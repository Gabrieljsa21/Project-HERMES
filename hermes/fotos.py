"""Fotos da Wikimedia Commons para os lugares que chegaram sem foto.

O Wikidata só dá foto a quem tem `P18`; o museu pequeno e o mirante do OpenStreetMap entram só com
nome e posição. `completar` procura a foto deles, do caminho mais certo para o menos certo:

1. o que o próprio lugar aponta: etiquetas `image` e `wikimedia_commons` do OSM, a categoria da
   Commons no Wikidata (`P373`) e a imagem do artigo da Wikipedia;
2. a categoria da Commons com o nome do lugar;
3. arquivos com o nome do lugar no título. A busca da Commons vive ocupada: sem resposta, o lugar
   volta à fila na próxima rodada.

Só entra foto do próprio lugar: o nome tem de aparecer no título (na categoria do lugar, basta uma
palavra própria dele no título: o pombo fotografado no parque também está nela), e a
posição (ou a cidade, no arquivo sem posição) tem de bater. Foto vizinha com outro assunto fica de
fora, mesmo que o lugar continue sem foto. Também sai o arquivo que a Commons põe na categoria de
outro lugar do catálogo ali perto: há foto do mercado enviada com o nome da alfândega ao lado. A imagem
do artigo da Wikipedia precisa citar o lugar no título, na descrição ou nas categorias.
Uma requisição por vez, com pausa, sempre em segundo plano.
"""

import json
import logging
import re
import sqlite3
import threading
import unicodedata
from dataclasses import dataclass
from datetime import date, timedelta
from urllib.parse import unquote

from hermes import banco
from hermes.catalogo import distancia_km
from hermes.provedores import wikimedia
from hermes.provedores.base import Progresso

log = logging.getLogger(__name__)

PROVEDOR = "commons-busca"       # distingue da foto que veio do Wikidata: a reimportação não a apaga
VALIDADE_DIAS = 60               # quem não tinha foto é procurado de novo depois disso
DISTANCIA_MAXIMA_KM = 3.0        # praia e parque são compridos: a foto pode sair da outra ponta
LARGURA_MINIMA = 640
MAXIMO_POR_NOME = 50             # com mais arquivos que isso, o nome é comum e quem decide é a posição ou a cidade
RAIO_POSICAO_M = 1000
FALHAS_SEGUIDAS = 3              # da busca: o resto fica para a próxima rodada

# Palavras que sozinhas não identificam lugar nenhum ("mirante leste", "Bairro de Centro").
GENERICAS = set("""a o as os e de da do das dos em no na the of and in at
    mirante mirador viewpoint vista ponto observacao pier deck museu museum ecomuseu memorial jardim garden jard
    parque park praca bairro centro rua avenida praia beach morro pico pedra ponta trilha casa bar cafe loja
    serra ilha lago lagoa rio baia nacional estadual municipal national castle bridge
    norte sul leste oeste nordeste noroeste sudeste sudoeste north south east west best""".split())
# Assunto que não é o lugar, mesmo com o nome dele no título.
OUTRO_ASSUNTO = set("""mapa map logo logotipo brasao bandeira flag planta diagrama diagram placa sign cartaz poster
    folheto livro documento carta retrato portrait selo assinatura marca figure
    amphibians reptiles anfibios repteis amigos visits visit wrapping
    prostituta prostituicao pessoas people mulher woman homem man menino menina selfie casamento wedding
    almoco jantar reuniao evento discussao palestra lancamento inauguracao protesto manifestacao passeata greve
    acidente incendio enchente crime policia""".split())
# Categoria da Commons que denuncia desenho: o "Morumbi.png" é o mapa do bairro.
CATEGORIA_DE_DESENHO = set("maps logos diagrams flags mapas logotipos".split())
# Antes do nome no título, dizem que a foto é de outra coisa ("Rua da Casa da Memória").
ANTES_DE_OUTRO = set("""rua avenida estrada rodovia travessa praca bairro restaurante hotel pousada bar perto proximo
    near ao lado frente desde from entre acesso caminho bondinho estacao ponto""".split())

INDICADA = "imagem indicada pelo OpenStreetMap"
DO_ARTIGO = "imagem do Wikidata ou do artigo da Wikipedia"   # às vezes é um bicho do parque ou a praia ao lado
# Antes do nome sem pontuação no meio, só estas (ou palavra genérica): "Pasocon Kobo Osaka Nipponbashi" é a loja.
LIGACOES = set("a o as os e de da do das dos em no na nos nas the of in at from sobre".split())

_rodada = threading.Lock()


@dataclass(frozen=True)
class Foto:
    arquivo: str                 # nome na Commons, sem "File:"
    evidencia: str               # por que é do lugar; vai para `fonte.trecho`
    autor: str | None
    licenca: str | None
    pagina: str | None


def _sem_acento(texto: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", texto or "")
                   if not unicodedata.combining(c)).casefold().replace("_", " ")


def _palavras(texto: str) -> list[str]:
    return re.findall(r"\w+", _sem_acento(texto))


def _sem_extensao(arquivo: str) -> str:
    return arquivo.rsplit(".", 1)[0]


def nome_limpo(nome: str) -> str:
    """Sem o aposto entre parênteses: "Praia X (área nudista)" -> "Praia X"."""
    return re.sub(r"\s*\([^)]*\)", "", nome or "").strip()


def _chave_nome(nome: str) -> str:
    return " ".join(_palavras(nome_limpo(nome)))


def identifica(nome: str) -> bool:
    """O nome tem alguma palavra própria, além do tipo do lugar e dos pontos cardeais."""
    return any(p not in GENERICAS and len(p) > 1 and not p.isdigit() for p in _palavras(nome_limpo(nome)))


def _posicao_do_nome(nome: str, texto: str) -> int:
    """Onde o nome começa no texto, em palavras inteiras e seguidas; -1 se não aparece."""
    alvo, palavras = _palavras(nome_limpo(nome)), _palavras(texto)
    if not alvo:
        return -1
    return next((i for i in range(len(palavras) - len(alvo) + 1) if palavras[i:i + len(alvo)] == alvo), -1)


def titulo_do_lugar(nome: str, titulo: str) -> bool:
    """O título do arquivo fala do lugar, e não de algo perto dele ou com o nome dele."""
    inicio = _posicao_do_nome(nome, titulo)
    if inicio < 0:
        return False
    palavras = _palavras(titulo)
    if set(palavras) & (OUTRO_ASSUNTO - set(_palavras(nome))) or set(palavras[max(0, inicio - 3):inicio]) & ANTES_DE_OUTRO:
        return False
    anterior = palavras[inicio - 1] if inicio else ""
    # "Loja Tal Bairro X": outro nome próprio colado no do lugar, sem ligação nem pontuação.
    return (len(anterior) < 3 or anterior.isdigit() or anterior in LIGACOES | GENERICAS
            or not re.search(rf"{anterior}\s+{palavras[inicio]}\b", _sem_acento(titulo)))


def _cita_o_nome(lugar: dict, textos: list[str]) -> bool:
    """Alguma palavra própria do nome aparece, mesmo colada em outra ("BateriaSaoCaetano")."""
    proprias = set(_palavras(nome_limpo(lugar["nome"]))) - GENERICAS - set(_palavras(lugar.get("cidade") or ""))
    texto = " ".join(p for t in textos for p in _palavras(t))
    return any(p in texto if len(p) > 3 else p in texto.split() for p in proprias if len(p) > 1)


def _perto(lugar: dict, coordenadas: list | None) -> float | None:
    if not coordenadas:
        return None
    return distancia_km(lugar["latitude"], lugar["longitude"], coordenadas[0]["lat"], coordenadas[0]["lon"])


def _cita_cidade(lugar: dict, textos: list[str]) -> bool:
    return bool(lugar.get("cidade")) and any(_posicao_do_nome(lugar["cidade"], t) >= 0 for t in textos)


def categoria_do_lugar(lugar: dict, pagina: dict) -> bool:
    """A categoria com o nome do lugar é dele: posição perto ou, sem posição, a cidade nas categorias acima."""
    acima = [c["title"] for c in pagina.get("categories", [])]
    if pagina.get("missing") or not pagina.get("categoryinfo", {}).get("files") \
            or any("isambiguation" in c for c in acima):
        return False
    distancia = _perto(lugar, pagina.get("coordinates"))
    return distancia <= DISTANCIA_MAXIMA_KM if distancia is not None else _cita_cidade(lugar, [pagina["title"], *acima])


def avaliar(lugar: dict, pagina: dict, certa: str | None = None) -> tuple[tuple, str] | None:
    """(ordem de preferência, evidência) se o arquivo é foto do lugar; None se não é.

    `certa` diz de onde o arquivo veio, se foi da categoria do lugar ou de quem o indica (`INDICADA`,
    `DO_ARTIGO`): aí o nome inteiro não precisa estar no título, mas a posição continua não podendo contradizer."""
    info = (pagina.get("imageinfo") or [{}])[0]
    if info.get("mime") not in ("image/jpeg", "image/png", "image/webp") or info.get("width", 0) < LARGURA_MINIMA:
        return None
    if not info.get("extmetadata", {}).get("LicenseShortName", {}).get("value"):
        return None
    titulo = _sem_extensao(pagina["title"].removeprefix("File:"))
    no_titulo = set(_palavras(titulo))
    if no_titulo & (OUTRO_ASSUNTO - set(_palavras(lugar["nome"]))):
        return None
    categorias = [c["title"].removeprefix("Category:") for c in pagina.get("categories", [])]
    if any(CATEGORIA_DE_DESENHO & set(_palavras(c)) for c in categorias):
        return None
    descricao = wikimedia.sem_html(info["extmetadata"].get("ImageDescription", {}).get("value", ""))
    distancia = _perto(lugar, pagina.get("coordinates"))
    if distancia is not None and distancia > DISTANCIA_MAXIMA_KM:
        return None
    nome_inteiro = titulo_do_lugar(lugar["nome"], titulo)
    do_nome = set(_palavras(nome_limpo(lugar["nome"])))
    if certa == DO_ARTIGO:
        if not _cita_o_nome(lugar, [titulo, descricao, *categorias]):
            return None
    elif certa and certa != INDICADA and not nome_inteiro:
        if not (do_nome - GENERICAS - set(_palavras(lugar.get("cidade") or ""))) & no_titulo:
            return None
    if certa not in (INDICADA, DO_ARTIGO):
        nas_categorias = {_chave_nome(c) for c in categorias}
        if _chave_nome(lugar["nome"]) not in nas_categorias and nas_categorias & lugar.get("vizinhos", frozenset()):
            return None
    if not certa:
        if not nome_inteiro:
            return None
        if distancia is None and not _cita_cidade(lugar, [titulo, descricao, *categorias]):
            return None
        certa = "nome no título"
    evidencia = certa + (f", a {round(distancia * 1000)} m do ponto" if distancia is not None else "")
    # Quanto mais do nome no título, mais a foto é do lugar inteiro (e não do lustre do museu). Foto em
    # pé perde metade no cartão; entre as deitadas, a mais larga.
    return (nome_inteiro, len({p for p in do_nome & no_titulo if len(p) > 2}), info["width"] >= info.get("height", 0), min(info["width"], 4000)), evidencia


# --- Consultas ----------------------------------------------------------------

def _apontados(lugares: list[dict]) -> tuple[dict[str, dict[str, str]], dict[str, set[str]]]:
    """O que cada lugar já aponta: (origem por arquivo, categorias da Commons), pelas etiquetas do OSM, pelo
    Wikidata e pelo artigo da Wikipedia."""
    arquivos: dict[str, dict[str, str]] = {l["chave"]: {} for l in lugares}
    categorias: dict[str, set[str]] = {l["chave"]: set() for l in lugares}
    qids: dict[str, str] = {}
    artigos: dict[str, dict[str, str]] = {}
    for lugar in lugares:
        chave, tags = lugar["chave"], lugar.get("tags") or {}
        for valor in (tags.get("wikimedia_commons", ""), tags.get("image", "")):
            achado = re.search(r"(File|Category):([^?#|;]+)", unquote(valor))
            if achado and achado.group(1) == "File":
                arquivos[chave][achado.group(2).replace("_", " ").strip()] = INDICADA
            elif achado:
                categorias[chave].add(achado.group(2).replace("_", " ").strip())
        qid = chave.removeprefix("wikidata:") if chave.startswith("wikidata:") else tags.get("wikidata")
        if qid and re.fullmatch(r"Q\d+", qid):
            qids[chave] = qid
        if re.match(r"[a-z]{2,3}:.", tags.get("wikipedia", "")):
            idioma, titulo = tags["wikipedia"].split(":", 1)
            artigos.setdefault(idioma, {})[chave] = titulo
    entidades = wikimedia.entidades_wikidata(list(qids.values())) if qids else {}
    for chave, qid in qids.items():
        dados = entidades.get(qid, {})
        for imagem in dados.get("imagens", []):
            arquivos[chave].setdefault(imagem, DO_ARTIGO)
        categorias[chave] |= set(dados.get("categorias", []))
        for idioma, titulo in dados.get("artigos", {}).items():
            artigos.setdefault(idioma, {}).setdefault(chave, titulo)
    for idioma, titulos in artigos.items():
        imagens = wikimedia.imagens_dos_artigos(idioma, list(titulos.values()))
        for chave, titulo in titulos.items():
            if titulo in imagens:
                arquivos[chave].setdefault(imagens[titulo], DO_ARTIGO)
    return arquivos, categorias


def _melhor(lugar: dict, paginas: list[dict], certa: str | None = None) -> Foto | None:
    aceitas = [(a[0], p["title"], a[1], p) for p in paginas if (a := avaliar(lugar, p, certa))]
    if not aceitas:
        return None
    _, titulo, evidencia, pagina = max(aceitas, key=lambda x: (x[0], x[1]))
    dados = wikimedia.autoria(pagina["imageinfo"][0])
    return Foto(titulo.removeprefix("File:"), evidencia, dados["autor"], dados["licenca"], dados["pagina"])


def procurar(lugares: list[dict], progresso: Progresso = lambda m: None) -> tuple[dict[str, Foto], set[str]]:
    """(foto por chave, chaves sem resposta). Cada lugar traz chave, nome, latitude, longitude,
    cidade, `vizinhos` e `tags` do OSM. Quem não está em nenhum dos dois foi procurado e não tem foto que sirva."""
    fotos: dict[str, Foto] = {}
    progresso(f"Fotos na Wikimedia Commons: {len(lugares)} lugares")
    arquivos, categorias = _apontados(lugares)
    detalhes = wikimedia.arquivos_commons([a for lista in arquivos.values() for a in lista])
    for lugar in lugares:
        for origem in (INDICADA, DO_ARTIGO):
            paginas = [detalhes[a] for a, de in arquivos[lugar["chave"]].items() if de == origem and a in detalhes]
            if foto := _melhor(lugar, paginas, origem):
                fotos[lugar["chave"]] = foto
                break

    # Categorias: as apontadas e as que têm o nome do lugar, com e sem a cidade.
    faltam = [l for l in lugares if l["chave"] not in fotos]
    por_nome: dict[str, list[str]] = {}
    for lugar in faltam:
        nome = nome_limpo(lugar["nome"])
        por_nome[lugar["chave"]] = ([f"{nome} ({lugar['cidade']})"] if lugar.get("cidade") else []) + [nome] \
            if identifica(nome) else []
    todas = [c for l in faltam for c in [*categorias[l["chave"]], *por_nome[l["chave"]]]]
    paginas_categoria = wikimedia.categorias_commons(todas)
    conteudo: dict[str, list[dict]] = {}
    for lugar in faltam:
        nomes = sorted(categorias[lugar["chave"]]) + [
            c for c in por_nome[lugar["chave"]]
            if c in paginas_categoria and categoria_do_lugar(lugar, paginas_categoria[c])]
        for nome in nomes:
            if nome not in conteudo:
                conteudo[nome] = wikimedia.arquivos_da_categoria(nome)
            if foto := _melhor(lugar, conteudo[nome], f"categoria {nome}"):
                fotos[lugar["chave"]] = foto
                break

    # Título: só diz algo de quem tem nome próprio.
    faltam = [l for l in faltam if l["chave"] not in fotos and identifica(l["nome"])]
    candidatos: dict[str, list[str]] = {}
    falhas = 0
    for numero, lugar in enumerate(faltam, start=1):
        if falhas >= FALHAS_SEGUIDAS:
            break
        progresso(f"Fotos na Wikimedia Commons: {numero} de {len(faltam)}")
        try:
            achados = wikimedia.arquivos_pelo_titulo(nome_limpo(lugar["nome"]), MAXIMO_POR_NOME)
            if len(achados) >= MAXIMO_POR_NOME:   # nome comum: o arquivo daqui pode ter ficado de fora da lista
                achados = wikimedia.arquivos_perto(lugar["latitude"], lugar["longitude"], RAIO_POSICAO_M)
                if lugar.get("cidade"):
                    achados += wikimedia.arquivos_pelo_titulo(nome_limpo(lugar["nome"]), MAXIMO_POR_NOME, lugar["cidade"])
            falhas = 0
        except wikimedia.ErroMediaWiki as erro:
            log.info("Busca da Commons sem resposta (%s)", erro)
            falhas += 1
            continue
        candidatos[lugar["chave"]] = [a for a in achados if titulo_do_lugar(lugar["nome"], _sem_extensao(a))]
    detalhes = wikimedia.arquivos_commons([a for lista in candidatos.values() for a in lista])
    for lugar in faltam:
        paginas = [detalhes[a] for a in candidatos.get(lugar["chave"], []) if a in detalhes]
        if foto := _melhor(lugar, paginas):
            fotos[lugar["chave"]] = foto
    return fotos, {l["chave"] for l in faltam} - set(candidatos)


# --- Banco ----------------------------------------------------------------------

def pendentes(conexao: sqlite3.Connection, pais: str, hoje: date | None = None) -> list[dict]:
    """Lugares visíveis do país sem foto e ainda não procurados nos últimos `VALIDADE_DIAS`."""
    limite = ((hoje or date.today()) - timedelta(days=VALIDADE_DIAS)).isoformat()
    with banco.trava:
        linhas = conexao.execute(
            "SELECT a.chave, a.nome, a.latitude, a.longitude, c.nome AS cidade, "
            "(SELECT conteudo FROM importacao_bruta WHERE provedor = 'openstreetmap' AND chave_externa = a.chave) AS bruto "
            "FROM atracao a LEFT JOIN cidade c ON c.chave = a.cidade "
            "LEFT JOIN busca_foto b ON b.chave = a.chave "
            "WHERE a.pais = ? AND a.oculto IS NULL AND a.latitude IS NOT NULL AND a.longitude IS NOT NULL "
            "AND a.tipo IS NOT 'evento' AND (b.buscado_em IS NULL OR b.buscado_em <= ?) "
            "AND NOT EXISTS (SELECT 1 FROM imagem WHERE entidade = 'atracao' AND chave = a.chave) "
            "ORDER BY a.popularidade DESC, a.chave", (pais, limite)).fetchall()
        todos = conexao.execute("SELECT chave, nome, latitude, longitude FROM atracao "
                                "WHERE pais = ? AND latitude IS NOT NULL", (pais,)).fetchall() if linhas else []
    todos = [(l["chave"], _chave_nome(l["nome"]), l["latitude"], l["longitude"]) for l in todos if identifica(l["nome"])]

    def vizinhos(lugar) -> frozenset[str]:
        """Nome dos outros lugares do catálogo por perto."""
        return frozenset(nome for chave, nome, lat, lon in todos if chave != lugar["chave"] and distancia_km(
            lugar["latitude"], lugar["longitude"], lat, lon) <= DISTANCIA_MAXIMA_KM)

    return [{**{k: l[k] for k in ("chave", "nome", "latitude", "longitude", "cidade")},
             "vizinhos": vizinhos(l), "tags": json.loads(l["bruto"]).get("tags") if l["bruto"] else None} for l in linhas]


def gravar(conexao: sqlite3.Connection, fotos: dict[str, Foto]) -> int:
    """Grava as fotos com autor, licença e página. Quem ganhou foto nesse meio-tempo fica como está."""
    gravadas = 0
    with banco.trava:
        for chave, foto in fotos.items():
            if conexao.execute("SELECT 1 FROM imagem WHERE entidade = 'atracao' AND chave = ?", (chave,)).fetchone():
                continue
            fonte = conexao.execute(
                "INSERT INTO fonte (provedor, url, licenca, autor, trecho, tipo, confianca, verificado_em) "
                "VALUES (?, ?, ?, ?, ?, 'aberta', 'media', ?)",
                (PROVEDOR, foto.pagina, foto.licenca, foto.autor, foto.evidencia, date.today().isoformat())).lastrowid
            conexao.execute(
                "INSERT INTO imagem (entidade, chave, url, autor, licenca, fonte_id) VALUES ('atracao', ?, ?, ?, ?, ?)",
                (chave, wikimedia.url_imagem(foto.arquivo), foto.autor, foto.licenca, fonte))
            gravadas += 1
        conexao.commit()
    return gravadas


def completar(conexao: sqlite3.Connection, pais: str, progresso: Progresso = lambda m: None) -> int:
    """Procura e grava a foto dos lugares do país que não têm. Devolve quantos ganharam foto.

    Uma rodada por vez no processo: a segunda sai sem fazer nada. Quem ficou sem resposta não é
    marcado e volta na próxima rodada."""
    if not _rodada.acquire(blocking=False):
        return 0
    try:
        lugares = pendentes(conexao, pais)
        if not lugares:
            return 0
        fotos, sem_resposta = procurar(lugares, progresso)
        gravadas = gravar(conexao, fotos)
        with banco.trava:
            conexao.executemany(
                "INSERT INTO busca_foto (chave, buscado_em) VALUES (?, ?) "
                "ON CONFLICT(chave) DO UPDATE SET buscado_em = excluded.buscado_em",
                [(l["chave"], date.today().isoformat()) for l in lugares if l["chave"] not in sem_resposta])
            conexao.commit()
        log.info("Fotos de %s: %s de %s lugares, %s sem resposta", pais, gravadas, len(lugares), len(sem_resposta))
        return gravadas
    finally:
        _rodada.release()

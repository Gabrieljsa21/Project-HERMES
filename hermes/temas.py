"""Pesquisa de lugares por tema (cultura otaku, games, principais pontos turísticos).

As classes do Wikidata não cobrem interesses de nicho: não existe "lugar
otaku", e bairros que são distritos oficiais (Shibuya, Shinjuku) ficam de
fora da importação por serem municípios. A pesquisa tem dois passos:

1. o LLM sugere candidatos para o tema no país (só sugere);
2. cada candidato é procurado no Wikidata e só entra se existir, ficar no
   país e tiver coordenada;
3. o que não está no Wikidata (lojas, fliperamas, cafés) é procurado no
   OpenStreetMap (Nominatim). Achado no país, entra sem foto e com a frase
   do LLM marcada como descrição gerada por IA. O que não for achado em
   nenhum dos dois é descartado.

Os lugares confirmados passam pela mesma montagem da importação (resumo,
foto, tradução) e ficam ligados ao tema em `atracao_tema`.

Cada tema também tem a pesquisa de eventos anuais (`hermes.eventos`), com a
chave "eventos:<tema>" em `pesquisa_tema`; os eventos ficam ligados ao mesmo
tema.

Cada destino de viagem do país também ganha uma pesquisa dos principais pontos
dele ("destino:<chave da cidade>"): a pesquisa do país inteiro lista o que é
famoso nacionalmente e deixa de fora destinos pequenos (as praias de Fernando
de Noronha). Os lugares achados entram como "principais".
"""

import re
import sqlite3
import time
from datetime import datetime

from hermes import banco, eventos, llm
from hermes.catalogo import fechado_no_osm, gravar_lugares, ocultar
from hermes.provedores.base import Fonte, LugarImportado, Progresso
from hermes.provedores.http import obter_json
from hermes.provedores.lugares.wikidata import classificar, detalhar, subclasses_de_interesse
from hermes.provedores.wikimedia import qid, sparql
from hermes.tipos import DETALHES_TEMA, TEMAS
from hermes.traducao import MODELO, traduzir_catalogo

URL_WIKIDATA_API = "https://www.wikidata.org/w/api.php"
URL_NOMINATIM = "https://nominatim.openstreetmap.org/search"
PAUSA_NOMINATIM = 1.1  # a política de uso do Nominatim pede no máximo 1 consulta por segundo
TEMA_PRINCIPAIS = "principais"
MINIMO_SITELINKS = 3   # menos que isso costuma ser item duplicado ou sem conteúdo
# Acontecimentos que o LLM às vezes sugere como "lugar" (o incêndio de um prédio
# em Kabukichō entrou como lugar de cosplay). Não dá para excluir "acontecimento"
# inteiro: no Wikidata, mercado também é um.
ACONTECIMENTOS_EXCLUIDOS = ["Q3839081", "Q83267", "Q171558", "Q3196"]  # desastre, crime, acidente, incêndio

# O que pedir ao LLM em cada tema, e quantos candidatos.
PEDIDOS = {
    TEMA_PRINCIPAIS: ("os principais pontos turísticos, os lugares mais famosos e visitados, inclusive bairros e "
                      "cruzamentos famosos", 60),
    "otaku": ("cultura otaku: bairros, ruas e lojas de anime, mangá e colecionáveis, cafés temáticos", 30),
    "anime_manga": ("anime e mangá: só lugares dedicados ao tema, como museus de anime e mangá, estúdios abertos "
                    "à visita, lojas oficiais e cafés temáticos; não inclua castelos, templos, parques, "
                    "festivais ou museus gerais só por aparecerem em alguma obra", 30),
    "games": ("games: lojas oficiais (Nintendo, Pokémon), museus de jogos, fliperamas famosos", 30),
    "cosplay": ("cosplay: bairros, lojas e locais conhecidos por encontros de cosplay", 20),
    "musica": ("música pop e idols: casas de show famosas, lojas de música, teatros de idols e lugares ligados "
               "a artistas", 20),
    "carros": ("carros e cultura JDM (como em Velozes e Furiosos: Desafio em Tóquio e Initial D): pontos de "
               "encontro de carros customizados (como o Daikoku PA), pistas de drift abertas ao público, museus e "
               "showrooms de montadoras e de carros esportivos, lojas famosas de peças e de tuning, estradas de "
               "montanha famosas entre os fãs", 25),
    "gastronomia": ("gastronomia: ruas e mercados de comida, praças de alimentação famosas, museus de comida "
                    "(ramen, por exemplo) e restaurantes históricos ou muito famosos", 30),
    "cafes_tematicos": ("cafés e restaurantes temáticos: cafés de animais (gatos, corujas, ouriços), maid cafés "
                        "e restaurantes com tema", 20),
    "vida_noturna": ("vida noturna: ruas e becos de bares, áreas de izakaya, karaokê famoso, bares com vista", 20),
    "tradicional": ("cultura tradicional: casas de chá e cerimônia do chá, aluguel de quimono, oficinas de "
                    "artesanato, teatros de kabuki e nô, bairros de gueixas", 25),
    "historia": ("samurais e história: castelos, museus de samurais e ninjas, vilas e ruas históricas "
                 "preservadas", 25),
    "arte": ("arte e design: museus de arte, arte digital imersiva, ilhas e parques de arte, arquitetura "
             "moderna famosa", 25),
    "tecnologia": ("tecnologia e robôs: museus de ciência e tecnologia, showrooms de marcas, lojas de "
                   "eletrônicos famosas", 20),
    "compras": ("moda e compras: ruas de moda, lojas de departamento famosas, outlets e lojas de 100 ienes "
                "conhecidas", 25),
    "mirantes": ("mirantes e fotografia: observatórios, vistas famosas da cidade e paisagens muito "
                 "fotografadas", 25),
    "esportes": ("esportes: arenas de sumô, estádios de beisebol, academias e museus de artes marciais", 15),
    "trilhas": ("trilhas e natureza: caminhadas de um dia, florestas, desfiladeiros e montanhas fáceis de "
                "subir", 25),
    "mergulho": ("mergulho: escolas e centros de mergulho que dão curso de certificação para turistas (PADI, SSI), "
                 "de preferência com instrutor que fala inglês, e os pontos de mergulho mais conhecidos", 20),
}


def categoria_padrao(tema: str) -> str:
    """Categoria de quem não cabe em nenhuma classe do Wikidata."""
    return DETALHES_TEMA[tema].categoria if tema in DETALHES_TEMA else "cultura"

INSTRUCOES = (
    "Você ajuda a montar o catálogo de um planejador de viagens. Liste só lugares físicos que existem e estão "
    "abertos hoje no país pedido e que um turista pode visitar. Não invente: se não tiver certeza de que o "
    "lugar existe, não liste. Não liste cidades inteiras, lugares fechados, planejados ou de outro país. O "
    "nome vai sem comentários entre parênteses. Responda só com JSON {\"lugares\": [{\"nome\": nome em "
    "inglês, como aparece na Wikipedia ou no mapa, \"nome_local\": nome na língua do país, \"cidade\": "
    "cidade, \"descricao\": uma frase em português dizendo o que o lugar é}]}, dos mais conhecidos para os menos."
)

CONSULTA_ACONTECIMENTOS = """
SELECT DISTINCT ?item WHERE {{
  VALUES ?item {{ {itens} }}
  VALUES ?raiz {{ {raizes} }}
  ?item wdt:P31 ?classe.
  ?classe wdt:P279* ?raiz. hint:Prior hint:gearing "forward".
}}
"""

CONSULTA_CONFIRMACAO = """
SELECT ?item (MAX(?sl) AS ?sitelinks) (GROUP_CONCAT(DISTINCT ?tipo) AS ?tipos) WHERE {{
  VALUES ?item {{ {itens} }}
  ?item wdt:P17 wd:{pais}; wdt:P625 []; wikibase:sitelinks ?sl.
  OPTIONAL {{ ?item wdt:P31 ?tipo }}
}} GROUP BY ?item
"""


PREFIXO_DESTINO = "destino:"
QUANTIDADE_DESTINO = 30


def pedido_de_destino(nome: str) -> str:
    return (f"os principais pontos turísticos de {nome} e arredores: praias, mirantes, trilhas, parques, museus, "
            f"bairros e lugares que todo visitante conhece")


def candidatos_llm(nome_pais: str, tema: str, pedido_livre: tuple[str, int] | None = None) -> list[dict]:
    pedido, quantidade = pedido_livre or PEDIDOS[tema]
    resposta = llm.chamar_json([
        {"role": "system", "content": INSTRUCOES},
        {"role": "user", "content": f"País: {nome_pais}. Tema: {pedido}. Liste até {quantidade} lugares."},
    ], MODELO)
    lugares = resposta.get("lugares")
    return [l for l in lugares if isinstance(l, dict) and l.get("nome")] if isinstance(lugares, list) else []


def limpar_nome(nome: str) -> str:
    """Tira comentários que o LLM às vezes põe no nome: "Kanda Myojin (Anime Pilgrimage)" -> "Kanda Myojin"."""
    return re.split(r"\s+[(\[–—]|\s+-\s+", nome or "")[0].strip()


def _buscar_ids(texto: str, idioma: str) -> list[str]:
    if not texto:
        return []
    resposta = obter_json(URL_WIKIDATA_API, {
        "action": "wbsearchentities", "search": texto, "language": idioma, "limit": 3, "format": "json",
    }, timeout=30)
    return [item["id"] for item in resposta.get("search", [])]


def confirmar(candidatos: list[dict], pais_qid: str, idioma_local: str,
              cidades_excluidas: set[str]) -> tuple[dict[str, tuple[float, set[str]]], list[dict]]:
    """QID confirmado de cada candidato -> (sitelinks, classes), e os candidatos
    que o Wikidata não confirmou. Vale o resultado da busca que está no país, tem
    coordenada, não é uma das cidades e é o mais citado."""
    por_candidato = [
        _buscar_ids(limpar_nome(c.get("nome", "")), "en") + _buscar_ids(limpar_nome(c.get("nome_local", "")), idioma_local)
        for c in candidatos
    ]
    todos = sorted({i for ids in por_candidato for i in ids})
    validos: dict[str, tuple[float, set[str]]] = {}
    for inicio in range(0, len(todos), 150):
        lote = todos[inicio:inicio + 150]
        itens = " ".join(f"wd:{i}" for i in lote)
        for linha in sparql(CONSULTA_CONFIRMACAO.format(itens=itens, pais=pais_qid)):
            validos[qid(linha["item"])] = (float(linha["sitelinks"]),
                                           {qid(t) for t in linha.get("tipos", "").split()})
        raizes = " ".join(f"wd:{r}" for r in ACONTECIMENTOS_EXCLUIDOS)
        for linha in sparql(CONSULTA_ACONTECIMENTOS.format(itens=itens, raizes=raizes)):
            validos.pop(qid(linha["item"]), None)
    # Entre os resultados válidos de cada candidato fica o mais citado: a busca
    # às vezes devolve antes um item duplicado e quase vazio ("Kiyomizu-dera
    # Temple", 2 artigos) do que o principal (Kiyomizu-dera, 77).
    confirmados, sem_wikidata = {}, []
    for candidato, ids in zip(candidatos, por_candidato):
        opcoes = [c for c in ids if c in validos and f"wikidata:{c}" not in cidades_excluidas
                  and validos[c][0] >= MINIMO_SITELINKS]
        if opcoes:
            melhor = max(opcoes, key=lambda c: validos[c][0])
            confirmados[melhor] = validos[melhor]
        else:
            sem_wikidata.append(candidato)
    return confirmados, sem_wikidata


def localizar_no_osm(candidatos: list[dict], pais: str, tema: str) -> list[LugarImportado]:
    """Procura no OpenStreetMap os candidatos sem Wikidata; entram só os achados no país."""
    lugares, vistos = [], set()
    for candidato in candidatos:
        achado = None
        for texto in (limpar_nome(candidato.get("nome", "")), limpar_nome(candidato.get("nome_local", ""))):
            if not texto:
                continue
            consulta = f"{texto}, {candidato['cidade']}" if candidato.get("cidade") else texto
            resultado = obter_json(URL_NOMINATIM, {"q": consulta, "format": "jsonv2", "limit": 1,
                                                   "countrycodes": pais.lower(), "extratags": 1}, timeout=30)
            time.sleep(PAUSA_NOMINATIM)
            if resultado and fechado_no_osm(resultado[0].get("extratags") or {}):
                break
            if resultado:
                achado = resultado[0]
                break
        if not achado:
            continue
        chave = f"osm:{achado['osm_type']}/{achado['osm_id']}"
        if chave in vistos:
            continue
        vistos.add(chave)
        descricao = (candidato.get("descricao") or "").strip() or None
        lugares.append(LugarImportado(
            chave=chave,
            nome=limpar_nome(candidato["nome"]),
            categoria=categoria_padrao(tema),
            fonte=Fonte(provedor="openstreetmap", tipo="aberta", confianca="media",
                        url=f"https://www.openstreetmap.org/{achado['osm_type']}/{achado['osm_id']}", licenca="ODbL 1.0"),
            conteudo_bruto={"candidato": candidato, "nominatim": achado},
            descricao=descricao,
            # Provedor terminando em "-pt": a frase já vem em português e não passa pela tradução.
            fonte_descricao=Fonte(provedor="llm-pt", tipo="extraido_llm", confianca="baixa",
                                  trecho=f"Frase escrita por {MODELO} ao sugerir o lugar.") if descricao else None,
            latitude=float(achado["lat"]),
            longitude=float(achado["lon"]),
        ))
    return lugares


def interesses(conexao: sqlite3.Connection) -> list[str]:
    with banco.trava:
        return [l["tema"] for l in conexao.execute("SELECT tema FROM interesse_tema ORDER BY tema")]


def definir_interesses(conexao: sqlite3.Connection, temas: list[str]) -> None:
    desconhecidos = set(temas) - set(TEMAS)
    if desconhecidos:
        raise ValueError(f"Temas desconhecidos: {', '.join(sorted(desconhecidos))}")
    agora = datetime.now().isoformat(timespec="seconds")
    with banco.trava:
        conexao.execute("DELETE FROM interesse_tema")
        conexao.executemany("INSERT INTO interesse_tema (tema, atualizado_em) VALUES (?, ?)",
                            [(tema, agora) for tema in temas])
        conexao.commit()


def pendentes(conexao: sqlite3.Connection, pais: str) -> list[str]:
    """Pesquisas que faltam no país: os principais pontos e os interesses ainda
    não pesquisados, cada um com a pesquisa de eventos ("eventos:<tema>") depois."""
    with banco.trava:
        feitos = {l["tema"] for l in conexao.execute("SELECT tema FROM pesquisa_tema WHERE pais = ?", (pais,))}
    temas = [TEMA_PRINCIPAIS, *interesses(conexao)]
    with banco.trava:
        destinos = [f"{PREFIXO_DESTINO}{l['cidade_base']}" for l in conexao.execute(
            "SELECT DISTINCT cidade_base FROM viagem WHERE pais = ? AND cidade_base IS NOT NULL ORDER BY cidade_base",
            (pais,))]
    todas = temas + destinos + [eventos.chave(t) for t in temas if t in eventos.PEDIDOS]
    return [t for t in todas if t not in feitos]


def pesquisar_tema(conexao: sqlite3.Connection, pais: str, config_pais: dict, tema: str,
                   progresso: Progresso = lambda mensagem: None) -> int:
    """Pesquisa um tema (ou os eventos dele, "eventos:<tema>") no país e grava o
    que foi confirmado. Devolve quantos encontrou."""
    if eventos.eh_pesquisa_de_eventos(tema):
        tema_base = tema.removeprefix(eventos.PREFIXO)
        achados = eventos.pesquisar(conexao, pais, config_pais, tema_base, progresso)
        _ligar_ao_tema(conexao, pais, tema, tema_base, achados,
                       f"Evento sugerido por {MODELO} e confirmado no Wikidata (país).")
        return len(achados)
    pesquisa, pedido_livre = tema, None
    if tema.startswith(PREFIXO_DESTINO):
        with banco.trava:
            cidade = conexao.execute("SELECT nome FROM cidade WHERE chave = ?",
                                     (tema.removeprefix(PREFIXO_DESTINO),)).fetchone()
        nome_destino = cidade["nome"] if cidade else tema.removeprefix(PREFIXO_DESTINO)
        pedido_livre = (pedido_de_destino(nome_destino), QUANTIDADE_DESTINO)
        tema, rotulo = TEMA_PRINCIPAIS, f"principais de {nome_destino}"
    else:
        rotulo = "principais pontos turísticos" if tema == TEMA_PRINCIPAIS else TEMAS[tema].split(":")[0].lower()
    progresso(f"Pesquisando {rotulo}")
    candidatos = candidatos_llm(config_pais["nome"], tema, pedido_livre)
    with banco.trava:
        cidades = {l["chave"] for l in conexao.execute("SELECT chave FROM cidade WHERE pais = ?", (pais,))}
    progresso(f"Conferindo {len(candidatos)} sugestões no Wikidata ({rotulo})")
    confirmados, sem_wikidata = confirmar(candidatos, config_pais["wikidata"], config_pais.get("idioma", "en"), cidades)

    subclasses = subclasses_de_interesse()
    escolhidos = {}
    for codigo, (sitelinks, classes) in confirmados.items():
        achado = classificar(classes, subclasses)
        categoria, tipo = (achado[1], achado[2]) if achado else (categoria_padrao(tema), None)
        escolhidos[codigo] = (sitelinks, categoria, tipo)
    lugares = detalhar(escolhidos, progresso, config_pais.get("classe_regiao")) if escolhidos else []
    if sem_wikidata:
        progresso(f"Procurando {len(sem_wikidata)} lugares no OpenStreetMap ({rotulo})")
        lugares += localizar_no_osm(sem_wikidata, pais, tema)
    gravar_lugares(conexao, pais, f"tema:{tema}", lugares)
    _ligar_ao_tema(conexao, pais, pesquisa, tema, lugares,
                   f"Sugerido por {MODELO} para o tema e confirmado no Wikidata (país e coordenada).")
    return len(lugares)


def _ligar_ao_tema(conexao: sqlite3.Connection, pais: str, pesquisa: str, tema: str,
                   lugares: list[LugarImportado], trecho: str) -> None:
    """Liga os lugares ao tema e registra a pesquisa como feita."""
    agora = datetime.now().isoformat(timespec="seconds")
    fonte = Fonte(provedor=f"tema:{tema}", tipo="extraido_llm", confianca="media", trecho=trecho)
    with banco.trava:
        fonte_id = conexao.execute(
            "INSERT INTO fonte (provedor, url, licenca, autor, trecho, tipo, confianca, verificado_em) "
            "VALUES (?, NULL, NULL, NULL, ?, ?, ?, ?)",
            (fonte.provedor, fonte.trecho, fonte.tipo, fonte.confianca, fonte.verificado_em),
        ).lastrowid
        conexao.executemany(
            "INSERT INTO atracao_tema (chave, tema, fonte_id) VALUES (?, ?, ?) "
            "ON CONFLICT(chave, tema) DO UPDATE SET fonte_id = excluded.fonte_id",
            [(lugar.chave, tema, fonte_id) for lugar in lugares],
        )
        conexao.execute(
            "INSERT INTO pesquisa_tema (pais, tema, pesquisado_em, encontrados) VALUES (?, ?, ?, ?) "
            "ON CONFLICT(pais, tema) DO UPDATE SET pesquisado_em = excluded.pesquisado_em, "
            "encontrados = excluded.encontrados",
            (pais, pesquisa, agora, len(lugares)),
        )
        conexao.commit()


def pesquisar_pendentes(conexao: sqlite3.Connection, pais: str, config_pais: dict,
                        progresso: Progresso = lambda mensagem: None) -> dict:
    """Pesquisa os temas que faltam e traduz as descrições novas."""
    if not llm.disponivel():
        progresso("Pesquisa por tema pulada: nenhuma chave do Groq configurada")
        return {"temas": {}}
    resultado = {}
    for tema in pendentes(conexao, pais):
        try:
            resultado[tema] = pesquisar_tema(conexao, pais, config_pais, tema, progresso)
        except llm.LimiteDiario:
            progresso("Pesquisa pausada: limite diário do Groq; o resto fica para depois")
            break
    if resultado:
        ocultar(conexao, pais, progresso)
    traduzir_catalogo(conexao, pais, progresso)
    return {"temas": resultado}

"""OpenStreetMap como segundo provedor de lugares, por região da viagem.

O catálogo do Wikidata só leva o que tem `minimo_sitelinks` artigos na Wikipedia (6 no Japão):
fica de fora o museu pequeno, o mirante do bairro, o onsen local. `importar_regiao` busca no
Overpass, num raio de `RAIO_KM` em volta de cada base da viagem, os pontos turísticos com nome
(`ETIQUETAS`), descarta os fechados, os que o catálogo já tem (pelo Wikidata da etiqueta ou por
nome igual a menos de `DISTANCIA_MESMO_M`) e grava o resto como `osm:<tipo>/<id>`, com
popularidade baixa: entram no deck depois dos famosos. Templo e santuário só entram com
artigo na Wikipedia (o Japão tem dezenas de milhares sem nada a ver para o turista); o resto vai
até `MAXIMO_POR_BASE` por base, os com artigo primeiro.

Roda em segundo plano (tarefa `viagem/<id>/osm`), nunca durante o swipe; a vigia diária refaz
a região de cada viagem futura depois de `VALIDADE_DIAS`.
"""

import dataclasses
import logging
import math
import sqlite3
import unicodedata
from datetime import date

from hermes import banco, catalogo, recomendacao, traducao
from hermes.provedores.base import Fonte, LugarImportado, Progresso
from hermes.provedores.http import obter_json
from hermes.provedores.lugares.wikidata import detalhar

log = logging.getLogger(__name__)

URL_OVERPASS = "https://overpass-api.de/api/interpreter"
RAIO_KM = 25
DISTANCIA_MESMO_M = 300
VALIDADE_DIAS = 60
MAXIMO_POR_BASE = 200
POPULARIDADE_COM_WIKI = 1.0   # tem artigo, mas menos que o mínimo do catálogo
POPULARIDADE_SEM_WIKI = 0.3

# (chave, valor) da etiqueta do OSM -> (categoria, tipo)
ETIQUETAS = {
    ("tourism", "museum"): ("cultura", "museu"),
    ("tourism", "theme_park"): ("parques", "parque_tematico"),
    ("tourism", "zoo"): ("natureza", "zoologico"),
    ("tourism", "aquarium"): ("natureza", "aquario"),
    ("tourism", "viewpoint"): ("natureza", None),
    ("historic", "castle"): ("cultura", "castelo"),
    ("leisure", "garden"): ("natureza", "jardim"),
    ("natural", "waterfall"): ("natureza", "cachoeira"),
    ("amenity", "public_bath"): ("natureza", "onsen"),
    ("tourism", "attraction"): ("cultura", None),
    ("historic", "archaeological_site"): ("cultura", "sitio_arqueologico"),
    ("historic", "ruins"): ("cultura", "sitio_arqueologico"),
    ("natural", "peak"): ("natureza", "montanha"),
    ("amenity", "place_of_worship"): ("cultura", None),
}
# Só com artigo na Wikipedia: em Tóquio são 2.700 templos com Wikidata e centenas de "atrações" genéricas.
SO_COM_WIKIPEDIA = {("tourism", "attraction"), ("historic", "archaeological_site"), ("historic", "ruins"),
                    ("natural", "peak"), ("amenity", "place_of_worship")}
RELIGIAO_TIPO = {"shinto": "santuario", "buddhist": "templo", "christian": "igreja"}


class ErroOverpass(RuntimeError):
    """O Overpass respondeu 200 com erro no `remark` (tempo esgotado, memória)."""


def _sem_acento(texto: str) -> str:
    return unicodedata.normalize("NFKD", texto or "").encode("ascii", "ignore").decode().lower().strip()


def consulta(latitude: float, longitude: float, raio_km: float = RAIO_KM) -> str:
    """Overpass QL de uma caixa de `raio_km` em volta do ponto, um filtro por chave (o `around` com
    um filtro por etiqueta passa do tempo do servidor em Tóquio)."""
    dlat = raio_km / 111.0
    dlon = raio_km / (111.0 * max(math.cos(math.radians(latitude)), 0.1))
    caixa = f"{latitude - dlat:.4f},{longitude - dlon:.4f},{latitude + dlat:.4f},{longitude + dlon:.4f}"
    grupos: dict[tuple[str, bool], list[str]] = {}
    for chave, valor in ETIQUETAS:
        if (chave, valor) != ("amenity", "public_bath"):
            grupos.setdefault((chave, (chave, valor) in SO_COM_WIKIPEDIA), []).append(valor)
    partes = [f'nwr["{chave}"~"^({"|".join(valores)})$"]["name"]{'["wikipedia"]' if wiki else ""};'
              for (chave, wiki), valores in grupos.items()]
    partes.append('nwr["amenity"="public_bath"]["bath:type"="onsen"]["name"];')
    # O que fica dentro de um parque temático conhecido (os brinquedos da Disney) sai; o parque fica.
    return (f"[out:json][timeout:150][bbox:{caixa}];"
            'wr["tourism"="theme_park"]["wikidata"]->.parques;.parques map_to_area->.areas;'
            f"({''.join(partes)})->.todos;nwr.todos(area.areas)->.dentro;"
            "((.todos; - .dentro;);.parques;);out center tags;")


def _classificar(etiquetas: dict) -> tuple[str, str | None] | None:
    for (chave, valor), destino in ETIQUETAS.items():
        if etiquetas.get(chave) == valor:
            categoria, tipo = destino
            if (chave, valor) == ("amenity", "place_of_worship"):
                tipo = RELIGIAO_TIPO.get(etiquetas.get("religion", ""))
                if tipo is None:
                    return None
            return categoria, tipo
    return None


def lugares_da_resposta(resposta: dict) -> list[LugarImportado]:
    """Os elementos do Overpass que viram lugar: com nome, classificáveis e abertos."""
    lugares = []
    for elemento in resposta.get("elements") or []:
        etiquetas = elemento.get("tags") or {}
        classe = _classificar(etiquetas)
        nome = etiquetas.get("name:pt") or etiquetas.get("name:en") or etiquetas.get("name")
        centro = elemento.get("center") or elemento
        if not classe or not nome or centro.get("lat") is None or catalogo.fechado_no_osm(etiquetas):
            continue
        tipo_osm, ident = elemento["type"], elemento["id"]
        wiki = bool(etiquetas.get("wikidata") or etiquetas.get("wikipedia"))
        lugares.append(LugarImportado(
            chave=f"osm:{tipo_osm}/{ident}", nome=nome, categoria=classe[0], tipo=classe[1],
            fonte=Fonte(provedor="openstreetmap", tipo="aberta", confianca="media",
                        url=f"https://www.openstreetmap.org/{tipo_osm}/{ident}", licenca="ODbL 1.0"),
            conteudo_bruto={"tags": etiquetas},
            latitude=float(centro["lat"]), longitude=float(centro["lon"]),
            popularidade=POPULARIDADE_COM_WIKI if wiki else POPULARIDADE_SEM_WIKI,
        ))
    # Teto por base: os com artigo primeiro e, em cada faixa, um de cada etiqueta por vez (sem o
    # rodízio, os 560 museus de Tóquio ocupariam tudo).
    ordem = {etiqueta: i for i, etiqueta in enumerate(ETIQUETAS)}
    vez: dict[tuple, int] = {}

    def posicao(lugar: LugarImportado) -> tuple:
        etiqueta = min(ordem[(k, v)] for k, v in ETIQUETAS if lugar.conteudo_bruto["tags"].get(k) == v)
        faixa = (-lugar.popularidade, etiqueta)
        vez[faixa] = vez.get(faixa, -1) + 1
        return -lugar.popularidade, vez[faixa], etiqueta

    return sorted(lugares, key=posicao)[:MAXIMO_POR_BASE]


def mesmo_lugar(lugar: LugarImportado, existentes: list[dict]) -> dict | None:
    """O lugar já gravado com o mesmo nome (ou um dentro do outro) a menos de `DISTANCIA_MESMO_M`."""
    nome = _sem_acento(lugar.nome)
    if not nome or lugar.latitude is None:
        return None
    for e in existentes:
        if e["chave"] == lugar.chave or e["latitude"] is None or not (outro := _sem_acento(e["nome"])):
            continue
        if (nome in outro or outro in nome) and catalogo.distancia_km(
                lugar.latitude, lugar.longitude, e["latitude"], e["longitude"]) * 1000 <= DISTANCIA_MESMO_M:
            return e
    return None


def novos(lugares: list[LugarImportado], existentes: list[dict]) -> list[LugarImportado]:
    """Tira o que o catálogo já tem: o mesmo Wikidata, ou o mesmo nome a menos de `DISTANCIA_MESMO_M`."""
    chaves = {e["chave"] for e in existentes}
    saida, vistos = [], set()
    for lugar in lugares:
        qid = (lugar.conteudo_bruto.get("tags") or {}).get("wikidata")
        if lugar.chave in vistos or (qid and f"wikidata:{qid}" in chaves):
            continue
        # O próprio lugar já gravado (importação anterior da região) não conta: a nova o atualiza.
        if mesmo_lugar(lugar, existentes):
            continue
        vistos.add(lugar.chave)
        saida.append(lugar)
    return saida


def completar_pelo_wikidata(lugares: list[LugarImportado], classe_regiao: str | None,
                            progresso: Progresso = lambda m: None, detalhar=detalhar) -> list[LugarImportado]:
    """Quem tem a tag `wikidata` (quase todos: templo e ruína só entram com artigo) ganha nome em
    português ou inglês, resumo, foto com autoria, cidade e região pela mesma montagem do catálogo.
    A chave, a categoria, o tipo e a popularidade continuam os do OSM."""
    por_qid = {(l.conteudo_bruto.get("tags") or {}).get("wikidata"): l for l in lugares}
    por_qid.pop(None, None)
    if not por_qid:
        return lugares
    detalhados = {d.chave.removeprefix("wikidata:"): d for d in detalhar(
        {qid: (l.popularidade, l.categoria, l.tipo) for qid, l in por_qid.items()}, progresso, classe_regiao)}
    saida = []
    for lugar in lugares:
        qid = (lugar.conteudo_bruto.get("tags") or {}).get("wikidata")
        extra = detalhados.get(qid)
        saida.append(dataclasses.replace(
            extra, chave=lugar.chave, fonte=lugar.fonte, categoria=lugar.categoria, tipo=lugar.tipo,
            popularidade=lugar.popularidade, latitude=lugar.latitude, longitude=lugar.longitude,
            conteudo_bruto={**lugar.conteudo_bruto, "wikidata": extra.conteudo_bruto},
        ) if extra else lugar)
    return saida


def importar_regiao(conexao: sqlite3.Connection, viagem_id: int, progresso: Progresso = lambda m: None,
                    buscar=obter_json, config_pais: dict | None = None, detalhar=detalhar) -> int:
    """Importa do OSM os lugares em volta de cada base da viagem. Devolve quantos gravou."""
    regiao = recomendacao.regiao_da_viagem(conexao, viagem_id)
    pais = regiao["pais"]
    with banco.trava:
        existentes = [dict(l) for l in conexao.execute(
            "SELECT chave, nome, latitude, longitude FROM atracao WHERE pais = ?", (pais,))]
    gravados = 0
    for base in regiao["bases"]:
        progresso(f"Lugares do OpenStreetMap perto de {base['nome']}")
        resposta = buscar(URL_OVERPASS, {"data": consulta(base["lat"], base["lon"])}, timeout=200)
        if "error" in (resposta.get("remark") or ""):
            raise ErroOverpass(resposta["remark"])
        lista = completar_pelo_wikidata(novos(lugares_da_resposta(resposta), existentes),
                                        (config_pais or {}).get("classe_regiao"), progresso, detalhar)
        gravados += catalogo.gravar_lugares(conexao, pais, "openstreetmap", lista)
        existentes += [{"chave": l.chave, "nome": l.nome, "latitude": l.latitude, "longitude": l.longitude}
                       for l in lista]
        log.info("OSM perto de %s: %s lugares novos", base["nome"], len(lista))
    with banco.trava:
        conexao.execute("UPDATE viagem SET osm_em = ? WHERE id = ?", (date.today().isoformat(), viagem_id))
        conexao.commit()
    if gravados:
        traducao.traduzir_catalogo(conexao, pais, progresso)   # sem chave do Groq, não faz nada
    return gravados


def precisa(conexao: sqlite3.Connection, viagem_id: int, hoje: date | None = None) -> bool:
    """A região da viagem ainda não foi importada, ou a importação passou de `VALIDADE_DIAS`."""
    hoje = hoje or date.today()
    with banco.trava:
        linha = conexao.execute("SELECT osm_em FROM viagem WHERE id = ?", (viagem_id,)).fetchone()
    return not linha or not linha["osm_em"] or (hoje - date.fromisoformat(linha["osm_em"])).days >= VALIDADE_DIAS

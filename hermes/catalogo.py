"""Importação do catálogo: provedores -> camada bruta -> catálogo tratado.

A busca nos provedores (lenta, pela rede) acontece fora da trava do banco; a
gravação acontece de uma vez, numa transação. A reimportação atualiza nome,
coordenadas, descrição e foto pela chave persistente e nunca toca em
`reacao`, `perfil_viagem` nem `viagem`.
"""

import json
import logging
import math
import sqlite3
from dataclasses import dataclass
from datetime import datetime

from hermes import banco
from hermes.categorias import CATEGORIAS
from hermes.provedores import provedores_do_pais
from hermes.provedores.base import CidadeImportada, Fonte, LugarImportado, Progresso
from hermes.provedores.http import obter_json
from hermes.provedores.wikimedia import qid, sparql
from hermes.traducao import traduzir_catalogo

# Atração a mais de 80 km de qualquer cidade importada fica sem cidade.
DISTANCIA_MAXIMA_CIDADE_KM = 80


def _agora() -> str:
    return datetime.now().isoformat(timespec="seconds")


def distancia_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Distância em linha reta (haversine)."""
    raio = 6371.0
    dlat, dlon = math.radians(lat2 - lat1), math.radians(lon2 - lon1)
    a = (math.sin(dlat / 2) ** 2
         + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(dlon / 2) ** 2)
    return 2 * raio * math.asin(math.sqrt(a))


def cidade_mais_proxima(latitude, longitude, cidades: list[CidadeImportada]) -> str | None:
    if latitude is None or longitude is None or not cidades:
        return None
    distancia, chave = min((distancia_km(latitude, longitude, c.latitude, c.longitude), c.chave) for c in cidades)
    return chave if distancia <= DISTANCIA_MAXIMA_CIDADE_KM else None


def cidade_do_lugar(lugar: LugarImportado, cidades: list[CidadeImportada]) -> str | None:
    """A cidade importada que contém o lugar pela cadeia P131 (a mais próxima,
    quando a cadeia passa por mais de uma); sem nenhuma, a mais próxima até 80 km."""
    dentro = [c for c in cidades if c.chave in lugar.administrativos]
    if not dentro:
        return cidade_mais_proxima(lugar.latitude, lugar.longitude, cidades)
    if lugar.latitude is None or lugar.longitude is None:
        return dentro[0].chave
    return min(dentro, key=lambda c: distancia_km(lugar.latitude, lugar.longitude, c.latitude, c.longitude)).chave


class _Fontes:
    """Grava cada fonte distinta uma única vez por importação."""

    def __init__(self, conexao: sqlite3.Connection):
        self.conexao = conexao
        self.ids: dict[Fonte, int] = {}

    def id(self, fonte: Fonte | None) -> int | None:
        if fonte is None:
            return None
        if fonte not in self.ids:
            self.ids[fonte] = self.conexao.execute(
                "INSERT INTO fonte (provedor, url, licenca, autor, trecho, tipo, confianca, verificado_em) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (fonte.provedor, fonte.url, fonte.licenca, fonte.autor, fonte.trecho,
                 fonte.tipo, fonte.confianca, fonte.verificado_em),
            ).lastrowid
        return self.ids[fonte]


def buscar_pais(pais: str, config_pais: dict, progresso: Progresso) -> tuple[list[CidadeImportada], list[tuple[str, LugarImportado]]]:
    """Consulta todos os provedores do país (rede, sem tocar no banco)."""
    cidades = [cidade for provedor in provedores_do_pais("cidades", config_pais)
               for cidade in provedor.buscar(pais, config_pais, progresso)]
    lugares = [(provedor.nome, lugar) for provedor in provedores_do_pais("lugares", config_pais)
               for lugar in provedor.buscar(pais, config_pais, progresso)]
    return cidades, lugares


def _gravar_lugar(conexao: sqlite3.Connection, fontes: "_Fontes", pais: str, provedor: str,
                  lugar: LugarImportado, cidades: list[CidadeImportada], agora: str) -> bool:
    """Grava um lugar (bruto, atração, proveniência e foto). Chamar dentro da trava."""
    if lugar.categoria not in CATEGORIAS:
        return False
    conexao.execute(
        "INSERT INTO importacao_bruta (provedor, chave_externa, conteudo, importado_em) "
        "VALUES (?, ?, ?, ?) ON CONFLICT(provedor, chave_externa) "
        "DO UPDATE SET conteudo = excluded.conteudo, importado_em = excluded.importado_em",
        (provedor, lugar.chave, json.dumps(lugar.conteudo_bruto, ensure_ascii=False), agora),
    )
    if lugar.regiao_chave:
        conexao.execute("INSERT INTO regiao (chave, pais, nome) VALUES (?, ?, ?) ON CONFLICT(chave) DO NOTHING",
                        (lugar.regiao_chave, pais, lugar.regiao_nome or lugar.regiao_chave))
    conexao.execute(
        "INSERT INTO atracao (chave, pais, cidade, nome, descricao, categoria, tipo, latitude, longitude, "
        "popularidade, fonte_id, atualizado_em, meses, regiao) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?) "
        "ON CONFLICT(chave) DO UPDATE SET cidade = excluded.cidade, nome = excluded.nome, "
        "descricao = excluded.descricao, categoria = excluded.categoria, tipo = excluded.tipo, "
        "latitude = excluded.latitude, longitude = excluded.longitude, "
        "popularidade = excluded.popularidade, fonte_id = excluded.fonte_id, "
        "atualizado_em = excluded.atualizado_em, meses = excluded.meses, "
        "regiao = COALESCE(excluded.regiao, atracao.regiao)",
        (lugar.chave, pais, cidade_do_lugar(lugar, cidades),
         lugar.nome, lugar.descricao, lugar.categoria, lugar.tipo, lugar.latitude, lugar.longitude,
         lugar.popularidade, fontes.id(lugar.fonte), agora,
         ",".join(str(m) for m in lugar.meses) or None, lugar.regiao_chave),
    )
    conexao.execute("DELETE FROM proveniencia_campo WHERE entidade = 'atracao' AND chave = ?", (lugar.chave,))
    if lugar.fonte_descricao:
        conexao.execute(
            "INSERT INTO proveniencia_campo (entidade, chave, campo, fonte_id) VALUES ('atracao', ?, 'descricao', ?)",
            (lugar.chave, fontes.id(lugar.fonte_descricao)),
        )
    # A foto que `hermes.fotos` achou na Commons só sai quando o provedor traz uma: a reimportação
    # de um lugar sem foto não a apaga.
    conexao.execute(
        "DELETE FROM imagem WHERE entidade = 'atracao' AND chave = ? "
        "AND (? OR fonte_id IS NULL OR fonte_id NOT IN (SELECT id FROM fonte WHERE provedor = 'commons-busca'))",
        (lugar.chave, lugar.imagem is not None))
    if lugar.imagem:
        fonte_imagem = lugar.imagem.fonte
        conexao.execute(
            "INSERT INTO imagem (entidade, chave, url, autor, licenca, fonte_id) VALUES ('atracao', ?, ?, ?, ?, ?)",
            (lugar.chave, lugar.imagem.url, fonte_imagem.autor, fonte_imagem.licenca, fontes.id(fonte_imagem)),
        )
    return True


def gravar_pais(conexao: sqlite3.Connection, pais: str, cidades: list[CidadeImportada],
                lugares: list[tuple[str, LugarImportado]]) -> dict:
    """Grava cidades, regiões e atrações numa transação. Devolve as contagens."""
    agora = _agora()
    with banco.trava:
        fontes = _Fontes(conexao)
        for cidade in cidades:
            if cidade.regiao_chave:
                conexao.execute(
                    "INSERT INTO regiao (chave, pais, nome) VALUES (?, ?, ?) "
                    "ON CONFLICT(chave) DO UPDATE SET nome = excluded.nome",
                    (cidade.regiao_chave, pais, cidade.regiao_nome or cidade.regiao_chave),
                )
            conexao.execute(
                "INSERT INTO cidade (chave, pais, regiao, nome, latitude, longitude, populacao, fonte_id) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?) ON CONFLICT(chave) DO UPDATE SET regiao = excluded.regiao, "
                "nome = excluded.nome, latitude = excluded.latitude, longitude = excluded.longitude, "
                "populacao = excluded.populacao, fonte_id = excluded.fonte_id",
                (cidade.chave, pais, cidade.regiao_chave, cidade.nome, cidade.latitude, cidade.longitude,
                 cidade.populacao, fontes.id(cidade.fonte)),
            )

        gravadas = sum(_gravar_lugar(conexao, fontes, pais, provedor, lugar, cidades, agora)
                       for provedor, lugar in lugares)
        # Fontes de importações anteriores que nada mais referencia.
        conexao.execute(
            "DELETE FROM fonte WHERE id NOT IN ("
            + " UNION ".join(f"SELECT fonte_id FROM {tabela} WHERE fonte_id IS NOT NULL"
                             for tabela in ("regiao", "cidade", "atracao", "evento", "imagem", "proveniencia_campo",
                                           "atracao_tema"))
            + ")"
        )
        conexao.commit()
    return {"cidades": len(cidades), "atracoes": gravadas}


def cidades_gravadas(conexao: sqlite3.Connection, pais: str) -> list[CidadeImportada]:
    """Cidades já no banco, só com o necessário para achar a mais próxima de um lugar."""
    fonte = Fonte(provedor="banco", tipo="aberta", confianca="alta")
    with banco.trava:
        linhas = conexao.execute(
            "SELECT chave, nome, latitude, longitude FROM cidade WHERE pais = ? AND latitude IS NOT NULL", (pais,)
        ).fetchall()
    return [CidadeImportada(l["chave"], l["nome"], fonte, l["latitude"], l["longitude"]) for l in linhas]


def gravar_lugares(conexao: sqlite3.Connection, pais: str, provedor: str, lugares: list[LugarImportado]) -> int:
    """Grava lugares avulsos (pesquisa por tema) sem tocar nas cidades. Devolve quantos gravou."""
    cidades = cidades_gravadas(conexao, pais)
    agora = _agora()
    with banco.trava:
        fontes = _Fontes(conexao)
        gravadas = sum(_gravar_lugar(conexao, fontes, pais, provedor, lugar, cidades, agora) for lugar in lugares)
        conexao.commit()
    return gravadas


@dataclass(frozen=True)
class _Ponto:
    """O que `cidade_do_lugar` precisa de um lugar já gravado."""
    latitude: float | None
    longitude: float | None
    administrativos: frozenset[str]


def atualizar_fora_da_importacao(conexao: sqlite3.Connection, pais: str, config_pais: dict,
                                 importadas: set[str], cidades: list[CidadeImportada],
                                 progresso: Progresso = lambda mensagem: None) -> int:
    """Lugares do Wikidata que ficaram de importações antigas (saíram do corte por classe,
    vieram de um tema) continuam no banco: ganham cidade e região pela cadeia P131, como os
    importados agora. Nada é apagado. Devolve quantos mudaram."""
    from hermes.provedores.lugares.wikidata import administrativos

    with banco.trava:
        linhas = [dict(l) for l in conexao.execute(
            "SELECT chave, cidade, regiao, latitude, longitude FROM atracao "
            "WHERE pais = ? AND chave LIKE 'wikidata:%' AND tipo IS NOT 'evento'", (pais,))]
    antigas = [l for l in linhas if l["chave"] not in importadas]
    if not antigas:
        return 0
    progresso(f"Wikidata: cidade de {len(antigas)} lugares de importações anteriores")
    divisoes = administrativos([l["chave"].removeprefix("wikidata:") for l in antigas],
                               config_pais.get("classe_regiao"))
    mudancas = []
    for l in antigas:
        dados = divisoes.get(l["chave"].removeprefix("wikidata:"))
        if not dados:
            continue
        cidade = cidade_do_lugar(_Ponto(l["latitude"], l["longitude"], dados["administrativos"]), cidades)
        regiao = dados["regiao_chave"] or l["regiao"]
        if (cidade, regiao) != (l["cidade"], l["regiao"]):
            mudancas.append((cidade, regiao, dados.get("regiao_nome"), l["chave"]))
    with banco.trava:
        for cidade, regiao, nome_regiao, chave in mudancas:
            if regiao:
                conexao.execute("INSERT INTO regiao (chave, pais, nome) VALUES (?, ?, ?) ON CONFLICT(chave) DO NOTHING",
                                (regiao, pais, nome_regiao or regiao))
            conexao.execute("UPDATE atracao SET cidade = ?, regiao = ? WHERE chave = ?", (cidade, regiao, chave))
        conexao.commit()
    return len(mudancas)


def importar_pais(conexao: sqlite3.Connection, pais: str, config_pais: dict,
                  progresso: Progresso = lambda mensagem: None) -> dict:
    cidades, lugares = buscar_pais(pais, config_pais, progresso)
    progresso("Gravando o catálogo")
    resultado = gravar_pais(conexao, pais, cidades, lugares)
    try:
        resultado["antigas_atualizadas"] = atualizar_fora_da_importacao(
            conexao, pais, config_pais, {lugar.chave for _, lugar in lugares}, cidades, progresso)
    except Exception:  # noqa: BLE001  (o catálogo novo já está gravado; isto é só arrumação)
        logging.getLogger(__name__).warning("Cidade dos lugares antigos não atualizada", exc_info=True)
    resultado["ocultos"] = ocultar(conexao, pais, progresso)
    return {**resultado, **traduzir_catalogo(conexao, pais, progresso)}


# --- Fechados e complexos ----------------------------------------------------
#
# Um lugar fechado continua no Wikidata e no mapa (o J-World Tokyo fechou em
# 2019). E um complexo aparece ao lado das partes dele: o Tokyo Disney Resort
# é a Disneyland mais a DisneySea. Os dois ficam no banco, com `oculto`, e
# saem dos cards. Lugar tombado (P1435) não conta como fechado: a mina de
# Iwami Ginzan fechou em 1923 e hoje é patrimônio mundial aberto à visita.

URL_NOMINATIM_LOOKUP = "https://nominatim.openstreetmap.org/lookup"
LOTE_WIKIDATA = 200
LOTE_NOMINATIM = 50   # máximo de ids por consulta do /lookup
# Prefixos que o OpenStreetMap usa nas tags de um lugar que deixou de funcionar.
PREFIXOS_FECHADO = ("disused:", "was:", "abandoned:", "demolished:", "removed:")

CONSULTA_FECHADOS_E_PARTES = """
SELECT ?item (SAMPLE(?fechou) AS ?fechado_em) (SAMPLE(?tombo) AS ?tombado)
       (GROUP_CONCAT(DISTINCT ?parte) AS ?partes) WHERE {{
  VALUES ?item {{ {itens} }}
  OPTIONAL {{ ?item wdt:P3999 ?fechou }}
  OPTIONAL {{ ?item wdt:P1435 ?tombo }}
  OPTIONAL {{ ?item wdt:P527 ?parte }}
}} GROUP BY ?item
"""

_OSM_TIPOS = {"node": "N", "way": "W", "relation": "R"}


def fechado_no_osm(etiquetas: dict) -> bool:
    """O ponto continua no mapa, mas as tags dizem que o lugar fechou."""
    return "end_date" in etiquetas or any(k.startswith(PREFIXOS_FECHADO) for k in etiquetas)


def _wikidata_do_osm(chaves: list[str]) -> tuple[dict[str, str], set[str]]:
    """Para lugares do OpenStreetMap: o QID que o ponto aponta (tag `wikidata`) e
    os que as próprias tags já dão como fechados."""
    qids, fechados = {}, set()
    for inicio in range(0, len(chaves), LOTE_NOMINATIM):
        lote = chaves[inicio:inicio + LOTE_NOMINATIM]
        ids = ",".join(_OSM_TIPOS[c.removeprefix("osm:").split("/")[0]] + c.split("/")[1] for c in lote)
        for achado in obter_json(URL_NOMINATIM_LOOKUP, {"osm_ids": ids, "format": "jsonv2", "extratags": 1},
                                 timeout=30):
            chave = f"osm:{achado['osm_type']}/{achado['osm_id']}"
            etiquetas = achado.get("extratags") or {}
            if fechado_no_osm(etiquetas):
                fechados.add(chave)
            if etiquetas.get("wikidata"):
                qids[chave] = etiquetas["wikidata"]
    return qids, fechados


def ocultos_do_pais(atracoes: list[dict], fechados_osm: set[str], dados: dict[str, dict],
                    hoje: str) -> dict[str, str]:
    """Motivo de cada atração que sai dos cards. `atracoes` traz chave, tipo e
    `qid`; `dados`, por QID, a data de fechamento (P3999), se é tombado (P1435)
    e as partes (P527)."""
    ocultos = {a["chave"]: "fechado" for a in atracoes if a["chave"] in fechados_osm}
    for atracao in atracoes:
        dado = dados.get(atracao["qid"], {})
        fechou = dado.get("fechado_em")
        if fechou and fechou[:10] <= hoje and not dado.get("tombado"):
            ocultos[atracao["chave"]] = "fechado"
    visiveis = {(a["qid"], a["tipo"]) for a in atracoes if a["chave"] not in ocultos and a["qid"]}
    for atracao in atracoes:
        partes = dados.get(atracao["qid"], {}).get("partes", set())
        if atracao["chave"] not in ocultos and atracao["tipo"] and any(
                (parte, atracao["tipo"]) in visiveis for parte in partes):
            ocultos[atracao["chave"]] = "complexo"
    return ocultos


def ocultar(conexao: sqlite3.Connection, pais: str, progresso: Progresso = lambda mensagem: None) -> int:
    """Confere no Wikidata (e nas tags do OpenStreetMap) quem fechou e quem é
    complexo de outras atrações do mesmo tipo, e grava `oculto`. Devolve quantos."""
    with banco.trava:
        linhas = [dict(l) for l in conexao.execute(
            "SELECT chave, tipo FROM atracao WHERE pais = ?", (pais,))]
    progresso("Conferindo lugares fechados")
    osm = [l["chave"] for l in linhas if l["chave"].startswith("osm:")]
    qids_osm, fechados_osm = _wikidata_do_osm(osm) if osm else ({}, set())
    for linha in linhas:
        chave = linha["chave"]
        linha["qid"] = chave.removeprefix("wikidata:") if chave.startswith("wikidata:") else qids_osm.get(chave)
    codigos = sorted({l["qid"] for l in linhas if l["qid"]})
    dados: dict[str, dict] = {}
    for inicio in range(0, len(codigos), LOTE_WIKIDATA):
        itens = " ".join(f"wd:{c}" for c in codigos[inicio:inicio + LOTE_WIKIDATA])
        for linha in sparql(CONSULTA_FECHADOS_E_PARTES.format(itens=itens)):
            dados[qid(linha["item"])] = {"fechado_em": linha.get("fechado_em"), "tombado": "tombado" in linha,
                                         "partes": {qid(p) for p in linha.get("partes", "").split()}}
    ocultos = ocultos_do_pais(linhas, fechados_osm, dados, datetime.now().date().isoformat())
    with banco.trava:
        conexao.execute("UPDATE atracao SET oculto = NULL WHERE pais = ?", (pais,))
        conexao.executemany("UPDATE atracao SET oculto = ? WHERE chave = ?",
                            [(motivo, chave) for chave, motivo in ocultos.items()])
        conexao.commit()
    return len(ocultos)

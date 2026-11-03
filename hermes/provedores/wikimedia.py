"""Acesso às APIs da Wikimedia: Wikidata (SPARQL), Wikipedia e Commons."""

import re
import time
from html import unescape
from urllib.parse import quote, unquote

from hermes.provedores.http import obter_json

URL_SPARQL = "https://query.wikidata.org/sparql"
URL_COMMONS = "https://commons.wikimedia.org/w/api.php"
PAUSA_SPARQL = 2.0   # segundos entre consultas, para não receber 429


def sparql(consulta: str) -> list[dict]:
    """Executa a consulta e devolve cada linha como {variável: valor}."""
    resposta = obter_json(URL_SPARQL, {"query": consulta, "format": "json"})
    time.sleep(PAUSA_SPARQL)
    return [{nome: dado["value"] for nome, dado in linha.items()}
            for linha in resposta["results"]["bindings"]]


def qid(uri: str) -> str:
    return uri.rsplit("/", 1)[-1]


def ponto(wkt: str) -> tuple[float, float] | None:
    """'Point(139.69 35.68)' -> (latitude, longitude)."""
    achado = re.match(r"Point\(([-\d.eE]+) ([-\d.eE]+)\)", wkt or "")
    if not achado:
        return None
    return float(achado.group(2)), float(achado.group(1))


def arquivo_commons(uri: str) -> str:
    """URI 'Special:FilePath/Nome%20do%20arquivo.jpg' -> 'Nome do arquivo.jpg'."""
    return unquote(uri.rsplit("Special:FilePath/", 1)[-1])


def url_imagem(arquivo: str, largura: int = 800) -> str:
    return f"https://commons.wikimedia.org/wiki/Special:FilePath/{quote(arquivo)}?width={largura}"


def _em_lotes(itens: list, tamanho: int):
    for inicio in range(0, len(itens), tamanho):
        yield itens[inicio:inicio + tamanho]


def resumos_wikipedia(idioma: str, titulos: list[str], frases: int = 3) -> dict[str, str]:
    """Primeiras frases do artigo de cada título, em lotes de 20 (limite da API)."""
    resumos = {}
    for lote in _em_lotes(sorted(set(titulos)), 20):
        resposta = obter_json(f"https://{idioma}.wikipedia.org/w/api.php", {
            "action": "query", "prop": "extracts", "exintro": 1, "explaintext": 1,
            "exsentences": frases, "exlimit": 20, "redirects": 1, "format": "json",
            "formatversion": 2, "titles": "|".join(lote),
        })
        consulta = resposta.get("query", {})
        # Mapeia o título pedido para o título final (normalizado ou redirecionado).
        final = {t: t for t in lote}
        for chave in ("normalized", "redirects"):
            for troca in consulta.get(chave, []):
                for pedido, atual in final.items():
                    if atual == troca["from"]:
                        final[pedido] = troca["to"]
        textos = {pagina["title"]: pagina.get("extract", "").strip()
                  for pagina in consulta.get("pages", [])}
        for pedido, atual in final.items():
            if textos.get(atual):
                resumos[pedido] = textos[atual]
    return resumos


def _sem_html(texto: str) -> str:
    return unescape(re.sub(r"<[^>]+>", "", texto or "")).strip()


def metadados_commons(arquivos: list[str]) -> dict[str, dict]:
    """Autor, licença e página de cada arquivo do Commons, em lotes de 50."""
    metadados = {}
    for lote in _em_lotes(sorted(set(arquivos)), 50):
        resposta = obter_json(URL_COMMONS, {
            "action": "query", "prop": "imageinfo", "iiprop": "extmetadata|url",
            "iiextmetadatafilter": "Artist|LicenseShortName", "format": "json",
            "formatversion": 2, "titles": "|".join(f"File:{arquivo}" for arquivo in lote),
        })
        consulta = resposta.get("query", {})
        nomes = {t: t for t in (f"File:{a}" for a in lote)}
        for troca in consulta.get("normalized", []):
            nomes[troca["from"]] = troca["to"]
        por_titulo = {pagina["title"]: pagina for pagina in consulta.get("pages", [])}
        for arquivo in lote:
            pagina = por_titulo.get(nomes[f"File:{arquivo}"])
            if not pagina or not pagina.get("imageinfo"):
                continue
            info = pagina["imageinfo"][0]
            extra = info.get("extmetadata", {})
            metadados[arquivo] = {
                "autor": _sem_html(extra.get("Artist", {}).get("value", "")) or None,
                "licenca": extra.get("LicenseShortName", {}).get("value") or None,
                "pagina": info.get("descriptionurl"),
            }
    return metadados

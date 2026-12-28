"""Acesso às APIs da Wikimedia: Wikidata (SPARQL), Wikipedia e Commons."""

import re
import time
from html import unescape
from urllib.parse import quote, unquote

from hermes.provedores.http import obter_json

URL_SPARQL = "https://query.wikidata.org/sparql"
URL_COMMONS = "https://commons.wikimedia.org/w/api.php"
URL_WIKIDATA = "https://www.wikidata.org/w/api.php"
PAUSA_SPARQL = 2.0   # segundos entre consultas, para não receber 429
PAUSA_API = 1.0      # idem, nas APIs do MediaWiki (Commons, Wikipedia, Wikidata)
# O MediaWiki responde 200 com o erro no corpo quando está ocupado ou limitando.
ERROS_PASSAGEIROS = {"maxlag", "ratelimited", "cirrussearch-too-busy-error"}
ESPERAS_OCUPADO = (4.0, 8.0)


class ErroMediaWiki(RuntimeError):
    """A API respondeu 200 com um erro no corpo."""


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


# Seções do Wikivoyage que dizem o que fazer no lugar (e quando). As outras
# (como chegar, onde comer, onde dormir) ficam de fora do resumo.
SECOES_WIKIVOYAGE = {"understand": 600, "see": 700, "do": 900, "climb": 900, "hike": 700, "buy": 500,
                     "entender": 600, "veja": 700, "faça": 900, "compre": 500}
LIMITE_WIKIVOYAGE = 3200


def texto_wikivoyage(idioma: str, titulo: str) -> str | None:
    """Introdução e seções de "o que ver e fazer" de um artigo do Wikivoyage,
    cortadas para caber num pedido ao LLM (que resume para o card)."""
    resposta = obter_json(f"https://{idioma}.wikivoyage.org/w/api.php", {
        "action": "query", "prop": "extracts", "explaintext": 1, "exsectionformat": "wiki",
        "redirects": 1, "format": "json", "formatversion": 2, "titles": titulo,
    })
    paginas = resposta.get("query", {}).get("pages", [])
    texto = (paginas[0].get("extract") or "").strip() if paginas else ""
    if not texto:
        return None
    partes = re.split(r"^(={2,})\s*(.+?)\s*\1\s*$", texto, flags=re.MULTILINE)
    trechos = [partes[0].strip()[:900]]
    for posicao in range(1, len(partes) - 2, 3):
        nivel, titulo_secao, corpo = partes[posicao], partes[posicao + 1], partes[posicao + 2].strip()
        nome = titulo_secao.lower()
        # Subseções contam só quando falam da época ("Climbing season", "When to go").
        limite = (SECOES_WIKIVOYAGE.get(nome) if len(nivel) == 2
                  else 500 if any(p in nome for p in ("season", "when to", "temporada", "quando")) else None)
        if limite and corpo:
            trechos.append(f"{titulo_secao}: {corpo[:limite]}")
    return "\n\n".join(t for t in trechos if t)[:LIMITE_WIKIVOYAGE]


def sem_html(texto: str) -> str:
    return unescape(re.sub(r"<[^>]+>", "", texto or "")).strip()


def autoria(info: dict) -> dict:
    """Autor, licença e página de um `imageinfo` com `extmetadata`."""
    extra = info.get("extmetadata", {})
    return {
        "autor": sem_html(extra.get("Artist", {}).get("value", "")) or None,
        "licenca": extra.get("LicenseShortName", {}).get("value") or None,
        "pagina": info.get("descriptionurl"),
    }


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
            metadados[arquivo] = autoria(pagina["imageinfo"][0])
    return metadados


# --- Busca de fotos -----------------------------------------------------------

_DETALHES_ARQUIVO = {
    "prop": "imageinfo|coordinates|categories", "iiprop": "extmetadata|url|mime|size",
    "iiextmetadatafilter": "Artist|LicenseShortName|ImageDescription",
    "cllimit": "max", "clshow": "!hidden", "colimit": "max",
}


def consultar(url: str, params: dict) -> dict:
    """Uma consulta à API do MediaWiki, com pausa depois. Ocupada, espera e repete; o 429 e o
    `Retry-After` são do `obter_json`."""
    for espera in (*ESPERAS_OCUPADO, None):
        resposta = obter_json(url, {"action": "query", "format": "json", "formatversion": 2, **params})
        time.sleep(PAUSA_API)
        erro = (resposta.get("error") or {}).get("code")
        if not erro:
            return resposta
        if erro not in ERROS_PASSAGEIROS or espera is None:
            raise ErroMediaWiki(erro)
        time.sleep(espera)
    raise AssertionError("inalcançável")


def _juntar(paginas: dict[str, dict], pagina: dict) -> None:
    """Junta à página o que veio na continuação: listas (categorias) somam, o resto substitui."""
    junta = paginas.setdefault(pagina["title"], {})
    for campo, valor in pagina.items():
        junta[campo] = junta[campo] + valor if isinstance(valor, list) and campo in junta else valor


def _paginas(url: str, params: dict) -> list[dict]:
    """Páginas da consulta, seguindo a continuação e juntando as propriedades de cada uma."""
    juntas: dict[str, dict] = {}
    seguir: dict = {}
    while True:
        resposta = consultar(url, {**params, **seguir})
        for pagina in resposta.get("query", {}).get("pages", []):
            _juntar(juntas, pagina)
        seguir = resposta.get("continue") or {}
        # Continuar o gerador traria mais arquivos; só interessam as propriedades dos já listados.
        if not seguir or any(c.startswith("g") for c in seguir):
            return list(juntas.values())


def _por_titulo(url: str, titulos: list[str], params: dict) -> dict[str, dict]:
    """Página de cada título pedido, em lotes de 50, com a troca de nome (normalizado, redirecionado)."""
    saida = {}
    for lote in _em_lotes(sorted(set(titulos)), 50):
        final = {t: t for t in lote}
        paginas: dict[str, dict] = {}
        seguir: dict = {}
        while True:
            resposta = consultar(url, {**params, **seguir, "titles": "|".join(lote)})
            consulta = resposta.get("query", {})
            for chave in ("normalized", "redirects"):
                for troca in consulta.get(chave, []):
                    final.update({p: troca["to"] for p, atual in final.items() if atual == troca["from"]})
            for pagina in consulta.get("pages", []):
                _juntar(paginas, pagina)
            seguir = resposta.get("continue") or {}
            if not seguir:
                break
        saida.update({p: paginas[atual] for p, atual in final.items() if atual in paginas})
    return saida


def arquivos_commons(arquivos: list[str]) -> dict[str, dict]:
    """Tamanho, autoria, posição e categorias de cada arquivo (nome sem "File:"); inexistente fica fora."""
    paginas = _por_titulo(URL_COMMONS, [f"File:{a}" for a in arquivos], _DETALHES_ARQUIVO)
    return {t.removeprefix("File:"): p for t, p in paginas.items() if p.get("imageinfo")}


def categorias_commons(nomes: list[str]) -> dict[str, dict]:
    """Quantidade de arquivos, posição e categorias acima de cada categoria que existe."""
    paginas = _por_titulo(URL_COMMONS, [f"Category:{n}" for n in nomes], {
        "prop": "categoryinfo|coordinates|categories", "cllimit": "max", "clshow": "!hidden", "colimit": "max"})
    return {t.removeprefix("Category:"): p for t, p in paginas.items() if not p.get("missing")}


def arquivos_da_categoria(nome: str) -> list[dict]:
    """Até 50 arquivos da categoria, com os detalhes de `arquivos_commons`."""
    return _paginas(URL_COMMONS, {**_DETALHES_ARQUIVO, "generator": "categorymembers", "gcmtype": "file",
                                  "gcmtitle": f"Category:{nome}", "gcmlimit": 50})


def arquivos_pelo_titulo(nome: str, limite: int, cidade: str | None = None) -> list[str]:
    """Até `limite` arquivos com o nome (e a cidade, se vier) no título. Ocupada, levanta `ErroMediaWiki`.

    `intitle:` e não o texto inteiro: a busca por frase solta responde "ocupada" metade das vezes. Um
    nome por consulta: `intitle:"A" OR intitle:"B"` devolve zero resultados, sem erro."""
    busca = " ".join('intitle:"{}"'.format(t.replace('"', " ")) for t in (nome, cidade) if t)
    resposta = consultar(URL_COMMONS, {"list": "search", "srsearch": busca, "srnamespace": 6,
                                       "srlimit": limite, "srprop": ""})
    return [a["title"].removeprefix("File:") for a in resposta.get("query", {}).get("search", [])]


def arquivos_perto(latitude: float, longitude: float, raio_m: int) -> list[str]:
    """Até 500 arquivos tirados a `raio_m` do ponto, do mais perto ao mais longe."""
    resposta = consultar(URL_COMMONS, {"list": "geosearch", "gsnamespace": 6, "gslimit": 500, "gsradius": raio_m,
                                       "gscoord": f"{latitude}|{longitude}"})
    return [a["title"].removeprefix("File:") for a in resposta.get("query", {}).get("geosearch", [])]


def entidades_wikidata(qids: list[str]) -> dict[str, dict]:
    """Foto (`P18`), categoria da Commons (`P373` ou link) e artigos em português e inglês de cada item."""
    saida = {}
    for lote in _em_lotes(sorted(set(qids)), 50):
        resposta = consultar(URL_WIKIDATA, {"action": "wbgetentities", "ids": "|".join(lote),
                                            "props": "claims|sitelinks", "sitefilter": "commonswiki|ptwiki|enwiki"})
        for codigo, item in resposta.get("entities", {}).items():
            def valores(propriedade, item=item):
                return [v for a in item.get("claims", {}).get(propriedade, [])
                        if isinstance(v := a.get("mainsnak", {}).get("datavalue", {}).get("value"), str)]
            links = {site: link["title"] for site, link in item.get("sitelinks", {}).items()}
            comum = links.get("commonswiki", "")
            saida[codigo] = {
                "imagens": valores("P18"),
                "categorias": sorted({*valores("P373"), *([comum[9:]] if comum.startswith("Category:") else [])}),
                "artigos": {site[:2]: links[site] for site in ("ptwiki", "enwiki") if site in links},
            }
    return saida


def imagens_dos_artigos(idioma: str, titulos: list[str]) -> dict[str, str]:
    """Nome do arquivo da imagem principal (só licença livre) do artigo de cada título."""
    paginas = _por_titulo(f"https://{idioma}.wikipedia.org/w/api.php", titulos, {
        "prop": "pageimages", "piprop": "name", "pilicense": "free", "pilimit": 50, "redirects": 1})
    return {t: p["pageimage"].replace("_", " ") for t, p in paginas.items() if p.get("pageimage")}

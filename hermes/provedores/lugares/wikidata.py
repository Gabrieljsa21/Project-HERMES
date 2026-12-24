"""Atrações do Wikidata, com resumo da Wikipedia e foto do Commons.

Consultar classe por classe com `wdt:P31/wdt:P279*` estoura o tempo do
serviço SPARQL em classes grandes (templos levaram 3 minutos). Por isso a
busca tem três passos rápidos:

1. todos os lugares do país com coordenada e ao menos `minimo_sitelinks`
   artigos em outras línguas (popularidade), com as classes de cada um;
2. todas as subclasses das classes de interesse, para classificar em Python;
3. detalhes (nome, coordenada, foto, artigos) só dos escolhidos, em lotes.

Quando um lugar cabe em mais de uma classe, vale a primeira da lista, por
isso as classes mais específicas vêm antes.
"""

from dataclasses import dataclass
from urllib.parse import quote

from hermes.provedores.base import Fonte, ImagemImportada, LugarImportado, Progresso, registrar
from hermes.provedores.wikimedia import (
    arquivo_commons, metadados_commons, ponto, qid, resumos_wikipedia, sparql, texto_wikivoyage, url_imagem,
)

# (classe do Wikidata, categoria do HERMES, tipo do HERMES; ver hermes/tipos.py)
CLASSES = [
    ("Q194195", "parques", "parque_tematico"),   # parque de diversões
    ("Q2416723", "parques", "parque_tematico"),  # parque temático
    ("Q43501", "parques", "zoologico"),
    ("Q2281788", "parques", "aquario"),
    ("Q845945", "cultura", "santuario"),         # santuário xintoísta
    # Igreja também é "templo" no Wikidata, mas não tem o omikuji de templos e
    # santuários: tipo e pergunta próprios.
    ("Q16970", "cultura", "igreja"),
    ("Q5465500", "gastronomia", "museu_comida"),  # museu de comida ou bebida (é museu: vem antes)
    ("Q44539", "cultura", "templo"),
    ("Q23413", "cultura", "castelo"),
    ("Q33506", "cultura", "museu"),
    ("Q839954", "cultura", "sitio_arqueologico"),
    ("Q8502", "natureza", "montanha"),
    ("Q46169", "natureza", "parque_nacional"),
    ("Q1107656", "natureza", "jardim"),
    ("Q22698", "natureza", "parque"),
    ("Q34038", "natureza", "cachoeira"),
    ("Q23397", "natureza", "lago"),
    ("Q177380", "natureza", "onsen"),            # fonte termal
    ("Q40080", "natureza", "praia"),
    # Shōtengai é subclasse de bairro no Wikidata: mercado e rua comercial vêm antes,
    # senão o Mercado Nishiki e Ameyoko viram bairro (que não é card).
    ("Q132510", "gastronomia", "mercado"),       # mercado (o lugar)
    ("Q37654", "gastronomia", "mercado"),        # mercado (o conceito), onde o Wikidata põe parte deles
    ("Q5465537", "gastronomia", "rua_de_comida"),
    ("Q142393497", "gastronomia", "rua_de_comida"),  # yokochō
    ("Q96288394", "compras", "rua_comercial"),   # shōtengai; mercado coberto (Nishiki) fica como mercado
    ("Q123705", "bairros", "bairro"),
    ("Q11315", "compras", "centro_comercial"),
    ("Q12518", "arquitetura", "torre"),
    ("Q11303", "arquitetura", "arranha_ceu"),
    ("Q12280", "arquitetura", "ponte"),
]

# Lugares destas classes nunca viram card, mesmo cabendo numa classe acima:
# cidades inteiras (Quioto também é "destino turístico") e bolsas (de valores,
# de arroz), que o Wikidata classifica como mercado.
EXCLUIDAS = ["Q515", "Q15284", "Q11691", "Q475000", "Q179076"]  # cidade, município, bolsa de valores,
# mercado de ações, local de negociação

CONSULTA_POPULARES = """
SELECT ?item ?sl (GROUP_CONCAT(?tipo) AS ?tipos) WHERE {{
  ?item wdt:P17 wd:{pais}; wikibase:sitelinks ?sl.
  FILTER(?sl >= {minimo})
  ?item wdt:P625 [].
  ?item wdt:P31 ?tipo.
}} GROUP BY ?item ?sl
"""

# A mesma busca, só nas classes de uma categoria e com um mínimo menor de
# artigos: mercado e museu de comida raramente têm artigo em muitas línguas.
CONSULTA_POPULARES_TIPOS = """
SELECT ?item ?sl (GROUP_CONCAT(?tipo) AS ?tipos) WHERE {{
  VALUES ?tipo {{ {tipos} }}
  ?item wdt:P31 ?tipo; wdt:P17 wd:{pais}; wikibase:sitelinks ?sl.
  FILTER(?sl >= {minimo})
  ?item wdt:P625 [].
}} GROUP BY ?item ?sl
"""

CONSULTA_SUBCLASSES = """
SELECT ?subclasse ?classe WHERE {{
  VALUES ?classe {{ {classes} }}
  ?subclasse wdt:P279* ?classe.
}}
"""

# Lugares com página no Atlas Obscura (P7772). Só o identificador, que é dado do Wikidata: o
# site recusa acesso automático, e o texto dele fica de fora. Demolido ou extinto (P576) sai,
# a menos que seja tombado (P1435), a mesma regra dos fechados em `catalogo.ocultar`.
CONSULTA_CURIOSOS = """
SELECT ?item (MAX(?s) AS ?sl) (MIN(?p) AS ?pagina) (GROUP_CONCAT(DISTINCT ?tipo) AS ?tipos) WHERE {{
  ?item wdt:P7772 ?p; wdt:P17 wd:{pais}; wikibase:sitelinks ?s.
  ?item wdt:P625 [].
  OPTIONAL {{ ?item wdt:P31 ?tipo }}
  FILTER(!EXISTS {{ ?item wdt:P576 [] }} || EXISTS {{ ?item wdt:P1435 [] }})
}} GROUP BY ?item
"""
URL_ATLAS_OBSCURA = "https://www.atlasobscura.com/places/"

# Ordem de preferência do resumo. Depois do português e do inglês vêm as
# línguas que um leitor brasileiro entende melhor: muitos lugares só têm
# artigo em japonês, chinês e mais uma ou duas línguas europeias.
IDIOMAS_RESUMO = ["pt", "en", "es", "it", "fr", "de"]
# Último recurso: a descrição curta do próprio Wikidata ("cachoeira", "ponte no mar de Seto").
IDIOMAS_DESCRICAO_CURTA = ["pt", "en"]
# Wikivoyage vem antes da Wikipedia: é escrito para viajante (o que ver, o que
# fazer, quando ir), não para enciclopédia (população, área). Cobre sobretudo
# bairros, montanhas, parques e lagos.
IDIOMAS_WIKIVOYAGE = ["en", "pt"]  # o inglês é muito mais completo; o resumo sai em português de qualquer jeito

def consulta_detalhes(codigos: list[str]) -> str:
    """Nome, coordenada, foto, título do artigo em cada língua de `IDIOMAS_RESUMO`
    e descrição curta do Wikidata dos lugares escolhidos."""
    titulos = " ".join(f"(SAMPLE(?t_{i}) AS ?titulo_{i})" for i in IDIOMAS_RESUMO)
    descricoes = " ".join(f"(SAMPLE(?d_{i}) AS ?descricao_{i})" for i in IDIOMAS_DESCRICAO_CURTA)
    artigos = "\n".join(
        f"  OPTIONAL {{ ?a_{i} schema:about ?item; schema:isPartOf <https://{i}.wikipedia.org/>; schema:name ?t_{i} }}"
        for i in IDIOMAS_RESUMO)
    guias = "\n".join(
        f"  OPTIONAL {{ ?v_{i} schema:about ?item; schema:isPartOf <https://{i}.wikivoyage.org/>; schema:name ?g_{i} }}"
        for i in IDIOMAS_WIKIVOYAGE)
    titulos_guia = " ".join(f"(SAMPLE(?g_{i}) AS ?guia_{i})" for i in IDIOMAS_WIKIVOYAGE)
    curtas = "\n".join(
        f'  OPTIONAL {{ ?item schema:description ?d_{i} FILTER(lang(?d_{i}) = "{i}") }}'
        for i in IDIOMAS_DESCRICAO_CURTA)
    itens = " ".join(f"wd:{c}" for c in codigos)
    return f"""
SELECT ?item ?itemLabel (SAMPLE(?coord) AS ?coordenada) (SAMPLE(?img) AS ?imagem) {titulos} {titulos_guia} {descricoes} WHERE {{
  VALUES ?item {{ {itens} }}
  OPTIONAL {{ ?item (wdt:P625|wdt:P276/wdt:P625) ?coord }}
  OPTIONAL {{ ?item wdt:P18 ?img }}
{artigos}
{guias}
{curtas}
  SERVICE wikibase:label {{ bd:serviceParam wikibase:language "pt,en,ja". }}
}} GROUP BY ?item ?itemLabel
"""

LOTE_DETALHES = 150

# Cadeia "localizado em" (P131) de cada lugar e, nela, a região do país (prefeitura, estado).
CONSULTA_ADMINISTRATIVOS = """
SELECT ?item (GROUP_CONCAT(DISTINCT ?adm) AS ?adms) (SAMPLE(?reg) AS ?regiao)
       (SAMPLE(COALESCE(?nome_pt, ?nome_en)) AS ?regiao_nome) WHERE {{
  VALUES ?item {{ {itens} }}
  ?item wdt:P131+ ?adm.
  OPTIONAL {{
    ?adm wdt:P31 wd:{classe}. BIND(?adm AS ?reg)
    OPTIONAL {{ ?adm rdfs:label ?nome_pt FILTER(lang(?nome_pt) = "pt") }}
    OPTIONAL {{ ?adm rdfs:label ?nome_en FILTER(lang(?nome_en) = "en") }}
  }}
}} GROUP BY ?item
"""


def administrativos(codigos: list[str], classe_regiao: str | None) -> dict[str, dict]:
    """Por QID: divisões que contêm o lugar ("wikidata:Q...") e a região, se houver."""
    achados: dict[str, dict] = {}
    for inicio in range(0, len(codigos), LOTE_DETALHES):
        itens = " ".join(f"wd:{c}" for c in codigos[inicio:inicio + LOTE_DETALHES])
        # Sem classe de região no país, a consulta usa uma classe que nada tem.
        for linha in sparql(CONSULTA_ADMINISTRATIVOS.format(itens=itens, classe=classe_regiao or "Q0")):
            regiao = linha.get("regiao")
            achados[qid(linha["item"])] = {
                "administrativos": frozenset(f"wikidata:{qid(a)}" for a in linha.get("adms", "").split()),
                "regiao_chave": f"wikidata:{qid(regiao)}" if regiao else None,
                "regiao_nome": linha.get("regiao_nome"),
            }
    return achados


def _url_wikipedia(idioma: str, titulo: str) -> str:
    return f"https://{idioma}.wikipedia.org/wiki/{titulo.replace(' ', '_')}"


def escolher_descricao(codigo: str, linha: dict, resumos: dict[str, dict[str, str]],
                       guias: dict[str, dict[str, str]] | None = None) -> tuple[str | None, Fonte | None]:
    """Texto do Wikivoyage, se houver; senão o resumo da Wikipedia na primeira
    língua de `IDIOMAS_RESUMO` que tiver; sem nenhum, a descrição curta do
    Wikidata; sem ela, nada."""
    for idioma in IDIOMAS_WIKIVOYAGE:
        titulo = linha.get(f"guia_{idioma}")
        if titulo in (guias or {}).get(idioma, {}):
            return guias[idioma][titulo], Fonte(
                provedor=f"wikivoyage-{idioma}", tipo="aberta", confianca="media",
                url=f"https://{idioma}.wikivoyage.org/wiki/{titulo.replace(' ', '_')}", licenca="CC BY-SA 4.0")
    for idioma in IDIOMAS_RESUMO:
        titulo = linha.get(f"titulo_{idioma}")
        if titulo in resumos.get(idioma, {}):
            return resumos[idioma][titulo], Fonte(
                provedor=f"wikipedia-{idioma}", tipo="aberta", confianca="media",
                url=_url_wikipedia(idioma, titulo), licenca="CC BY-SA 4.0")
    for idioma in IDIOMAS_DESCRICAO_CURTA:
        curta = (linha.get(f"descricao_{idioma}") or "").strip()
        if curta:
            return curta[0].upper() + curta[1:] + ".", Fonte(
                provedor=f"wikidata-descricao-{idioma}", tipo="aberta", confianca="media",
                url=f"https://www.wikidata.org/wiki/{codigo}", licenca="CC0 1.0")
    return None, None


def classificar(tipos: set[str], subclasses: dict[str, set[str]]) -> tuple[str, str, str] | None:
    """Primeira (classe, categoria, tipo) de `CLASSES` que cobre alguma das classes do lugar."""
    if any(tipos & subclasses.get(classe, set()) for classe in EXCLUIDAS):
        return None
    for classe, categoria, tipo in CLASSES:
        if tipos & subclasses.get(classe, set()):
            return classe, categoria, tipo
    return None


def subclasses_de_interesse() -> dict[str, set[str]]:
    """Subclasses de cada classe de `CLASSES` e `EXCLUIDAS`, para classificar em Python."""
    subclasses: dict[str, set[str]] = {}
    for linha in sparql(CONSULTA_SUBCLASSES.format(
            classes=" ".join(f"wd:{c}" for c in [c for c, _, _ in CLASSES] + EXCLUIDAS))):
        subclasses.setdefault(qid(linha["classe"]), set()).add(qid(linha["subclasse"]))
    return subclasses


def populares_por_categoria(config_pais: dict, subclasses: dict[str, set[str]]) -> list[dict]:
    """Lugares das categorias com mínimo próprio de artigos (`minimo_sitelinks_por_categoria`)."""
    achados = []
    for categoria, minimo in (config_pais.get("minimo_sitelinks_por_categoria") or {}).items():
        tipos = sorted({t for classe, cat, _ in CLASSES if cat == categoria for t in subclasses.get(classe, set())})
        if tipos:
            achados += sparql(CONSULTA_POPULARES_TIPOS.format(
                tipos=" ".join(f"wd:{t}" for t in tipos), pais=config_pais["wikidata"], minimo=minimo))
    return achados


@dataclass(frozen=True)
class Curioso:
    sitelinks: float
    classes: set[str]
    url: str             # página no Atlas Obscura, para o usuário abrir


def curiosos(pais_qid: str) -> dict[str, Curioso]:
    """Lugares do país com página no Atlas Obscura, por QID. Página repetida em dois itens (o
    navio e o museu dele) fica só com o mais citado."""
    por_pagina: dict[str, tuple[float, str, set[str]]] = {}
    for linha in sparql(CONSULTA_CURIOSOS.format(pais=pais_qid)):
        item = (float(linha["sl"]), qid(linha["item"]), {qid(t) for t in linha.get("tipos", "").split()})
        atual = por_pagina.get(linha["pagina"])
        if atual is None or item[:2] > atual[:2]:
            por_pagina[linha["pagina"]] = item
    return {codigo: Curioso(sitelinks, classes, URL_ATLAS_OBSCURA + quote(pagina))
            for pagina, (sitelinks, codigo, classes) in por_pagina.items()}


@registrar("lugares", "wikidata")
class ProvedorWikidata:
    def buscar(self, pais: str, config_pais: dict, progresso: Progresso) -> list[LugarImportado]:
        limite = config_pais.get("limite_por_classe", 40)

        progresso("Wikidata: lugares populares do país")
        populares = sparql(CONSULTA_POPULARES.format(pais=config_pais["wikidata"],
                                                     minimo=config_pais.get("minimo_sitelinks", 6)))
        progresso("Wikidata: classes de atração")
        subclasses = subclasses_de_interesse()
        populares += populares_por_categoria(config_pais, subclasses)

        # Os mais populares de cada classe, até o limite.
        por_classe: dict[str, list[tuple[float, str, str, str]]] = {}
        vistos = set()
        for linha in populares:
            if linha["item"] in vistos:  # achado nas duas consultas
                continue
            vistos.add(linha["item"])
            achado = classificar({qid(t) for t in linha["tipos"].split()}, subclasses)
            if achado:
                classe, categoria, tipo = achado
                por_classe.setdefault(classe, []).append((float(linha["sl"]), qid(linha["item"]), categoria, tipo))
        escolhidos = {codigo: (sitelinks, categoria, tipo)
                      for lista in por_classe.values()
                      for sitelinks, codigo, categoria, tipo in sorted(lista, reverse=True)[:limite]}

        return detalhar(escolhidos, progresso, config_pais.get("classe_regiao"))


def detalhar(escolhidos: dict[str, tuple[float, str, str | None]], progresso: Progresso,
             classe_regiao: str | None = None) -> list[LugarImportado]:
    """Monta os lugares a partir dos QIDs escolhidos (sitelinks, categoria, tipo):
    nome, coordenada, divisões administrativas, resumo (Wikipedia ou Wikidata)
    e foto com autoria (Commons). Usada pela importação do país e pela pesquisa por tema."""
    linhas: dict[str, dict] = {}
    codigos = sorted(escolhidos)
    for inicio in range(0, len(codigos), LOTE_DETALHES):
        lote = codigos[inicio:inicio + LOTE_DETALHES]
        progresso(f"Wikidata: detalhes {inicio + len(lote)}/{len(codigos)}")
        for linha in sparql(consulta_detalhes(lote)):
            codigo = qid(linha["item"])
            # Sem rótulo, o serviço devolve o próprio QID: lugar sem nome útil.
            if linha.get("itemLabel", codigo) != codigo:
                linhas[codigo] = linha

    # Cada língua só busca os lugares que ainda ficaram sem resumo.
    resumos: dict[str, dict[str, str]] = {}
    sem_resumo = dict(linhas)
    for idioma in IDIOMAS_RESUMO:
        titulos = {c: l[f"titulo_{idioma}"] for c, l in sem_resumo.items() if f"titulo_{idioma}" in l}
        if not titulos:
            continue
        progresso(f"Wikipedia ({idioma}): resumos de {len(titulos)} lugares")
        resumos[idioma] = resumos_wikipedia(idioma, list(titulos.values()))
        sem_resumo = {c: l for c, l in sem_resumo.items() if titulos.get(c) not in resumos[idioma]}

    guias: dict[str, dict[str, str]] = {}
    sem_guia = dict(linhas)
    for idioma in IDIOMAS_WIKIVOYAGE:
        titulos = {c: l[f"guia_{idioma}"] for c, l in sem_guia.items() if f"guia_{idioma}" in l}
        if titulos:
            progresso(f"Wikivoyage ({idioma}): {len(titulos)} guias")
        for codigo, titulo in titulos.items():
            texto = texto_wikivoyage(idioma, titulo)
            if texto:
                guias.setdefault(idioma, {})[titulo] = texto
                sem_guia.pop(codigo, None)

    progresso("Wikidata: cidade e região de cada lugar")
    divisoes = administrativos(sorted(linhas), classe_regiao)

    progresso("Commons: autoria e licença das fotos")
    arquivos = {codigo: arquivo_commons(l["imagem"]) for codigo, l in linhas.items() if "imagem" in l}
    metadados = metadados_commons(list(arquivos.values()))

    lugares = []
    for codigo, linha in linhas.items():
        sitelinks, categoria, tipo = escolhidos[codigo]
        coordenada = ponto(linha.get("coordenada", ""))
        descricao, fonte_descricao = escolher_descricao(codigo, linha, resumos, guias)
        imagem = None
        if codigo in arquivos and arquivos[codigo] in metadados:
            dados = metadados[arquivos[codigo]]
            imagem = ImagemImportada(
                url=url_imagem(arquivos[codigo]),
                fonte=Fonte(provedor="wikimedia-commons", tipo="aberta", confianca="alta",
                            url=dados["pagina"], licenca=dados["licenca"], autor=dados["autor"]),
            )
        lugares.append(LugarImportado(
            chave=f"wikidata:{codigo}",
            nome=linha["itemLabel"],
            categoria=categoria,
            tipo=tipo,
            fonte=Fonte(provedor="wikidata", tipo="aberta", confianca="alta",
                        url=f"https://www.wikidata.org/wiki/{codigo}", licenca="CC0 1.0"),
            conteudo_bruto={**linha, "sitelinks": sitelinks},
            descricao=descricao,
            fonte_descricao=fonte_descricao,
            imagem=imagem,
            latitude=coordenada[0] if coordenada else None,
            longitude=coordenada[1] if coordenada else None,
            popularidade=sitelinks,
            **divisoes.get(codigo, {}),
        ))
    return lugares

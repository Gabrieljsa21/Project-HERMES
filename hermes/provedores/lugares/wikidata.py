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

from hermes.provedores.base import Fonte, ImagemImportada, LugarImportado, Progresso, registrar
from hermes.provedores.wikimedia import (
    arquivo_commons, metadados_commons, ponto, qid, resumos_wikipedia, sparql, url_imagem,
)

# (classe do Wikidata, categoria do HERMES)
CLASSES = [
    ("Q194195", "parques"),     # parque de diversões
    ("Q2416723", "parques"),    # parque temático
    ("Q43501", "parques"),      # zoológico
    ("Q2281788", "parques"),    # aquário
    ("Q845945", "cultura"),     # santuário xintoísta
    ("Q44539", "cultura"),      # templo
    ("Q23413", "cultura"),      # castelo
    ("Q33506", "cultura"),      # museu
    ("Q839954", "cultura"),     # sítio arqueológico
    ("Q8502", "natureza"),      # montanha
    ("Q46169", "natureza"),     # parque nacional
    ("Q1107656", "natureza"),   # jardim
    ("Q22698", "natureza"),     # parque
    ("Q34038", "natureza"),     # cachoeira
    ("Q23397", "natureza"),     # lago
    ("Q177380", "natureza"),    # fonte termal
    ("Q40080", "natureza"),     # praia
    ("Q123705", "bairros"),     # bairro
    ("Q37654", "gastronomia"),  # mercado
    ("Q11315", "compras"),      # centro comercial
    ("Q12518", "arquitetura"),  # torre
    ("Q11303", "arquitetura"),  # arranha-céu
    ("Q12280", "arquitetura"),  # ponte
]

# Lugares destas classes nunca viram card, mesmo cabendo numa classe acima:
# cidades inteiras (Quioto também é "destino turístico") e bolsas de valores
# (que o Wikidata classifica como mercado).
EXCLUIDAS = ["Q515", "Q15284", "Q11691", "Q475000"]  # cidade, município, bolsa de valores, mercado de ações

CONSULTA_POPULARES = """
SELECT ?item ?sl (GROUP_CONCAT(?tipo) AS ?tipos) WHERE {{
  ?item wdt:P17 wd:{pais}; wikibase:sitelinks ?sl.
  FILTER(?sl >= {minimo})
  ?item wdt:P625 [].
  ?item wdt:P31 ?tipo.
}} GROUP BY ?item ?sl
"""

CONSULTA_SUBCLASSES = """
SELECT ?subclasse ?classe WHERE {{
  VALUES ?classe {{ {classes} }}
  ?subclasse wdt:P279* ?classe.
}}
"""

CONSULTA_DETALHES = """
SELECT ?item ?itemLabel (SAMPLE(?coord) AS ?coordenada) (SAMPLE(?img) AS ?imagem)
       (SAMPLE(?pt) AS ?titulo_pt) (SAMPLE(?en) AS ?titulo_en) WHERE {{
  VALUES ?item {{ {itens} }}
  ?item wdt:P625 ?coord.
  OPTIONAL {{ ?item wdt:P18 ?img }}
  OPTIONAL {{ ?artigo_pt schema:about ?item; schema:isPartOf <https://pt.wikipedia.org/>; schema:name ?pt }}
  OPTIONAL {{ ?artigo_en schema:about ?item; schema:isPartOf <https://en.wikipedia.org/>; schema:name ?en }}
  SERVICE wikibase:label {{ bd:serviceParam wikibase:language "pt,en,ja". }}
}} GROUP BY ?item ?itemLabel
"""

LOTE_DETALHES = 150


def _url_wikipedia(idioma: str, titulo: str) -> str:
    return f"https://{idioma}.wikipedia.org/wiki/{titulo.replace(' ', '_')}"


def classificar(tipos: set[str], subclasses: dict[str, set[str]]) -> tuple[str, str] | None:
    """Primeira (classe, categoria) de `CLASSES` que cobre algum dos tipos do lugar."""
    if any(tipos & subclasses.get(classe, set()) for classe in EXCLUIDAS):
        return None
    for classe, categoria in CLASSES:
        if tipos & subclasses.get(classe, set()):
            return classe, categoria
    return None


@registrar("lugares", "wikidata")
class ProvedorWikidata:
    def buscar(self, pais: str, config_pais: dict, progresso: Progresso) -> list[LugarImportado]:
        limite = config_pais.get("limite_por_classe", 40)

        progresso("Wikidata: lugares populares do país")
        populares = sparql(CONSULTA_POPULARES.format(pais=config_pais["wikidata"],
                                                     minimo=config_pais.get("minimo_sitelinks", 6)))
        progresso("Wikidata: classes de atração")
        subclasses: dict[str, set[str]] = {}
        for linha in sparql(CONSULTA_SUBCLASSES.format(
                classes=" ".join(f"wd:{c}" for c in [c for c, _ in CLASSES] + EXCLUIDAS))):
            subclasses.setdefault(qid(linha["classe"]), set()).add(qid(linha["subclasse"]))

        # Os mais populares de cada classe, até o limite.
        por_classe: dict[str, list[tuple[float, str, str]]] = {}
        for linha in populares:
            achado = classificar({qid(t) for t in linha["tipos"].split()}, subclasses)
            if achado:
                classe, categoria = achado
                por_classe.setdefault(classe, []).append((float(linha["sl"]), qid(linha["item"]), categoria))
        escolhidos = {codigo: (sitelinks, categoria)
                      for lista in por_classe.values()
                      for sitelinks, codigo, categoria in sorted(lista, reverse=True)[:limite]}

        linhas: dict[str, dict] = {}
        codigos = sorted(escolhidos)
        for inicio in range(0, len(codigos), LOTE_DETALHES):
            lote = codigos[inicio:inicio + LOTE_DETALHES]
            progresso(f"Wikidata: detalhes {inicio + len(lote)}/{len(codigos)}")
            for linha in sparql(CONSULTA_DETALHES.format(itens=" ".join(f"wd:{c}" for c in lote))):
                codigo = qid(linha["item"])
                # Sem rótulo, o serviço devolve o próprio QID: lugar sem nome útil.
                if linha.get("itemLabel", codigo) != codigo:
                    linhas[codigo] = linha

        progresso(f"Wikipedia: resumos de {len(linhas)} lugares")
        resumos_pt = resumos_wikipedia("pt", [l["titulo_pt"] for l in linhas.values() if "titulo_pt" in l])
        faltando = [l["titulo_en"] for l in linhas.values()
                    if "titulo_en" in l and l.get("titulo_pt") not in resumos_pt]
        resumos_en = resumos_wikipedia("en", faltando)

        progresso("Commons: autoria e licença das fotos")
        arquivos = {codigo: arquivo_commons(l["imagem"]) for codigo, l in linhas.items() if "imagem" in l}
        metadados = metadados_commons(list(arquivos.values()))

        lugares = []
        for codigo, linha in linhas.items():
            sitelinks, categoria = escolhidos[codigo]
            coordenada = ponto(linha.get("coordenada", ""))
            descricao, fonte_descricao = None, None
            for idioma, resumos in (("pt", resumos_pt), ("en", resumos_en)):
                titulo = linha.get(f"titulo_{idioma}")
                if titulo in resumos:
                    descricao = resumos[titulo]
                    fonte_descricao = Fonte(provedor=f"wikipedia-{idioma}", tipo="aberta", confianca="media",
                                            url=_url_wikipedia(idioma, titulo), licenca="CC BY-SA 4.0")
                    break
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
                fonte=Fonte(provedor="wikidata", tipo="aberta", confianca="alta",
                            url=f"https://www.wikidata.org/wiki/{codigo}", licenca="CC0 1.0"),
                conteudo_bruto={**linha, "sitelinks": sitelinks},
                descricao=descricao,
                fonte_descricao=fonte_descricao,
                imagem=imagem,
                latitude=coordenada[0] if coordenada else None,
                longitude=coordenada[1] if coordenada else None,
                popularidade=sitelinks,
            ))
        return lugares

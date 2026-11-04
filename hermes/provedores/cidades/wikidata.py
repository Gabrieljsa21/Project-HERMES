"""Cidades principais do país pelo Wikidata, com a região (primeiro nível administrativo).

Destinos que não são cidade nem passam do mínimo de população (o arquipélago
de Fernando de Noronha) entram por `cidades_extras` no país, com o QID.
"""

from hermes.provedores.base import CidadeImportada, Fonte, Progresso, registrar
from hermes.provedores.wikimedia import ponto, qid, sparql

CONSULTA = """
SELECT ?cidade ?cidadeLabel (MAX(?pop) AS ?populacao) (SAMPLE(?coord) AS ?coordenada)
       (SAMPLE(?regiao) AS ?reg) (SAMPLE(COALESCE(?nome_pt, ?nome_en)) AS ?reg_nome) WHERE {{
  ?cidade wdt:P31/wdt:P279* wd:Q515; wdt:P17 wd:{pais}; wdt:P1082 ?pop; wdt:P625 ?coord.
  FILTER(?pop >= {populacao_minima})
  {filtro_regiao}
  SERVICE wikibase:label {{ bd:serviceParam wikibase:language "pt,en". }}
}} GROUP BY ?cidade ?cidadeLabel ORDER BY DESC(?populacao)
"""

CONSULTA_EXTRAS = """
SELECT ?cidade ?cidadeLabel (MAX(?pop) AS ?populacao) (SAMPLE(?coord) AS ?coordenada)
       (SAMPLE(?regiao) AS ?reg) (SAMPLE(COALESCE(?nome_pt, ?nome_en)) AS ?reg_nome) WHERE {{
  VALUES ?cidade {{ {itens} }}
  ?cidade wdt:P625 ?coord.
  OPTIONAL {{ ?cidade wdt:P1082 ?pop }}
  {filtro_regiao}
  SERVICE wikibase:label {{ bd:serviceParam wikibase:language "pt,en". }}
}} GROUP BY ?cidade ?cidadeLabel
"""

FILTRO_REGIAO = """
  OPTIONAL {{
    ?cidade wdt:P131 ?regiao. ?regiao wdt:P31 wd:{classe}.
    OPTIONAL {{ ?regiao rdfs:label ?nome_pt FILTER(lang(?nome_pt) = "pt") }}
    OPTIONAL {{ ?regiao rdfs:label ?nome_en FILTER(lang(?nome_en) = "en") }}
  }}
"""


@registrar("cidades", "wikidata")
class ProvedorCidadesWikidata:
    def buscar(self, pais: str, config_pais: dict, progresso: Progresso) -> list[CidadeImportada]:
        progresso("Wikidata: cidades principais")
        # Sem `classe_regiao` no país, as cidades ficam sem região.
        filtro_regiao = (FILTRO_REGIAO.format(classe=config_pais["classe_regiao"])
                         if config_pais.get("classe_regiao") else "")
        linhas = sparql(CONSULTA.format(
            pais=config_pais["wikidata"],
            filtro_regiao=filtro_regiao,
            populacao_minima=config_pais.get("populacao_minima_cidade", 150000),
        ))
        extras = config_pais.get("cidades_extras", [])
        if extras:
            linhas += sparql(CONSULTA_EXTRAS.format(itens=" ".join(f"wd:{q}" for q in extras),
                                                    filtro_regiao=filtro_regiao))
        cidades, nomes_vistos = [], set()
        for linha in linhas:
            coordenada = ponto(linha.get("coordenada", ""))
            nome = linha.get("cidadeLabel", "")
            codigo = qid(linha["cidade"])
            # A mesma cidade pode existir como município e como área urbana; fica a mais populosa.
            if not coordenada or nome == codigo or nome in nomes_vistos:
                continue
            nomes_vistos.add(nome)
            regiao = linha.get("reg")
            cidades.append(CidadeImportada(
                chave=f"wikidata:{codigo}",
                nome=nome,
                fonte=Fonte(provedor="wikidata", tipo="aberta", confianca="alta",
                            url=f"https://www.wikidata.org/wiki/{codigo}", licenca="CC0 1.0"),
                latitude=coordenada[0],
                longitude=coordenada[1],
                populacao=int(float(linha["populacao"])) if linha.get("populacao") else None,
                regiao_chave=f"wikidata:{qid(regiao)}" if regiao else None,
                regiao_nome=linha.get("reg_nome"),
            ))
        return cidades

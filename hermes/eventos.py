"""Eventos que se repetem todo ano (festivais, feiras, convenções).

Mesma ideia da pesquisa por tema (`hermes.temas`):

1. o LLM sugere eventos do país, os gerais e os dos temas de interesse, com
   os meses em que costumam acontecer;
2. cada sugestão é procurada no Wikidata e só entra se existir, for do país
   e tiver ao menos `MINIMO_SITELINKS` artigos;
3. a coordenada vem do Wikidata (do evento ou do local dele); sem ela, da
   cidade sugerida, se estiver no catálogo. Sem nenhuma das duas, sai.

O mês não costuma estar no Wikidata, então fica o do LLM, marcado na
proveniência como extraído por IA; o card avisa para conferir.

Cada evento vira uma atração de tipo "evento" e categoria "eventos", e passa
pelas mesmas reações, foto, resumo e tradução dos lugares.
"""

import dataclasses
import sqlite3
import unicodedata

from hermes import banco, llm
from hermes.catalogo import gravar_lugares
from hermes.provedores.base import Fonte, LugarImportado, Progresso
from hermes.provedores.lugares.wikidata import detalhar
from hermes.provedores.wikimedia import qid, sparql
from hermes.traducao import MODELO

PREFIXO = "eventos:"
MINIMO_SITELINKS = 3
CATEGORIA = "eventos"
TIPO = "evento"

# O que pedir em cada tema (o mesmo nome de tema de `hermes.temas`) e quantos.
PEDIDOS = {
    "principais": ("os eventos e festivais anuais mais famosos: festas tradicionais (matsuri), fogos de "
                   "artifício, festivais de música e de cultura", 25),
    "otaku": ("eventos anuais de cultura otaku: feiras e convenções de anime e mangá, feiras de figures e garage "
              "kits (como o Wonder Festival), eventos de editoras e de franquias (como o Jump Festa), comic cons e "
              "feiras de colecionáveis", 20),
    "anime_manga": ("eventos anuais de anime e mangá: feiras, convenções e festivais", 12),
    "games": ("feiras e eventos anuais de games", 8),
    "cosplay": ("eventos anuais de cosplay: campeonatos, festivais de cosplay de rua (inclusive os de Halloween, "
                "como o de Ikebukuro) e feiras onde o cosplay é tradição", 15),
    "musica": ("festivais de música e grandes shows anuais de música pop e idols", 10),
    "carros": ("salões e eventos anuais de carros customizados e de automobilismo abertos ao público: salões de "
               "tuning (como o Tokyo Auto Salon), salões de montadoras (como o Japan Mobility Show), campeonatos e "
               "festivais de drift e corridas famosas", 10),
    "gastronomia": ("festivais anuais de comida e bebida (ramen, saquê, comida regional)", 8),
    "tradicional": ("festivais tradicionais e apresentações anuais de dança, teatro e artesanato", 10),
    "historia": ("festivais históricos anuais, desfiles de samurais e reconstituições", 8),
    "arte": ("festivais e trienais de arte, festivais de luz e iluminação", 8),
    "tecnologia": ("feiras anuais de tecnologia, robótica e automóveis abertas ao público", 6),
    "esportes": ("torneios esportivos anuais abertos ao público, como os de sumô", 6),
}

INSTRUCOES = (
    "Você ajuda a montar o catálogo de um planejador de viagens. Liste só eventos que se repetem todo ano no "
    "país pedido, que existem hoje e que um turista pode visitar, e que tenham artigo na Wikipedia. Não "
    "invente: se não tiver certeza, não liste. Não liste estações do ano, feriados sem evento, eventos "
    "cancelados ou de outro país. Responda só com JSON {\"eventos\": [{\"nome\": nome em inglês, como "
    "aparece na Wikipedia, \"nome_local\": nome na língua do país, \"cidade\": cidade onde acontece, "
    "\"meses\": [números de 1 a 12 dos meses em que costuma acontecer], \"descricao\": uma frase em "
    "português dizendo o que é}]}, dos mais conhecidos para os menos."
)

CONSULTA_CONFIRMACAO = """
SELECT ?item (MAX(?sl) AS ?sitelinks) (SAMPLE(?coord) AS ?coordenada) WHERE {{
  VALUES ?item {{ {itens} }}
  ?item (wdt:P17|wdt:P276/wdt:P17) wd:{pais}; wikibase:sitelinks ?sl.
  OPTIONAL {{ ?item (wdt:P625|wdt:P276/wdt:P625) ?coord }}
}} GROUP BY ?item
"""


def chave(tema: str) -> str:
    return f"{PREFIXO}{tema}"


def eh_pesquisa_de_eventos(chave_pesquisa: str) -> bool:
    return chave_pesquisa.startswith(PREFIXO)


def meses_validos(valor) -> tuple[int, ...]:
    if not isinstance(valor, list):
        return ()
    return tuple(sorted({m for m in valor if isinstance(m, int) and 1 <= m <= 12}))


def candidatos_llm(nome_pais: str, tema: str) -> list[dict]:
    pedido, quantidade = PEDIDOS[tema]
    resposta = llm.chamar_json([
        {"role": "system", "content": INSTRUCOES},
        {"role": "user", "content": f"País: {nome_pais}. Eventos: {pedido}. Liste até {quantidade}."},
    ], MODELO)
    eventos = resposta.get("eventos")
    return [e for e in eventos if isinstance(e, dict) and e.get("nome")] if isinstance(eventos, list) else []


def _normalizar(texto: str) -> str:
    return unicodedata.normalize("NFKD", texto or "").encode("ascii", "ignore").decode().lower().strip()


def _coordenada_da_cidade(conexao: sqlite3.Connection, pais: str, nome: str) -> tuple[float, float] | None:
    alvo = _normalizar(nome)
    if not alvo:
        return None
    with banco.trava:
        cidades = conexao.execute(
            "SELECT nome, latitude, longitude FROM cidade WHERE pais = ? ORDER BY populacao DESC", (pais,)).fetchall()
    for cidade in cidades:
        if _normalizar(cidade["nome"]) == alvo:
            return cidade["latitude"], cidade["longitude"]
    return None


def confirmar(candidatos: list[dict], pais_qid: str, idioma_local: str) -> dict[str, tuple[float, bool, dict]]:
    """QID de cada candidato confirmado -> (sitelinks, tem coordenada, candidato)."""
    from hermes.temas import _buscar_ids, limpar_nome  # import local: temas também importa este módulo

    por_candidato = [
        _buscar_ids(limpar_nome(c.get("nome", "")), "en") + _buscar_ids(limpar_nome(c.get("nome_local", "")), idioma_local)
        for c in candidatos
    ]
    todos = sorted({i for ids in por_candidato for i in ids})
    validos: dict[str, tuple[float, bool]] = {}
    for inicio in range(0, len(todos), 150):
        lote = todos[inicio:inicio + 150]
        for linha in sparql(CONSULTA_CONFIRMACAO.format(itens=" ".join(f"wd:{i}" for i in lote), pais=pais_qid)):
            validos[qid(linha["item"])] = (float(linha["sitelinks"]), "coordenada" in linha)
    confirmados = {}
    for candidato, ids in zip(candidatos, por_candidato):
        opcoes = [c for c in ids if c in validos and validos[c][0] >= MINIMO_SITELINKS]
        if opcoes:
            melhor = max(opcoes, key=lambda c: validos[c][0])
            confirmados.setdefault(melhor, (*validos[melhor], candidato))
    return confirmados


def pesquisar(conexao: sqlite3.Connection, pais: str, config_pais: dict, tema: str,
              progresso: Progresso = lambda mensagem: None) -> list[LugarImportado]:
    """Pesquisa os eventos do tema e grava os confirmados. Devolve os eventos gravados."""
    progresso(f"Pesquisando eventos ({tema})")
    candidatos = candidatos_llm(config_pais["nome"], tema)
    progresso(f"Conferindo {len(candidatos)} eventos no Wikidata")
    confirmados = confirmar(candidatos, config_pais["wikidata"], config_pais.get("idioma", "en"))
    lugares = detalhar({codigo: (sitelinks, CATEGORIA, TIPO) for codigo, (sitelinks, _, _) in confirmados.items()},
                       progresso) if confirmados else []

    fonte_meses = Fonte(provedor="llm-meses", tipo="extraido_llm", confianca="media",
                        trecho=f"Meses sugeridos por {MODELO} ao listar o evento.")
    eventos = []
    for lugar in lugares:
        candidato = confirmados[lugar.chave.removeprefix("wikidata:")][2]
        latitude, longitude = lugar.latitude, lugar.longitude
        if latitude is None:
            coordenada = _coordenada_da_cidade(conexao, pais, candidato.get("cidade", ""))
            if coordenada is None:
                continue
            latitude, longitude = coordenada
        eventos.append(dataclasses.replace(lugar, latitude=latitude, longitude=longitude,
                                           meses=meses_validos(candidato.get("meses"))))
    gravar_lugares(conexao, pais, chave(tema), eventos)

    with banco.trava:
        fonte_id = conexao.execute(
            "INSERT INTO fonte (provedor, url, licenca, autor, trecho, tipo, confianca, verificado_em) "
            "VALUES (?, NULL, NULL, NULL, ?, ?, ?, ?)",
            (fonte_meses.provedor, fonte_meses.trecho, fonte_meses.tipo, fonte_meses.confianca,
             fonte_meses.verificado_em),
        ).lastrowid
        conexao.executemany(
            "INSERT INTO proveniencia_campo (entidade, chave, campo, fonte_id) VALUES ('atracao', ?, 'meses', ?) "
            "ON CONFLICT(entidade, chave, campo) DO UPDATE SET fonte_id = excluded.fonte_id",
            [(evento.chave, fonte_id) for evento in eventos if evento.meses],
        )
        conexao.commit()
    return eventos

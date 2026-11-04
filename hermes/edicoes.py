"""Próxima edição dos eventos curtidos: datas e local confirmados, com a fonte.

O mês de cada evento (`atracao.meses`) vem da pesquisa por IA, de memória, e
erra: o World Cosplay Summit aparecia em abril (era no verão e, a partir de
2027, passou para novembro) e a AnimeJapan 2027 saiu de Tóquio para Osaka.
Aqui o LLM pesquisa na web a próxima edição de cada evento curtido ou marcado
como talvez e devolve início, fim, local, cidade, se a organização já confirmou
e a URL que comprova. Uma resposta sem data válida ou sem URL é descartada.

A edição é a do ano da viagem (`viagem.ano`; sem ano, o ano que vem): "a
próxima a partir de hoje" trazia o Comiket de dezembro de 2026 para uma viagem
de 2027. Fica em `evento_edicao`, por evento e ano, e é refeita depois de
`VALIDADE_DIAS`. Nome que é um tipo de evento e não um evento único ("Hanabi
Taikai", festival de fogos) volta como genérico: vale o mês tradicional.
"""

import json
import sqlite3
import time
from datetime import date, datetime, timedelta

from hermes import banco, llm, recomendacao
from hermes.eventos import _coordenada_da_cidade
from hermes.provedores.base import Progresso
from hermes.provedores.http import obter_json
from hermes.traducao import MODELO

VALIDADE_DIAS = 14
URL_NOMINATIM = "https://nominatim.openstreetmap.org/search"
PAUSA_NOMINATIM = 1.1

PEDIDO = (
    'Hoje é {hoje}. Pesquise na web a edição de {ano} do evento "{nome}" ({pais}). Prefira o site oficial '
    'do evento. Se a organização ainda não anunciou as datas de {ano}, estime pela data tradicional e pelo '
    'local mais recente. Se "{nome}" for um tipo de evento (como "festival de fogos") e não um evento único, '
    'responda só {{"generico": true}}. Senão, responda só com JSON: {{"inicio": "AAAA-MM-DD", "fim": '
    '"AAAA-MM-DD", "local": nome do local, "cidade": cidade, "situacao": "confirmada" se a organização já '
    'anunciou as datas de {ano} ou "estimada", "fonte": URL da página que mostra isso, "outras": lista de '
    '{{"inicio": "AAAA-MM-DD", "fim": "AAAA-MM-DD"}} com as outras edições do mesmo ano, se o evento tiver '
    'mais de uma (o Comiket tem em agosto e em dezembro), ou []}}. Não invente: sem fonte, use null.'
)


def ano_da_viagem(conexao: sqlite3.Connection, viagem_id: int) -> int:
    ano = recomendacao.regiao_da_viagem(conexao, viagem_id).get("ano")
    return ano or date.today().year + 1


def _data(valor) -> date | None:
    try:
        return date.fromisoformat(str(valor)[:10])
    except ValueError:
        return None


def validar(resposta: dict, ano: int) -> dict | None:
    """Edição aproveitável ou None: datas válidas no ano pedido, com URL. Genérico vira {"generico": True}."""
    if resposta.get("generico") is True:
        return {"generico": True}
    inicio, fim = _data(resposta.get("inicio")), _data(resposta.get("fim"))
    fonte = resposta.get("fonte")
    if not inicio or not isinstance(fonte, str) or not fonte.startswith("http"):
        return None
    fim = fim if fim and fim >= inicio else inicio
    if inicio.year != ano or (fim - inicio).days > 60:
        return None
    situacao = resposta.get("situacao") if resposta.get("situacao") in ("confirmada", "estimada") else "estimada"
    outras = []
    for outra in resposta.get("outras") or []:
        if not isinstance(outra, dict):
            continue
        comeco, termino = _data(outra.get("inicio")), _data(outra.get("fim"))
        if comeco and comeco.year == ano and comeco != inicio:
            termino = termino if termino and termino >= comeco else comeco
            outras.append({"inicio": comeco.isoformat(), "fim": termino.isoformat()})
    return {"inicio": inicio.isoformat(), "fim": fim.isoformat(), "local": resposta.get("local") or None,
            "cidade": resposta.get("cidade") or None, "situacao": situacao, "fonte_url": fonte, "outras": outras}


def _coordenada(conexao: sqlite3.Connection, pais: str, local: str | None, cidade: str | None):
    if cidade:
        achada = _coordenada_da_cidade(conexao, pais, cidade)
        if achada:
            return achada
    # O nome da cidade pode não bater com o do catálogo (Nagoya, Nagoia): o mapa resolve.
    for consulta in dict.fromkeys(filter(None, [", ".join(filter(None, [local, cidade])), cidade])):
        resultado = obter_json(URL_NOMINATIM, {"q": consulta, "format": "jsonv2", "limit": 1,
                                               "countrycodes": pais.lower()}, timeout=30)
        time.sleep(PAUSA_NOMINATIM)
        if resultado:
            return float(resultado[0]["lat"]), float(resultado[0]["lon"])
    return None


def edicoes(conexao: sqlite3.Connection, ano: int) -> dict[str, dict]:
    with banco.trava:
        return {l["chave"]: dict(l) for l in conexao.execute("SELECT * FROM evento_edicao WHERE ano = ?", (ano,))}


def pendentes(conexao: sqlite3.Connection, viagem_id: int, hoje: date | None = None) -> list[dict]:
    """Eventos curtidos ou talvez da viagem sem edição válida e recente."""
    hoje = hoje or date.today()
    gravadas = edicoes(conexao, ano_da_viagem(conexao, viagem_id))
    eventos = [c for reacao in ("curtir", "talvez")
               for c in recomendacao.listar_cards(conexao, viagem_id, reacao=reacao) if c["tipo"] == "evento"]
    faltam = []
    for evento in eventos:
        edicao = gravadas.get(evento["chave"])
        if edicao is None:
            faltam.append(evento)
            continue
        verificada = datetime.fromisoformat(edicao["verificado_em"]).date()
        if (hoje - verificada).days > VALIDADE_DIAS:
            faltam.append(evento)
    return faltam


def atualizar(conexao: sqlite3.Connection, viagem_id: int, config_pais: dict, pais: str,
              progresso: Progresso = lambda mensagem: None) -> dict:
    """Pesquisa a próxima edição dos eventos que faltam. Devolve quantas achou e quantas não."""
    hoje = date.today()
    ano = ano_da_viagem(conexao, viagem_id)
    fila = pendentes(conexao, viagem_id, hoje)
    achadas = sem_fonte = 0
    for posicao, evento in enumerate(fila, start=1):
        progresso(f"Conferindo datas oficiais {posicao}/{len(fila)}: {evento['nome']}")
        try:
            resposta = llm.chamar_json([{"role": "user", "content": PEDIDO.format(
                hoje=hoje.isoformat(), ano=ano, nome=evento["nome"], pais=config_pais.get("nome", pais))}],
                MODELO, max_tokens=3000, busca_web=True)
        except llm.LimiteDiario:
            progresso("Conferência pausada: limite diário do Groq")
            break
        except Exception:  # noqa: BLE001  (um evento ruim não para os outros)
            sem_fonte += 1
            continue
        edicao = validar(resposta, ano)
        agora = datetime.now().isoformat(timespec="seconds")
        if edicao is None or edicao.get("generico"):
            sem_fonte += 1
            # Grava a tentativa para não pesquisar de novo a cada abertura da tela.
            with banco.trava:
                conexao.execute(
                    "INSERT INTO evento_edicao (chave, ano, local, verificado_em) VALUES (?, ?, ?, ?) "
                    "ON CONFLICT(chave, ano) DO UPDATE SET inicio = NULL, fim = NULL, local = excluded.local, "
                    "cidade = NULL, latitude = NULL, longitude = NULL, situacao = NULL, fonte_url = NULL, "
                    "verificado_em = excluded.verificado_em",
                    (evento["chave"], ano, "genérico" if edicao else None, agora))
                conexao.commit()
            continue
        coordenada = _coordenada(conexao, pais, edicao["local"], edicao["cidade"])
        with banco.trava:
            conexao.execute(
                "INSERT INTO evento_edicao (chave, ano, inicio, fim, local, cidade, latitude, longitude, situacao, "
                "fonte_url, outras, verificado_em) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?) "
                "ON CONFLICT(chave, ano) DO UPDATE SET outras = excluded.outras, "
                "inicio = excluded.inicio, fim = excluded.fim, local = excluded.local, cidade = excluded.cidade, "
                "latitude = excluded.latitude, longitude = excluded.longitude, situacao = excluded.situacao, "
                "fonte_url = excluded.fonte_url, verificado_em = excluded.verificado_em",
                (evento["chave"], ano, edicao["inicio"], edicao["fim"], edicao["local"], edicao["cidade"],
                 coordenada[0] if coordenada else None, coordenada[1] if coordenada else None,
                 edicao["situacao"], edicao["fonte_url"], json.dumps(edicao["outras"]) if edicao["outras"] else None,
                 agora))
            conexao.commit()
        achadas += 1
    return {"achadas": achadas, "sem_fonte": sem_fonte}


def periodos(edicao: dict) -> list[tuple[str, str]]:
    """(início, fim) da edição principal e das outras do mesmo ano, em ordem."""
    lista = [(edicao["inicio"], edicao["fim"] or edicao["inicio"])]
    lista += [(o["inicio"], o["fim"]) for o in json.loads(edicao.get("outras") or "[]")]
    return sorted(lista)


def meses_da_edicao(edicao: dict) -> list[int]:
    """Meses cobertos pelas edições (um evento de 30/07 a 02/08 pega julho e agosto)."""
    meses = []
    for comeco, termino in periodos(edicao):
        dia, fim = _data(comeco), _data(termino)
        while dia <= fim:
            if dia.month not in meses:
                meses.append(dia.month)
            dia += timedelta(days=1)
    return sorted(meses)

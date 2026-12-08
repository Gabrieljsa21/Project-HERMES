"""Fase 4: hospedagem, passagem e custo da viagem, com preço real.

Fontes (servidores MCP públicos, sem chave, testados em 2026-11-03):
- **Trivago** (`trivago-accommodation-radius-search`): hotéis perto de um ponto,
  para as datas, com nota, estrelas, distância, foto e ofertas por anunciante;
- **Kiwi** (`search-flight`): passagens de ida e volta, com preço, duração,
  escalas e link de reserva;
- **Frankfurter** (câmbio do Banco Central Europeu, sem chave): converte as
  estimativas diárias do país (comida, transporte, ingressos) para reais.

As respostas trazem um `system_message` com instruções de formatação para
assistentes de IA; o HERMES usa só os dados. Cada consulta fica em `cotacao`
por `VALIDADE_HORAS`: preço muda, mas não a cada clique.

O orçamento sai como faixa (mínimo e máximo): passagem mais barata e mais cara
das opções boas, hotel escolhido (ou o mais barato e o mediano), e as diárias
estimadas do país, marcadas como estimativa.
"""

import asyncio
import json
import logging
import re
import sqlite3
import time
from datetime import date, datetime, timedelta
from pathlib import Path
from statistics import median

from hermes import banco, recomendacao
from hermes.catalogo import distancia_km
from hermes.config import CAMINHO_CAMBIO, CAMINHO_CAMBIO_PADRAO
from hermes.provedores.http import obter_json

URL_TRIVAGO = "https://mcp.trivago.com/mcp"
URL_KIWI = "https://mcp.kiwi.com"
URL_SKIPLAGGED = "https://mcp.skiplagged.com/mcp"
URL_CAMBIO = "https://api.frankfurter.app/latest"
VALIDADE_HORAS = 12
HOTEIS_MOSTRADOS = 8
VOOS_MOSTRADOS = 5
DESTINOS_MOSTRADOS = 12
JANELA_CALENDARIO_DIAS = 7   # sem datas, a passagem estimada olha a semana antes e a depois da sugerida
TENTATIVAS_MCP = 3
PAUSA_MCP_S = 2

log = logging.getLogger(__name__)
COMBINADOS = 3  # opções de volta pela última base, somadas às de ida e volta


# --- MCP ------------------------------------------------------------------------

async def _chamar_async(url: str, ferramenta: str, argumentos: dict) -> dict:
    from mcp import ClientSession
    from mcp.client.streamable_http import streamable_http_client

    async with streamable_http_client(url) as (leitura, escrita):
        async with ClientSession(leitura, escrita) as sessao:
            await sessao.initialize()
            resultado = (await sessao.call_tool(ferramenta, argumentos)).model_dump()
    conteudo = resultado.get("structuredContent")
    if conteudo:
        return conteudo
    texto = next((c.get("text") for c in resultado.get("content", []) if c.get("text")), "")
    try:
        return json.loads(texto[texto.find("{"):texto.rfind("}") + 1])
    except ValueError:      # o Skiplagged responde em Markdown, com as opções numa tabela
        return {"texto": texto}


def chamar_mcp(url: str, ferramenta: str, argumentos: dict) -> dict:
    """Chama a ferramenta; tenta de novo quando o servidor falha, o que o Skiplagged faz com
    frequência na mesma busca que funciona segundos depois (2026-12-07)."""
    for tentativa in range(1, TENTATIVAS_MCP + 1):
        try:
            return asyncio.run(_chamar_async(url, ferramenta, argumentos))
        except Exception:
            if tentativa == TENTATIVAS_MCP:
                raise
            log.warning("%s falhou em %s (tentativa %s), tentando de novo", ferramenta, url, tentativa)
            time.sleep(PAUSA_MCP_S)


def _com_cache(conexao: sqlite3.Connection, chave: str, buscar) -> tuple[dict, str]:
    """Resposta da consulta (do cache, se recente) e quando ela foi feita."""
    with banco.trava:
        linha = conexao.execute("SELECT resposta, consultado_em FROM cotacao WHERE chave = ?", (chave,)).fetchone()
    if linha and datetime.now() - datetime.fromisoformat(linha["consultado_em"]) < timedelta(hours=VALIDADE_HORAS):
        return json.loads(linha["resposta"]), linha["consultado_em"]
    resposta = buscar()
    agora = datetime.now().isoformat(timespec="seconds")
    with banco.trava:
        conexao.execute("INSERT INTO cotacao (chave, resposta, consultado_em) VALUES (?, ?, ?) ON CONFLICT(chave) "
                        "DO UPDATE SET resposta = excluded.resposta, consultado_em = excluded.consultado_em",
                        (chave, json.dumps(resposta, ensure_ascii=False), agora))
        conexao.commit()
    return resposta, agora


def valor(texto) -> float | None:
    """'R$ 1.234' -> 1234.0; '$78' -> 78.0; '1.234,50' -> 1234.5."""
    if isinstance(texto, (int, float)):
        return float(texto)
    numeros = re.sub(r"[^\d,.]", "", str(texto or ""))
    if not numeros:
        return None
    if "," in numeros and "." in numeros:
        numeros = numeros.replace(".", "").replace(",", ".") if numeros.rfind(",") > numeros.rfind(".") \
            else numeros.replace(",", "")
    elif "," in numeros:
        inteiro, _, fracao = numeros.rpartition(",")
        numeros = f"{inteiro.replace(',', '')}.{fracao}" if len(fracao) <= 2 else numeros.replace(",", "")
    elif numeros.count(".") > 1 or (numeros.count(".") == 1 and len(numeros.rpartition(".")[2]) == 3):
        numeros = numeros.replace(".", "")
    try:
        return float(numeros)
    except ValueError:
        return None


# --- Hotéis ----------------------------------------------------------------------

def hoteis(conexao: sqlite3.Connection, latitude: float, longitude: float, chegada: date, saida: date,
           adultos: int, buscar=chamar_mcp) -> tuple[list[dict], str]:
    argumentos = {"latitude": round(latitude, 4), "longitude": round(longitude, 4), "arrival": chegada.isoformat(),
                  "departure": saida.isoformat(), "adults": adultos, "rooms": 1, "country": "BR",
                  "language": "PT_BR", "currency": "BRL"}
    chave = "trivago:" + json.dumps(argumentos, sort_keys=True)
    resposta, quando = _com_cache(conexao, chave, lambda: buscar(URL_TRIVAGO, "trivago-accommodation-radius-search",
                                                                 argumentos))
    saida_bruta = resposta.get("output", [])
    lista = json.loads(saida_bruta) if isinstance(saida_bruta, str) else saida_bruta
    noites = max((saida - chegada).days, 1)
    resultado = []
    for hotel in lista or []:
        ofertas = [o for o in hotel.get("deals") or [] if valor(o.get("price_per_stay"))]
        if not ofertas:
            continue
        melhor = min(ofertas, key=lambda o: valor(o["price_per_stay"]))
        total = valor(melhor["price_per_stay"])
        atributos = {a.get("id") for a in melhor.get("price_attributes") or []}
        resultado.append({
            "id": hotel.get("accommodation_id"), "nome": hotel.get("accommodation_name"),
            "estrelas": hotel.get("hotel_rating"), "nota": valor(hotel.get("review_rating")),
            "avaliacoes": int(valor(hotel.get("review_count")) or 0), "local": hotel.get("distance"),
            "imagem": hotel.get("main_image"), "comodidades": hotel.get("top_amenities"),
            "anunciante": melhor.get("advertiser"), "total": round(total), "por_noite": round(total / noites),
            "moeda": melhor.get("currency", "BRL"), "link": melhor.get("deal_url"),
            "cancelamento_gratis": "freeCancellation" in atributos, "cafe": "breakfastIncluded" in atributos,
            "chegada": chegada.isoformat(), "saida": saida.isoformat(),
        })
    # Bom primeiro: nota alta (com muitas avaliações) pesa mais que o preço, mas o preço desempata.
    resultado.sort(key=lambda h: (-(h["nota"] or 0) * min(h["avaliacoes"], 1000) / 1000, h["total"]))
    return resultado[:HOTEIS_MOSTRADOS], quando


# --- Voos ------------------------------------------------------------------------

def voos(conexao: sqlite3.Connection, origem: str, destino: str, ida: date, volta: date, adultos: int,
         buscar=chamar_mcp) -> tuple[list[dict], str]:
    argumentos = {"flyFrom": origem, "flyTo": destino, "departureDate": ida.strftime("%d/%m/%Y"),
                  "returnDate": volta.strftime("%d/%m/%Y"), "adults": adultos, "currency": "BRL", "locale": "pt",
                  "sort": "price"}
    chave = "kiwi:" + json.dumps(argumentos, sort_keys=True)
    resposta, quando = _com_cache(conexao, chave, lambda: buscar(URL_KIWI, "search-flight", argumentos))
    resultado = []
    for item in resposta.get("itineraries") or []:
        trechos = [item.get("outbound") or {}, item.get("inbound") or {}]
        resultado.append({
            "preco": round(valor(item.get("price")) or 0), "moeda": resposta.get("currency", "BRL"),
            "horas": round((item.get("totalDurationSeconds") or 0) / 3600, 1),
            "ida": _trecho(trechos[0]), "volta": _trecho(trechos[1]),
            "companhias": _companhias(trechos), "link": item.get("bookingUrl"),
        })
    resultado.sort(key=lambda v: v["preco"])
    return [{**v, "fonte": "Kiwi"} for v in resultado[:VOOS_MOSTRADOS]], quando


# --- Skiplagged (reserva da Kiwi, calendário e destino mais barato) -------------------

_LINK = re.compile(r"\]\((https?://[^)\s]+)\)")
_VOO = re.compile(r"([A-Z]{3}) → ([A-Z]{3}) \((\d{4}-\d\d-\d\d) (\d\d:\d\d)")
_DURACAO = re.compile(r"(\d+)h(?:\s*(\d+)m)?")


def tabela_markdown(texto: str) -> list[dict]:
    """As linhas das tabelas Markdown do texto, cada uma como dicionário pelo cabeçalho. O
    Skiplagged repete o cabeçalho a cada 20 linhas e separa as tabelas por texto."""
    linhas, cabecalho = [], None
    for linha in (texto or "").splitlines():
        linha = linha.strip()
        if not linha.startswith("|"):
            cabecalho = None
            continue
        celulas = [c.strip() for c in linha.strip("|").split("|")]
        if all(c and set(c) <= set("-: ") for c in celulas):
            continue
        if cabecalho is None or celulas == cabecalho:
            cabecalho = celulas
            continue
        linhas.append(dict(zip(cabecalho, celulas)))
    return linhas


def _trecho_skiplagged(texto: str) -> dict:
    """'GRU → FCO (2027-04-12 18:55:00-03:00 → ...)<br/>...' -> saída, paradas e rota do trecho."""
    voos = _VOO.findall(texto)
    if not voos:
        return {"saida": None, "chegada": None, "paradas": None, "rota": []}
    return {"saida": f"{voos[0][2]}T{voos[0][3]}", "chegada": None, "paradas": len(voos) - 1,
            "rota": [voos[0][0]] + [v[1] for v in voos]}


def voos_skiplagged(conexao: sqlite3.Connection, origem: str, destino: str, ida: date, volta: date, adultos: int,
                    buscar=chamar_mcp) -> tuple[list[dict], str]:
    """As passagens de ida e volta mais baratas do Skiplagged, no mesmo formato das da Kiwi. Sem
    "cidade escondida" (descer na escala), que cancela a volta e não aceita bagagem despachada."""
    argumentos = {"origin": origem, "destination": destino, "departureDate": ida.isoformat(),
                  "returnDate": volta.isoformat(), "adults": adultos, "currency": "BRL", "sort": "price",
                  "limit": VOOS_MOSTRADOS, "includeHiddenCity": False}
    resposta, quando = _com_cache(conexao, "skiplagged:" + json.dumps(argumentos, sort_keys=True),
                                  lambda: buscar(URL_SKIPLAGGED, "sk_flights_search", argumentos))
    resultado = []
    for linha in tabela_markdown(resposta.get("texto", "")):
        preco, link = valor(linha.get("Price")), _LINK.search(linha.get("Booking", ""))
        if not preco or not link:
            continue
        texto_ida, _, texto_volta = linha.get("Segments", "").partition("Return:")
        horas = sum(int(h) + int(m or 0) / 60 for h, m in _DURACAO.findall(linha.get("Duration", "")))
        resultado.append({
            "preco": round(preco), "moeda": "BRL", "horas": round(horas, 1),
            "ida": _trecho_skiplagged(texto_ida), "volta": _trecho_skiplagged(texto_volta),
            "companhias": sorted({c.strip() for c in linha.get("Airlines", "").split(",") if c.strip()}),
            "link": link.group(1), "fonte": "Skiplagged",
        })
    resultado.sort(key=lambda v: v["preco"])
    return resultado[:VOOS_MOSTRADOS], quando


def calendario_ida(conexao: sqlite3.Connection, origem: str, destino: str, dia: date,
                   buscar=chamar_mcp) -> dict[str, int]:
    """Data (ISO) -> menor preço só de ida, em reais, nas semanas em volta de `dia` (Skiplagged)."""
    argumentos = {"origin": origem, "destination": destino, "departureDate": dia.isoformat(), "currency": "BRL",
                  "sort": "date"}
    resposta, _ = _com_cache(conexao, "skiplagged-calendario:" + json.dumps(argumentos, sort_keys=True),
                             lambda: buscar(URL_SKIPLAGGED, "sk_flex_departure_calendar", argumentos))
    precos = {}
    for linha in tabela_markdown(resposta.get("texto", "")):
        preco, data = valor(linha.get("Price")), linha.get("Departure", "")
        if preco and re.fullmatch(r"\d{4}-\d\d-\d\d", data):
            precos[data] = round(preco)
    return precos


def destinos_baratos(conexao: sqlite3.Connection, origem: str, ida: date, volta: date,
                     buscar=chamar_mcp) -> tuple[list[dict], str]:
    """Para onde é mais barato voar saindo de `origem` nessas datas (Skiplagged, ida e volta)."""
    argumentos = {"from": origem, "depart": ida.isoformat(), "return": volta.isoformat(), "currency": "BRL"}
    resposta, quando = _com_cache(conexao, "skiplagged-destinos:" + json.dumps(argumentos, sort_keys=True),
                                  lambda: buscar(URL_SKIPLAGGED, "sk_destinations_anywhere", argumentos))
    resultado = []
    for linha in tabela_markdown(resposta.get("texto", "")):
        nome = re.match(r"\*\*(.+?)\*\*\s*(?:\((\w{3})\))?", linha.get("Destination", ""))
        preco, link = valor(linha.get("Price")), _LINK.search(linha.get("Booking", ""))
        if not nome or not preco or not link or linha.get("Flight type", "Standard") != "Standard":
            continue
        resultado.append({"destino": nome.group(1), "aeroporto": nome.group(2), "regiao": linha.get("Region"),
                          "preco": round(preco), "link": link.group(1)})
    resultado.sort(key=lambda d: d["preco"])
    return resultado[:DESTINOS_MOSTRADOS], quando


def _trecho(trecho: dict) -> dict:
    return {"saida": trecho.get("departureTime"), "chegada": trecho.get("arrivalTime"),
            "paradas": trecho.get("stops"), "rota": trecho.get("route")}


def _companhias(trechos: list[dict]) -> list[str]:
    return sorted({s.get("carrierName") for t in trechos for s in t.get("segments") or [] if s.get("carrierName")})


def so_ida(conexao: sqlite3.Connection, origem: str, destino: str, dia: date, adultos: int,
           buscar=chamar_mcp) -> tuple[list[dict], str]:
    """Os voos só de ida mais baratos (preço, horas, trecho, companhias, link)."""
    argumentos = {"flyFrom": origem, "flyTo": destino, "departureDate": dia.strftime("%d/%m/%Y"),
                  "adults": adultos, "currency": "BRL", "locale": "pt", "sort": "price"}
    resposta, quando = _com_cache(conexao, "kiwi:" + json.dumps(argumentos, sort_keys=True),
                                  lambda: buscar(URL_KIWI, "search-flight", argumentos))
    resultado = [{"preco": round(valor(item.get("price")) or 0),
                  "horas": round((item.get("totalDurationSeconds") or 0) / 3600, 1),
                  "trecho": _trecho(item.get("outbound") or {}),
                  "companhias": _companhias([item.get("outbound") or {}]), "link": item.get("bookingUrl")}
                 for item in resposta.get("itineraries") or []]
    resultado.sort(key=lambda v: v["preco"])
    return resultado[:COMBINADOS], quando


def ida_mais_barata_no_mes(conexao: sqlite3.Connection, origem: str, destino: str, primeiro: date, ultimo: date,
                           buscar=chamar_mcp) -> int | None:
    """Menor preço só de ida, em reais, saindo entre `primeiro` e `ultimo` (Kiwi, uma consulta com a
    janela de datas): a reserva do calendário do Skiplagged em "Quando ir"."""
    argumentos = {"flyFrom": origem, "flyTo": destino, "departureDate": primeiro.strftime("%d/%m/%Y"),
                  "departureDateTo": ultimo.strftime("%d/%m/%Y"), "adults": 1, "currency": "BRL", "locale": "pt",
                  "sort": "price"}
    resposta, _ = _com_cache(conexao, "kiwi-mes:" + json.dumps(argumentos, sort_keys=True),
                             lambda: buscar(URL_KIWI, "search-flight", argumentos))
    precos = [round(p) for item in resposta.get("itineraries") or [] if (p := valor(item.get("price")))]
    return min(precos) if precos else None


def voos_volta_pela_ultima(conexao: sqlite3.Connection, consulta: dict, buscar=chamar_mcp) -> list[dict]:
    """Ida até a primeira base e volta saindo da última, em duas passagens só de ida. A Kiwi não
    busca ida e volta por cidades diferentes; aqui somam-se as mais baratas de cada trecho."""
    idas, _ = so_ida(conexao, consulta["origem"], consulta["destino"], consulta["ida"], consulta["adultos"], buscar)
    voltas, _ = so_ida(conexao, consulta["destino_volta"], consulta["origem"], consulta["volta"], consulta["adultos"],
                       buscar)
    combinados = [{"preco": i["preco"] + v["preco"], "moeda": "BRL", "horas": round(i["horas"] + v["horas"], 1),
                   "ida": i["trecho"], "volta": v["trecho"],
                   "companhias": sorted(set(i["companhias"]) | set(v["companhias"])),
                   "link": i["link"], "link_volta": v["link"], "volta_por": consulta["volta_por"], "fonte": "Kiwi"}
                  for i in idas for v in voltas]
    combinados.sort(key=lambda v: v["preco"])
    return combinados[:COMBINADOS]


# --- Câmbio e custos do dia a dia --------------------------------------------------

def cambio_para_real(conexao: sqlite3.Connection, moeda: str) -> float:
    """Taxa de referência (Banco Central Europeu, pelo Frankfurter): o que o turista paga é mais."""
    if moeda == "BRL":
        return 1.0
    resposta, _ = _com_cache(conexao, f"cambio:{moeda}",
                             lambda: obter_json(URL_CAMBIO, {"from": moeda, "to": "BRL"}, timeout=30))
    return float(resposta["rates"]["BRL"])


def custo_do_cambio(caminho: Path | None = None) -> dict:
    """Spread e IOF (frações: 0.04 é 4%) de `data/cambio.json`, ou o padrão de `config/cambio.json`."""
    if caminho is None:
        caminho = CAMINHO_CAMBIO if CAMINHO_CAMBIO.exists() else CAMINHO_CAMBIO_PADRAO
    try:
        dados = json.loads(caminho.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        dados = {}
    return {"spread": float(dados.get("spread") or 0), "iof": float(dados.get("iof") or 0), "fonte": dados.get("fonte")}


def taxa_efetiva(conexao: sqlite3.Connection, moeda: str) -> tuple[float, float]:
    """(referência, efetiva): a efetiva soma o spread e o IOF da compra em moeda estrangeira."""
    referencia = cambio_para_real(conexao, moeda)
    if moeda == "BRL":
        return referencia, referencia
    custo = custo_do_cambio()
    return referencia, referencia * (1 + custo["spread"]) * (1 + custo["iof"])


def custos_locais(conexao: sqlite3.Connection, config_pais: dict, dias: int, tipos_no_roteiro: list[str | None]) -> dict:
    """Comida, transporte e ingressos estimados (faixa), já em reais pela taxa efetiva."""
    custos = config_pais.get("custos")
    if not custos:
        return {}
    referencia, taxa = taxa_efetiva(conexao, custos["moeda"])
    comida = [v * dias * taxa for v in custos["comida_dia"]]
    transporte = [v * dias * taxa for v in custos["transporte_dia"]]
    ingressos = sum(custos["ingressos"].get(t or "", 0) for t in tipos_no_roteiro) * taxa
    cambio = {**custo_do_cambio(), "referencia": referencia, "efetiva": taxa} if custos["moeda"] != "BRL" else None
    return {
        "comida": [round(v) for v in comida], "transporte": [round(v) for v in transporte],
        "ingressos": [round(ingressos * 0.8), round(ingressos * 1.2)], "taxa": taxa, "moeda": custos["moeda"],
        "fonte": custos.get("fonte"), "cambio": cambio,
    }


# --- Sem datas: previsão por mês --------------------------------------------------

def tendencia_hotel(conexao: sqlite3.Connection, cidade: str, primeiro: str, ultimo: str,
                    buscar=chamar_mcp) -> dict[str, list[int]]:
    """Mês ('AAAA-MM') -> diária média prevista pela Trivago na cidade, em reais: [da categoria
    mais barata, da mais cara]. Previsão, não oferta: serve para comparar meses e estimar sem datas.
    Vai pelo nome: por coordenada, a Trivago escolhe um bairro (Shibuya) que vem sem preço."""
    argumentos = {"query": cidade, "start_month": primeiro, "end_month": ultimo,
                  "country": "BR", "currency": "BRL", "language": "PT_BR"}
    resposta, _ = _com_cache(conexao, "trivago-tendencia:" + json.dumps(argumentos, sort_keys=True),
                             lambda: buscar(URL_TRIVAGO, "trivago-destination-price-trends", argumentos))
    meses = {}
    for destino in (resposta.get("destinations") or [])[:1]:
        for mes in destino.get("monthly_prices") or []:
            medias = [valor(p.get("average_price")) for p in mes.get("star_rating_prices") or []]
            medias = [m for m in medias if m]
            if medias and mes.get("month"):
                meses[mes["month"]] = [round(min(medias)), round(max(medias))]
    return meses


def precos_por_mes(conexao: sqlite3.Connection, viagem_id: int, config_pais: dict, ano: int, meses_voo: list[int],
                   hoje: date | None = None, buscar=chamar_mcp) -> dict:
    """Para "Quando ir": a diária média prevista na cidade base em cada mês do ano da viagem que
    ainda não passou (Trivago, uma consulta) e a ida mais barata nos meses pedidos (calendário do
    Skiplagged em volta do dia 15, só os dias daquele mês; se ele falha ou vem vazio, a Kiwi com a
    janela do mês inteiro). Fonte que falha vira `erros`."""
    hoje = hoje or date.today()
    regiao = recomendacao.regiao_da_viagem(conexao, viagem_id)
    saida = {"hotel": {}, "ida": {}, "erros": {}, "cidade": regiao["base_nome"]}
    if not regiao["bases"]:
        return saida
    primeiro = max(date(ano, 1, 1), hoje.replace(day=1))
    if primeiro.year == ano:
        try:
            saida["hotel"] = {mes: faixa[0] for mes, faixa in tendencia_hotel(
                conexao, regiao["base_nome"], f"{primeiro:%Y-%m}", f"{ano}-12", buscar).items()}
        except Exception as erro:  # noqa: BLE001
            saida["erros"]["hotel"] = f"Previsão da Trivago indisponível agora ({type(erro).__name__})."
    for mes in sorted(set(meses_voo)):
        dia = date(ano, mes, 15)
        consulta = consulta_do_voo(conexao, viagem_id, config_pais, dia)
        if dia < hoje or consulta is None:
            continue
        try:
            precos = [p for d, p in calendario_ida(conexao, consulta["origem"], consulta["destino"], dia, buscar).items()
                      if d[:7] == f"{dia:%Y-%m}"]
        except Exception:  # noqa: BLE001
            log.warning("Calendário do Skiplagged falhou para %s; tentando a Kiwi", f"{dia:%Y-%m}", exc_info=True)
            precos = []
        if not precos:
            primeiro_dia = max(dia.replace(day=1), hoje)
            ultimo_dia = (dia.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)
            try:
                menor = ida_mais_barata_no_mes(conexao, consulta["origem"], consulta["destino"], primeiro_dia,
                                               ultimo_dia, buscar)
            except Exception as erro:  # noqa: BLE001
                saida["erros"]["ida"] = f"Skiplagged e Kiwi indisponíveis agora ({type(erro).__name__})."
                continue
            precos = [menor] if menor else []
        if precos:
            saida["ida"][f"{dia:%Y-%m}"] = min(precos)
    return saida


def _noites_por_base(bases: list[dict], dias: int) -> list[int]:
    """Noites em cada base: os dias dela, menos a última noite da viagem (a da partida)."""
    noites = [b["dias"] for b in bases]
    if noites:
        noites[-1] = max(dias - 1 - sum(noites[:-1]), 0)
    return noites


def estimar_sem_datas(conexao: sqlite3.Connection, viagem_id: int, config_pais: dict, inicio: date,
                      tipos_no_roteiro: list[str | None], buscar=chamar_mcp) -> tuple[dict, dict, dict]:
    """Orçamento em faixa antes de marcar as datas, para a chegada sugerida: diária média prevista
    pela Trivago no mês e passagem pelo calendário do Skiplagged (a ida e a volta só de ida mais
    baratas na semana antes e depois, até a mediana). Devolve (orçamento, erros, custos locais)."""
    regiao = recomendacao.regiao_da_viagem(conexao, viagem_id)
    viagem = dados_da_viagem(conexao, viagem_id)
    dias = viagem["dias"] or recomendacao.DIAS_PADRAO
    partes, erros = {}, {}
    mes = inicio.strftime("%Y-%m")
    try:
        hospedagem = [0, 0]
        for base, noites in zip(regiao["bases"], _noites_por_base(regiao["bases"], dias)):
            diaria = tendencia_hotel(conexao, base["nome"], mes, mes, buscar).get(mes)
            if diaria and noites:
                hospedagem = [hospedagem[0] + diaria[0] * noites, hospedagem[1] + diaria[1] * noites]
        if hospedagem[1]:
            partes["hospedagem"] = hospedagem
    except Exception as erro:  # noqa: BLE001  (sem previsão de hotel, o resto continua)
        erros["hoteis"] = f"Previsão da Trivago indisponível agora ({type(erro).__name__})."
    consulta = consulta_do_voo(conexao, viagem_id, config_pais, inicio)
    if consulta:
        try:
            faixas = []
            for origem, destino, dia in ((consulta["origem"], consulta["destino"], consulta["ida"]),
                                         (consulta["destino"], consulta["origem"], consulta["volta"])):
                precos = [p for d, p in calendario_ida(conexao, origem, destino, dia, buscar).items()
                          if abs((date.fromisoformat(d) - dia).days) <= JANELA_CALENDARIO_DIAS]
                if precos:
                    faixas.append([min(precos), round(median(precos))])
            if len(faixas) == 2:
                partes["passagem"] = [faixas[0][0] + faixas[1][0], faixas[0][1] + faixas[1][1]]
        except Exception as erro:  # noqa: BLE001
            erros["voos"] = f"Calendário do Skiplagged indisponível agora ({type(erro).__name__})."
    try:
        locais = custos_locais(conexao, config_pais, dias, tipos_no_roteiro)
        trechos = entre_bases(conexao, config_pais, regiao["bases"])
    except Exception as erro:  # noqa: BLE001
        locais, trechos, erros["cambio"] = {}, [], f"Câmbio indisponível agora ({type(erro).__name__})."
    if trechos:
        partes["entre_bases"] = trechos
    for chave in ("comida", "transporte", "ingressos"):
        if locais.get(chave):
            partes[chave] = locais[chave]
    total = [sum(v[0] for v in partes.values()), sum(v[1] for v in partes.values())]
    return {"partes": partes, "total": total, "estimativa": True, "mes": mes}, erros, locais


# --- Tudo junto ------------------------------------------------------------------

def dados_da_viagem(conexao: sqlite3.Connection, viagem_id: int) -> dict:
    with banco.trava:
        return dict(conexao.execute(
            "SELECT dias, viajantes, inicio, origem, hospedagem, voo, alerta_preco FROM viagem WHERE id = ?",
            (viagem_id,)).fetchone())


def ponto_da_hospedagem(dias_roteiro: list[dict], base: dict) -> tuple[float, float, str]:
    """Onde ficar: o centro dos lugares dos dias na cidade (onde a viagem passa mais tempo)."""
    pontos = [(i["latitude"], i["longitude"]) for d in dias_roteiro if d["tipo"] in ("cidade", "troca")
              for i in d.get("itens", []) if i.get("latitude") is not None]
    if pontos:
        return (sum(p[0] for p in pontos) / len(pontos), sum(p[1] for p in pontos) / len(pontos),
                "no meio dos lugares dos dias na cidade")
    return base["lat"], base["lon"], f"no centro de {base['nome']}"


def entre_bases(conexao: sqlite3.Connection, config_pais: dict, bases: list[dict],
                voltar_a_primeira: bool = True) -> list[int]:
    """Faixa, em reais, do transporte entre as bases (e de volta à primeira, de onde sai o voo,
    a menos que a volta saia da última), pelo custo por quilômetro do país (`custos.entre_bases_km`)."""
    por_km = (config_pais.get("custos") or {}).get("entre_bases_km")
    if not por_km or len(bases) < 2:
        return []
    pernas = list(zip(bases, bases[1:] + (bases[:1] if voltar_a_primeira else [])))
    km = sum(distancia_km(a["lat"], a["lon"], b["lat"], b["lon"]) for a, b in pernas)
    _, taxa = taxa_efetiva(conexao, config_pais["custos"]["moeda"])
    return [round(km * por_km[0] * taxa), round(km * por_km[1] * taxa)]


def passe_de_trem(conexao: sqlite3.Connection, config_pais: dict, bases: list[dict], dias_roteiro: list[dict],
                  voltar_a_primeira: bool = True) -> dict | None:
    """Trens longos do roteiro (trocas de base, volta à primeira e bate-voltas, ida e volta) pelo custo
    por km do país, e o passe (`passe_trem`) quando ele sai mais barato que o mínimo disso. O passe
    é o menor que cobre do primeiro ao último dia com trem longo. None sem custo por km ou sem trem longo."""
    por_km = (config_pais.get("custos") or {}).get("entre_bases_km")
    if not por_km:
        return None
    km, dias_com_trem = 0.0, []
    if len(bases) >= 2:
        pernas = list(zip(bases, bases[1:] + (bases[:1] if voltar_a_primeira else [])))
        km += sum(distancia_km(a["lat"], a["lon"], b["lat"], b["lon"]) for a, b in pernas)
        dias_com_trem += [d["numero"] for d in dias_roteiro if d["tipo"] == "troca"]
        if voltar_a_primeira and dias_roteiro:
            dias_com_trem.append(dias_roteiro[-1]["numero"])
    for dia in dias_roteiro:
        destino = next((i for i in dia.get("itens", []) if i.get("latitude") is not None), None)
        if dia["tipo"] == "bate-volta" and destino and bases:
            base = bases[min(dia.get("base_indice", 0), len(bases) - 1)]
            km += 2 * distancia_km(base["lat"], base["lon"], destino["latitude"], destino["longitude"])
            dias_com_trem.append(dia["numero"])
    if not km:
        return None
    _, taxa = taxa_efetiva(conexao, config_pais["custos"]["moeda"])
    avulso = [round(km * por_km[0] * taxa), round(km * por_km[1] * taxa)]
    saida = {"avulso": avulso, "km": round(km), "passe": None}
    passe = config_pais.get("passe_trem")
    if passe and dias_com_trem:
        dias = max(dias_com_trem) - min(dias_com_trem) + 1
        opcoes = sorted((int(d), p) for d, p in passe["precos"].items() if int(d) >= dias)
        if opcoes:
            duracao, preco_local = opcoes[0]
            preco = round(preco_local * taxa)
            if preco < avulso[0]:
                saida["passe"] = {"nome": f"{passe['nome']} de {duracao} dias", "preco": preco, "dias": duracao}
    return saida


def orcamento(voos_lista: list[dict], hospedagens: list[tuple[list[dict], dict | None]], locais: dict,
              voo_escolhido: dict | None, trechos: list[int] | None = None, trem: dict | None = None) -> dict:
    """Faixa (mínimo, máximo) de cada parte e do total, em reais. `hospedagens`: de cada base,
    as opções de hotel e o escolhido."""
    partes = {}
    if voo_escolhido:
        partes["passagem"] = [voo_escolhido["preco"]] * 2
    elif voos_lista:
        precos = [v["preco"] for v in voos_lista]
        partes["passagem"] = [min(precos), max(precos)]
    hospedagem = [0, 0]
    for lista, escolhido in hospedagens:
        if escolhido:
            faixa = [escolhido["total"]] * 2
        elif lista:
            totais = [h["total"] for h in lista]
            faixa = [min(totais), round(median(totais))]
        else:
            continue
        hospedagem = [hospedagem[0] + faixa[0], hospedagem[1] + faixa[1]]
    if hospedagem[1]:
        partes["hospedagem"] = hospedagem
    passe = (trem or {}).get("passe")
    if passe:
        partes["passe_trem"] = [passe["preco"]] * 2
    elif trem:
        partes["trens"] = trem["avulso"]
    elif trechos:
        partes["entre_bases"] = trechos
    for chave in ("comida", "transporte", "ingressos"):
        if locais.get(chave):
            partes[chave] = locais[chave]
    total = [sum(v[0] for v in partes.values()), sum(v[1] for v in partes.values())]
    return {"partes": partes, "total": total, "passe": passe, "trens_avulso": (trem or {}).get("avulso")}


def consulta_do_voo(conexao: sqlite3.Connection, viagem_id: int, config_pais: dict,
                    inicio: date | None = None) -> dict | None:
    """Origem, destino, ida, volta e viajantes da passagem da viagem; None sem datas ou destino.
    `inicio`: a chegada a usar quando a viagem ainda não tem data (a sugerida)."""
    regiao = recomendacao.regiao_da_viagem(conexao, viagem_id)
    viagem = dados_da_viagem(conexao, viagem_id)
    if not (viagem["inicio"] or inicio) or regiao["base_lat"] is None:
        return None
    chegada = date.fromisoformat(viagem["inicio"]) if viagem["inicio"] else inicio
    partida = chegada + timedelta(days=max((viagem["dias"] or recomendacao.DIAS_PADRAO) - 1, 1))
    aeroportos = config_pais.get("aeroportos", {})
    destino = aeroportos.get(regiao["cidade_base"], regiao["base_nome"])
    ultima = regiao["bases"][-1] if len(regiao["bases"]) > 1 else None
    destino_volta = aeroportos.get(ultima["cidade"], ultima["nome"]) if ultima else None
    return {
        "origem": viagem["origem"] or config_pais.get("origem_padrao", "São Paulo"),
        "destino": destino,
        # Com a última base em outra cidade de aeroporto, compara também voltar por ela.
        "destino_volta": destino_volta if destino_volta and destino_volta != destino else None,
        "volta_por": ultima["nome"] if ultima else None,
        # O voo sai um dia antes: viagem longa chega no dia seguinte.
        "ida": chegada - timedelta(days=config_pais.get("dias_de_voo_antes", 0)), "volta": partida,
        "adultos": viagem["viajantes"] or 1,
    }


# --- Histórico do preço da passagem (alerta de queda) ------------------------------------

def registrar_preco(conexao: sqlite3.Connection, viagem_id: int, consulta: dict, voos_lista: list[dict],
                    hoje: date | None = None) -> None:
    """Guarda o menor preço de hoje para a consulta (origem, destino e datas)."""
    if not voos_lista:
        return
    melhor = min(voos_lista, key=lambda v: v["preco"])
    assinatura = f"{consulta['origem']}>{consulta['destino']} {consulta['ida']} {consulta['volta']} x{consulta['adultos']}"
    with banco.trava:
        conexao.execute(
            "INSERT INTO preco_voo (viagem_id, dia, consulta, preco, link) VALUES (?, ?, ?, ?, ?) "
            "ON CONFLICT(viagem_id, dia) DO UPDATE SET consulta = excluded.consulta, "
            "preco = CASE WHEN preco_voo.consulta = excluded.consulta THEN MIN(preco_voo.preco, excluded.preco) "
            "ELSE excluded.preco END, link = excluded.link",
            ((viagem_id, (hoje or date.today()).isoformat(), assinatura, melhor["preco"], melhor.get("link"))))
        conexao.commit()


def historico_precos(conexao: sqlite3.Connection, viagem_id: int) -> list[dict]:
    """Menor preço por dia, só da consulta mais recente (preço de outras datas não se compara)."""
    with banco.trava:
        linhas = [dict(l) for l in conexao.execute(
            "SELECT dia, consulta, preco, link FROM preco_voo WHERE viagem_id = ? ORDER BY dia", (viagem_id,))]
    if not linhas:
        return []
    atual = linhas[-1]["consulta"]
    return [{"dia": l["dia"], "preco": l["preco"], "link": l["link"]} for l in linhas if l["consulta"] == atual]


def _dia_mes(iso: str) -> str:
    return f"{iso[8:10]}/{iso[5:7]}"


def conferir_escolhido(bloco: dict) -> tuple[dict | None, str | None]:
    """O hotel escolhido com o preço das datas de agora, quando ele ainda está entre as
    opções; fora delas, o escolhido como foi guardado e um aviso curto."""
    escolhido = bloco["escolhido"]
    if not escolhido or not bloco["hoteis"]:
        return escolhido, None
    atual = next((h for h in bloco["hoteis"] if h["id"] == escolhido.get("id")), None)
    if atual:
        return atual, None
    if escolhido.get("chegada") and (escolhido["chegada"], escolhido.get("saida")) != (bloco["chegada"], bloco["saida"]):
        return escolhido, (f"Preço de {_dia_mes(escolhido['chegada'])} a {_dia_mes(escolhido['saida'])}; "
                           "as datas mudaram.")
    return escolhido, "Não aparece mais entre as opções."


def montar(conexao: sqlite3.Connection, viagem_id: int, config_pais: dict, dias_roteiro: list[dict],
           tipos_no_roteiro: list[str | None], buscar=chamar_mcp, inicio_sugerido: date | None = None) -> dict:
    regiao = recomendacao.regiao_da_viagem(conexao, viagem_id)
    viagem = dados_da_viagem(conexao, viagem_id)
    numero_dias = viagem["dias"] or recomendacao.DIAS_PADRAO
    with banco.trava:
        extras = {l["ordem"]: l["hospedagem"] for l in conexao.execute(
            "SELECT ordem, hospedagem FROM viagem_base WHERE viagem_id = ?", (viagem_id,))}
    hoteis_escolhidos = [json.loads(texto) if texto else None
                         for texto in [viagem["hospedagem"]] + [extras.get(o) for o in sorted(extras)]]
    escolhidos = {"hotel": hoteis_escolhidos[0], "voo": json.loads(viagem["voo"]) if viagem["voo"] else None}
    saida = {"inicio": viagem["inicio"], "origem": viagem["origem"] or config_pais.get("origem_padrao", "São Paulo"),
             "dias": numero_dias, "viajantes": viagem["viajantes"] or 1, "escolhidos": escolhidos,
             "hoteis": [], "voos": [], "bases": [], "erros": {}, "consultas": {},
             "precos": {"alerta": bool(viagem["alerta_preco"]), "historico": historico_precos(conexao, viagem_id)}}
    consulta = consulta_do_voo(conexao, viagem_id, config_pais)
    if consulta is None:
        saida["falta"] = "datas" if not viagem["inicio"] else "destino"
        if saida["falta"] == "datas" and inicio_sugerido and recomendacao.regiao_da_viagem(conexao, viagem_id)["bases"]:
            saida["orcamento"], saida["erros"], saida["custos_locais"] = estimar_sem_datas(
                conexao, viagem_id, config_pais, inicio_sugerido, tipos_no_roteiro, buscar)
        return saida
    chegada = date.fromisoformat(viagem["inicio"])
    partida = consulta["volta"]
    saida.update({"fim": partida.isoformat(), "noites": (partida - chegada).days})

    # Um hotel por base: entra no primeiro dia dela e sai no primeiro dia da seguinte (ou na partida).
    bases = regiao["bases"]
    primeiro, proximo = {}, 1
    for indice, base in enumerate(bases):
        if proximo <= numero_dias:
            primeiro[indice] = proximo
        proximo += base["dias"]
    for indice, base in enumerate(bases):
        if indice not in primeiro:
            continue
        entrada = chegada + timedelta(days=primeiro[indice] - 1)
        saida_hotel = (chegada + timedelta(days=primeiro[indice + 1] - 1)) if indice + 1 in primeiro else partida
        if saida_hotel <= entrada:
            saida_hotel = entrada + timedelta(days=1)
        do_trecho = [d for d in dias_roteiro if d.get("base_indice", 0) == indice]
        latitude, longitude, onde = ponto_da_hospedagem(do_trecho, base)
        bloco = {"indice": indice, "nome": base["nome"], "chegada": entrada.isoformat(), "saida": saida_hotel.isoformat(),
                 "noites": (saida_hotel - entrada).days, "hoteis": [],
                 "escolhido": hoteis_escolhidos[indice] if indice < len(hoteis_escolhidos) else None,
                 "ponto": {"latitude": latitude, "longitude": longitude, "descricao": onde}}
        try:
            bloco["hoteis"], saida["consultas"]["hoteis"] = hoteis(conexao, latitude, longitude, entrada, saida_hotel,
                                                                   saida["viajantes"], buscar)
        except Exception as erro:  # noqa: BLE001  (sem hotel, o resto do orçamento continua)
            saida["erros"]["hoteis"] = f"Trivago indisponível agora ({type(erro).__name__})."
        bloco["escolhido"], bloco["aviso_escolhido"] = conferir_escolhido(bloco)
        saida["bases"].append(bloco)
    if saida["bases"]:
        saida["hoteis"], saida["ponto"] = saida["bases"][0]["hoteis"], saida["bases"][0]["ponto"]
    try:
        saida["voos"], saida["consultas"]["voos"] = voos(conexao, consulta["origem"], consulta["destino"],
                                                         consulta["ida"], consulta["volta"], consulta["adultos"], buscar)
    except Exception as erro:  # noqa: BLE001
        saida["erros"]["voos"] = f"Kiwi indisponível agora ({type(erro).__name__})."
    if not saida["voos"]:       # Kiwi fora do ar ou sem opção: o Skiplagged é a reserva
        try:
            saida["voos"], saida["consultas"]["voos"] = voos_skiplagged(
                conexao, consulta["origem"], consulta["destino"], consulta["ida"], consulta["volta"],
                consulta["adultos"], buscar)
            if saida["voos"]:
                saida["erros"].pop("voos", None)
        except Exception as erro:  # noqa: BLE001
            saida["erros"]["voos"] = f"Kiwi e Skiplagged indisponíveis agora ({type(erro).__name__})."
    if saida["voos"]:
        registrar_preco(conexao, viagem_id, consulta, saida["voos"])
        saida["precos"]["historico"] = historico_precos(conexao, viagem_id)
    if consulta["destino_volta"]:
        try:
            saida["voos"] = sorted(saida["voos"] + voos_volta_pela_ultima(conexao, consulta, buscar),
                                   key=lambda v: v["preco"])
        except Exception as erro:  # noqa: BLE001  (as de ida e volta continuam valendo)
            saida["erros"]["volta_pela_ultima"] = f"Volta por {consulta['volta_por']} indisponível ({type(erro).__name__})."
    try:
        locais = custos_locais(conexao, config_pais, numero_dias, tipos_no_roteiro)
        trem = passe_de_trem(conexao, config_pais, bases, dias_roteiro,
                             voltar_a_primeira=not (escolhidos["voo"] or {}).get("volta_por"))
    except Exception as erro:  # noqa: BLE001
        locais, trem, saida["erros"]["cambio"] = {}, None, f"Câmbio indisponível agora ({type(erro).__name__})."
    saida["custos_locais"] = locais
    saida["orcamento"] = orcamento(saida["voos"], [(b["hoteis"], b["escolhido"]) for b in saida["bases"]], locais,
                                   escolhidos["voo"], trem=trem)
    return saida

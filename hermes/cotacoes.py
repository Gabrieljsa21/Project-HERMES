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
import re
import sqlite3
from datetime import date, datetime, timedelta
from statistics import median

from hermes import banco, recomendacao
from hermes.provedores.http import obter_json

URL_TRIVAGO = "https://mcp.trivago.com/mcp"
URL_KIWI = "https://mcp.kiwi.com"
URL_CAMBIO = "https://api.frankfurter.app/latest"
VALIDADE_HORAS = 12
HOTEIS_MOSTRADOS = 8
VOOS_MOSTRADOS = 5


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
    return json.loads(texto[texto.find("{"):texto.rfind("}") + 1])


def chamar_mcp(url: str, ferramenta: str, argumentos: dict) -> dict:
    return asyncio.run(_chamar_async(url, ferramenta, argumentos))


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
        companhias = sorted({s.get("carrierName") for t in trechos for s in t.get("segments") or [] if s.get("carrierName")})
        resultado.append({
            "preco": round(valor(item.get("price")) or 0), "moeda": resposta.get("currency", "BRL"),
            "horas": round((item.get("totalDurationSeconds") or 0) / 3600, 1),
            "ida": {"saida": trechos[0].get("departureTime"), "chegada": trechos[0].get("arrivalTime"),
                    "paradas": trechos[0].get("stops"), "rota": trechos[0].get("route")},
            "volta": {"saida": trechos[1].get("departureTime"), "chegada": trechos[1].get("arrivalTime"),
                      "paradas": trechos[1].get("stops"), "rota": trechos[1].get("route")},
            "companhias": companhias, "link": item.get("bookingUrl"),
        })
    resultado.sort(key=lambda v: v["preco"])
    return resultado[:VOOS_MOSTRADOS], quando


# --- Câmbio e custos do dia a dia --------------------------------------------------

def cambio_para_real(conexao: sqlite3.Connection, moeda: str) -> float:
    if moeda == "BRL":
        return 1.0
    resposta, _ = _com_cache(conexao, f"cambio:{moeda}",
                             lambda: obter_json(URL_CAMBIO, {"from": moeda, "to": "BRL"}, timeout=30))
    return float(resposta["rates"]["BRL"])


def custos_locais(conexao: sqlite3.Connection, config_pais: dict, dias: int, tipos_no_roteiro: list[str | None]) -> dict:
    """Comida, transporte e ingressos estimados (faixa), já em reais."""
    custos = config_pais.get("custos")
    if not custos:
        return {}
    taxa = cambio_para_real(conexao, custos["moeda"])
    comida = [v * dias * taxa for v in custos["comida_dia"]]
    transporte = [v * dias * taxa for v in custos["transporte_dia"]]
    ingressos = sum(custos["ingressos"].get(t or "", 0) for t in tipos_no_roteiro) * taxa
    return {
        "comida": [round(v) for v in comida], "transporte": [round(v) for v in transporte],
        "ingressos": [round(ingressos * 0.8), round(ingressos * 1.2)], "taxa": taxa, "moeda": custos["moeda"],
        "fonte": custos.get("fonte"),
    }


# --- Tudo junto ------------------------------------------------------------------

def dados_da_viagem(conexao: sqlite3.Connection, viagem_id: int) -> dict:
    with banco.trava:
        return dict(conexao.execute(
            "SELECT dias, viajantes, inicio, origem, hospedagem, voo FROM viagem WHERE id = ?", (viagem_id,)).fetchone())


def ponto_da_hospedagem(dias_roteiro: list[dict], regiao: dict) -> tuple[float, float, str]:
    """Onde ficar: o centro dos lugares dos dias na cidade (onde a viagem passa mais tempo)."""
    pontos = [(i["latitude"], i["longitude"]) for d in dias_roteiro if d["tipo"] == "cidade"
              for i in d.get("itens", []) if i.get("latitude") is not None]
    if pontos:
        return (sum(p[0] for p in pontos) / len(pontos), sum(p[1] for p in pontos) / len(pontos),
                "no meio dos lugares dos dias na cidade")
    return regiao["base_lat"], regiao["base_lon"], f"no centro de {regiao['base_nome']}"


def orcamento(voos_lista: list[dict], hoteis_lista: list[dict], locais: dict, escolhidos: dict) -> dict:
    """Faixa (mínimo, máximo) de cada parte e do total, em reais."""
    partes = {}
    if escolhidos.get("voo"):
        partes["passagem"] = [escolhidos["voo"]["preco"]] * 2
    elif voos_lista:
        precos = [v["preco"] for v in voos_lista]
        partes["passagem"] = [min(precos), max(precos)]
    if escolhidos.get("hotel"):
        partes["hospedagem"] = [escolhidos["hotel"]["total"]] * 2
    elif hoteis_lista:
        totais = [h["total"] for h in hoteis_lista]
        partes["hospedagem"] = [min(totais), round(median(totais))]
    for chave in ("comida", "transporte", "ingressos"):
        if locais.get(chave):
            partes[chave] = locais[chave]
    total = [sum(v[0] for v in partes.values()), sum(v[1] for v in partes.values())]
    return {"partes": partes, "total": total}


def montar(conexao: sqlite3.Connection, viagem_id: int, config_pais: dict, dias_roteiro: list[dict],
           tipos_no_roteiro: list[str | None], buscar=chamar_mcp) -> dict:
    regiao = recomendacao.regiao_da_viagem(conexao, viagem_id)
    viagem = dados_da_viagem(conexao, viagem_id)
    numero_dias = viagem["dias"] or 7
    escolhidos = {"hotel": json.loads(viagem["hospedagem"]) if viagem["hospedagem"] else None,
                  "voo": json.loads(viagem["voo"]) if viagem["voo"] else None}
    saida = {"inicio": viagem["inicio"], "origem": viagem["origem"] or config_pais.get("origem_padrao", "São Paulo"),
             "dias": numero_dias, "viajantes": viagem["viajantes"] or 1, "escolhidos": escolhidos,
             "hoteis": [], "voos": [], "erros": {}, "consultas": {}}
    if not viagem["inicio"] or regiao["base_lat"] is None:
        saida["falta"] = "datas" if not viagem["inicio"] else "destino"
        return saida
    chegada = date.fromisoformat(viagem["inicio"])
    partida = chegada + timedelta(days=max(numero_dias - 1, 1))
    saida.update({"fim": partida.isoformat(), "noites": (partida - chegada).days})
    latitude, longitude, onde = ponto_da_hospedagem(dias_roteiro, regiao)
    saida["ponto"] = {"latitude": latitude, "longitude": longitude, "descricao": onde}
    try:
        saida["hoteis"], saida["consultas"]["hoteis"] = hoteis(conexao, latitude, longitude, chegada, partida,
                                                               saida["viajantes"], buscar)
    except Exception as erro:  # noqa: BLE001  (sem hotel, o resto do orçamento continua)
        saida["erros"]["hoteis"] = f"Trivago indisponível agora ({type(erro).__name__})."
    destino = config_pais.get("aeroportos", {}).get(regiao["cidade_base"], regiao["base_nome"])
    try:
        # O voo sai um dia antes: viagem longa chega no dia seguinte.
        ida = chegada - timedelta(days=config_pais.get("dias_de_voo_antes", 0))
        saida["voos"], saida["consultas"]["voos"] = voos(conexao, saida["origem"], destino, ida, partida,
                                                         saida["viajantes"], buscar)
    except Exception as erro:  # noqa: BLE001
        saida["erros"]["voos"] = f"Kiwi indisponível agora ({type(erro).__name__})."
    try:
        locais = custos_locais(conexao, config_pais, numero_dias, tipos_no_roteiro)
    except Exception as erro:  # noqa: BLE001
        locais, saida["erros"]["cambio"] = {}, f"Câmbio indisponível agora ({type(erro).__name__})."
    saida["custos_locais"] = locais
    saida["orcamento"] = orcamento(saida["voos"], saida["hoteis"], locais, escolhidos)
    return saida

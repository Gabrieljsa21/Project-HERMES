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
from hermes.catalogo import distancia_km
from hermes.provedores.http import obter_json

URL_TRIVAGO = "https://mcp.trivago.com/mcp"
URL_KIWI = "https://mcp.kiwi.com"
URL_CAMBIO = "https://api.frankfurter.app/latest"
VALIDADE_HORAS = 12
HOTEIS_MOSTRADOS = 8
VOOS_MOSTRADOS = 5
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
    return resultado[:VOOS_MOSTRADOS], quando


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


def voos_volta_pela_ultima(conexao: sqlite3.Connection, consulta: dict, buscar=chamar_mcp) -> list[dict]:
    """Ida até a primeira base e volta saindo da última, em duas passagens só de ida. A Kiwi não
    busca ida e volta por cidades diferentes; aqui somam-se as mais baratas de cada trecho."""
    idas, _ = so_ida(conexao, consulta["origem"], consulta["destino"], consulta["ida"], consulta["adultos"], buscar)
    voltas, _ = so_ida(conexao, consulta["destino_volta"], consulta["origem"], consulta["volta"], consulta["adultos"],
                       buscar)
    combinados = [{"preco": i["preco"] + v["preco"], "moeda": "BRL", "horas": round(i["horas"] + v["horas"], 1),
                   "ida": i["trecho"], "volta": v["trecho"],
                   "companhias": sorted(set(i["companhias"]) | set(v["companhias"])),
                   "link": i["link"], "link_volta": v["link"], "volta_por": consulta["volta_por"]}
                  for i in idas for v in voltas]
    combinados.sort(key=lambda v: v["preco"])
    return combinados[:COMBINADOS]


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
    taxa = cambio_para_real(conexao, config_pais["custos"]["moeda"])
    return [round(km * por_km[0] * taxa), round(km * por_km[1] * taxa)]


def orcamento(voos_lista: list[dict], hospedagens: list[tuple[list[dict], dict | None]], locais: dict,
              voo_escolhido: dict | None, trechos: list[int] | None = None) -> dict:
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
    if trechos:
        partes["entre_bases"] = trechos
    for chave in ("comida", "transporte", "ingressos"):
        if locais.get(chave):
            partes[chave] = locais[chave]
    total = [sum(v[0] for v in partes.values()), sum(v[1] for v in partes.values())]
    return {"partes": partes, "total": total}


def consulta_do_voo(conexao: sqlite3.Connection, viagem_id: int, config_pais: dict) -> dict | None:
    """Origem, destino, ida, volta e viajantes da passagem da viagem; None sem datas ou destino."""
    regiao = recomendacao.regiao_da_viagem(conexao, viagem_id)
    viagem = dados_da_viagem(conexao, viagem_id)
    if not viagem["inicio"] or regiao["base_lat"] is None:
        return None
    chegada = date.fromisoformat(viagem["inicio"])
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
           tipos_no_roteiro: list[str | None], buscar=chamar_mcp) -> dict:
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
        registrar_preco(conexao, viagem_id, consulta, saida["voos"])
        saida["precos"]["historico"] = historico_precos(conexao, viagem_id)
    except Exception as erro:  # noqa: BLE001
        saida["erros"]["voos"] = f"Kiwi indisponível agora ({type(erro).__name__})."
    if consulta["destino_volta"]:
        try:
            saida["voos"] = sorted(saida["voos"] + voos_volta_pela_ultima(conexao, consulta, buscar),
                                   key=lambda v: v["preco"])
        except Exception as erro:  # noqa: BLE001  (as de ida e volta continuam valendo)
            saida["erros"]["volta_pela_ultima"] = f"Volta por {consulta['volta_por']} indisponível ({type(erro).__name__})."
    try:
        locais = custos_locais(conexao, config_pais, numero_dias, tipos_no_roteiro)
        trechos = entre_bases(conexao, config_pais, bases,
                              voltar_a_primeira=not (escolhidos["voo"] or {}).get("volta_por"))
    except Exception as erro:  # noqa: BLE001
        locais, trechos, saida["erros"]["cambio"] = {}, [], f"Câmbio indisponível agora ({type(erro).__name__})."
    saida["custos_locais"] = locais
    saida["orcamento"] = orcamento(saida["voos"], [(b["hoteis"], b["escolhido"]) for b in saida["bases"]], locais,
                                   escolhidos["voo"], trechos)
    return saida

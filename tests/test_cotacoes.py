import json
from datetime import date

from hermes import cotacoes
from hermes import recomendacao as rec

HOTEL = {"accommodation_id": "1", "accommodation_name": "Hotel Teste", "hotel_rating": 4, "review_rating": "8.5",
         "review_count": "1.200", "distance": "0,5 km do centro", "main_image": "https://img", "top_amenities": "Wi-Fi",
         "deals": [{"advertiser": "Booking", "price_per_night": "R$ 400", "price_per_stay": "R$ 2.400", "currency": "BRL",
                    "deal_url": "https://trivago/1", "price_attributes": [{"id": "freeCancellation"}]},
                   {"advertiser": "Expedia", "price_per_stay": "R$ 2.600", "currency": "BRL", "deal_url": "x"}]}
BARATO = {**HOTEL, "accommodation_id": "2", "accommodation_name": "Hostel", "review_rating": "6.0",
          "review_count": "30", "deals": [{"advertiser": "Hostelworld", "price_per_stay": "R$ 600", "deal_url": "y"}]}
VOO = {"price": 9500, "totalDurationSeconds": 180000, "bookingUrl": "https://kiwi/1",
       "outbound": {"departureTime": "2027-07-18T10:00", "stops": 1, "route": ["GRU", "DOH", "HND"],
                    "segments": [{"carrierName": "Qatar Airways"}]},
       "inbound": {"departureTime": "2027-07-25T10:00", "stops": 1, "route": ["HND", "DOH", "GRU"], "segments": []}}


def falso(url, ferramenta, argumentos):
    if "trivago" in url:
        return {"system_message": "ignorar", "output": json.dumps([BARATO, HOTEL])}
    return {"currency": "BRL", "itineraries": [VOO, {**VOO, "price": 12000}]}


def test_valor_entende_formatos():
    assert cotacoes.valor("R$ 2.400") == 2400 and cotacoes.valor("$78") == 78
    assert cotacoes.valor("1.234,50") == 1234.5 and cotacoes.valor("1,234.50") == 1234.5
    assert cotacoes.valor("") is None


def test_hoteis_e_voos_com_cache(conexao):
    chamadas = []

    def contar(url, ferramenta, argumentos):
        chamadas.append(ferramenta)
        return falso(url, ferramenta, argumentos)

    lista, _ = cotacoes.hoteis(conexao, 35.69, 139.69, date(2027, 7, 19), date(2027, 7, 25), 1, contar)
    assert [h["nome"] for h in lista] == ["Hotel Teste", "Hostel"]       # nota com muitas avaliações vem antes
    assert lista[0]["total"] == 2400 and lista[0]["por_noite"] == 400 and lista[0]["cancelamento_gratis"]
    cotacoes.hoteis(conexao, 35.69, 139.69, date(2027, 7, 19), date(2027, 7, 25), 1, contar)
    voos, _ = cotacoes.voos(conexao, "São Paulo", "Tokyo", date(2027, 7, 18), date(2027, 7, 25), 1, contar)
    assert [v["preco"] for v in voos] == [9500, 12000] and voos[0]["companhias"] == ["Qatar Airways"]
    assert chamadas == ["trivago-accommodation-radius-search", "search-flight"]   # a segunda busca veio do cache


def test_montar_orcamento_em_faixa(catalogo, monkeypatch):
    catalogo.execute("UPDATE viagem SET cidade_base = 'exemplo:cidade-1', raio_km = 150, dias = 7, "
                     "inicio = '2027-07-19' WHERE id = 1")
    catalogo.commit()
    rec.reagir(catalogo, 1, "exemplo:9", "curtir")
    monkeypatch.setattr(cotacoes, "cambio_para_real", lambda conexao, moeda: 0.04)
    monkeypatch.setattr(cotacoes, "custo_do_cambio", lambda: {"spread": 0, "iof": 0, "fonte": None})
    config = {"custos": {"moeda": "JPY", "comida_dia": [3000, 6000], "transporte_dia": [1000, 1000],
                         "ingressos": {"torre": 2500}}, "dias_de_voo_antes": 1}
    resultado = cotacoes.montar(catalogo, 1, config, [], ["torre", None], falso)
    assert resultado["noites"] == 6 and resultado["fim"] == "2027-07-25"
    partes = resultado["orcamento"]["partes"]
    assert partes["passagem"] == [9500, 12000] and partes["hospedagem"] == [600, 1500]
    assert partes["comida"] == [840, 1680] and partes["ingressos"] == [80, 120]
    assert resultado["orcamento"]["total"][0] == 9500 + 600 + 840 + 280 + 80
    escolhido = cotacoes.orcamento([], [([], {"total": 2400})], {}, {"preco": 9800})
    assert escolhido["total"] == [12200, 12200]


def test_sem_data_pede_a_data(catalogo):
    catalogo.execute("UPDATE viagem SET cidade_base = 'exemplo:cidade-1', raio_km = 150 WHERE id = 1")
    catalogo.commit()
    assert cotacoes.montar(catalogo, 1, {}, [], [], falso)["falta"] == "datas"


def _bloco(escolhido, hoteis):
    return {"chegada": "2027-04-01", "saida": "2027-04-05", "escolhido": escolhido, "hoteis": hoteis}


def test_escolhido_na_lista_usa_o_preco_das_datas_de_agora():
    agora = {"id": 7, "total": 3000, "chegada": "2027-04-01", "saida": "2027-04-05"}
    antigo = {"id": 7, "total": 2400, "chegada": "2027-03-01", "saida": "2027-03-05"}
    assert cotacoes.conferir_escolhido(_bloco(antigo, [agora])) == (agora, None)


def test_escolhido_fora_da_lista_avisa():
    outro = {"id": 1, "total": 900}
    antigo = {"id": 7, "total": 2400, "chegada": "2027-03-01", "saida": "2027-03-05"}
    assert cotacoes.conferir_escolhido(_bloco(antigo, [outro]))[1] == "Preço de 01/03 a 05/03; as datas mudaram."
    sem_datas = {"id": 7, "total": 2400}
    assert cotacoes.conferir_escolhido(_bloco(sem_datas, [outro])) == (sem_datas, "Não aparece mais entre as opções.")
    assert cotacoes.conferir_escolhido(_bloco(None, [outro])) == (None, None)


SKIPLAGGED = """# Flight search results (GRU → TYO)

| Price | Duration | Stops | Type | Airlines | Segments | Booking |
| --- | --- | --- | --- | --- | --- | --- |
| R$8,952 | Outbound: 27h 30m<br/>Return: 29h 5m | 3 stops | — | ITA Airways, Air Canada | Outbound:<br/>GRU → FCO (2027-04-12 18:55:00-03:00 → 2027-04-13 11:00:00+02:00)<br/>Layover in FCO – 3h 55m<br/>FCO → HND (2027-04-13 14:55:00+02:00 → 2027-04-14 10:25:00+09:00)<br/><br/>Return:<br/>NRT → YYZ (2027-04-28 15:55:00+09:00 → 2027-04-28 19:27:00-04:00)<br/>YYZ → GRU (2027-04-28 22:00:00-04:00 → 2027-04-29 09:00:00-03:00) | [Book](https://skiplagged.com/flights/GRU/TYO#trip=1) |
"""

CALENDARIO = """# Flex price calendar (GRU → TYO)

| Departure | Return | Price |
| --- | --- | --- |
| 2027-07-10 | — | R$5,092 |
| 2027-07-17 | — | R$4,878 |
| Departure | Return | Price |
| --- | --- | --- |
| 2027-07-20 | — | R$5,500 |
| 2027-08-20 | — | R$3,000 |
"""

TENDENCIA = {"destinations": [{"name": "Tóquio", "monthly_prices": [
    {"month": "2027-07", "star_rating_prices": [{"star_rating": 3, "average_price": "R$700"},
                                               {"star_rating": 4, "average_price": "R$1.100"}]}]}]}


def test_skiplagged_vira_voo_no_formato_da_kiwi(conexao):
    voos, _ = cotacoes.voos_skiplagged(conexao, "São Paulo", "Tokyo", date(2027, 4, 12), date(2027, 4, 28), 1,
                                       lambda url, ferramenta, argumentos: {"texto": SKIPLAGGED})
    assert len(voos) == 1
    voo = voos[0]
    assert voo["preco"] == 8952 and voo["horas"] == 56.6 and voo["fonte"] == "Skiplagged"
    assert voo["ida"] == {"saida": "2027-04-12T18:55", "chegada": None, "paradas": 1, "rota": ["GRU", "FCO", "HND"]}
    assert voo["volta"]["rota"] == ["NRT", "YYZ", "GRU"] and voo["companhias"] == ["Air Canada", "ITA Airways"]
    assert voo["link"] == "https://skiplagged.com/flights/GRU/TYO#trip=1"


def test_kiwi_fora_do_ar_usa_o_skiplagged(catalogo, monkeypatch):
    catalogo.execute("UPDATE viagem SET cidade_base = 'exemplo:cidade-1', raio_km = 150, dias = 7, "
                     "inicio = '2027-04-13' WHERE id = 1")
    catalogo.commit()
    monkeypatch.setattr(cotacoes, "cambio_para_real", lambda conexao, moeda: 0.04)

    def buscar(url, ferramenta, argumentos):
        if "kiwi" in url:
            raise ConnectionError
        if "skiplagged" in url:
            assert argumentos["includeHiddenCity"] is False
            return {"texto": SKIPLAGGED}
        return falso(url, ferramenta, argumentos)

    resultado = cotacoes.montar(catalogo, 1, {}, [], [], buscar)
    assert [v["fonte"] for v in resultado["voos"]] == ["Skiplagged"] and "voos" not in resultado["erros"]
    assert resultado["orcamento"]["partes"]["passagem"] == [8952, 8952]


def test_cambio_soma_spread_e_iof(conexao, monkeypatch, tmp_path):
    arquivo = tmp_path / "cambio.json"
    arquivo.write_text('{"spread": 0.04, "iof": 0.035}', encoding="utf-8")
    assert cotacoes.custo_do_cambio(arquivo)["iof"] == 0.035
    monkeypatch.setattr(cotacoes, "cambio_para_real", lambda conexao, moeda: 0.04)
    monkeypatch.setattr(cotacoes, "custo_do_cambio", lambda: {"spread": 0.04, "iof": 0.035, "fonte": "x"})
    referencia, efetiva = cotacoes.taxa_efetiva(conexao, "JPY")
    assert referencia == 0.04 and round(efetiva, 5) == round(0.04 * 1.04 * 1.035, 5)
    locais = cotacoes.custos_locais(conexao, {"custos": {"moeda": "JPY", "comida_dia": [1000, 1000],
                                                         "transporte_dia": [0, 0], "ingressos": {}}}, 1, [])
    assert locais["comida"] == [43, 43] and locais["cambio"]["referencia"] == 0.04


def test_sem_data_estima_pela_previsao_e_pelo_calendario(catalogo, monkeypatch):
    catalogo.execute("UPDATE viagem SET cidade_base = 'exemplo:cidade-1', raio_km = 150, dias = 5 WHERE id = 1")
    catalogo.commit()
    monkeypatch.setattr(cotacoes, "cambio_para_real", lambda conexao, moeda: 1.0)

    def buscar(url, ferramenta, argumentos):
        if ferramenta == "trivago-destination-price-trends":
            assert argumentos["start_month"] == "2027-07"
            return TENDENCIA
        if ferramenta == "sk_flex_departure_calendar":
            return {"texto": CALENDARIO}
        raise AssertionError(ferramenta)

    resultado = cotacoes.montar(catalogo, 1, {}, [], [], buscar, inicio_sugerido=date(2027, 7, 15))
    assert resultado["falta"] == "datas"
    orcamento = resultado["orcamento"]
    assert orcamento["estimativa"] and orcamento["partes"]["hospedagem"] == [2800, 4400]   # 4 noites
    # Ida em 15/07 e volta em 19/07: só as datas a até 7 dias contam (10/07 sai da volta, 20/08 de tudo).
    assert orcamento["partes"]["passagem"] == [4878 * 2, 5092 + 5189]


def test_destinos_baratos(conexao):
    texto = """| Destination | Region | Flight type | Price | Booking |
| --- | --- | --- | --- | --- |
| **Lima** (LIM) | Peru | Standard | R$2,702 | [See flight](https://skiplagged.com/flights/GRU/LIM) |
| **Rio de Janeiro** (GIG) | Brazil | Standard | R$554 | [See flight](https://skiplagged.com/flights/GRU/GIG) |
| **Miami** (MIA) | United States | Hidden city | R$1,000 | [See flight](https://skiplagged.com/x) |
"""
    lista, _ = cotacoes.destinos_baratos(conexao, "São Paulo", date(2027, 4, 12), date(2027, 4, 26),
                                         lambda url, ferramenta, argumentos: {"texto": texto})
    assert [(d["destino"], d["aeroporto"], d["preco"]) for d in lista] == [("Rio de Janeiro", "GIG", 554),
                                                                            ("Lima", "LIM", 2702)]


def test_precos_por_mes(catalogo):
    catalogo.execute("UPDATE viagem SET cidade_base = 'exemplo:cidade-1', raio_km = 150, dias = 7 WHERE id = 1")
    catalogo.commit()
    pedidos = []

    def buscar(url, ferramenta, argumentos):
        pedidos.append((ferramenta, argumentos.get("start_month") or argumentos.get("departureDate")))
        if ferramenta == "trivago-destination-price-trends":
            return TENDENCIA
        return {"texto": CALENDARIO}

    precos = cotacoes.precos_por_mes(catalogo, 1, {}, 2027, [7, 1], hoje=date(2027, 3, 10), buscar=buscar)
    assert precos["hotel"] == {"2027-07": 700}
    assert precos["ida"] == {"2027-07": 4878}       # agosto do calendário não conta para julho
    # Janeiro de 2027 já passou: sem consulta. A Trivago começa no mês de hoje.
    assert pedidos == [("trivago-destination-price-trends", "2027-03"), ("sk_flex_departure_calendar", "2027-07-15")]


def test_precos_por_mes_cai_para_a_kiwi(catalogo, monkeypatch):
    """Skiplagged fora do ar: a ida do mês sai da Kiwi, com a janela do mês inteiro."""
    monkeypatch.setattr(cotacoes, "PAUSA_MCP_S", 0)
    catalogo.execute("UPDATE viagem SET cidade_base = 'exemplo:cidade-1', raio_km = 150, dias = 7 WHERE id = 1")
    catalogo.commit()
    janelas = []

    def buscar(url, ferramenta, argumentos):
        if ferramenta == "trivago-destination-price-trends":
            return TENDENCIA
        if ferramenta == "sk_flex_departure_calendar":
            raise RuntimeError("-32603")
        janelas.append((argumentos["departureDate"], argumentos["departureDateTo"]))
        return {"itineraries": [{"price": 5100}, {"price": 4300}]}

    precos = cotacoes.precos_por_mes(catalogo, 1, {}, 2027, [7], hoje=date(2027, 3, 10), buscar=buscar)
    assert precos["ida"] == {"2027-07": 4300}
    assert janelas == [("01/07/2027", "31/07/2027")]
    assert "ida" not in precos["erros"]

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

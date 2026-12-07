from datetime import date

from hermes import clima, quando
from hermes import recomendacao as rec

CONFIG = {
    "temporadas": [
        {"nome": "tufões", "meses": [8, 9], "efeito": -1, "texto": "Temporada de tufões."},
        {"nome": "florada", "meses": [3, 4], "efeito": 1, "texto": "Florada das cerejeiras."},
    ],
    "restricoes": {"exemplo:4": {"meses": [7, 8, 9], "texto": "Monte Fuji: subida só no verão."}},
}


def _normais(conexao, lat, lon):
    # Agosto quente e junho chuvoso; o resto ameno.
    base = {m: {"tmax": 20.0, "tmin": 10.0, "chuva_mm": 100, "dias_chuva": 8} for m in range(1, 13)}
    base[8]["tmax"] = 31.0
    base[6]["chuva_mm"] = 200
    return base


def _base_toquio(conexao):
    conexao.execute("UPDATE viagem SET cidade_base = 'exemplo:cidade-1', raio_km = 150 WHERE id = 1")
    conexao.commit()


def test_mes_soma_eventos_temporadas_e_clima(catalogo):
    _base_toquio(catalogo)
    rec.reagir(catalogo, 1, "exemplo:13", "curtir")          # Comiket: agosto e dezembro
    resultado = quando.avaliar(catalogo, 1, CONFIG, _normais)
    meses = {m["mes"]: m for m in resultado["meses"]}
    assert meses[12]["nota"] == 3                              # Comiket
    assert meses[8]["nota"] == 3 - 1 - 1                       # Comiket, tufões, calor forte
    assert meses[3]["nota"] == 1 and meses[6]["nota"] == -1    # florada; mês chuvoso
    assert resultado["recomendados"][0] == 12
    assert resultado["cidade"] == "Tóquio" and resultado["erro_clima"] is None


def test_clima_de_cada_base_diz_onde(catalogo):
    _base_toquio(catalogo)
    catalogo.execute("INSERT INTO viagem_base (viagem_id, ordem, cidade, raio_km, dias) "
                     "VALUES (1, 1, 'exemplo:cidade-2', 80, 3)")
    catalogo.commit()

    def normais(conexao, lat, lon):
        dados = _normais(conexao, lat, lon)
        if lon < 137:   # Quioto: janeiro frio
            dados[1] = {**dados[1], "tmin": -1.0}
        return dados

    meses = {m["mes"]: m for m in quando.avaliar(catalogo, 1, CONFIG, normais)["meses"]}
    assert [a["texto"] for a in meses[1]["avisos"]] == ["Frio em Quioto: mínima média de -1 °C."]
    assert meses[1]["nota"] == -1
    assert [a["rotulo"] for a in meses[8]["avisos"]].count("calor forte") == 1   # um aviso só, nas duas bases


def test_conflitos_de_eventos_mes_ruim_e_lugar(catalogo):
    _base_toquio(catalogo)
    rec.reagir(catalogo, 1, "exemplo:13", "curtir")          # Comiket (8, 12)
    catalogo.execute("UPDATE atracao SET meses = '3' WHERE chave = 'exemplo:10'")   # Museu Ghibli vira "evento"
    catalogo.execute("UPDATE atracao SET tipo = 'evento' WHERE chave = 'exemplo:10'")
    catalogo.commit()
    rec.reagir(catalogo, 1, "exemplo:10", "curtir")
    rec.reagir(catalogo, 1, "exemplo:4", "curtir")           # Monte Fuji
    textos = [c["texto"] for c in quando.avaliar(catalogo, 1, CONFIG, _normais)["conflitos"]]
    assert any(t.startswith("Os eventos que você curtiu acontecem em meses diferentes") for t in textos)
    assert "Comiket em agosto pega tufões e calor forte. Em dezembro também tem." in textos
    assert any(t.startswith("Monte Fuji: subida só no verão.") for t in textos)


def test_sem_clima_a_avaliacao_continua(catalogo):
    _base_toquio(catalogo)

    def falha(*_):
        raise TimeoutError

    resultado = quando.avaliar(catalogo, 1, CONFIG, falha)
    assert resultado["erro_clima"] and resultado["fontes"]["clima"] is None
    assert len(resultado["meses"]) == 12


def test_calcular_normais_media_por_mes():
    diario = {"time": ["2015-01-01", "2015-01-02", "2016-01-01"], "temperature_2m_max": [10, 12, 14],
              "temperature_2m_min": [0, 2, None], "precipitation_sum": [5.0, 0.2, 10.0]}
    normais = clima.calcular_normais(diario)
    assert normais[1] == {"tmax": 12.0, "tmin": 1.0, "chuva_mm": 2, "dias_chuva": 0, "neve_cm": 0.0}


def test_normais_usam_o_cache(conexao, monkeypatch):
    chamadas = []

    def obter_json(url, params, timeout=60):
        chamadas.append(params)
        dias = [f"2015-{m:02d}-01" for m in range(1, 13)]
        return {"daily": {"time": dias, "temperature_2m_max": [20] * 12, "temperature_2m_min": [10] * 12,
                          "precipitation_sum": [3.0] * 12}}

    monkeypatch.setattr(clima, "obter_json", obter_json)
    primeira = clima.normais_mensais(conexao, 35.6895, 139.6917)
    segunda = clima.normais_mensais(conexao, 35.6895, 139.6917)
    assert primeira == segunda and len(chamadas) == 1
    assert chamadas[0]["latitude"] == 35.69


def test_temporada_de_tema_so_vale_com_o_interesse(catalogo):
    from hermes import temas

    _base_toquio(catalogo)
    config = {"temporadas": CONFIG["temporadas"] + [
        {"nome": "água boa para mergulho", "meses": [7, 8, 9, 10], "efeito": 1, "tema": "mergulho",
         "texto": "Água mais quente."}]}
    sem = quando.avaliar(catalogo, 1, config, _normais)
    assert "água boa para mergulho" not in {t["nome"] for t in sem["temporadas"]}
    assert sem["meses"][9]["nota"] == 0                      # outubro
    temas.definir_interesses(catalogo, ["mergulho"])
    com = quando.avaliar(catalogo, 1, config, _normais)
    assert "água boa para mergulho" in {t["nome"] for t in com["temporadas"]}
    assert com["meses"][9]["nota"] == 1


def test_normais_trazem_a_neve_e_refazem_cache_sem_neve(conexao, monkeypatch):
    chamadas = []

    def obter_json(url, params, timeout=60):
        chamadas.append(params["daily"])
        dias = [f"2015-{m:02d}-01" for m in range(1, 13)]
        return {"daily": {"time": dias, "temperature_2m_max": [5] * 12, "temperature_2m_min": [-2] * 12,
                          "precipitation_sum": [3.0] * 12, "snowfall_sum": [20.0] + [0.0] * 11}}

    monkeypatch.setattr(clima, "obter_json", obter_json)
    conexao.executemany(
        "INSERT INTO clima_mensal (latitude, longitude, mes, tmax, tmin, chuva_mm, dias_chuva, periodo, atualizado_em) "
        "VALUES (1.0, 2.0, ?, 10, 5, 50, 5, '2015-2024', '2026-11-04')", [(m,) for m in range(1, 13)])
    normais = clima.normais_mensais(conexao, 1.0, 2.0)
    assert len(chamadas) == 1 and "snowfall_sum" in chamadas[0]
    assert normais[1]["neve_cm"] == 2.0 and normais[2]["neve_cm"] == 0.0


def test_temporada_regional_so_vale_no_destino(catalogo):
    _base_toquio(catalogo)                                    # exemplo:cidade-1
    config = {"temporadas": [
        {"nome": "inverno no Sul", "meses": [7], "efeito": -1, "texto": "Frio.", "cidades": ["exemplo:cidade-2"]},
        {"nome": "chuva em Tóquio", "meses": [6], "efeito": -1, "texto": "Chuva.", "cidades": ["exemplo:cidade-1"]},
    ]}
    nomes = {t["nome"] for t in quando.avaliar(catalogo, 1, config, _normais)["temporadas"]}
    assert nomes == {"chuva em Tóquio"}


def test_planos_um_por_evento_e_juntam_o_que_cabe(catalogo):
    _base_toquio(catalogo)
    catalogo.execute("UPDATE viagem SET dias = 7 WHERE id = 1")
    catalogo.execute("UPDATE atracao SET tipo = 'evento', meses = '8' WHERE chave = 'exemplo:10'")   # outro evento
    catalogo.commit()
    rec.reagir(catalogo, 1, "exemplo:13", "curtir")          # Comiket: agosto e dezembro
    rec.reagir(catalogo, 1, "exemplo:10", "curtir")          # agosto
    resultado = quando.avaliar(catalogo, 1, CONFIG, _normais)
    titulos = [(p["mes"], sorted(e["nome"] for e in p["eventos"])) for p in resultado["planos"]]
    assert titulos == [(8, ["Comiket", "Museu Ghibli"]), (12, ["Comiket"])]
    agosto = resultado["planos"][0]
    assert "tufões" in agosto["ruins"] and agosto["chegada"] is None


def test_plano_com_datas_separa_edicoes_longe(catalogo):
    _base_toquio(catalogo)
    catalogo.execute("UPDATE viagem SET dias = 5, ano = 2027 WHERE id = 1")
    catalogo.execute("UPDATE atracao SET tipo = 'evento', meses = '8' WHERE chave = 'exemplo:10'")
    catalogo.executemany(
        "INSERT INTO evento_edicao (chave, ano, inicio, fim, situacao, fonte_url, verificado_em) "
        "VALUES (?, 2027, ?, ?, 'confirmada', 'https://x', '2026-11-04T10:00:00')",
        [("exemplo:13", "2027-08-14", "2027-08-15"), ("exemplo:10", "2027-08-28", "2027-08-29")])
    catalogo.commit()
    rec.reagir(catalogo, 1, "exemplo:13", "curtir")
    rec.reagir(catalogo, 1, "exemplo:10", "curtir")
    planos = quando.avaliar(catalogo, 1, {}, _normais)["planos"]
    assert [[e["nome"] for e in p["eventos"]] for p in planos] == [["Comiket"], ["Museu Ghibli"]]
    assert planos[0]["chegada"] == "2027-08-13"


def test_frio_perto_de_zero_nao_mostra_menos_zero():
    avisos = quando._avisos_de_clima([("Tóquio", {"tmax": 9.0, "tmin": -0.3, "chuva_mm": 50})], False)
    assert [a["texto"] for a in avisos] == ["Frio: mínima média de 0 °C."]


GOLDEN_WEEK = {"nome": "Golden Week", "meses": [5], "meses_parciais": [4], "efeito": -1, "texto": "Golden Week.",
               "datas": {"inicio": "04-29", "fim": "05-05"}}
ANO_NOVO = {"nome": "ano-novo", "meses": [1], "meses_parciais": [12], "efeito": -1, "texto": "Ano-novo.",
            "datas": {"inicio": "12-29", "fim": "01-03"}}


def test_pascoa_e_carnaval():
    assert quando.pascoa(2027) == date(2027, 3, 28) and quando.pascoa(2026) == date(2026, 4, 5)
    carnaval = {"nome": "Carnaval", "datas": "carnaval"}
    assert quando.periodos_da_temporada(carnaval, 2027)[1] == (date(2027, 2, 6), date(2027, 2, 10))


def test_ano_novo_atravessa_o_ano():
    achados = quando.temporadas_na_viagem([ANO_NOVO], date(2027, 1, 1), 5)
    assert achados[0]["pega"] and achados[0]["inicio"] == date(2026, 12, 29)


def _plano_de_maio(chegada):
    mes = {"mes": 5, "nota": -1, "avisos": [{"rotulo": "Golden Week", "efeito": -1, "texto": "x"}]}
    return {"mes": 5, "nota": -1, "chegada": chegada, "boas": [], "ruins": ["Golden Week"], "parciais": []}, mes


def test_plano_fora_da_golden_week_nao_perde_ponto():
    plano, mes = _plano_de_maio("2027-05-10")
    quando._pelo_dia_exato(plano, mes, [GOLDEN_WEEK], 7)
    assert plano["nota"] == 0 and plano["ruins"] == []
    assert plano["justificativa"] == "Evita: Golden Week (29/04 a 05/05)."


def test_plano_dentro_da_golden_week_avisa_com_as_datas():
    plano, mes = _plano_de_maio("2027-05-02")
    quando._pelo_dia_exato(plano, mes, [GOLDEN_WEEK], 7)
    assert plano["nota"] == -1 and plano["ruins"] == ["Golden Week"]
    assert plano["justificativa"] == "Pega: Golden Week (29/04 a 05/05)."
    # Em abril a Golden Week é só "parte do mês" (efeito 0): pegar os últimos dias passa a contar.
    abril = {"mes": 4, "nota": 0, "chegada": "2027-04-25", "boas": [], "ruins": [], "parciais": ["Golden Week"]}
    quando._pelo_dia_exato(abril, {"mes": 4}, [GOLDEN_WEEK], 7)
    assert abril["nota"] == -1 and abril["ruins"] == ["Golden Week"] and abril["parciais"] == []

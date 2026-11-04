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
    assert normais[1] == {"tmax": 12.0, "tmin": 1.0, "chuva_mm": 2, "dias_chuva": 0}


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

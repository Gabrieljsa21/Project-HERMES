from datetime import date

from hermes import edicoes, quando
from hermes import recomendacao as rec

HOJE = date(2026, 11, 4)
ANO = date.today().year + 1      # viagem sem ano: vale o ano que vem


def test_validar_aceita_so_edicao_futura_com_fonte():
    boa = {"inicio": "2027-11-12", "fim": "2027-11-14", "local": "Aichi Arts Center", "cidade": "Nagoya",
           "situacao": "confirmada", "fonte": "https://worldcosplaysummit.jp/"}
    assert edicoes.validar(boa, 2027)["situacao"] == "confirmada"
    assert edicoes.validar({**boa, "fonte": None}, 2027) is None
    assert edicoes.validar({**boa, "inicio": "2026-12-29", "fim": "2026-12-31"}, 2027) is None   # outro ano
    assert edicoes.validar({**boa, "inicio": "data", "fim": None}, 2027) is None
    assert edicoes.validar({**boa, "situacao": "talvez"}, 2027)["situacao"] == "estimada"
    assert edicoes.validar({"generico": True}, 2027) == {"generico": True}


def test_meses_da_edicao_pega_os_dois_meses_da_virada_e_as_outras_edicoes():
    assert edicoes.meses_da_edicao({"inicio": "2027-07-30", "fim": "2027-08-02"}) == [7, 8]
    assert edicoes.meses_da_edicao({"inicio": "2027-11-12", "fim": None}) == [11]
    comiket = {"inicio": "2027-08-14", "fim": "2027-08-15", "outras": '[{"inicio": "2027-12-30", "fim": "2027-12-31"}]'}
    assert edicoes.meses_da_edicao(comiket) == [8, 12]
    resposta = {"inicio": "2027-08-14", "fim": "2027-08-15", "fonte": "https://www.comiket.co.jp/",
                "outras": [{"inicio": "2027-12-30", "fim": "2027-12-31"}, {"inicio": "2026-12-30"}, "lixo"]}
    assert edicoes.validar(resposta, 2027)["outras"] == [{"inicio": "2027-12-30", "fim": "2027-12-31"}]


def _base_toquio(conexao):
    conexao.execute("UPDATE viagem SET cidade_base = 'exemplo:cidade-1', raio_km = 150 WHERE id = 1")
    conexao.commit()


def _sem_clima(conexao, lat, lon):
    return {}


def test_edicao_muda_o_mes_e_aponta_fora_da_regiao(catalogo):
    _base_toquio(catalogo)
    rec.reagir(catalogo, 1, "exemplo:13", "curtir")          # Comiket: (8, 12) pela IA
    catalogo.execute(
        "INSERT INTO evento_edicao (chave, ano, inicio, fim, local, cidade, latitude, longitude, situacao, fonte_url, "
        "verificado_em) VALUES ('exemplo:13', ?, ?, ?, 'Intex Osaka', 'Osaka', 34.64, 135.42, "
        "'confirmada', 'https://exemplo.org', '2026-11-04T10:00:00')", (ANO, f"{ANO}-03-27", f"{ANO}-03-28"))
    catalogo.commit()
    resultado = quando.avaliar(catalogo, 1, {}, _sem_clima)
    meses = {m["mes"]: m for m in resultado["meses"]}
    assert meses[3]["nota"] == 1 and meses[8]["nota"] == 0     # fora do raio: pesa como talvez
    evento = resultado["eventos"][0]
    assert evento["edicao"]["situacao"] == "confirmada" and evento["edicao"]["distancia_km"] > 350
    fora = [c["texto"] for c in resultado["conflitos"] if c["tipo"] == "fora_da_regiao"]
    assert fora and fora[0].startswith("Comiket (27/03 a 28/03) é em Intex Osaka, Osaka")
    assert resultado["ano"] == ANO


def test_imperdivel_pesa_mais_e_conflita(catalogo):
    _base_toquio(catalogo)
    rec.reagir(catalogo, 1, "exemplo:13", "curtir")          # Comiket (8, 12)
    catalogo.execute("UPDATE atracao SET tipo = 'evento', meses = '3' WHERE chave = 'exemplo:10'")
    catalogo.commit()
    rec.reagir(catalogo, 1, "exemplo:10", "curtir")
    catalogo.executemany("INSERT INTO evento_imperdivel (viagem_id, chave) VALUES (1, ?)",
                         [("exemplo:13",), ("exemplo:10",)])
    catalogo.commit()
    resultado = quando.avaliar(catalogo, 1, {}, _sem_clima)
    assert {m["mes"]: m["nota"] for m in resultado["meses"]}[12] == quando.PESO_IMPERDIVEL
    assert resultado["conflitos"][0]["tipo"] == "imperdiveis"


def test_pendentes_refaz_edicao_vencida(catalogo):
    rec.reagir(catalogo, 1, "exemplo:13", "curtir")
    assert [e["chave"] for e in edicoes.pendentes(catalogo, 1, HOJE)] == ["exemplo:13"]
    catalogo.execute("INSERT INTO evento_edicao (chave, ano, inicio, fim, verificado_em) "
                     "VALUES ('exemplo:13', ?, '2027-08-14', '2027-08-15', '2026-11-01T10:00:00')", (ANO,))
    catalogo.commit()
    assert edicoes.pendentes(catalogo, 1, HOJE) == []
    assert edicoes.pendentes(catalogo, 1, date(2026, 12, 1))  # mais de 14 dias depois


def test_atualizar_grava_a_edicao_da_busca(catalogo, monkeypatch):
    from hermes import llm

    rec.reagir(catalogo, 1, "exemplo:13", "curtir")
    monkeypatch.setattr(llm, "chamar_json", lambda mensagens, modelo, max_tokens=4000, busca_web=False: {
        "inicio": f"{ANO}-08-14", "fim": f"{ANO}-08-15", "local": "Tokyo Big Sight", "cidade": "Tóquio",
        "situacao": "confirmada", "fonte": "https://www.comiket.co.jp/"})
    assert edicoes.atualizar(catalogo, 1, {"nome": "Japão"}, "JP") == {"achadas": 1, "sem_fonte": 0}
    gravada = edicoes.edicoes(catalogo, ANO)["exemplo:13"]
    assert gravada["latitude"] is not None and gravada["fonte_url"] == "https://www.comiket.co.jp/"


def test_extrair_json_tolera_texto_em_volta():
    from hermes import llm

    assert llm.extrair_json('Achei:\n```json\n{"ano": 2027}\n```') == {"ano": 2027}


def test_nome_generico_fica_com_o_mes_tradicional(catalogo, monkeypatch):
    from hermes import llm

    rec.reagir(catalogo, 1, "exemplo:13", "curtir")
    monkeypatch.setattr(llm, "chamar_json", lambda *a, **k: {"generico": True})
    assert edicoes.atualizar(catalogo, 1, {"nome": "Japão"}, "JP") == {"achadas": 0, "sem_fonte": 1}
    assert edicoes.pendentes(catalogo, 1) == []                # não pesquisa de novo a cada abertura
    evento = quando.avaliar(catalogo, 1, {}, _sem_clima)["eventos"][0]
    assert evento["edicao"] is None and evento["meses"] == [8, 12]


def test_ano_da_viagem_vem_da_viagem(catalogo):
    catalogo.execute("UPDATE viagem SET ano = 2028 WHERE id = 1")
    catalogo.commit()
    assert edicoes.ano_da_viagem(catalogo, 1) == 2028

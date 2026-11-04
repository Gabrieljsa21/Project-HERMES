from hermes import recomendacao as rec
from hermes import roteiro


def _viagem(conexao, dias=4, raio=150, mes=8):
    conexao.execute("UPDATE viagem SET cidade_base = 'exemplo:cidade-1', raio_km = ?, dias = ?, mes = ? WHERE id = 1",
                    (raio, dias, mes))
    conexao.commit()


def test_roteiro_agrupa_por_dia_e_separa_bate_volta(catalogo):
    _viagem(catalogo)
    for chave in ("exemplo:4", "exemplo:6", "exemplo:9", "exemplo:11", "exemplo:13"):   # Fuji, Disney, Shibuya,
        rec.reagir(catalogo, 1, chave, "curtir")                                      # Super Potato, Comiket
    resultado = roteiro.montar(catalogo, 1, {})
    dias = {d["numero"]: d for d in resultado["dias"]}
    assert len(dias) == 4 and dias[1]["titulo"] == "Chegada" and dias[4]["titulo"] == "Partida"
    bate_volta = [d for d in dias.values() if d["tipo"] == "bate-volta"]
    assert bate_volta and bate_volta[0]["itens"][0]["nome"] == "Monte Fuji"
    colocados = {i["nome"] for d in dias.values() for i in d["itens"]} | {i["nome"] for i in resultado["nao_coube"]}
    assert colocados == {"Monte Fuji", "Tokyo Disneyland", "Cruzamento de Shibuya", "Super Potato", "Comiket"}
    assert all(d["horas"] <= d["capacidade"] + 0.01 for d in dias.values() if len(d["itens"]) > 1)
    assert resultado["mes"] == 8 and resultado["mes_escolhido"]


def test_evento_fora_do_mes_nao_entra(catalogo):
    _viagem(catalogo, mes=3)
    rec.reagir(catalogo, 1, "exemplo:13", "curtir")            # Comiket: agosto e dezembro
    resultado = roteiro.montar(catalogo, 1, {})
    assert all(i["nome"] != "Comiket" for d in resultado["dias"] for i in d["itens"])


def test_ajuste_trava_no_dia_e_tira_do_roteiro(catalogo):
    _viagem(catalogo)
    for chave in ("exemplo:9", "exemplo:11"):
        rec.reagir(catalogo, 1, chave, "curtir")
    roteiro.ajustar(catalogo, 1, "exemplo:9", 3)
    roteiro.ajustar(catalogo, 1, "exemplo:11", 0)
    resultado = roteiro.montar(catalogo, 1, {})
    dia3 = next(d for d in resultado["dias"] if d["numero"] == 3)
    assert [i["nome"] for i in dia3["itens"]][0] == "Cruzamento de Shibuya" and dia3["itens"][0]["travado"]
    assert [i["nome"] for i in resultado["removidos"]] == ["Super Potato"]
    roteiro.ajustar(catalogo, 1, "exemplo:11", None)
    assert roteiro.montar(catalogo, 1, {})["removidos"] == []


def test_restricao_do_lugar_vira_aviso(catalogo):
    _viagem(catalogo, mes=3)
    rec.reagir(catalogo, 1, "exemplo:4", "curtir")             # Monte Fuji
    config = {"restricoes": {"exemplo:4": {"meses": [7, 8, 9], "texto": "Subida só no verão."}}}
    assert roteiro.montar(catalogo, 1, config)["avisos"] == ["Subida só no verão."]


def test_api_roteiro_e_mes(tmp_path):
    import time

    from fastapi.testclient import TestClient

    from conftest import PAISES
    from hermes.api import criar_app

    cliente = TestClient(criar_app(tmp_path / "hermes.db", PAISES, tmp_path / "sem_frontend"))
    cliente.post("/api/paises/JP/importar")
    for _ in range(50):
        if cliente.get("/api/paises/JP/importacao").json()["situacao"] != "importando":
            break
        time.sleep(0.05)
    viagem = cliente.post("/api/viagens", json={"pais": "JP", "nome": "T", "dias": 3,
                                                  "cidade_base": "exemplo:cidade-1", "raio_km": 150}).json()
    assert cliente.put(f"/api/viagens/{viagem['id']}/mes", json={"mes": 8}).json()["mes"] == 8
    cliente.post(f"/api/viagens/{viagem['id']}/reacoes", json={"chave": "exemplo:9", "tipo": "curtir"})
    dados = cliente.get(f"/api/viagens/{viagem['id']}/roteiro").json()
    assert dados["mes_nome"] == "agosto" and len(dados["dias"]) == 3
    assert cliente.put(f"/api/viagens/{viagem['id']}/roteiro/exemplo:9", json={"dia": 2}).json()["ok"]
    dados = cliente.get(f"/api/viagens/{viagem['id']}/roteiro").json()
    assert dados["dias"][1]["itens"][0]["chave"] == "exemplo:9"

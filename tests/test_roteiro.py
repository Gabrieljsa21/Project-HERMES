from datetime import date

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

    cliente = TestClient(criar_app(tmp_path / "hermes.db", PAISES, tmp_path / "sem_frontend"), base_url="http://127.0.0.1")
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


def test_item_do_dia_inteiro_nao_vai_para_a_chegada(catalogo):
    _viagem(catalogo, dias=3)
    rec.reagir(catalogo, 1, "exemplo:6", "curtir")             # Tokyo Disneyland: 9 horas
    rec.reagir(catalogo, 1, "exemplo:11", "curtir")            # Super Potato: 1 hora
    dias = {d["numero"]: [i["nome"] for i in d["itens"]] for d in roteiro.montar(catalogo, 1, {})["dias"]}
    assert "Tokyo Disneyland" not in dias[1] and "Tokyo Disneyland" in dias[2]


def test_modo_da_noite_leva_os_lugares_da_noite_para_o_bloco_da_noite(catalogo):
    _viagem(catalogo, dias=3)
    catalogo.execute("UPDATE viagem SET noturno = 1 WHERE id = 1")
    catalogo.execute("UPDATE atracao SET nome = 'Kabukichō' WHERE chave = 'exemplo:9'")   # vira lugar da noite
    catalogo.commit()
    for chave in ("exemplo:9", "exemplo:11"):
        rec.reagir(catalogo, 1, chave, "curtir")
    rec.reagir(catalogo, 1, "exemplo:7", "descartar")         # Aquário de Sumida: não é da noite
    config = {"lugares_noturnos": ["Kabukichō"]}
    resultado = roteiro.montar(catalogo, 1, config)
    noites = [i["nome"] for d in resultado["dias"] for i in d["noite"]]
    dias = [i["nome"] for d in resultado["dias"] for i in d["itens"]]
    assert noites == ["Kabukichō"] and "Kabukichō" not in dias and "Super Potato" in dias
    assert resultado["dias"][-1]["noite"] == []                # sem noite no dia da partida
    assert resultado["noturno"] and resultado["noite_descartados"] == []


def test_eh_noturno():
    assert roteiro.eh_noturno({"nome": "Bar High Five", "tipo": None}, {})
    assert roteiro.eh_noturno({"nome": "Tokyo Sky Tree", "tipo": "torre"}, {})
    assert roteiro.eh_noturno({"nome": "Shinjuku Golden Gai", "tipo": "bairro"}, {"lugares_noturnos": ["Golden Gai"]})
    assert not roteiro.eh_noturno({"nome": "Barcelona Café", "tipo": None}, {})   # "bar" só como palavra
    assert not roteiro.eh_noturno({"nome": "Akihabara", "tipo": "bairro"}, {"lugares_noturnos": ["Golden Gai"]})


def _base(nome, dias):
    return {"nome": nome, "cidade": f"exemplo:{nome}", "raio_km": 80, "dias": dias, "lat": 0, "lon": 0}


def _item(base, horas, periodos=None, importancia=1, nome="Lugar"):
    return {"base": base, "horas": horas, "evento_periodos": periodos, "importancia": importancia, "nome": nome}


def test_dias_por_peso_respeita_o_minimo():
    assert roteiro._dias_por_peso([9, 3], 8) == [5, 3]
    assert roteiro._dias_por_peso([10, 0, 0], 7) == [3, 2, 2]
    assert roteiro._dias_por_peso([1, 1], 3) == [2, 1]        # 3 dias não cabem 2 por base: mínimo 1
    assert roteiro._dias_por_peso([0, 0], 7) is None


def test_sugere_dias_pelos_lugares_curtidos():
    bases = [_base("A", 4), _base("B", 4)]
    itens = [_item(0, 9), _item(0, 9), _item(1, 3)]
    sugestao = roteiro.sugerir_bases(bases, itens, date(2027, 7, 10), 8)
    assert [(b["nome"], b["dias"]) for b in sugestao["bases"]] == [("A", 5), ("B", 3)]
    assert sugestao["motivo"] == "Os dias seguem os lugares curtidos em cada cidade."


def test_sugere_a_ordem_que_pega_o_evento():
    bases = [_base("A", 3), _base("B", 3)]
    # O festival em B é nos dias 1 e 2 da viagem: B tem de vir primeiro.
    itens = [_item(0, 6), _item(1, 6, [("2027-07-10", "2027-07-11")], nome="Festival")]
    sugestao = roteiro.sugerir_bases(bases, itens, date(2027, 7, 10), 6)
    assert [b["nome"] for b in sugestao["bases"]] == ["B", "A"]
    assert "Festival (10/07)" in sugestao["motivo"]


def test_sem_sugestao_quando_ja_esta_bom():
    bases = [_base("A", 3), _base("B", 3)]
    assert roteiro.sugerir_bases(bases, [_item(0, 6), _item(1, 6)], date(2027, 7, 10), 6) is None
    assert roteiro.sugerir_bases([_base("A", 6)], [_item(0, 6)], date(2027, 7, 10), 6) is None


def _lugar(nome, lat, lon, horas=1.0, horario=None, tipo=None):
    return {"nome": nome, "latitude": lat, "longitude": lon, "horas": horas, "horario": horario, "tipo": tipo}


def test_ordem_do_dia_respeita_o_horario():
    # O mercado só funciona de manhã e o bar só à tarde: mesmo mais longe, o mercado vai primeiro.
    bar = _lugar("Bar", 35.0, 139.0, horario="15:00-23:00")
    mercado = _lugar("Mercado", 35.05, 139.05, horario="05:00-11:00")
    templo = _lugar("Templo", 35.01, 139.01)
    ordem, chegadas, fora = roteiro.ordenar_dia([bar, templo, mercado], 9.0)
    assert ordem[0]["nome"] == "Mercado" and ordem[-1]["nome"] == "Bar"
    assert not fora and chegadas[0] == 9.0 and chegadas[-1] >= 15.0      # espera o bar abrir
    _, _, fora = roteiro.ordenar_dia([_lugar("Museu", 35, 139, horas=3, horario="09:00-10:00")], 9.0)
    assert not fora                                                        # visita encurta até fechar
    _, _, fora = roteiro.ordenar_dia([_lugar("Museu", 35, 139, horario="09:00-10:00")], 11.0)
    assert [i["nome"] for i in fora] == ["Museu"]


def test_ordem_do_dia_com_muitos_lugares_usa_2_opt():
    lugares = [_lugar(f"L{n}", 35 + (n % 2) * 0.1, 139 + n * 0.01) for n in range(9)]
    ordem, _, _ = roteiro.ordenar_dia(lugares, 9.0)
    assert sorted(i["nome"] for i in ordem) == sorted(i["nome"] for i in lugares)
    assert roteiro._agenda(ordem, 9.0)[1] <= roteiro._agenda(lugares, 9.0)[1]


def test_janela_e_minutos_de_trem():
    assert roteiro._janela("10:00-17:30") == (10.0, 17.5)
    assert roteiro._janela("18:00-02:00") == (18.0, 26.0)
    assert roteiro._janela(None) is None and roteiro._janela("sempre") is None
    config = {"trens": [["Tóquio", "Quioto", 135], ["Quioto", "Nara", 45]]}
    assert roteiro.minutos_de_trem(config, "Quioto", "Tóquio") == 135
    assert roteiro.minutos_de_trem(config, "quioto", "NARA") == 45
    assert roteiro.minutos_de_trem(config, "Tóquio", "Nara") is None


def test_mergulho_fica_longe_da_partida_e_da_altitude(catalogo):
    _viagem(catalogo, dias=4)
    catalogo.execute("INSERT INTO atracao_tema (chave, tema) VALUES ('exemplo:9', 'mergulho')")   # Shibuya
    catalogo.commit()
    rec.reagir(catalogo, 1, "exemplo:9", "curtir")
    resultado = roteiro.montar(catalogo, 1, {})
    dia = next(d["numero"] for d in resultado["dias"] if any(i["nome"] == "Cruzamento de Shibuya" for i in d["itens"]))
    assert dia <= 2                                                         # 4 dias: nada no 3 nem no 4
    assert all("hora" in i for d in resultado["dias"] for i in d["itens"])

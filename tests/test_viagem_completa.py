"""Várias bases, eventos no dia, dias de fechamento, "Antes de ir", alerta de preço e exportação."""

import json
import subprocess
import time
from datetime import date
from pathlib import Path

from fastapi.testclient import TestClient

from conftest import PAISES
from hermes import antes, cotacoes, exportar, pratico, roteiro, vigia
from hermes import recomendacao as rec
from hermes.api import criar_app

PRATICO_VAZIO = {"fecha": [], "melhor": [], "horario": None, "reserva": False, "antecedencia_dias": None,
                 "como": None, "fonte_url": None}


def _viagem(conexao, dias=5, inicio="2027-07-19", raio=150):
    conexao.execute("UPDATE viagem SET cidade_base = 'exemplo:cidade-1', raio_km = ?, dias = ?, inicio = ?, "
                    "ano = 2027 WHERE id = 1", (raio, dias, inicio))
    conexao.commit()


def _todos_os_itens(resultado):
    return {i["nome"]: d for d in resultado["dias"] for i in d["itens"] + d["noite"]}


# --- Várias bases ------------------------------------------------------------------------

def test_duas_bases_dividem_os_dias_e_os_lugares(catalogo):
    _viagem(catalogo, dias=7)
    catalogo.execute("INSERT INTO viagem_base (viagem_id, ordem, cidade, raio_km, dias) "
                     "VALUES (1, 1, 'exemplo:cidade-2', 80, 3)")
    catalogo.commit()
    regiao = rec.regiao_da_viagem(catalogo, 1)
    assert [(b["nome"], b["dias"]) for b in regiao["bases"]] == [("Tóquio", 4), ("Quioto", 3)]
    deck = {c["nome"]: c for c in rec.listar_cards(catalogo, 1)}
    assert deck["Akihabara"]["base"] == 0 and deck["Fushimi Inari-taisha"]["base"] == 1
    assert deck["Dotonbori"]["base"] == 1 and deck["Dotonbori"]["distancia_km"] < 80      # Osaka, perto de Quioto

    for chave in ("exemplo:9", "exemplo:11", "exemplo:1", "exemplo:5"):   # Shibuya, Super Potato, Fushimi, Kiyomizu
        rec.reagir(catalogo, 1, chave, "curtir")
    resultado = roteiro.montar(catalogo, 1, {})
    onde = _todos_os_itens(resultado)
    assert onde["Cruzamento de Shibuya"]["numero"] <= 4 and onde["Super Potato"]["numero"] <= 4
    assert onde["Fushimi Inari-taisha"]["numero"] >= 5 and onde["Kiyomizu-dera"]["numero"] >= 5
    troca = resultado["dias"][4]
    assert troca["tipo"] == "troca" and troca["titulo"] == "Tóquio → Quioto" and troca["capacidade"] < roteiro.HORAS_DIA
    assert [(b["nome"], b["dias"], b["primeiro_dia"]) for b in resultado["bases"]] == [("Tóquio", 4, 1), ("Quioto", 3, 5)]


def test_api_grava_bases_e_recusa_dias_demais(tmp_path):
    cliente = TestClient(criar_app(tmp_path / "hermes.db", PAISES, tmp_path / "sem_frontend"), base_url="http://127.0.0.1")
    cliente.post("/api/paises/JP/importar")
    for _ in range(50):
        if cliente.get("/api/paises/JP/importacao").json()["situacao"] != "importando":
            break
        time.sleep(0.05)
    base = {"cidade": "exemplo:cidade-3", "raio_km": 80, "dias": 3}
    viagem = cliente.post("/api/viagens", json={"pais": "JP", "nome": "Duas", "dias": 8, "raio_km": 150,
                                                "cidade_base": "exemplo:cidade-1", "bases": [base]}).json()
    assert [(b["nome"], b["dias"]) for b in viagem["bases"]] == [("Osaka", 3)]
    recusa = cliente.patch(f"/api/viagens/{viagem['id']}", json={"dias": 3, "cidade_base": "exemplo:cidade-1",
                                                                 "raio_km": 150, "bases": [base]})
    assert recusa.status_code == 422
    # Sem `bases` no pedido, as bases extras ficam como estão; sem destino, somem.
    assert len(cliente.patch(f"/api/viagens/{viagem['id']}", json={"dias": 9, "cidade_base": "exemplo:cidade-1",
                                                                   "raio_km": 150}).json()["bases"]) == 1
    assert cliente.patch(f"/api/viagens/{viagem['id']}", json={"dias": 9}).json()["bases"] == []
    # A data de chegada manda no mês; trocar o mês desmarca uma chegada de outro mês.
    cliente.put(f"/api/viagens/{viagem['id']}/datas", json={"inicio": "2027-08-13"})
    assert cliente.get(f"/api/viagens/{viagem['id']}").json()["mes"] == 8
    cliente.put(f"/api/viagens/{viagem['id']}/mes", json={"mes": 3})
    assert cliente.get(f"/api/viagens/{viagem['id']}").json()["inicio"] is None
    assert cliente.get(f"/api/viagens/{viagem['id']}/exportar/ics").text.count("BEGIN:VEVENT") == 9
    assert cliente.get(f"/api/viagens/{viagem['id']}/exportar/docx").status_code == 404


# --- Evento no dia exato -------------------------------------------------------------------

def _edicao_comiket(conexao):
    conexao.execute("INSERT INTO evento_edicao (chave, ano, inicio, fim, situacao, fonte_url, verificado_em) "
                    "VALUES ('exemplo:13', 2027, '2027-08-14', '2027-08-15', 'confirmada', 'https://comiket', '2026-11-09')")
    conexao.commit()


def test_evento_com_data_entra_no_dia_em_que_acontece(catalogo):
    _viagem(catalogo, dias=5, inicio="2027-08-12")
    _edicao_comiket(catalogo)
    for chave in ("exemplo:13", "exemplo:9", "exemplo:6"):
        rec.reagir(catalogo, 1, chave, "curtir")
    resultado = roteiro.montar(catalogo, 1, {})
    dia = _todos_os_itens(resultado)["Comiket"]
    assert dia["data"] == "2027-08-14" and dia["semana"] == "sábado"
    assert next(i for i in dia["itens"] if i["nome"] == "Comiket")["data_fixa"]
    assert resultado["datas_definidas"] and resultado["inicio"] == "2027-08-12" and resultado["fim"] == "2027-08-16"


def test_evento_fora_das_datas_sai_e_vira_aviso_e_sem_data_a_chegada_e_sugerida(catalogo):
    _viagem(catalogo, dias=5, inicio="2027-08-18")
    _edicao_comiket(catalogo)
    rec.reagir(catalogo, 1, "exemplo:13", "curtir")
    resultado = roteiro.montar(catalogo, 1, {})
    assert "Comiket" not in _todos_os_itens(resultado)
    assert any("Comiket" in a and "3 dias" in a for a in resultado["avisos"])

    catalogo.execute("UPDATE viagem SET inicio = NULL, mes = 8 WHERE id = 1")
    catalogo.commit()
    sugerido = roteiro.montar(catalogo, 1, {})
    assert not sugerido["datas_definidas"] and sugerido["inicio"] == "2027-08-13"      # véspera do evento
    assert _todos_os_itens(sugerido)["Comiket"]["data"] == "2027-08-14"


# --- Dias de fechamento ----------------------------------------------------------------------

def test_lugar_nao_cai_no_dia_em_que_fecha(catalogo):
    _viagem(catalogo, dias=3, inicio="2027-07-19")           # segunda, terça e quarta
    rec.reagir(catalogo, 1, "exemplo:10", "curtir")            # Museu Ghibli
    assert _todos_os_itens(roteiro.montar(catalogo, 1, {}))["Museu Ghibli"]["semana"] == "terça"   # o dia cheio
    pratico.gravar(catalogo, "exemplo:10", {**PRATICO_VAZIO, "fecha": [1], "horario": "10:00-18:00"})
    resultado = roteiro.montar(catalogo, 1, {})
    dia = _todos_os_itens(resultado)["Museu Ghibli"]
    assert dia["semana"] != "terça" and dia["itens"][0]["horario"] == "10:00-18:00" and dia["itens"][0]["fecha"] == [1]

    pratico.gravar(catalogo, "exemplo:10", {**PRATICO_VAZIO, "melhor": [5]})      # só aos sábados
    resultado = roteiro.montar(catalogo, 1, {})
    assert any("Museu Ghibli funciona aos sábados" in a for a in resultado["avisos"])
    roteiro.ajustar(catalogo, 1, "exemplo:10", 2)
    pratico.gravar(catalogo, "exemplo:10", {**PRATICO_VAZIO, "fecha": [1]})
    assert any("costuma fechar às terças" in a for a in roteiro.montar(catalogo, 1, {})["avisos"])


def test_validar_pratico_descarta_formato_ruim():
    bom = pratico.validar({"fecha": [1, 1, "x", 9], "melhor": [], "horario": "10:00-17:00", "reserva": True,
                           "antecedencia_dias": 30, "como": " Ingressos no site. ", "fonte": "https://ghibli"})
    assert bom == {"fecha": [1], "melhor": [], "horario": "10:00-17:00", "reserva": True, "antecedencia_dias": 30,
                   "como": "Ingressos no site.", "fonte_url": "https://ghibli"}
    ruim = pratico.validar({"fecha": [0, 1, 2, 3, 4, 5], "melhor": [4, 5], "horario": "o dia todo", "reserva": "sim",
                            "antecedencia_dias": 9999, "fonte": "ghibli"})
    assert ruim == {**PRATICO_VAZIO, "melhor": [4, 5]}


def test_pendentes_do_pratico_pulam_lugar_aberto_e_o_que_ja_foi_pesquisado(catalogo):
    _viagem(catalogo)
    for chave in ("exemplo:2", "exemplo:10", "exemplo:9"):      # Akihabara é bairro: não se pesquisa
        rec.reagir(catalogo, 1, chave, "curtir")
    assert {c["nome"] for c in pratico.pendentes(catalogo, 1)} == {"Museu Ghibli", "Cruzamento de Shibuya"}
    pratico.gravar(catalogo, "exemplo:10", PRATICO_VAZIO)
    assert {c["nome"] for c in pratico.pendentes(catalogo, 1)} == {"Cruzamento de Shibuya"}
    pratico.gravar(catalogo, "exemplo:9", PRATICO_VAZIO, agora="2026-01-01T00:00:00")      # velho: refaz
    assert len(pratico.pendentes(catalogo, 1, hoje=date(2026, 11, 9))) == 1


# --- Antes de ir e avisos ----------------------------------------------------------------------

CONFIG = {"antes_de_ir": [
    {"chave": "passagem", "nome": "Comprar a passagem", "dias_antes": 90, "texto": "Veja as opções."},
    {"chave": "noronha", "nome": "Taxa de Noronha", "dias_antes": 7, "cidades": ["wikidata:Q175057"]},
]}


def test_antes_de_ir_junta_reservas_e_itens_do_pais(catalogo):
    _viagem(catalogo, dias=3, inicio="2027-07-19")
    rec.reagir(catalogo, 1, "exemplo:10", "curtir")
    pratico.gravar(catalogo, "exemplo:10", {**PRATICO_VAZIO, "reserva": True, "antecedencia_dias": 30,
                                            "como": "Vende no dia 10 do mês anterior.", "fonte_url": "https://ghibli"})
    lista = antes.montar(catalogo, 1, CONFIG, hoje=date(2027, 4, 20))
    itens = {i["chave"]: i for i in lista["itens"]}
    assert set(itens) == {"geral:passagem", "exemplo:10"}                   # o de Noronha não vale para Tóquio
    assert itens["geral:passagem"]["data"] == "2027-04-20" and itens["geral:passagem"]["situacao"] == "agora"
    ghibli = itens["exemplo:10"]
    assert ghibli["data"] == "2027-06-20" and ghibli["visita"] == "2027-07-20" and ghibli["situacao"] == "depois"
    antes.marcar(catalogo, 1, "geral:passagem", True)
    depois = antes.montar(catalogo, 1, CONFIG, hoje=date(2027, 4, 20))
    assert depois["feitos"] == 1 and depois["itens"][-1]["chave"] == "geral:passagem"      # feitos vão para o fim


def test_vigia_avisa_prazo_uma_vez_e_queda_de_preco(catalogo):
    _viagem(catalogo, dias=3, inicio="2027-07-19")
    precos = [10000]

    def kiwi(url, ferramenta, argumentos):
        return {"currency": "BRL", "itineraries": [{"price": precos[0], "bookingUrl": "https://kiwi/1",
                                                    "outbound": {}, "inbound": {}}]}

    paises = {"JP": CONFIG}

    def dia(numero, preco):
        catalogo.execute("DELETE FROM cotacao")
        precos[0] = preco
        return vigia.rodar(catalogo, paises, date(2027, 4, numero), kiwi)

    catalogo.execute("UPDATE alvo_preco SET ativo = 0")      # só a viagem com data neste teste

    primeiro = vigia.rodar(catalogo, paises, date(2027, 4, 20), kiwi)
    assert len(primeiro) == 1 and "Comprar a passagem, até 20/04" in primeiro[0]     # prazo; preço sem histórico
    queda = dia(21, 9800)                                                               # menor já visto: avisa
    assert len(queda) == 1 and "menor preço já visto, R$ 9.800" in queda[0] and "antes: R$ 10.000" in queda[0]
    assert dia(22, 9900) == [] and dia(23, 9800) == []                                  # subiu, ou empatou: não
    assert "R$ 9.000" in dia(24, 9000)[0]
    assert [p["preco"] for p in cotacoes.historico_precos(catalogo, 1)] == [10000, 9800, 9900, 9800, 9000]
    assert len(vigia.avisos(catalogo)) == 3
    # Para a Caixa de Avisos da GAIA vão todos, com o tipo, até ela marcar como enviados.
    pendentes = vigia.pendentes_discord(catalogo)
    assert [p["tipo"] for p in pendentes] == ["prazo", "preco", "preco"]
    assert "já visto, R$ 9.800" in pendentes[1]["texto"] and "já visto, R$ 9.000" in pendentes[2]["texto"]
    # A frase que a Gala fala: sem "R$", código de aeroporto nem data em número.
    assert "menor preço já visto: 9.800 reais." in pendentes[1]["fala"] and "R$" not in pendentes[1]["fala"]
    assert pendentes[0]["fala"].endswith("Comprar a passagem até 20 de abril.")
    vigia.marcar_enviado_discord(catalogo, pendentes[0]["id"])
    assert len(vigia.pendentes_discord(catalogo)) == 2
    vigia.marcar_lido(catalogo, vigia.avisos(catalogo, 1)[0]["id"])
    assert len(vigia.avisos(catalogo)) == 2
    # Alerta desligado: o preço não é mais conferido; viagem que já começou sai da vigia.
    catalogo.execute("UPDATE viagem SET alerta_preco = 0 WHERE id = 1")
    assert dia(25, 5000) == []
    assert vigia.rodar(catalogo, paises, date(2027, 7, 20), kiwi) == []


def test_rota_da_vigia_roda_uma_vez_por_dia(tmp_path, monkeypatch):
    rodadas = []
    monkeypatch.setattr(vigia, "rodar", lambda conexao, paises: rodadas.append(1) or [])
    cliente = TestClient(criar_app(tmp_path / "hermes.db", PAISES, tmp_path / "sem_frontend"), base_url="http://127.0.0.1")
    assert cliente.post("/api/vigia").json() == [] and cliente.post("/api/vigia").json() == []
    assert len(rodadas) == 1
    # O dia fica no banco: o servidor reiniciado não roda de novo.
    reiniciado = TestClient(criar_app(tmp_path / "hermes.db", PAISES, tmp_path / "sem_frontend"), base_url="http://127.0.0.1")
    assert reiniciado.post("/api/vigia").json() == [] and len(rodadas) == 1


def test_encerrar_so_da_propria_maquina(tmp_path):
    app = criar_app(tmp_path / "hermes.db", PAISES, tmp_path / "sem_frontend")
    pedidos = []
    app.state.encerrar = lambda: pedidos.append(1)
    assert TestClient(app, base_url="http://127.0.0.1").post("/api/encerrar").status_code == 403      # o TestClient vem de "testclient"
    assert TestClient(app, client=("127.0.0.1", 50000), base_url="http://127.0.0.1").post("/api/encerrar").json() == {"ok": True}
    assert pedidos == [1]


def test_hotel_por_base_e_transporte_entre_bases(catalogo, monkeypatch):
    _viagem(catalogo, dias=7)
    catalogo.execute("INSERT INTO viagem_base (viagem_id, ordem, cidade, raio_km, dias) "
                     "VALUES (1, 1, 'exemplo:cidade-3', 80, 3)")
    catalogo.commit()
    monkeypatch.setattr(cotacoes, "cambio_para_real", lambda conexao, moeda: 0.04)
    buscas = []

    def falso(url, ferramenta, argumentos):
        if "trivago" in url:
            buscas.append((argumentos["arrival"], argumentos["departure"]))
            return {"output": [{"accommodation_id": "1", "accommodation_name": "Hotel", "review_rating": "8",
                                "review_count": "100", "deals": [{"price_per_stay": "R$ 1.000", "deal_url": "x"}]}]}
        return {"currency": "BRL", "itineraries": []}

    config = {"custos": {"moeda": "JPY", "comida_dia": [0, 0], "transporte_dia": [0, 0], "ingressos": {},
                         "entre_bases_km": [25, 40]}}
    resultado = cotacoes.montar(catalogo, 1, config, [], [], falso)
    assert buscas == [("2027-07-19", "2027-07-23"), ("2027-07-23", "2027-07-25")]      # 4 noites e 2 noites
    assert [(b["nome"], b["noites"]) for b in resultado["bases"]] == [("Tóquio", 4), ("Osaka", 2)]
    partes = resultado["orcamento"]["partes"]
    assert partes["hospedagem"] == [2000, 2000]
    assert 700 < partes["trens"][0] < 900 and partes["trens"][1] > partes["trens"][0]   # ~800 km


def test_passe_de_trem_so_quando_compensa(monkeypatch):
    monkeypatch.setattr(cotacoes, "taxa_efetiva", lambda conexao, moeda: (0.04, 0.04))
    config = {"custos": {"moeda": "JPY", "entre_bases_km": [25, 40]},
              "passe_trem": {"nome": "JR Pass", "precos": {"7": 50000, "14": 80000}}}
    toquio = {"cidade": "t", "nome": "Tóquio", "lat": 35.6895, "lon": 139.6917}
    osaka = {"cidade": "o", "nome": "Osaka", "lat": 34.6937, "lon": 135.5023}
    quioto = {"latitude": 35.0116, "longitude": 135.7681}
    dias = [{"numero": 1, "tipo": "cidade", "itens": []}, {"numero": 4, "tipo": "troca", "itens": []},
            {"numero": 7, "tipo": "cidade", "itens": []}]
    # Só ida e volta a Osaka (~800 km, ¥20.000 no mínimo): o passe de ¥50.000 não compensa.
    so_bases = cotacoes.passe_de_trem(None, config, [toquio, osaka], dias)
    assert so_bases["passe"] is None and 700 < so_bases["avulso"][0] < 900
    # Com três bate-voltas de Tóquio a Quioto (~370 km cada trecho), passa de ¥75.000: entra o de 7 dias.
    bate_voltas = [{"numero": n, "tipo": "bate-volta", "base_indice": 0, "itens": [quioto]} for n in (2, 3, 5)]
    com_passe = cotacoes.passe_de_trem(None, config, [toquio, osaka], sorted(dias + bate_voltas, key=lambda d: d["numero"]))
    assert com_passe["passe"] == {"nome": "JR Pass de 7 dias", "preco": 2000, "dias": 7}
    orcamento = cotacoes.orcamento([], [], {}, None, trem=com_passe)
    assert orcamento["partes"] == {"passe_trem": [2000, 2000]} and orcamento["trens_avulso"] == com_passe["avulso"]
    # Trem longo espalhado por mais dias que o maior passe: fica o avulso.
    longe = [{"numero": 20, "tipo": "bate-volta", "base_indice": 0, "itens": [quioto]}]
    assert cotacoes.passe_de_trem(None, config, [toquio, osaka], dias + bate_voltas + longe)["passe"] is None


def test_volta_pela_ultima_base(catalogo, monkeypatch):
    _viagem(catalogo, dias=7)
    catalogo.execute("INSERT INTO viagem_base (viagem_id, ordem, cidade, raio_km, dias) "
                     "VALUES (1, 1, 'exemplo:cidade-3', 80, 3)")
    catalogo.commit()
    monkeypatch.setattr(cotacoes, "cambio_para_real", lambda conexao, moeda: 0.04)
    pedidos = []

    def falso(url, ferramenta, argumentos):
        if "trivago" in url:
            return {"output": []}
        pedidos.append((argumentos["flyFrom"], argumentos["flyTo"], "returnDate" in argumentos))
        trecho = {"departureTime": "2027-07-18T10:00", "stops": 1, "route": [], "segments": [{"carrierName": "Cia"}]}
        if "returnDate" in argumentos:
            return {"itineraries": [{"price": 9000, "bookingUrl": "ida-e-volta", "outbound": trecho, "inbound": trecho}]}
        preco = 3000 if argumentos["flyFrom"] == "São Paulo" else 4000
        return {"itineraries": [{"price": preco, "bookingUrl": f"so-ida-{argumentos['flyFrom']}", "outbound": trecho},
                                {"price": preco + 1500, "bookingUrl": f"cara-{argumentos['flyFrom']}", "outbound": trecho}]}

    config = {"custos": {"moeda": "JPY", "comida_dia": [0, 0], "transporte_dia": [0, 0], "ingressos": {},
                         "entre_bases_km": [25, 40]},
              "aeroportos": {"exemplo:cidade-1": "Tokyo", "exemplo:cidade-3": "Osaka"}}
    resultado = cotacoes.montar(catalogo, 1, config, [], [], falso)
    assert sorted(pedidos) == [("Osaka", "São Paulo", False), ("São Paulo", "Tokyo", False), ("São Paulo", "Tokyo", True)]
    voos = resultado["voos"]
    assert [v["preco"] for v in voos] == [7000, 8500, 8500, 9000]   # 3000 + 4000 é a mais barata
    assert voos[0]["volta_por"] == "Osaka" and voos[0]["link_volta"] == "so-ida-Osaka"
    assert "volta_por" not in voos[3]
    ida_e_volta = resultado["orcamento"]["partes"]["trens"]

    # Escolhida a volta por Osaka, o trem de volta a Tóquio sai do orçamento.
    catalogo.execute("UPDATE viagem SET voo = ? WHERE id = 1", (json.dumps(voos[0]),))
    catalogo.commit()
    so_ida = cotacoes.montar(catalogo, 1, config, [], [], falso)["orcamento"]["partes"]["trens"]
    assert so_ida[0] < ida_e_volta[0] / 1.5


# --- Exportar ----------------------------------------------------------------------------------

def test_exporta_calendario_mapa_e_pagina(catalogo):
    _viagem(catalogo, dias=3, inicio="2027-07-19")
    for chave in ("exemplo:9", "exemplo:11"):
        rec.reagir(catalogo, 1, chave, "curtir")
    dados = roteiro.montar(catalogo, 1, {})
    calendario = exportar.ics(dados, "Japão; 2027", 1)
    assert calendario.count("BEGIN:VEVENT") == 3 and "DTSTART;VALUE=DATE:20270719" in calendario
    assert "Japão\\; 2027" in calendario and all(len(l.encode()) <= 75 for l in calendario.split("\r\n"))
    mapa = exportar.kml(dados, "Japão & cia")
    assert mapa.count("<Placemark>") == 2 and "Japão &amp; cia" in mapa and "139.700500,35.659500" in mapa
    pagina = exportar.html(dados, antes.montar(catalogo, 1, CONFIG, dados_roteiro=dados), "Japão <2027>")
    assert "Japão &lt;2027&gt;" in pagina and "Cruzamento de Shibuya" in pagina and "Antes de ir" in pagina
    # A hora prevista de cada lugar vai nos três, como na tela; dia vazio diz só "Dia livre".
    lugar = next(i for d in dados["dias"] for i in d["itens"] if i["nome"] == "Cruzamento de Shibuya")
    assert f"{lugar['hora']} Cruzamento de Shibuya" in calendario.replace("\r\n ", "")
    assert f"às {lugar['hora']}" in mapa and f"{lugar['hora']}</span> Cruzamento de Shibuya" in pagina
    assert "Dia livre" in pagina and "0 h de passeio" not in pagina


def test_exportar_html_baixa_e_janela_sobe_o_servidor(tmp_path, monkeypatch):
    from hermes import janela

    cliente = TestClient(criar_app(tmp_path / "hermes.db", PAISES, tmp_path / "sem_frontend"), base_url="http://127.0.0.1")
    viagem = cliente.post("/api/viagens", json={"pais": "JP", "nome": "Uma"}).json()
    resposta = cliente.get(f"/api/viagens/{viagem['id']}/exportar/html")
    assert resposta.headers["content-disposition"].startswith("attachment") and resposta.text.startswith("<!doctype")
    chamadas = []
    monkeypatch.setattr(janela.subprocess, "Popen", lambda *a, **k: chamadas.append(a[0]))
    monkeypatch.setattr(janela, "servidor_respondendo", lambda: True)
    janela.subir_servidor()
    monkeypatch.setattr(janela, "servidor_respondendo", lambda: False)
    janela.subir_servidor()
    assert len(chamadas) == 1 and chamadas[0][1:] == ["-m", "hermes.main"]


def test_exportar_pdf_pelo_edge(tmp_path, monkeypatch):
    """O Edge é trocado por um falso: a suíte não depende dele nem espera por ele."""
    cliente = TestClient(criar_app(tmp_path / "hermes.db", PAISES, tmp_path / "sem_frontend"), base_url="http://127.0.0.1")
    viagem = cliente.post("/api/viagens", json={"pais": "JP", "nome": "Uma"}).json()
    rota, comandos = f"/api/viagens/{viagem['id']}/exportar/pdf", []

    def edge_falso(comando, **opcoes):
        comandos.append(comando)
        destino = next(a.split("=", 1)[1] for a in comando if a.startswith("--print-to-pdf="))
        Path(destino).write_bytes(b"%PDF-1.4 teste")
        return subprocess.CompletedProcess(comando, 0, stderr=b"")

    monkeypatch.setattr(exportar, "_edge", lambda: Path("msedge.exe"))
    monkeypatch.setattr(exportar.subprocess, "run", edge_falso)
    resposta = cliente.get(rota)
    assert resposta.content.startswith(b"%PDF") and resposta.headers["content-type"] == "application/pdf"
    assert resposta.headers["content-disposition"].endswith('.pdf"')
    perfil = next(a.split("=", 1)[1] for a in comandos[0] if a.startswith("--user-data-dir="))
    assert not Path(perfil).parent.exists()          # a pasta temporária, com a página, some no fim

    # Edge que sai sem gravar, que trava ou que não existe: erro com texto para a tela.
    def travado(comando, **opcoes):
        raise subprocess.TimeoutExpired(comando, 60)

    monkeypatch.setattr(exportar.subprocess, "run", lambda c, **o: subprocess.CompletedProcess(c, 1, stderr=b"x"))
    assert cliente.get(rota).status_code == 503
    monkeypatch.setattr(exportar.subprocess, "run", travado)
    assert "não ficou pronto" in cliente.get(rota).json()["detail"]
    monkeypatch.setattr(exportar, "_edge", lambda: None)
    assert "Edge" in cliente.get(rota).json()["detail"]

"""`POST /api/planejar` (pedido da Gala) e o destino da janela."""

import pytest
from fastapi.testclient import TestClient

from hermes import janela
from hermes.api import criar_app
from hermes.catalogo import importar_pais

from conftest import PAISES

PAISES_2 = {**PAISES, "BR": {"nome": "Brasil", "moeda": "BRL", "provedores": {}}}


@pytest.fixture
def cliente(tmp_path):
    app = criar_app(tmp_path / "hermes.db", PAISES_2, tmp_path / "sem_frontend")
    importar_pais(app.state.conexao, "JP", PAISES["JP"])
    return TestClient(app, base_url="http://127.0.0.1")


def planejar(cliente, destino, **resto):
    resposta = cliente.post("/api/planejar", json={"destino": destino, **resto})
    assert resposta.status_code == 200, resposta.text
    return resposta.json()


def test_cria_so_com_o_que_foi_dito_e_nao_repete(cliente):
    criada = planejar(cliente, "japao")
    assert criada["situacao"] == "criada" and criada["viagem"]["nome"] == "Japão"
    viagem = cliente.get(f"/api/viagens/{criada['viagem']['id']}").json()
    assert [viagem[c] for c in ("dias", "mes", "ano", "inicio", "origem", "cidade_base", "raio_km")] == [None] * 7

    # O mesmo pedido, mesmo com outros dados, abre a que existe sem mudar nada nela.
    de_novo = planejar(cliente, "Japão", dias=20, mes=5, ano=2027, nova=True)
    assert de_novo == {"situacao": "existente", "viagem": criada["viagem"]}
    assert cliente.get(f"/api/viagens/{viagem['id']}").json() == viagem
    assert len(cliente.get("/api/viagens").json()) == 1


def test_cidade_com_dias_e_mes(cliente):
    criada = planejar(cliente, "Quioto, Japão", dias=10, mes=5, ano=2027)
    viagem = cliente.get(f"/api/viagens/{criada['viagem']['id']}").json()
    assert (viagem["nome"], viagem["cidade_base_nome"], viagem["raio_km"]) == ("Quioto", "Quioto", 150)
    assert (viagem["dias"], viagem["mes"], viagem["ano"]) == (10, 5, 2027)
    assert planejar(cliente, "quioto")["situacao"] == "existente"
    assert planejar(cliente, "Japão")["viagem"]["id"] == viagem["id"]      # a única ao país


def test_outra_cidade_do_pais_pergunta_antes(cliente):
    japao = planejar(cliente, "Japão")["viagem"]
    resposta = planejar(cliente, "Quioto")
    assert resposta == {"situacao": "outra_cidade", "destino": "Quioto", "viagens": [japao]}
    assert len(cliente.get("/api/viagens").json()) == 1
    assert planejar(cliente, "Quioto", nova=True)["situacao"] == "criada"
    assert planejar(cliente, "Japão")["viagem"] == japao                    # o nome exato decide


def test_varias_viagens_ao_destino(cliente):
    for nome in ("Primavera", "Outono"):
        cliente.post("/api/viagens", json={"pais": "JP", "nome": nome})
    resposta = planejar(cliente, "Japão")
    assert resposta["situacao"] == "varias" and [v["nome"] for v in resposta["viagens"]] == ["Outono", "Primavera"]
    assert planejar(cliente, "primavera")["viagem"]["nome"] == "Primavera"


def test_destino_fora_do_catalogo_nao_cria(cliente):
    assert planejar(cliente, "Itália") == {"situacao": "sem_destino", "paises": ["Japão", "Brasil"]}
    assert planejar(cliente, "日本")["situacao"] == "sem_destino"
    assert planejar(cliente, "Brasil") == {"situacao": "sem_catalogo", "destino": "Brasil", "pais": "Brasil"}
    assert cliente.post("/api/planejar", json={"destino": ""}).status_code == 422
    assert cliente.get("/api/viagens").json() == []


def test_janela_espera_a_pagina_para_navegar(tmp_path, monkeypatch):
    class Pagina:
        pronta = False
        chamadas: list[str] = []

        def evaluate_js(self, codigo):
            self.chamadas.append(codigo)
            return self.pronta

    monkeypatch.setattr(janela, "PASTA_DADOS", tmp_path)
    monkeypatch.setattr(janela, "CAMINHO_DESTINO", tmp_path / "janela_destino.txt")
    pagina = Pagina()
    janela.ir_ao_destino(pagina)
    assert pagina.chamadas == []                       # sem pedido, não mexe na página
    janela.pedir_destino("viagem/3")
    janela.ir_ao_destino(pagina)
    assert janela.CAMINHO_DESTINO.exists() and 'irPara("viagem/3")' in pagina.chamadas[-1]
    pagina.pronta = True
    janela.ir_ao_destino(pagina)
    assert not janela.CAMINHO_DESTINO.exists()

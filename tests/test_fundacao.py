import pytest
from fastapi.testclient import TestClient

from hermes import banco
from hermes.api import criar_app
from hermes.catalogo import importar_lugares
from hermes.provedores import provedores_do_pais, provedores_registrados

PAISES = {"JP": {"nome": "Japão", "moeda": "JPY", "provedores": {"lugares": ["exemplo"]}}}


@pytest.fixture
def conexao():
    conexao = banco.conectar(":memory:")
    banco.sincronizar_paises(conexao, PAISES)
    yield conexao
    conexao.close()


def test_esquema_criado_com_versao(conexao):
    assert banco.versao(conexao) == banco.VERSAO_ESQUEMA
    # Abrir de novo não duplica a versão.
    banco._criar_esquema(conexao)
    assert conexao.execute("SELECT COUNT(*) FROM versao_esquema").fetchone()[0] == 1


def test_provedor_exemplo_registrado():
    assert "exemplo" in provedores_registrados()["lugares"]


def test_provedor_desconhecido_no_pais_falha():
    with pytest.raises(ValueError):
        provedores_do_pais("lugares", {"provedores": {"lugares": ["inexistente"]}})


def test_importacao_grava_bruto_catalogo_e_fonte(conexao):
    assert importar_lugares(conexao, "JP", PAISES["JP"]) == 3
    assert conexao.execute("SELECT COUNT(*) FROM importacao_bruta").fetchone()[0] == 3
    linha = conexao.execute(
        "SELECT f.tipo FROM atracao a JOIN fonte f ON f.id = a.fonte_id WHERE a.chave = 'exemplo:1'"
    ).fetchone()
    assert linha["tipo"] == "exemplo"


def test_reimportacao_preserva_reacoes(conexao):
    importar_lugares(conexao, "JP", PAISES["JP"])
    conexao.execute("INSERT INTO viagem (id, pais, nome, criado_em) VALUES (1, 'JP', 'Teste', '2026-11-03')")
    conexao.execute(
        "INSERT INTO reacao (viagem_id, entidade, chave, tipo, criado_em) "
        "VALUES (1, 'atracao', 'exemplo:2', 'curtir', '2026-11-03')"
    )
    conexao.commit()

    importar_lugares(conexao, "JP", PAISES["JP"])

    assert conexao.execute("SELECT COUNT(*) FROM atracao").fetchone()[0] == 3
    assert conexao.execute("SELECT tipo FROM reacao WHERE chave = 'exemplo:2'").fetchone()["tipo"] == "curtir"


def test_evento_rejeita_estado_invalido(conexao):
    with pytest.raises(Exception):
        conexao.execute(
            "INSERT INTO evento (chave, pais, nome, categoria, estado_edicao, tipo_data, recorrencia, "
            "atualizado_em) VALUES ('x', 'JP', 'X', 'festival', 'talvez', 'oficial', 'anual', '2026-11-03')"
        )


def test_api_saude_paises_e_atracoes(tmp_path):
    cliente = TestClient(criar_app(tmp_path / "hermes.db", PAISES, tmp_path / "sem_frontend"))
    assert cliente.get("/api/saude").json()["status"] == "ok"
    assert cliente.get("/api/paises").json() == [{"codigo": "JP", "nome": "Japão", "moeda": "JPY"}]
    assert cliente.post("/api/paises/JP/importar").json() == {"importadas": 3}
    atracoes = cliente.get("/api/paises/JP/atracoes").json()
    assert {a["nome"] for a in atracoes} == {"Fushimi Inari-taisha", "Akihabara", "Dotonbori"}
    assert cliente.get("/api/paises/XX/atracoes").status_code == 404

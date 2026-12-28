import pytest

from hermes import banco
from hermes.catalogo import importar_pais

PAISES = {
    "JP": {
        "nome": "Japão",
        "moeda": "JPY",
        "provedores": {"cidades": ["exemplo"], "lugares": ["exemplo"]},
    }
}


@pytest.fixture
def conexao():
    conexao = banco.conectar(":memory:")
    banco.sincronizar_paises(conexao, PAISES)
    yield conexao
    conexao.close()


@pytest.fixture
def catalogo(conexao):
    """Banco com o catálogo de exemplo importado e uma viagem (id 1) ao Japão."""
    importar_pais(conexao, "JP", PAISES["JP"])
    conexao.execute("INSERT INTO viagem (id, pais, nome, criado_em) VALUES (1, 'JP', 'Teste', '2026-11-03')")
    conexao.commit()
    return conexao


@pytest.fixture(autouse=True)
def commons_sem_rede(monkeypatch):
    """Importação e vigia completam as fotos no fim: nos testes, sem consultar a Commons."""
    monkeypatch.setattr("hermes.fotos.procurar", lambda lugares, progresso=None: ({}, set()))

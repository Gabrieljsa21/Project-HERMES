import sqlite3
import time

import pytest
from fastapi.testclient import TestClient

from conftest import PAISES
from hermes import banco
from hermes.api import criar_app
from hermes.catalogo import cidade_mais_proxima, importar_pais
from hermes.provedores import CidadeImportada, Fonte, provedores_do_pais, provedores_registrados


def test_esquema_criado_com_versao(conexao):
    assert banco.versao(conexao) == banco.VERSAO_ESQUEMA
    # Abrir de novo não duplica a versão.
    banco._criar_esquema(conexao)
    assert conexao.execute("SELECT COUNT(*) FROM versao_esquema").fetchone()[0] == 1


def test_migracao_da_versao_1(tmp_path):
    caminho = tmp_path / "antigo.db"
    antigo = sqlite3.connect(caminho)
    antigo.executescript(
        "CREATE TABLE versao_esquema (versao INTEGER NOT NULL); INSERT INTO versao_esquema VALUES (1);"
        "CREATE TABLE cidade (chave TEXT PRIMARY KEY, pais TEXT NOT NULL, regiao TEXT, nome TEXT NOT NULL,"
        " latitude REAL, longitude REAL, fonte_id INTEGER);"
    )
    antigo.commit()
    antigo.close()

    conexao = banco.conectar(caminho)
    assert banco.versao(conexao) == banco.VERSAO_ESQUEMA
    colunas = {linha["name"] for linha in conexao.execute("PRAGMA table_info(cidade)")}
    assert "populacao" in colunas


def test_provedores_registrados():
    registrados = provedores_registrados()
    assert {"exemplo", "wikidata"} <= set(registrados["lugares"])
    assert {"exemplo", "wikidata"} <= set(registrados["cidades"])


def test_provedor_desconhecido_no_pais_falha():
    with pytest.raises(ValueError):
        provedores_do_pais("lugares", {"provedores": {"lugares": ["inexistente"]}})


def test_cidade_mais_proxima():
    fonte = Fonte(provedor="teste", tipo="exemplo", confianca="baixa")
    cidades = [CidadeImportada("a", "Quioto", fonte, 35.0116, 135.7681),
               CidadeImportada("b", "Tóquio", fonte, 35.6895, 139.6917)]
    assert cidade_mais_proxima(34.9671, 135.7727, cidades) == "a"
    # Monte Fuji fica a mais de 80 km de Quioto e de Tóquio.
    assert cidade_mais_proxima(35.3606, 138.7274, cidades) is None
    assert cidade_mais_proxima(None, None, cidades) is None


def test_importacao_grava_bruto_catalogo_cidades_e_fonte(catalogo):
    assert catalogo.execute("SELECT COUNT(*) FROM importacao_bruta").fetchone()[0] == 13
    assert catalogo.execute("SELECT COUNT(*) FROM cidade").fetchone()[0] == 3
    assert catalogo.execute("SELECT COUNT(*) FROM regiao").fetchone()[0] == 3
    linha = catalogo.execute(
        "SELECT f.tipo, c.nome AS cidade FROM atracao a JOIN fonte f ON f.id = a.fonte_id "
        "JOIN cidade c ON c.chave = a.cidade WHERE a.nome = 'Fushimi Inari-taisha'"
    ).fetchone()
    assert (linha["tipo"], linha["cidade"]) == ("exemplo", "Quioto")


def test_reimportacao_preserva_reacoes_e_nao_acumula_fontes(catalogo):
    catalogo.execute(
        "INSERT INTO reacao (viagem_id, entidade, chave, tipo, criado_em) "
        "VALUES (1, 'atracao', 'exemplo:2', 'curtir', '2026-11-03')"
    )
    catalogo.commit()
    fontes_antes = catalogo.execute("SELECT COUNT(*) FROM fonte").fetchone()[0]

    importar_pais(catalogo, "JP", PAISES["JP"])

    assert catalogo.execute("SELECT COUNT(*) FROM atracao").fetchone()[0] == 13
    assert catalogo.execute("SELECT tipo FROM reacao WHERE chave = 'exemplo:2'").fetchone()["tipo"] == "curtir"
    assert catalogo.execute("SELECT COUNT(*) FROM fonte").fetchone()[0] == fontes_antes


def test_evento_rejeita_estado_invalido(conexao):
    with pytest.raises(sqlite3.IntegrityError):
        conexao.execute(
            "INSERT INTO evento (chave, pais, nome, categoria, estado_edicao, tipo_data, recorrencia, "
            "atualizado_em) VALUES ('x', 'JP', 'X', 'festival', 'talvez', 'oficial', 'anual', '2026-11-03')"
        )


def test_api_fluxo_completo(tmp_path):
    cliente = TestClient(criar_app(tmp_path / "hermes.db", PAISES, tmp_path / "sem_frontend"), base_url="http://127.0.0.1")
    assert cliente.get("/api/saude").json()["status"] == "ok"

    cliente.post("/api/paises/JP/importar")
    for _ in range(50):
        estado = cliente.get("/api/paises/JP/importacao").json()
        if estado["situacao"] != "importando":
            break
        time.sleep(0.05)
    assert estado["situacao"] == "concluida", estado
    assert cliente.get("/api/paises").json()[0]["atracoes"] == 13

    assert cliente.get("/api/perfil").json()["definido"] is False
    assert cliente.put("/api/perfil/interesses", json={"categorias": ["cultura"]}).json()["pesos"]["cultura"] > 1
    assert cliente.put("/api/perfil/interesses", json={"categorias": ["inexistente"]}).status_code == 422

    viagem = cliente.post("/api/viagens", json={"pais": "JP", "nome": "Japão 2027"}).json()
    deck = cliente.get(f"/api/viagens/{viagem['id']}/deck", params={"quantidade": 10}).json()
    lugares = [c for c in deck if c["especie"] == "lugar"]
    assert deck[0]["especie"] == "tipo" and lugares[0]["categoria"] == "cultura"

    chave = lugares[0]["chave"]
    assert cliente.post(f"/api/viagens/{viagem['id']}/reacoes", json={"chave": chave, "tipo": "curtir"}).json()["ok"]
    assert cliente.post(f"/api/viagens/{viagem['id']}/reacoes", json={"chave": chave, "tipo": "x"}).status_code == 422
    curtidas = cliente.get(f"/api/viagens/{viagem['id']}/cards", params={"reacao": "curtir"}).json()
    assert [c["chave"] for c in curtidas] == [chave]
    assert cliente.get(f"/api/viagens/{viagem['id']}").json()["reacoes"]["curtir"] == 1

    assert cliente.delete(f"/api/viagens/{viagem['id']}/reacoes/{chave}").json()["ok"]
    assert cliente.get(f"/api/viagens/{viagem['id']}/cards", params={"reacao": "curtir"}).json() == []
    assert cliente.get("/api/viagens/999/deck").status_code == 404


def test_classificacao_wikidata_respeita_ordem_e_exclusoes():
    from hermes.provedores.lugares.wikidata import classificar

    subclasses = {
        "Q44539": {"Q44539", "Q160742"},        # templo, mosteiro budista
        "Q33506": {"Q33506"},                   # museu
        "Q123705": {"Q123705"},                 # bairro
        "Q515": {"Q515", "Q494721"},            # cidade, cidade do Japão
        "Q11691": {"Q11691"},                   # bolsa de valores
        "Q37654": {"Q37654", "Q11691"},         # mercado (inclui bolsa)
    }
    assert classificar({"Q160742", "Q33506"}, subclasses) == ("Q44539", "cultura", "templo")
    assert classificar({"Q123705"}, subclasses) == ("Q123705", "bairros", "bairro")
    assert classificar({"Q494721", "Q123705"}, subclasses) is None
    assert classificar({"Q11691"}, subclasses) is None
    assert classificar({"Q999"}, subclasses) is None


def test_descricao_segue_a_ordem_de_idiomas_e_cai_no_wikidata():
    from hermes.provedores.lugares.wikidata import escolher_descricao

    resumos = {"en": {"Falls": "English text."}, "es": {"Cascada": "Texto en español."}}
    texto, fonte = escolher_descricao("Q1", {"titulo_en": "Falls", "titulo_es": "Cascada"}, resumos)
    assert (texto, fonte.provedor) == ("English text.", "wikipedia-en")
    texto, fonte = escolher_descricao("Q1", {"titulo_es": "Cascada", "titulo_de": "Fall"}, resumos)
    assert (texto, fonte.provedor, fonte.licenca) == ("Texto en español.", "wikipedia-es", "CC BY-SA 4.0")
    texto, fonte = escolher_descricao("Q1", {"titulo_ja": "滝", "descricao_en": "waterfall"}, resumos)
    assert (texto, fonte.provedor, fonte.url) == ("Waterfall.", "wikidata-descricao-en", "https://www.wikidata.org/wiki/Q1")
    assert escolher_descricao("Q1", {}, resumos) == (None, None)
    # Guia do Wikivoyage vem antes da Wikipedia.
    guias = {"en": {"Mount Fuji": "Climb it in summer."}}
    texto, fonte = escolher_descricao("Q1", {"titulo_en": "Fuji", "guia_en": "Mount Fuji"}, resumos, guias)
    assert (texto, fonte.provedor, fonte.url) == (
        "Climb it in summer.", "wikivoyage-en", "https://en.wikivoyage.org/wiki/Mount_Fuji")


def test_api_regiao_da_viagem(tmp_path):
    cliente = TestClient(criar_app(tmp_path / "hermes.db", PAISES, tmp_path / "sem_frontend"), base_url="http://127.0.0.1")
    cliente.post("/api/paises/JP/importar")
    for _ in range(50):
        if cliente.get("/api/paises/JP/importacao").json()["situacao"] != "importando":
            break
        time.sleep(0.05)
    assert {c["nome"] for c in cliente.get("/api/paises/JP/cidades").json()} == {"Tóquio", "Quioto", "Osaka"}

    viagem = cliente.post("/api/viagens", json={"pais": "JP", "nome": "Semana", "dias": 7,
                                                  "cidade_base": "exemplo:cidade-1", "raio_km": 30}).json()
    assert (viagem["dias"], viagem["cidade_base_nome"], viagem["atracoes"]) == (7, "Tóquio", 7)

    ajustada = cliente.patch(f"/api/viagens/{viagem['id']}", json={"dias": 7, "cidade_base": None}).json()
    assert (ajustada["cidade_base"], ajustada["raio_km"], ajustada["atracoes"]) == (None, None, 13)

    assert cliente.patch(f"/api/viagens/{viagem['id']}", json={"cidade_base": "nao:existe", "raio_km": 30}).status_code == 422
    assert cliente.patch(f"/api/viagens/{viagem['id']}", json={"dias": 0}).status_code == 422


def test_migracao_da_versao_5_sem_coluna_escolha(tmp_path):
    caminho = tmp_path / "v5.db"
    antigo = sqlite3.connect(caminho)
    antigo.executescript(
        "CREATE TABLE versao_esquema (versao INTEGER NOT NULL); INSERT INTO versao_esquema VALUES (5);"
        "CREATE TABLE reacao_tipo (viagem_id INTEGER NOT NULL, tipo TEXT NOT NULL, resposta TEXT NOT NULL,"
        " criado_em TEXT NOT NULL, PRIMARY KEY (viagem_id, tipo));"
    )
    antigo.commit()
    antigo.close()
    conexao = banco.conectar(caminho)
    assert "escolha" in {linha["name"] for linha in conexao.execute("PRAGMA table_info(reacao_tipo)")}


def test_api_excluir_viagem_apaga_reacoes_e_mantem_perfil(tmp_path):
    cliente = TestClient(criar_app(tmp_path / "hermes.db", PAISES, tmp_path / "sem_frontend"), base_url="http://127.0.0.1")
    cliente.post("/api/paises/JP/importar")
    for _ in range(50):
        if cliente.get("/api/paises/JP/importacao").json()["situacao"] != "importando":
            break
        time.sleep(0.05)
    fica = cliente.post("/api/viagens", json={"pais": "JP", "nome": "Fica"}).json()["id"]
    sai = cliente.post("/api/viagens", json={"pais": "JP", "nome": "Sai"}).json()["id"]
    for viagem in (fica, sai):
        cliente.post(f"/api/viagens/{viagem}/reacoes", json={"chave": "exemplo:1", "tipo": "curtir"})
    cliente.post(f"/api/viagens/{sai}/tipos", json={"tipo": "aquario", "resposta": "nao"})
    peso = cliente.get("/api/perfil").json()["pesos"]["cultura"]

    assert cliente.delete(f"/api/viagens/{sai}").json()["ok"]
    assert [v["nome"] for v in cliente.get("/api/viagens").json()] == ["Fica"]
    assert cliente.get(f"/api/viagens/{sai}").status_code == 404
    assert cliente.delete(f"/api/viagens/{sai}").status_code == 404
    assert cliente.get(f"/api/viagens/{fica}").json()["reacoes"]["curtir"] == 1
    assert cliente.get("/api/perfil").json()["pesos"]["cultura"] == peso
    banco_aberto = sqlite3.connect(tmp_path / "hermes.db")
    for tabela in ("reacao", "reacao_historico", "reacao_tipo"):
        assert banco_aberto.execute(f"SELECT COUNT(*) FROM {tabela} WHERE viagem_id = ?", (sai,)).fetchone()[0] == 0


def test_cidades_extras_entram_sem_populacao(monkeypatch):
    from hermes.provedores.cidades import wikidata as cidades_wikidata

    consultas = []

    def sparql(consulta):
        consultas.append(consulta)
        if "VALUES ?cidade" in consulta:                      # Fernando de Noronha, sem população
            return [{"cidade": "http://www.wikidata.org/entity/Q175057", "cidadeLabel": "Fernando de Noronha",
                     "coordenada": "Point(-32.42 -3.85)", "reg": "http://www.wikidata.org/entity/Q40942",
                     "reg_nome": "Pernambuco"}]
        return [{"cidade": "http://www.wikidata.org/entity/Q174", "cidadeLabel": "São Paulo", "populacao": "11451999",
                 "coordenada": "Point(-46.63 -23.55)"}]

    monkeypatch.setattr(cidades_wikidata, "sparql", sparql)
    config = {"wikidata": "Q155", "classe_regiao": "Q485258", "cidades_extras": ["Q175057"]}
    cidades = cidades_wikidata.ProvedorCidadesWikidata().buscar("BR", config, lambda m: None)
    assert [(c.nome, c.populacao, c.regiao_nome) for c in cidades] == [
        ("São Paulo", 11451999, None), ("Fernando de Noronha", None, "Pernambuco")]
    assert len(consultas) == 2


def test_pagina_sempre_revalidada(tmp_path):
    """A janela e o celular pegam a versão nova assim que ela é compilada."""
    pasta = tmp_path / "dist"
    (pasta / "assets").mkdir(parents=True)
    (pasta / "index.html").write_text("nova", encoding="utf-8")
    cliente = TestClient(criar_app(tmp_path / "hermes.db", PAISES, pasta), base_url="http://127.0.0.1")
    for caminho in ("/", "/index.html"):
        resposta = cliente.get(caminho)
        assert (resposta.text, resposta.headers["cache-control"]) == ("nova", "no-cache")

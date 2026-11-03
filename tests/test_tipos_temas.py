import pytest

from hermes import recomendacao as rec
from hermes import temas


@pytest.fixture
def poucos_imperdiveis(monkeypatch):
    # Com 3 imperdíveis por região, só Monte Fuji, Kiyomizu-dera e Fushimi Inari
    # viram card por fama; parque temático e aquários viram perguntas.
    monkeypatch.setattr(rec, "IMPERDIVEIS_POR_REGIAO", 3)


def _base_toquio(conexao, raio=150):
    conexao.execute("UPDATE viagem SET cidade_base = 'exemplo:cidade-1', raio_km = ? WHERE id = 1", (raio,))
    conexao.commit()


def test_deck_intercala_perguntas_de_tipo(catalogo, poucos_imperdiveis):
    deck = rec.montar_deck(catalogo, 1, 10)
    perguntas = [c for c in deck if c["especie"] == "tipo"]
    assert {p["tipo"] for p in perguntas} == {"aquario", "parque_tematico"}
    assert deck[2]["especie"] == "tipo"
    # Lugares de tipo substituível fora dos imperdíveis não viram card próprio.
    lugares = {c["nome"] for c in deck if c["especie"] == "lugar"}
    assert lugares == {"Monte Fuji", "Kiyomizu-dera", "Fushimi Inari-taisha", "Akihabara", "Dotonbori"}
    aquario = next(p for p in perguntas if p["tipo"] == "aquario")
    assert aquario["pergunta"] == "Quer visitar um aquário?" and aquario["total"] == 2


def test_ranking_pesa_fama_e_proximidade(catalogo, poucos_imperdiveis):
    cards = rec.listar_cards(catalogo, 1)
    assert [c["nome"] for c in rec.ranking_tipo(cards, "aquario", None)] == ["Kamogawa Sea World", "Aquário de Sumida"]
    _base_toquio(catalogo)
    cards = rec.listar_cards(catalogo, 1)
    # A partir de Tóquio, o Sumida (7 km) passa o Kamogawa (~75 km), um pouco mais famoso.
    assert [c["nome"] for c in rec.ranking_tipo(cards, "aquario", 150)] == ["Aquário de Sumida", "Kamogawa Sea World"]


def test_sim_curte_o_melhor_e_desfazer_tira_a_curtida(catalogo, poucos_imperdiveis):
    _base_toquio(catalogo)
    rec.responder_tipo(catalogo, 1, "aquario", "sim")
    assert [c["nome"] for c in rec.listar_cards(catalogo, 1, reacao="curtir")] == ["Aquário de Sumida"]
    assert rec.pesos(catalogo)["parques"] == pytest.approx(1.25)
    assert all(c["chave"] != "tipo:aquario" for c in rec.montar_deck(catalogo, 1, 10))

    assert rec.desfazer_tipo(catalogo, 1, "aquario")
    assert rec.listar_cards(catalogo, 1, reacao="curtir") == []
    assert rec.pesos(catalogo)["parques"] == pytest.approx(1.0)
    assert any(c["chave"] == "tipo:aquario" for c in rec.montar_deck(catalogo, 1, 10))


def test_sim_respeita_lugar_ja_curtido_e_nao_nao_curte(catalogo, poucos_imperdiveis):
    rec.reagir(catalogo, 1, "exemplo:7", "curtir")             # Aquário de Sumida
    rec.responder_tipo(catalogo, 1, "aquario", "sim")
    assert [c["nome"] for c in rec.listar_cards(catalogo, 1, reacao="curtir")] == ["Aquário de Sumida"]
    rec.responder_tipo(catalogo, 1, "parque_tematico", "nao")
    assert rec.respostas_tipo(catalogo, 1)["parque_tematico"]["escolha"] is None
    with pytest.raises(ValueError):
        rec.responder_tipo(catalogo, 1, "aquario", "talvez-nao")
    with pytest.raises(KeyError):
        rec.responder_tipo(catalogo, 1, "bairro", "sim")         # bairro não é substituível


def test_lugar_de_tema_de_interesse_vira_card_proprio(catalogo, poucos_imperdiveis):
    catalogo.execute("INSERT INTO atracao_tema (chave, tema) VALUES ('exemplo:7', 'otaku')")
    catalogo.commit()
    nomes = {c["nome"] for c in rec.montar_deck(catalogo, 1, 10) if c["especie"] == "lugar"}
    assert "Aquário de Sumida" not in nomes
    temas.definir_interesses(catalogo, ["otaku"])
    nomes = {c["nome"] for c in rec.montar_deck(catalogo, 1, 10) if c["especie"] == "lugar"}
    assert "Aquário de Sumida" in nomes


def test_interesses_e_temas_pendentes(conexao):
    assert temas.pendentes(conexao, "JP") == ["principais"]
    temas.definir_interesses(conexao, ["games", "otaku"])
    assert temas.pendentes(conexao, "JP") == ["principais", "games", "otaku"]
    conexao.execute("INSERT INTO pesquisa_tema VALUES ('JP', 'principais', '2026-11-03', 50)")
    assert temas.pendentes(conexao, "JP") == ["games", "otaku"]
    with pytest.raises(ValueError):
        temas.definir_interesses(conexao, ["futebol"])


def test_confirmar_fica_com_o_mais_citado_e_descarta_cidades(monkeypatch):
    buscas = {"Kiyomizu-dera": ["Q2", "Q1"], "Tokyo": ["Q10"], "Lugar inventado": ["Q99"], "Quase vazio": ["Q5"]}
    monkeypatch.setattr(temas, "_buscar_ids", lambda texto, idioma: buscas.get(texto, []))
    monkeypatch.setattr(temas, "sparql", lambda consulta: [
        {"item": "http://www.wikidata.org/entity/Q1", "sitelinks": "77", "tipos": "http://www.wikidata.org/entity/Q44539"},
        {"item": "http://www.wikidata.org/entity/Q2", "sitelinks": "2", "tipos": ""},
        {"item": "http://www.wikidata.org/entity/Q10", "sitelinks": "300", "tipos": ""},
        {"item": "http://www.wikidata.org/entity/Q5", "sitelinks": "1", "tipos": ""},
    ])
    candidatos = [{"nome": n} for n in buscas]
    confirmados, sem_wikidata = temas.confirmar(candidatos, "Q17", "ja", {"wikidata:Q10"})
    assert confirmados == {"Q1": (77.0, {"Q44539"})}
    assert [c["nome"] for c in sem_wikidata] == ["Tokyo", "Lugar inventado", "Quase vazio"]


def test_limpar_nome_tira_comentarios():
    assert temas.limpar_nome("Kanda Myojin Shrine (Anime Pilgrimage)") == "Kanda Myojin Shrine"
    assert temas.limpar_nome("Miraikan – National Museum of Emerging Science") == "Miraikan"
    assert temas.limpar_nome("Nintendo TOKYO") == "Nintendo TOKYO"


def test_osm_entra_sem_foto_e_com_descricao_marcada(monkeypatch):
    respostas = {"Nintendo TOKYO, Tóquio": [{"osm_type": "node", "osm_id": 123, "lat": "35.66", "lon": "139.70"}]}
    monkeypatch.setattr(temas, "obter_json", lambda url, params, timeout=30: respostas.get(params["q"], []))
    monkeypatch.setattr(temas.time, "sleep", lambda s: None)
    lugares = temas.localizar_no_osm([
        {"nome": "Nintendo TOKYO", "cidade": "Tóquio", "descricao": "Loja oficial da Nintendo."},
        {"nome": "Loja que não existe", "cidade": "Tóquio"},
    ], "JP", "games")
    assert [(l.chave, l.categoria, l.imagem) for l in lugares] == [("osm:node/123", "cultura_pop", None)]
    assert lugares[0].fonte_descricao.provedor == "llm-pt" and lugares[0].fonte_descricao.confianca == "baixa"


def test_api_tipos_e_temas(tmp_path, monkeypatch):
    import time

    from fastapi.testclient import TestClient

    from conftest import PAISES
    from hermes.api import criar_app

    monkeypatch.setattr(rec, "IMPERDIVEIS_POR_REGIAO", 3)
    cliente = TestClient(criar_app(tmp_path / "hermes.db", PAISES, tmp_path / "sem_frontend"))
    cliente.post("/api/paises/JP/importar")
    for _ in range(50):
        if cliente.get("/api/paises/JP/importacao").json()["situacao"] != "importando":
            break
        time.sleep(0.05)
    assert cliente.put("/api/perfil/interesses", json={"categorias": [], "temas": ["games"]}).json()["temas"] == ["games"]
    assert cliente.get("/api/perfil").json()["temas"] == ["games"]
    assert cliente.put("/api/perfil/interesses", json={"categorias": [], "temas": ["xadrez"]}).status_code == 422
    estado = cliente.get("/api/paises/JP/temas").json()
    assert estado["pendentes"] == ["principais", "games"]
    assert {t["codigo"] for t in estado["temas"] if t["escolhido"]} == {"principais", "games"}

    viagem = cliente.post("/api/viagens", json={"pais": "JP", "nome": "T"}).json()
    tipos = {t["tipo"]: t for t in cliente.get(f"/api/viagens/{viagem['id']}/tipos").json()}
    assert tipos["aquario"]["resposta"] is None and len(tipos["aquario"]["ranking"]) == 2
    assert cliente.post(f"/api/viagens/{viagem['id']}/tipos", json={"tipo": "aquario", "resposta": "sim"}).json()["ok"]
    tipos = {t["tipo"]: t for t in cliente.get(f"/api/viagens/{viagem['id']}/tipos").json()}
    assert tipos["aquario"]["resposta"] == "sim" and tipos["aquario"]["ranking"][0]["escolhido"]
    assert cliente.post(f"/api/viagens/{viagem['id']}/tipos", json={"tipo": "praia", "resposta": "sim"}).status_code == 404
    assert cliente.delete(f"/api/viagens/{viagem['id']}/tipos/aquario").json()["ok"]
    assert cliente.delete(f"/api/viagens/{viagem['id']}/tipos/aquario").status_code == 404

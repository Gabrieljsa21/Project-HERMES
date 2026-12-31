import pytest

from hermes import recomendacao as rec
from hermes import temas


def _base_toquio(conexao, raio=150):
    conexao.execute("UPDATE viagem SET cidade_base = 'exemplo:cidade-1', raio_km = ? WHERE id = 1", (raio,))
    conexao.commit()


def test_perguntas_vem_antes_dos_lugares(catalogo):
    deck = rec.montar_deck(catalogo, 1, 20)
    especies = [c["especie"] for c in deck]
    assert especies == ["tipo"] * 4 + ["lugar"] * 5
    perguntas = {c["tipo"]: c for c in deck if c["especie"] == "tipo"}
    assert set(perguntas) == {"templo_santuario", "montanha", "parque_tematico", "aquario"}
    # Lugar de tipo substituível (mesmo famoso) e bairro não viram card próprio.
    lugares = {c["nome"] for c in deck if c["especie"] == "lugar"}
    assert lugares == {"Cruzamento de Shibuya", "Museu Ghibli", "Super Potato", "Cerimônia do chá em Uji", "Comiket"}
    assert perguntas["aquario"]["pergunta"] == "Quer visitar um aquário?" and perguntas["aquario"]["total"] == 2


def test_templo_e_santuario_sao_uma_pergunta_so(catalogo):
    cards = rec.listar_cards(catalogo, 1)
    assert [c["nome"] for c in rec.ranking_tipo(cards, "templo_santuario", None)] == [
        "Kiyomizu-dera", "Fushimi Inari-taisha"]
    pergunta = next(c for c in rec.montar_deck(catalogo, 1, 20) if c["tipo"] == "templo_santuario")
    assert pergunta["nome"] == "Templo ou santuário" and pergunta["total"] == 2
    # Responder pelo tipo antigo cai na pergunta do grupo.
    rec.responder_tipo(catalogo, 1, "templo", "sim")
    assert set(rec.respostas_tipo(catalogo, 1)) == {"templo_santuario"}
    assert rec.desfazer_tipo(catalogo, 1, "santuario")


def test_migracao_junta_respostas_de_templo_e_santuario(tmp_path):
    import sqlite3

    from hermes import banco

    caminho = tmp_path / "antigo.db"
    conexao = banco.conectar(caminho)
    conexao.execute("ALTER TABLE atracao DROP COLUMN meses")
    conexao.execute("UPDATE versao_esquema SET versao = 6")
    conexao.execute("INSERT INTO pais (codigo, nome, moeda) VALUES ('JP', 'Japão', 'JPY')")
    conexao.execute("INSERT INTO viagem (id, pais, nome, criado_em) VALUES (1, 'JP', 'T', '2026-11-03')")
    conexao.execute("INSERT INTO reacao_tipo (viagem_id, tipo, resposta, criado_em, escolha) VALUES (1, 'santuario', 'nao', '2026-11-03', NULL)")
    conexao.execute("INSERT INTO reacao_tipo (viagem_id, tipo, resposta, criado_em, escolha) VALUES (1, 'templo', 'sim', '2026-11-03', 'wikidata:Q1')")
    conexao.commit()
    conexao.close()
    conexao = banco.conectar(caminho)
    linhas = [tuple(l) for l in conexao.execute("SELECT tipo, resposta, escolha FROM reacao_tipo")]
    assert linhas == [("templo_santuario", "sim", "wikidata:Q1")]
    assert banco.versao(conexao) == banco.VERSAO_ESQUEMA
    assert isinstance(conexao, sqlite3.Connection)


def test_bairro_vira_fica_em_e_evento_traz_os_meses(catalogo):
    cards = {c["nome"]: c for c in rec.listar_cards(catalogo, 1)}
    assert cards["Super Potato"]["bairro"] == "Akihabara"
    assert cards["Cruzamento de Shibuya"]["bairro"] is None
    assert cards["Comiket"]["meses"] == [8, 12] and cards["Comiket"]["tipo_nome"] == "Evento"


def test_bairro_de_tema_de_interesse_vira_card(catalogo):
    catalogo.execute("INSERT INTO atracao_tema (chave, tema) VALUES ('exemplo:2', 'otaku')")   # Akihabara
    catalogo.commit()
    assert "Akihabara" not in {c["nome"] for c in rec.montar_deck(catalogo, 1, 20)}
    temas.definir_interesses(catalogo, ["otaku"])
    assert "Akihabara" in {c["nome"] for c in rec.montar_deck(catalogo, 1, 20)}


def test_ranking_pesa_fama_e_proximidade(catalogo):
    cards = rec.listar_cards(catalogo, 1)
    assert [c["nome"] for c in rec.ranking_tipo(cards, "aquario", None)] == ["Kamogawa Sea World", "Aquário de Sumida"]
    _base_toquio(catalogo)
    cards = rec.listar_cards(catalogo, 1)
    # A partir de Tóquio, o Sumida (7 km) passa o Kamogawa (~75 km), um pouco mais famoso.
    assert [c["nome"] for c in rec.ranking_tipo(cards, "aquario", 150)] == ["Aquário de Sumida", "Kamogawa Sea World"]
    # Estrelas do menos (Sumida, 12 artigos) ao mais conhecido (Kamogawa, 15) do tipo na região.
    assert [c["fama_estrelas"] for c in rec.ranking_tipo(cards, "aquario", 150)] == [1, 5]


def test_sim_curte_o_melhor_e_desfazer_tira_a_curtida(catalogo):
    _base_toquio(catalogo)
    rec.responder_tipo(catalogo, 1, "aquario", "sim")
    assert [c["nome"] for c in rec.listar_cards(catalogo, 1, reacao="curtir")] == ["Aquário de Sumida"]
    assert rec.pesos(catalogo)["parques"] == pytest.approx(1.25)
    assert all(c["chave"] != "tipo:aquario" for c in rec.montar_deck(catalogo, 1, 10))

    assert rec.desfazer_tipo(catalogo, 1, "aquario")
    assert rec.listar_cards(catalogo, 1, reacao="curtir") == []
    assert rec.pesos(catalogo)["parques"] == pytest.approx(1.0)
    assert any(c["chave"] == "tipo:aquario" for c in rec.montar_deck(catalogo, 1, 10))


def test_sim_respeita_lugar_ja_curtido_e_nao_nao_curte(catalogo):
    rec.reagir(catalogo, 1, "exemplo:7", "curtir")             # Aquário de Sumida
    rec.responder_tipo(catalogo, 1, "aquario", "sim")
    assert [c["nome"] for c in rec.listar_cards(catalogo, 1, reacao="curtir")] == ["Aquário de Sumida"]
    rec.responder_tipo(catalogo, 1, "parque_tematico", "nao")
    assert rec.respostas_tipo(catalogo, 1)["parque_tematico"]["escolha"] is None
    with pytest.raises(ValueError):
        rec.responder_tipo(catalogo, 1, "aquario", "talvez-nao")
    with pytest.raises(KeyError):
        rec.responder_tipo(catalogo, 1, "bairro", "sim")         # bairro não é substituível


def test_lugar_de_tema_de_interesse_vira_card_proprio(catalogo):
    catalogo.execute("INSERT INTO atracao_tema (chave, tema) VALUES ('exemplo:7', 'otaku')")
    catalogo.commit()
    nomes = {c["nome"] for c in rec.montar_deck(catalogo, 1, 10) if c["especie"] == "lugar"}
    assert "Aquário de Sumida" not in nomes
    temas.definir_interesses(catalogo, ["otaku"])
    nomes = {c["nome"] for c in rec.montar_deck(catalogo, 1, 10) if c["especie"] == "lugar"}
    assert "Aquário de Sumida" in nomes


def test_interesses_e_temas_pendentes(conexao):
    assert temas.pendentes(conexao, "JP") == ["principais", "eventos:principais"]
    temas.definir_interesses(conexao, ["games", "otaku"])
    assert temas.pendentes(conexao, "JP") == [
        "principais", "games", "otaku", "eventos:principais", "eventos:games", "eventos:otaku"]
    conexao.execute("INSERT INTO pesquisa_tema VALUES ('JP', 'principais', '2026-11-03', 50)")
    conexao.execute("INSERT INTO pesquisa_tema VALUES ('JP', 'eventos:principais', '2026-11-03', 20)")
    assert temas.pendentes(conexao, "JP") == ["games", "otaku", "eventos:games", "eventos:otaku"]
    with pytest.raises(ValueError):
        temas.definir_interesses(conexao, ["futebol"])


def test_destino_da_viagem_ganha_pesquisa_propria(catalogo, monkeypatch):
    catalogo.execute("UPDATE viagem SET cidade_base = 'exemplo:cidade-2' WHERE id = 1")
    catalogo.commit()
    assert "destino:exemplo:cidade-2" in temas.pendentes(catalogo, "JP")
    pedidos = []
    monkeypatch.setattr(temas, "candidatos_llm", lambda pais, tema, pedido_livre=None: pedidos.append(
        (tema, pedido_livre)) or [])
    monkeypatch.setattr(temas, "confirmar", lambda *a: ({}, []))
    monkeypatch.setattr(temas, "subclasses_de_interesse", lambda: {})
    assert temas.pesquisar_tema(catalogo, "JP", {"nome": "Japão", "wikidata": "Q17"}, "destino:exemplo:cidade-2") == 0
    assert pedidos[0][0] == "principais" and "Quioto" in pedidos[0][1][0]
    assert "destino:exemplo:cidade-2" not in temas.pendentes(catalogo, "JP")


def test_confirmar_fica_com_o_mais_citado_e_descarta_cidades(monkeypatch):
    buscas = {"Kiyomizu-dera": ["Q2", "Q1"], "Tokyo": ["Q10"], "Lugar inventado": ["Q99"], "Quase vazio": ["Q5"]}
    monkeypatch.setattr(temas, "_buscar_ids", lambda texto, idioma: buscas.get(texto, []))
    def sparql(consulta):
        if "gearing" in consulta:                                   # acontecimentos: o incêndio
            return [{"item": "http://www.wikidata.org/entity/Q7"}]
        return [
            {"item": "http://www.wikidata.org/entity/Q1", "sitelinks": "77", "tipos": "http://www.wikidata.org/entity/Q44539"},
            {"item": "http://www.wikidata.org/entity/Q2", "sitelinks": "2", "tipos": ""},
            {"item": "http://www.wikidata.org/entity/Q10", "sitelinks": "300", "tipos": ""},
            {"item": "http://www.wikidata.org/entity/Q5", "sitelinks": "1", "tipos": ""},
            {"item": "http://www.wikidata.org/entity/Q7", "sitelinks": "20", "tipos": ""},
        ]

    buscas["Incêndio famoso"] = ["Q7"]
    monkeypatch.setattr(temas, "sparql", sparql)
    candidatos = [{"nome": n} for n in buscas]
    confirmados, sem_wikidata = temas.confirmar(candidatos, "Q17", "ja", {"wikidata:Q10"})
    assert confirmados == {"Q1": (77.0, {"Q44539"})}
    assert [c["nome"] for c in sem_wikidata] == ["Tokyo", "Lugar inventado", "Quase vazio", "Incêndio famoso"]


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

    cliente = TestClient(criar_app(tmp_path / "hermes.db", PAISES, tmp_path / "sem_frontend"), base_url="http://127.0.0.1")
    cliente.post("/api/paises/JP/importar")
    for _ in range(50):
        if cliente.get("/api/paises/JP/importacao").json()["situacao"] != "importando":
            break
        time.sleep(0.05)
    assert cliente.put("/api/perfil/interesses", json={"categorias": [], "temas": ["games"]}).json()["temas"] == ["games"]
    assert cliente.get("/api/perfil").json()["temas"] == ["games"]
    assert cliente.put("/api/perfil/interesses", json={"categorias": [], "temas": ["xadrez"]}).status_code == 422
    estado = cliente.get("/api/paises/JP/temas").json()
    assert estado["pendentes"] == ["principais", "games", "eventos:principais", "eventos:games"]
    assert {t["codigo"] for t in estado["temas"] if t["escolhido"]} == {"principais", "games"}

    viagem = cliente.post("/api/viagens", json={"pais": "JP", "nome": "T"}).json()
    tipos = {t["tipo"]: t for t in cliente.get(f"/api/viagens/{viagem['id']}/tipos").json()}
    assert tipos["aquario"]["resposta"] is None and len(tipos["aquario"]["ranking"]) == 2
    assert cliente.post(f"/api/viagens/{viagem['id']}/tipos", json={"tipo": "aquario", "resposta": "sim"}).json()["ok"]
    tipos = {t["tipo"]: t for t in cliente.get(f"/api/viagens/{viagem['id']}/tipos").json()}
    assert tipos["aquario"]["resposta"] == "sim" and tipos["aquario"]["ranking"][0]["escolhido"]
    assert cliente.post(f"/api/viagens/{viagem['id']}/tipos", json={"tipo": "praia", "resposta": "sim"}).status_code == 404
    assert tipos["templo_santuario"]["pergunta"] == "Quer visitar um templo ou santuário?"
    assert "templo" not in tipos and "santuario" not in tipos
    assert cliente.delete(f"/api/viagens/{viagem['id']}/tipos/aquario").json()["ok"]
    assert cliente.delete(f"/api/viagens/{viagem['id']}/tipos/aquario").status_code == 404


def test_todo_tema_tem_grupo_categoria_e_pedido():
    from hermes import eventos
    from hermes.categorias import CATEGORIAS
    from hermes.tipos import DETALHES_TEMA, GRUPOS_TEMA, TEMAS

    assert set(DETALHES_TEMA) == set(TEMAS)
    # Os curiosos saem do Wikidata, sem pedido ao LLM.
    assert set(temas.PEDIDOS) == set(TEMAS) - {temas.TEMA_CURIOSOS} | {temas.TEMA_PRINCIPAIS}
    assert set(eventos.PEDIDOS) <= set(TEMAS) | {temas.TEMA_PRINCIPAIS}
    for info in DETALHES_TEMA.values():
        assert info.grupo in GRUPOS_TEMA and info.categoria in CATEGORIAS
    assert temas.categoria_padrao("gastronomia") == "gastronomia"
    assert temas.categoria_padrao(temas.TEMA_PRINCIPAIS) == "cultura"


def test_api_lista_temas_com_grupo(tmp_path):
    from fastapi.testclient import TestClient

    from conftest import PAISES
    from hermes.api import criar_app

    cliente = TestClient(criar_app(tmp_path / "hermes.db", PAISES, tmp_path / "sem_frontend"), base_url="http://127.0.0.1")
    lista = cliente.get("/api/temas").json()
    assert len(lista) == 19
    assert {t["grupo_nome"] for t in lista} == {"Cultura pop", "Comida e noite", "Cultura, arte e história",
                                               "Cidade e passeios", "Esporte e aventura"}


def test_omikuji_classico_sobe_no_ranking():
    # Yasukuni é mais famoso na Wikipedia; o Senso-ji tem o omikuji tradicional.
    cards = [{"nome": "Yasukuni", "tipo": "santuario", "popularidade": 51, "distancia_km": 5, "reacao": None,
              "omikuji": False},
             {"nome": "Senso-ji", "tipo": "templo", "popularidade": 32, "distancia_km": 5, "reacao": None,
              "omikuji": True}]
    assert [c["nome"] for c in rec.ranking_tipo(cards, "templo_santuario", 150)] == ["Senso-ji", "Yasukuni"]
    sem_bonus = [{**c, "omikuji": False} for c in cards]
    assert [c["nome"] for c in rec.ranking_tipo(sem_bonus, "templo_santuario", 150)] == ["Yasukuni", "Senso-ji"]


def test_card_marca_o_omikuji_pela_config(catalogo, monkeypatch):
    monkeypatch.setattr(rec, "_config_pais", lambda pais: {"omikuji_classico": {"lugares": ["exemplo:1"]}})
    cards = {c["chave"]: c for c in rec.listar_cards(catalogo, 1)}
    assert cards["exemplo:1"]["omikuji"] and not cards["exemplo:5"]["omikuji"]


# --- Lugares curiosos (P7772) --------------------------------------------------------------

def _wikidata_dos_curiosos(monkeypatch):
    """Wikidata falso: um lugar que o catálogo já tem, um que o OSM trouxe com a etiqueta, um que o OSM
    trouxe sem ela, um festival, uma cidade e um novo de verdade. Devolve os QIDs pedidos em `detalhar`."""
    from hermes.provedores.lugares import wikidata
    from hermes.provedores.lugares.wikidata import Fonte, LugarImportado

    base = "http://www.wikidata.org/entity/"
    linhas = [("Q1", "ja-tenho", "78", "Q44539"), ("Q2", "do-osm", "5", ""), ("Q3", "osm-sem-etiqueta", "4", ""),
              ("Q4", "festival", "29", "Q132241"), ("Q5", "cidade", "40", "Q515"), ("Q6", "orelhas & cia", "18", ""),
              ("Q7", "orelhas & cia", "2", "")]                       # a mesma página em dois itens
    monkeypatch.setattr(wikidata, "sparql", lambda consulta: [
        {"item": base + q, "pagina": p, "sl": s, "tipos": base + t if t else ""} for q, p, s, t in linhas])
    monkeypatch.setattr(temas, "sparql", lambda consulta: [{"item": base + "Q4"}])
    monkeypatch.setattr(temas, "subclasses_de_interesse", lambda: {"Q515": {"Q515"}, "Q44539": {"Q44539"}})
    pedidos, nomes = [], {"Q3": ("Funaoka Onsen", 35.0369, 135.7446), "Q6": ("Mimizuka", 34.9914, 135.7703)}

    def detalhar(escolhidos, progresso, classe_regiao=None):
        pedidos.extend(escolhidos)
        return [LugarImportado(chave=f"wikidata:{q}", nome=nomes[q][0], categoria=c, tipo=t, conteudo_bruto={},
                               fonte=Fonte("wikidata", "aberta", "alta"), latitude=nomes[q][1], longitude=nomes[q][2],
                               popularidade=s) for q, (s, c, t) in escolhidos.items()]

    monkeypatch.setattr(temas, "detalhar", detalhar)
    return pedidos


def _com_vizinhos(catalogo):
    for chave, nome, lat, lon, bruto in (
            ("wikidata:Q1", "Kiyomizu-dera (catálogo)", 34.9948, 135.785, None),
            ("osm:node/2", "Do OSM", 35.01, 135.76, '{"tags": {"wikidata": "Q2"}}'),
            ("osm:node/3", "Funaoka Onsen 船岡温泉", 35.037, 135.7447, '{"tags": {}}')):
        catalogo.execute("INSERT INTO atracao (chave, pais, nome, categoria, tipo, latitude, longitude, popularidade, "
                         "atualizado_em) VALUES (?, 'JP', ?, 'compras', 'mercado', ?, ?, 9, 'x')", (chave, nome, lat, lon))
        if bruto:
            catalogo.execute("INSERT INTO importacao_bruta (provedor, chave_externa, conteudo, importado_em) "
                             "VALUES ('openstreetmap', ?, ?, 'x')", (chave, bruto))
    catalogo.commit()


def test_curiosos_ligam_o_que_ja_existe_e_gravam_so_o_novo(catalogo, monkeypatch):
    pedidos = _wikidata_dos_curiosos(monkeypatch)
    _com_vizinhos(catalogo)
    antes = catalogo.execute("SELECT COUNT(*) FROM atracao").fetchone()[0]
    config = {"nome": "Japão", "wikidata": "Q17"}
    assert temas.pesquisar_tema(catalogo, "JP", config, "curiosos") == 4
    assert sorted(pedidos) == ["Q3", "Q6"]                    # sem festival, cidade, repetido nem o que já existe
    ligados = {l["chave"]: l["url"] for l in catalogo.execute(
        "SELECT t.chave, f.url FROM atracao_tema t JOIN fonte f ON f.id = t.fonte_id WHERE t.tema = 'curiosos'")}
    assert set(ligados) == {"wikidata:Q1", "osm:node/2", "osm:node/3", "wikidata:Q6"}
    assert ligados["wikidata:Q6"] == "https://www.atlasobscura.com/places/orelhas%20%26%20cia"
    assert catalogo.execute("SELECT COUNT(*) FROM atracao").fetchone()[0] == antes + 1
    # O lugar que já existia continua como estava.
    assert tuple(catalogo.execute("SELECT nome, tipo FROM atracao WHERE chave = 'wikidata:Q1'").fetchone()) == (
        "Kiyomizu-dera (catálogo)", "mercado")
    cards = {c["chave"]: c for c in rec.listar_cards(catalogo, 1)}
    assert cards["osm:node/2"]["curioso_url"].endswith("/do-osm") and cards["exemplo:7"]["curioso_url"] is None
    # De novo (reimportação): nada duplica.
    assert temas.pesquisar_tema(catalogo, "JP", config, "curiosos") == 4
    assert catalogo.execute("SELECT COUNT(*) FROM atracao").fetchone()[0] == antes + 1


def test_wikidata_fora_do_ar_deixa_os_curiosos_para_depois(catalogo, monkeypatch):
    import httpx

    temas.definir_interesses(catalogo, ["curiosos", "otaku"])
    feitos = []

    def pesquisar(conexao, pais, config, tema, progresso):
        if tema == "curiosos":
            raise httpx.ReadTimeout("lento")
        feitos.append(tema)
        return 0

    monkeypatch.setattr(temas.llm, "disponivel", lambda: True)
    monkeypatch.setattr(temas, "pesquisar_tema", pesquisar)
    monkeypatch.setattr(temas, "ocultar", lambda *a: 0)
    monkeypatch.setattr(temas, "traduzir_catalogo", lambda *a: {})
    assert temas.pendentes(catalogo, "JP")[-1] == "curiosos"              # por último: não segura os outros
    resultado = temas.pesquisar_pendentes(catalogo, "JP", {})
    assert "otaku" in feitos and "não respondeu" in resultado["aviso"]
    assert "curiosos" in temas.pendentes(catalogo, "JP")
    # Sem chave do Groq, só os curiosos rodam.
    feitos.clear()
    monkeypatch.setattr(temas.llm, "disponivel", lambda: False)
    assert temas.pesquisar_pendentes(catalogo, "JP", {})["aviso"] and feitos == []


def test_curiosos_nao_passam_na_frente_dos_famosos(catalogo):
    catalogo.execute("UPDATE atracao SET popularidade = 1 WHERE chave = 'exemplo:7'")
    catalogo.execute("INSERT INTO atracao_tema (chave, tema) VALUES ('exemplo:7', 'curiosos')")
    catalogo.commit()

    def lugares():
        return [c["chave"] for c in rec.montar_deck(catalogo, 1, 40) if c["especie"] == "lugar"]

    temas.definir_interesses(catalogo, ["curiosos"])
    assert "exemplo:7" in lugares() and lugares()[0] != "exemplo:7"

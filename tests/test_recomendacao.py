import pytest

from hermes import recomendacao as rec


def test_perfil_comeca_neutro_e_interesses_sobem_peso(catalogo):
    assert not rec.perfil_definido(catalogo)
    assert set(rec.pesos(catalogo).values()) == {rec.PESO_INICIAL}
    pesos = rec.definir_interesses(catalogo, ["natureza"])
    assert pesos["natureza"] == rec.PESO_INTERESSE and pesos["cultura"] == rec.PESO_INICIAL
    assert rec.perfil_definido(catalogo)
    with pytest.raises(ValueError):
        rec.definir_interesses(catalogo, ["praia"])


def test_reacoes_ajustam_peso_e_troca_desfaz_ajuste_anterior(catalogo):
    rec.reagir(catalogo, 1, "exemplo:1", "curtir")              # cultura
    assert rec.pesos(catalogo)["cultura"] == pytest.approx(1.25)
    rec.reagir(catalogo, 1, "exemplo:1", "descartar")           # troca: -0,25 e -0,15
    assert rec.pesos(catalogo)["cultura"] == pytest.approx(0.85)
    assert rec.desfazer(catalogo, 1, "exemplo:1")
    assert rec.pesos(catalogo)["cultura"] == pytest.approx(1.0)
    assert not rec.desfazer(catalogo, 1, "exemplo:1")
    historico = [l["tipo"] for l in catalogo.execute("SELECT tipo FROM reacao_historico ORDER BY id")]
    assert historico == ["curtir", "descartar", "desfeita"]


def test_ja_conheco_nao_conta_como_desinteresse(catalogo):
    rec.reagir(catalogo, 1, "exemplo:4", "ja_conheco")          # natureza
    assert rec.pesos(catalogo)["natureza"] > rec.PESO_INICIAL


def test_peso_respeita_limites(catalogo):
    for _ in range(30):
        rec.reagir(catalogo, 1, "exemplo:1", "descartar")
        rec.desfazer(catalogo, 1, "exemplo:1")
        rec.reagir(catalogo, 1, "exemplo:1", "descartar")
    assert rec.pesos(catalogo)["cultura"] >= rec.PESO_MINIMO


def test_detalhes_conta_uma_vez(catalogo):
    assert rec.registrar_detalhes(catalogo, 1, "exemplo:3")
    assert not rec.registrar_detalhes(catalogo, 1, "exemplo:3")
    assert rec.pesos(catalogo)["gastronomia"] == pytest.approx(1 + rec.AJUSTE_DETALHES)


def test_deck_exclui_cards_com_reacao_e_excluidos(catalogo):
    rec.reagir(catalogo, 1, "exemplo:4", "curtir")
    chaves = {c["chave"] for c in rec.montar_deck(catalogo, 1, 10, excluir=frozenset({"exemplo:1"}))}
    assert "exemplo:4" not in chaves and "exemplo:1" not in chaves
    assert len(chaves) == 6


def test_deck_prioriza_categoria_de_maior_peso(catalogo):
    rec.definir_interesses(catalogo, ["parques"])
    assert rec.montar_deck(catalogo, 1, 1)[0]["nome"] == "Tokyo Disneyland"


def test_deck_varia_categorias_e_tem_exploracao(catalogo):
    rec.definir_interesses(catalogo, ["cultura"])
    deck = rec.montar_deck(catalogo, 1, 6)
    # As duas atrações de cultura não aparecem em sequência.
    categorias = [c["categoria"] for c in deck]
    assert all(a != b for a, b in zip(categorias, categorias[1:]) if a == "cultura")
    # O 5º card é de exploração.
    assert deck[4]["exploracao"] and not deck[0]["exploracao"]


def test_filtros_por_categoria_e_busca_sem_acento(catalogo):
    assert {c["nome"] for c in rec.montar_deck(catalogo, 1, 10, categoria="cultura")} == {
        "Fushimi Inari-taisha", "Kiyomizu-dera"}
    assert [c["nome"] for c in rec.listar_cards(catalogo, 1, busca="quioto inari")] == ["Fushimi Inari-taisha"]
    assert [c["nome"] for c in rec.listar_cards(catalogo, 1, busca="TOQUIO disney")] == ["Tokyo Disneyland"]


def _regiao(conexao, cidade, raio):
    conexao.execute("UPDATE viagem SET cidade_base = ?, raio_km = ? WHERE id = 1", (cidade, raio))
    conexao.commit()


def test_deck_so_mostra_o_que_esta_no_raio_da_cidade_base(catalogo):
    _regiao(catalogo, "exemplo:cidade-1", 30)                 # Tóquio, 30 km
    assert {c["nome"] for c in rec.montar_deck(catalogo, 1, 10)} == {"Akihabara", "Tokyo Disneyland", "Aquário de Sumida"}
    _regiao(catalogo, "exemplo:cidade-1", 120)                # entra o Monte Fuji (~100 km)
    nomes = {c["nome"]: c["distancia_km"] for c in rec.montar_deck(catalogo, 1, 10)}
    assert set(nomes) == {"Akihabara", "Tokyo Disneyland", "Aquário de Sumida", "Monte Fuji", "Kamogawa Sea World"}
    assert 90 <= nomes["Monte Fuji"] <= 110
    _regiao(catalogo, None, None)                             # país todo
    assert len(rec.montar_deck(catalogo, 1, 10)) == 8
    assert all(c["distancia_km"] is None for c in rec.montar_deck(catalogo, 1, 10))


def test_selecao_mostra_reacoes_fora_do_raio(catalogo):
    rec.reagir(catalogo, 1, "exemplo:1", "curtir")            # Fushimi Inari, Quioto
    _regiao(catalogo, "exemplo:cidade-1", 30)
    assert [c["nome"] for c in rec.listar_cards(catalogo, 1, reacao="curtir")] == ["Fushimi Inari-taisha"]

import pytest

from hermes import llm, recomendacao, traducao


def _descricao_em_ingles(conexao, chave, texto):
    """Simula uma atração cuja descrição veio da Wikipedia em inglês."""
    fonte = conexao.execute(
        "INSERT INTO fonte (provedor, tipo, confianca, verificado_em) VALUES ('wikipedia-en', 'aberta', 'media', '2026-11-03')"
    ).lastrowid
    conexao.execute("UPDATE atracao SET descricao = ? WHERE chave = ?", (texto, chave))
    conexao.execute(
        "INSERT OR REPLACE INTO proveniencia_campo (entidade, chave, campo, fonte_id) VALUES ('atracao', ?, 'descricao', ?)",
        (chave, fonte),
    )
    conexao.commit()


@pytest.fixture
def groq_falso(monkeypatch):
    chamadas = []

    def chamar_json(mensagens, modelo, max_tokens=4000):
        import json
        textos = json.loads(mensagens[-1]["content"])["textos"]
        chamadas.append(textos)
        return {"traducoes": [f"PT: {t}" for t in textos]}

    monkeypatch.setattr(llm, "chaves", lambda: ["chave-de-teste"])
    monkeypatch.setattr(llm, "chamar_json", chamar_json)
    return chamadas


def _card(conexao, chave):
    return next(c for c in recomendacao.listar_cards(conexao, 1) if c["chave"] == chave)


def test_traduz_so_texto_fora_do_portugues_e_card_mostra_traducao(catalogo, groq_falso):
    _descricao_em_ingles(catalogo, "exemplo:4", "Mount Fuji is the highest mountain in Japan.")
    assert traducao.traduzir_catalogo(catalogo, "JP") == {"traduzidas": 1, "falhas": 0}
    card = _card(catalogo, "exemplo:4")
    assert card["descricao"] == "PT: Mount Fuji is the highest mountain in Japan."
    assert card["traducao"] == {"modelo": traducao.MODELO}
    # Já traduzida: a segunda rodada não chama o LLM.
    assert traducao.traduzir_catalogo(catalogo, "JP") == {"traduzidas": 0, "falhas": 0}
    assert len(groq_falso) == 1


def test_texto_novo_da_fonte_invalida_a_traducao_antiga(catalogo, groq_falso):
    _descricao_em_ingles(catalogo, "exemplo:4", "Mount Fuji is the highest mountain in Japan.")
    traducao.traduzir_catalogo(catalogo, "JP")
    _descricao_em_ingles(catalogo, "exemplo:4", "Mount Fuji is an active volcano in Japan.")
    card = _card(catalogo, "exemplo:4")
    assert card["descricao"] == "Mount Fuji is an active volcano in Japan." and card["traducao"] is None
    assert [c for c, _, _ in traducao.pendentes(catalogo, "JP")] == ["exemplo:4"]


def test_sem_chave_nao_traduz_e_mostra_original(catalogo, monkeypatch):
    monkeypatch.setattr(llm, "chaves", lambda: [])
    _descricao_em_ingles(catalogo, "exemplo:4", "Mount Fuji is the highest mountain in Japan.")
    assert traducao.traduzir_catalogo(catalogo, "JP") == {"traduzidas": 0, "falhas": 1}
    assert _card(catalogo, "exemplo:4")["traducao"] is None


def test_traducao_implausivel_e_descartada():
    original = "Mount Fuji is the highest mountain in Japan."
    assert traducao.traducao_plausivel(original, "O Monte Fuji é a montanha mais alta do Japão.")
    assert not traducao.traducao_plausivel(original, "")
    assert not traducao.traducao_plausivel(original, "Fuji.")
    assert not traducao.traducao_plausivel(original, None)


def test_chaves_preferem_hermes_e_extras_antes_da_principal(monkeypatch, tmp_path):
    monkeypatch.setenv("PROJETO_GAIA_DIR", str(tmp_path))
    (tmp_path / ".env").write_text("GROQ_API_KEY_LLM=principal\nGROQ_API_KEY_LLM_EXTRAS=a@b.com:extra1, extra2\n",
                                   encoding="utf-8")
    monkeypatch.setenv("HERMES_GROQ_API_KEY", "propria")
    monkeypatch.delenv("GROQ_API_KEY_LLM", raising=False)
    monkeypatch.delenv("GROQ_API_KEY_LLM_EXTRAS", raising=False)
    # A conta principal da GAIA nunca entra: a Gala depende dela.
    assert llm.chaves() == ["propria", "extra1", "extra2"]


def test_hifen_inseparavel_vira_hifen_comum(monkeypatch):
    monkeypatch.setattr(llm, "chamar_json", lambda m, modelo, max_tokens=4000: {
        "traducoes": ["Jardins Hama‑rikyū são um jardim em Tóquio."]})
    assert traducao.traduzir_textos(["Hama-rikyū Gardens is a garden in Tokyo."]) == [
        "Jardins Hama-rikyū são um jardim em Tóquio."]


def test_limite_diario_pausa_a_traducao(catalogo, monkeypatch):
    def sem_cota(mensagens, modelo, max_tokens=4000):
        raise llm.LimiteDiario("sem cota")

    monkeypatch.setattr(llm, "chaves", lambda: ["chave-de-teste"])
    monkeypatch.setattr(llm, "chamar_json", sem_cota)
    _descricao_em_ingles(catalogo, "exemplo:4", "Mount Fuji is the highest mountain in Japan.")
    assert traducao.traduzir_catalogo(catalogo, "JP") == {"traduzidas": 0, "falhas": 0, "pausada": True}


def test_rodada_respeita_o_teto(catalogo, groq_falso, monkeypatch):
    monkeypatch.setattr(traducao, "MAXIMO_POR_RODADA", 1)
    _descricao_em_ingles(catalogo, "exemplo:4", "Mount Fuji is the highest mountain in Japan.")
    _descricao_em_ingles(catalogo, "exemplo:5", "Kiyomizu-dera is a Buddhist temple in Kyoto.")
    assert traducao.traduzir_catalogo(catalogo, "JP")["traduzidas"] == 1
    assert len(traducao.pendentes(catalogo, "JP")) == 1


class _Resposta:
    def __init__(self, status, texto="", retry_after="5"):
        self.status_code, self.text, self.headers = status, texto, {"Retry-After": retry_after}


def test_chamar_json_desiste_no_limite_diario_sem_esperar(monkeypatch):
    chamadas = []
    monkeypatch.setattr(llm, "chaves", lambda: ["a", "b"])
    monkeypatch.setattr(llm.time, "sleep", lambda s: chamadas.append(("dormiu", s)))
    monkeypatch.setattr(llm.httpx, "post", lambda *a, **k: chamadas.append("post") or _Resposta(
        429, "Rate limit reached ... on tokens per day (TPD)"))
    with pytest.raises(llm.LimiteDiario):
        llm.chamar_json([], "openai/gpt-oss-120b")
    assert chamadas == ["post", "post"]


def test_guia_do_wikivoyage_vira_resumo_e_original_longo_e_cortado(catalogo, monkeypatch):
    guia = ("Mount Fuji is Japan's highest mountain. " * 20) + "\n\nDo: The thing to do on Mt. Fuji is to climb it."
    fonte = catalogo.execute(
        "INSERT INTO fonte (provedor, tipo, confianca, verificado_em) VALUES ('wikivoyage-en', 'aberta', 'media', '2026-11-03')"
    ).lastrowid
    catalogo.execute("UPDATE atracao SET descricao = ? WHERE chave = 'exemplo:4'", (guia,))
    catalogo.execute("INSERT OR REPLACE INTO proveniencia_campo VALUES ('atracao', 'exemplo:4', 'descricao', ?)", (fonte,))
    catalogo.commit()
    # Sem resumo ainda: o card mostra o começo do original, cortado numa frase.
    card = _card(catalogo, "exemplo:4")
    assert len(card["descricao"]) <= recomendacao.TAMANHO_MAXIMO_ORIGINAL + 10
    assert card["descricao"].endswith(". (...)")

    pedidos = []

    def chamar_json(mensagens, modelo, max_tokens=4000):
        import json
        pedidos.append(mensagens[0]["content"])
        return {"resumos": ["O Monte Fuji é a montanha mais alta do Japão; dá para escalar no verão."]}

    monkeypatch.setattr(llm, "chaves", lambda: ["chave-de-teste"])
    monkeypatch.setattr(llm, "chamar_json", chamar_json)
    assert traducao.traduzir_catalogo(catalogo, "JP") == {"traduzidas": 1, "falhas": 0}
    assert pedidos == [traducao.INSTRUCOES_GUIA]
    assert _card(catalogo, "exemplo:4")["descricao"].startswith("O Monte Fuji")


def test_texto_de_enciclopedia_vira_resumo_de_viajante(catalogo, monkeypatch):
    texto = "O Parque X fica no município Y e tem área de 12 km². Tem trilhas e um mirante sobre o vale."
    fonte = catalogo.execute(
        "INSERT INTO fonte (provedor, tipo, confianca, verificado_em) VALUES ('wikipedia-pt', 'aberta', 'media', '2026-12-06')"
    ).lastrowid
    catalogo.execute("UPDATE atracao SET descricao = ? WHERE chave = 'exemplo:4'", (texto,))
    catalogo.execute("INSERT OR REPLACE INTO proveniencia_campo VALUES ('atracao', 'exemplo:4', 'descricao', ?)", (fonte,))
    # Tradução literal de antes: vale até o resumo chegar, mas o texto continua pendente.
    catalogo.execute("INSERT INTO traducao VALUES ('atracao', 'exemplo:4', 'descricao', 'pt', ?, 'Literal.', 'm', 'x')",
                     (traducao.hash_texto(texto),))
    catalogo.commit()
    assert _card(catalogo, "exemplo:4")["descricao"] == "Literal."
    assert [c for c, _, _ in traducao.pendentes(catalogo, "JP")] == ["exemplo:4"]

    pedidos = []
    monkeypatch.setattr(llm, "chaves", lambda: ["chave-de-teste"])
    monkeypatch.setattr(llm, "chamar_json", lambda m, modelo, max_tokens=4000: pedidos.append(m[0]["content"]) or {
        "resumos": ["Parque com trilhas e um mirante sobre o vale, bom para uma caminhada curta."]})
    assert traducao.traduzir_catalogo(catalogo, "JP") == {"traduzidas": 1, "falhas": 0}
    assert pedidos == [traducao.INSTRUCOES_ENCICLOPEDIA] and "decretos" in pedidos[0]
    assert _card(catalogo, "exemplo:4")["descricao"].startswith("Parque com trilhas")
    assert traducao.pendentes(catalogo, "JP") == []


def test_pasta_da_gaia_nova_e_antiga(tmp_path, monkeypatch):
    from hermes import llm

    monkeypatch.delenv("PROJETO_GAIA_DIR", raising=False)
    monkeypatch.setattr(llm, "RAIZ", tmp_path / "Project-HERMES")
    antiga = tmp_path / "Project G.A.I.A" / "assistant"
    antiga.mkdir(parents=True)
    assert llm.pasta_gaia() == antiga                       # só a antiga existe
    (tmp_path / "Project-GAIA").mkdir()
    assert llm.pasta_gaia() == tmp_path / "Project-GAIA"     # a nova vence
    monkeypatch.setenv("PROJETO_GAIA_DIR", str(tmp_path / "outra"))
    assert llm.pasta_gaia() == tmp_path / "outra"


def test_resumo_com_area_e_pedido_de_novo(catalogo, monkeypatch):
    texto = "O Lago X tem área de 12 km² e população ribeirinha de 3 mil habitantes. Tem praias de água doce."
    fonte = catalogo.execute(
        "INSERT INTO fonte (provedor, tipo, confianca, verificado_em) VALUES ('wikipedia-pt', 'aberta', 'media', '2026-12-06')"
    ).lastrowid
    catalogo.execute("UPDATE atracao SET descricao = ? WHERE chave = 'exemplo:4'", (texto,))
    catalogo.execute("INSERT OR REPLACE INTO proveniencia_campo VALUES ('atracao', 'exemplo:4', 'descricao', ?)", (fonte,))
    catalogo.commit()
    respostas = iter(["O Lago X tem 12 km² de área e muitas praias para nadar no verão.",
                      "Lago com praias de água doce, bom para nadar e passar a tarde."])
    monkeypatch.setattr(llm, "chaves", lambda: ["chave-de-teste"])
    monkeypatch.setattr(llm, "chamar_json", lambda m, modelo, max_tokens=4000: {"resumos": [next(respostas)]})
    assert traducao.traduzir_catalogo(catalogo, "JP") == {"traduzidas": 1, "falhas": 0}
    assert _card(catalogo, "exemplo:4")["descricao"].startswith("Lago com praias")


def test_texto_que_sempre_falha_sai_da_fila(catalogo, monkeypatch):
    monkeypatch.setattr(llm, "chaves", lambda: ["chave-de-teste"])
    monkeypatch.setattr(llm, "chamar_json", lambda m, modelo, max_tokens=4000: {"traducoes": []})
    _descricao_em_ingles(catalogo, "exemplo:4", "Mount Fuji is the highest mountain in Japan.")
    for _ in range(traducao.MAXIMO_FALHAS):
        assert traducao.traduzir_catalogo(catalogo, "JP")["falhas"] == 1
    assert traducao.pendentes(catalogo, "JP") == []
    # Texto novo da fonte volta para a fila.
    _descricao_em_ingles(catalogo, "exemplo:4", "Mount Fuji is an active volcano in Japan.")
    assert [c for c, _, _ in traducao.pendentes(catalogo, "JP")] == ["exemplo:4"]


def test_bairro_fora_de_tema_nao_gasta_traducao(catalogo):
    _descricao_em_ingles(catalogo, "exemplo:4", "Mount Fuji is the highest mountain in Japan.")
    catalogo.execute("UPDATE atracao SET tipo = 'bairro' WHERE chave = 'exemplo:4'")
    catalogo.commit()
    assert traducao.pendentes(catalogo, "JP") == []
    catalogo.execute("INSERT INTO atracao_tema (chave, tema) VALUES ('exemplo:4', 'otaku')")
    catalogo.commit()
    assert [c for c, _, _ in traducao.pendentes(catalogo, "JP")] == ["exemplo:4"]


def test_resumo_perde_so_a_frase_de_area():
    resumo = ("O Parque Estadual da Pedra Branca, na Zona Oeste do Rio de Janeiro, protege uma grande floresta urbana. "
              "Abrange cerca de 12.400 hectares. Tem trilhas até o Pico da Pedra Branca.")
    assert traducao.limpar_resumo(resumo) == (
        "O Parque Estadual da Pedra Branca, na Zona Oeste do Rio de Janeiro, protege uma grande floresta urbana. "
        "Tem trilhas até o Pico da Pedra Branca.")
    # "1.350 km²" não corta a frase no ponto do número; o que sobra curto demais vira None.
    assert traducao.limpar_resumo("O lago tem 1 350 km² de área.") is None
    assert traducao.limpar_resumo(None) is None


def test_km2_sem_o_simbolo_tambem_marca_enciclopedia():
    texto = "Marfil Lake is a lake in Mato Grosso, Brazil. Its surface area is 97.5 km2."
    assert traducao.enciclopedico(texto, "wikipedia-en")
    assert not traducao.enciclopedico("Mount Fuji is the highest mountain in Japan.", "wikipedia-en")


def test_area_por_extenso_em_ingles_marca_enciclopedia():
    for texto in ("Tennoji Zoo is a 11-hectare (27-acre) zoo in Osaka.",
                  "Lake Man covers 0.11 square kilometres.",
                  "The park covers 300 acres of forest."):
        assert traducao.enciclopedico(texto, "wikipedia-en"), texto
    assert not traducao.enciclopedico("The Massacre was a turning point in the war.", "wikipedia-en")


def test_estado_do_acre_nao_e_medida():
    texto = "A ponte liga Brasileia, no Acre, a Cobija, na Bolivia."
    assert not traducao.enciclopedico(texto, "wikipedia-pt")
    resumo = "A Serra do Divisor e um parque nacional localizado no Acre, Brasil."
    assert traducao.limpar_resumo(resumo) == resumo


def test_frase_com_area_sai_antes_de_ir_ao_modelo():
    texto = ("O parque fica em uma capital do Centro-Oeste do Brasil.\n"
             "Possui uma area de 135 hectares de cerrado. Tem trilhas para esportes radicais.")
    assert traducao.sem_medidas(texto) == ("O parque fica em uma capital do Centro-Oeste do Brasil. "
                                            "Tem trilhas para esportes radicais.")
    curto = "O parque tem 135 hectares. Tem trilhas."
    assert traducao.sem_medidas(curto) == curto


def test_detector_de_enciclopedia_reconhece_acentos_e_simbolos():
    for texto in ("O parque tem população de 3 mil.", "Área de 12 km².", "Segundo o censo de 2010, é grande.",
                  "Criado por decreto em 1990."):
        assert traducao.enciclopedico(texto, "wikipedia-pt"), texto
    assert not traducao.enciclopedico("O decretoX e o censorado não contam.", "wikipedia-pt")

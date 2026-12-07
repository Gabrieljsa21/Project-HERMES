from hermes import catalogo as cat
from hermes import recomendacao
from hermes.provedores.base import CidadeImportada, Fonte, LugarImportado

FONTE = Fonte(provedor="teste", tipo="exemplo", confianca="alta")
QUIOTO = CidadeImportada("wikidata:Q34600", "Quioto", FONTE, 35.01, 135.77, regiao_chave="wikidata:Q120730")
UJI = CidadeImportada("wikidata:Q207754", "Uji", FONTE, 34.88, 135.80, regiao_chave="wikidata:Q120730")


def _lugar(chave="wikidata:Q1", lat=34.93, lon=135.77, **campos):
    return LugarImportado(chave=chave, nome="Lugar", categoria="cultura", fonte=FONTE, conteudo_bruto={},
                          latitude=lat, longitude=lon, **campos)


def test_cidade_pela_cadeia_p131_vence_a_mais_proxima():
    # Fushimi fica mais perto do centro de Uji, mas é um bairro de Quioto.
    fushimi = _lugar(administrativos=frozenset({"wikidata:Q1100", "wikidata:Q34600", "wikidata:Q120730"}))
    assert cat.cidade_mais_proxima(fushimi.latitude, fushimi.longitude, [QUIOTO, UJI]) == UJI.chave
    assert cat.cidade_do_lugar(fushimi, [QUIOTO, UJI]) == QUIOTO.chave


def test_sem_cidade_na_cadeia_vale_a_mais_proxima():
    assert cat.cidade_do_lugar(_lugar(), [QUIOTO, UJI]) == UJI.chave
    longe = _lugar(lat=43.0, lon=142.0, administrativos=frozenset({"wikidata:Q35581"}))
    assert cat.cidade_do_lugar(longe, [QUIOTO, UJI]) is None


def test_atracao_sem_cidade_fica_com_a_regiao_da_cadeia(conexao):
    longe = _lugar(lat=43.0, lon=142.0, regiao_chave="wikidata:Q35581", regiao_nome="Hokkaido")
    cat.gravar_pais(conexao, "JP", [QUIOTO], [("teste", longe)])
    linha = conexao.execute(
        "SELECT a.cidade, r.nome FROM atracao a JOIN regiao r ON r.chave = a.regiao WHERE a.chave = ?",
        (longe.chave,)).fetchone()
    assert (linha["cidade"], linha["nome"]) == (None, "Hokkaido")


def test_fechado_nas_tags_do_osm():
    assert cat.fechado_no_osm({"disused:tourism": "attraction"})
    assert cat.fechado_no_osm({"end_date": "2019-02-17"})
    assert not cat.fechado_no_osm({"website": "https://exemplo.org", "wikidata": "Q1"})


def test_ocultos_fechado_e_complexo():
    atracoes = [
        {"chave": "wikidata:Q10", "tipo": "parque_tematico", "qid": "Q10"},   # o resort
        {"chave": "wikidata:Q11", "tipo": "parque_tematico", "qid": "Q11"},   # um dos parques
        {"chave": "wikidata:Q12", "tipo": "museu", "qid": "Q12"},             # tem parte de outro tipo
        {"chave": "wikidata:Q13", "tipo": "museu", "qid": "Q13"},
        {"chave": "osm:node/1", "tipo": None, "qid": "Q14"},                  # fechou (Wikidata)
        {"chave": "osm:node/2", "tipo": None, "qid": None},                   # fechou (tags do OSM)
        {"chave": "wikidata:Q15", "tipo": "museu", "qid": "Q15"},             # fecha só no futuro
        {"chave": "wikidata:Q16", "tipo": "sitio_arqueologico", "qid": "Q16"},  # mina fechada e tombada
    ]
    dados = {"Q10": {"partes": {"Q11"}}, "Q12": {"partes": {"Q11"}},
             "Q14": {"fechado_em": "2019-02-17T00:00:00Z"}, "Q15": {"fechado_em": "2099-01-01T00:00:00Z"},
             "Q16": {"fechado_em": "1923-01-01T00:00:00Z", "tombado": True}}
    ocultos = cat.ocultos_do_pais(atracoes, {"osm:node/2"}, dados, "2026-12-06")
    assert ocultos == {"wikidata:Q10": "complexo", "osm:node/1": "fechado", "osm:node/2": "fechado"}


def test_complexo_fica_quando_a_parte_fechou():
    atracoes = [{"chave": "wikidata:Q10", "tipo": "parque_tematico", "qid": "Q10"},
                {"chave": "wikidata:Q11", "tipo": "parque_tematico", "qid": "Q11"}]
    dados = {"Q10": {"partes": {"Q11"}}, "Q11": {"fechado_em": "2000-01-01T00:00:00Z"}}
    assert cat.ocultos_do_pais(atracoes, set(), dados, "2026-12-06") == {"wikidata:Q11": "fechado"}


def test_oculto_sai_dos_cards(catalogo):
    chave = recomendacao.listar_cards(catalogo, 1)[0]["chave"]
    catalogo.execute("UPDATE atracao SET oculto = 'fechado' WHERE chave = ?", (chave,))
    assert chave not in {c["chave"] for c in recomendacao.listar_cards(catalogo, 1)}


def test_comida_tem_minimo_proprio_de_artigos_e_classe_antes_de_museu(monkeypatch):
    from hermes.provedores.lugares import wikidata

    consultas = []
    monkeypatch.setattr(wikidata, "sparql", lambda consulta: consultas.append(consulta) or [])
    subclasses = {"Q5465500": {"Q5465500", "Q123124989"}, "Q132510": {"Q132510"}, "Q33506": {"Q33506", "Q5465500"}}
    wikidata.populares_por_categoria({"wikidata": "Q17", "minimo_sitelinks_por_categoria": {"gastronomia": 3}}, subclasses)
    assert len(consultas) == 1 and "?sl >= 3" in consultas[0]
    assert "wd:Q123124989" in consultas[0] and "wd:Q33506 " not in consultas[0]   # só classes de comida
    # Museu de comida é museu no Wikidata; a classe de comida vem antes e vence.
    assert wikidata.classificar({"Q5465500"}, subclasses)[1:] == ("gastronomia", "museu_comida")
    assert wikidata.populares_por_categoria({"wikidata": "Q17"}, subclasses) == []


def test_processo_morto_aparece_no_log_da_proxima_vez(tmp_path, caplog):
    from hermes import main

    marca = tmp_path / "rodando.txt"
    main.marcar_inicio(marca)
    assert marca.exists() and not caplog.records
    main.marcar_inicio(marca)   # a primeira execução não encerrou
    assert "terminou sem encerrar" in caplog.text


def test_rua_comercial_e_mercado_vencem_bairro():
    from hermes.provedores.lugares import wikidata

    # No Wikidata, shōtengai (Q96288394) é subclasse de bairro (Q123705).
    subclasses = {"Q123705": {"Q123705", "Q96288394", "Q96288605"}, "Q96288394": {"Q96288394", "Q96288605"},
                  "Q132510": {"Q132510", "Q28142754"}}
    assert wikidata.classificar({"Q28142754", "Q96288605"}, subclasses)[2] == "mercado"     # Mercado Nishiki
    assert wikidata.classificar({"Q96288394"}, subclasses)[2] == "rua_comercial"            # Ameyoko
    assert wikidata.classificar({"Q123705"}, subclasses)[2] == "bairro"


def test_lugar_que_saiu_do_corte_ganha_cidade_pela_cadeia(conexao, monkeypatch):
    from hermes.provedores.lugares import wikidata

    cat.gravar_pais(conexao, "JP", [QUIOTO, UJI], [("wikidata", _lugar("wikidata:Q9", lat=34.89, lon=135.80))])
    conexao.execute("UPDATE atracao SET cidade = NULL, regiao = NULL WHERE chave = 'wikidata:Q9'")
    conexao.commit()
    monkeypatch.setattr(wikidata, "administrativos", lambda codigos, classe: {
        "Q9": {"administrativos": frozenset({"wikidata:Q34600"}), "regiao_chave": "wikidata:Q120730",
               "regiao_nome": "Quioto (prefeitura)"}})
    # Importado agora: não mexe.
    assert cat.atualizar_fora_da_importacao(conexao, "JP", {}, {"wikidata:Q9"}, [QUIOTO, UJI]) == 0
    # Fora da importação: a cadeia diz Quioto, mesmo com Uji mais perto.
    assert cat.atualizar_fora_da_importacao(conexao, "JP", {}, set(), [QUIOTO, UJI]) == 1
    linha = conexao.execute("SELECT cidade, regiao FROM atracao WHERE chave = 'wikidata:Q9'").fetchone()
    assert tuple(linha) == ("wikidata:Q34600", "wikidata:Q120730")
    assert cat.atualizar_fora_da_importacao(conexao, "JP", {}, set(), [QUIOTO, UJI]) == 0

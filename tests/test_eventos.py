from hermes import eventos
from hermes.provedores.base import Fonte, LugarImportado


def test_meses_validos_descarta_lixo():
    assert eventos.meses_validos([12, 8, 8, 13, "5", 0]) == (8, 12)
    assert eventos.meses_validos("agosto") == ()


def test_pesquisar_grava_evento_com_meses_e_coordenada_da_cidade(catalogo, monkeypatch):
    from hermes import temas

    monkeypatch.setattr(eventos, "candidatos_llm", lambda pais, tema: [
        {"nome": "Sanja Matsuri", "cidade": "Tóquio", "meses": [5]},
        {"nome": "Festival inventado", "cidade": "Tóquio", "meses": [1]},
    ])
    monkeypatch.setattr(temas, "_buscar_ids", lambda texto, idioma: {"Sanja Matsuri": ["Q1"]}.get(texto, []))
    monkeypatch.setattr(eventos, "sparql", lambda consulta: [
        {"item": "http://www.wikidata.org/entity/Q1", "sitelinks": "12"}])
    fonte = Fonte(provedor="wikidata", tipo="aberta", confianca="alta")
    # O Wikidata não tem coordenada do evento: vale a da cidade sugerida.
    monkeypatch.setattr(eventos, "detalhar", lambda escolhidos, progresso: [
        LugarImportado(chave="wikidata:Q1", nome="Sanja Matsuri", categoria="eventos", tipo="evento",
                       fonte=fonte, conteudo_bruto={}, popularidade=12)])
    achados = eventos.pesquisar(catalogo, "JP", {"nome": "Japão", "wikidata": "Q17"}, "principais")
    assert [(e.nome, e.meses) for e in achados] == [("Sanja Matsuri", (5,))]
    linha = catalogo.execute("SELECT meses, latitude, tipo, categoria FROM atracao WHERE chave = 'wikidata:Q1'").fetchone()
    assert (linha["meses"], linha["tipo"], linha["categoria"]) == ("5", "evento", "eventos")
    assert linha["latitude"] is not None
    provedor = catalogo.execute(
        "SELECT f.provedor FROM proveniencia_campo pc JOIN fonte f ON f.id = pc.fonte_id "
        "WHERE pc.chave = 'wikidata:Q1' AND pc.campo = 'meses'").fetchone()["provedor"]
    assert provedor == "llm-meses"

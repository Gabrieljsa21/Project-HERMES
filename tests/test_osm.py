from datetime import date

from hermes import osm
from hermes.provedores.base import Fonte, LugarImportado


def _elemento(ident, tags, lat=35.70, lon=139.77, tipo="node"):
    return {"type": tipo, "id": ident, "lat": lat, "lon": lon, "tags": tags}


RESPOSTA = {"elements": [
    _elemento(1, {"tourism": "museum", "name": "Museu Pequeno", "name:en": "Small Museum"}),
    _elemento(2, {"amenity": "place_of_worship", "religion": "shinto", "name": "Santuário X", "wikidata": "Q9"}),
    _elemento(3, {"amenity": "place_of_worship", "religion": "jain", "name": "Outro", "wikidata": "Q8"}),
    _elemento(4, {"tourism": "museum", "name": "Fechado", "disused:tourism": "museum"}),
    _elemento(5, {"tourism": "viewpoint"}),  # sem nome
    {"type": "way", "id": 6, "center": {"lat": 35.0, "lon": 135.7},
     "tags": {"amenity": "public_bath", "bath:type": "onsen", "name": "Onsen Local"}},
    _elemento(7, {"tourism": "attraction", "name": "Akihabara Electric Town"}, lat=35.6985, lon=139.7732),
]}


def test_lugares_da_resposta_classifica_e_descarta():
    lugares = {l.chave: l for l in osm.lugares_da_resposta(RESPOSTA)}
    assert set(lugares) == {"osm:node/1", "osm:node/2", "osm:way/6", "osm:node/7"}
    assert lugares["osm:node/1"].nome == "Small Museum"          # name:en antes do nome local
    assert lugares["osm:node/1"].tipo == "museu"
    assert lugares["osm:node/1"].popularidade == osm.POPULARIDADE_SEM_WIKI
    assert lugares["osm:node/2"].tipo == "santuario"
    assert lugares["osm:node/2"].popularidade == osm.POPULARIDADE_COM_WIKI
    assert lugares["osm:way/6"].tipo == "onsen" and lugares["osm:way/6"].latitude == 35.0
    assert lugares["osm:node/1"].fonte.licenca == "ODbL 1.0"


def test_consulta_pede_wikipedia_so_para_templo_e_generico():
    texto = osm.consulta(35.0, 135.0, 11.1)
    assert "[bbox:34.9000," in texto
    assert 'nwr["amenity"~"^(place_of_worship)$"]["name"]["wikipedia"];' in texto
    assert 'nwr["tourism"~"^(museum|theme_park|zoo|aquarium|viewpoint)$"]["name"];' in texto
    assert 'nwr["tourism"~"^(attraction)$"]["name"]["wikipedia"];' in texto
    assert '["bath:type"="onsen"]' in texto


def test_lugares_da_resposta_poe_os_com_artigo_primeiro_e_limita(monkeypatch):
    monkeypatch.setattr(osm, "MAXIMO_POR_BASE", 2)
    chaves = [l.chave for l in osm.lugares_da_resposta(RESPOSTA)]
    assert chaves == ["osm:node/2", "osm:node/1"]   # o santuário com Wikidata, depois o museu


def test_importar_regiao_falha_com_erro_do_overpass(catalogo):
    catalogo.execute("UPDATE viagem SET cidade_base = 'exemplo:cidade-1', raio_km = 50 WHERE id = 1")
    catalogo.commit()
    resposta = {"elements": [], "remark": "runtime error: Query timed out"}
    try:
        osm.importar_regiao(catalogo, 1, buscar=lambda url, params, timeout: resposta)
        raise AssertionError("devia falhar")
    except osm.ErroOverpass:
        pass
    assert osm.precisa(catalogo, 1)   # não marca a região como importada


def test_novos_tira_o_que_o_catalogo_ja_tem():
    lugares = osm.lugares_da_resposta(RESPOSTA)
    existentes = [{"chave": "exemplo:2", "nome": "Akihabara", "latitude": 35.6984, "longitude": 139.7731},
                  {"chave": "wikidata:Q9", "nome": "Outro nome", "latitude": 10.0, "longitude": 10.0}]
    chaves = {l.chave for l in osm.novos(lugares, existentes)}
    assert chaves == {"osm:node/1", "osm:way/6"}   # Akihabara pelo nome perto, o santuário pelo Wikidata


def _detalhar_falso(escolhidos, progresso, classe_regiao=None):
    """O que o Wikidata devolveria para o santuário Q9: nome em português e resumo."""
    fonte = Fonte(provedor="wikidata", tipo="aberta", confianca="alta")
    return [LugarImportado(chave=f"wikidata:{qid}", nome="Santuário Nove", categoria="natureza", tipo=None,
                           fonte=fonte, conteudo_bruto={"item": qid}, descricao="Santuário xintoísta do bairro.",
                           fonte_descricao=fonte, latitude=1.0, longitude=1.0, popularidade=99)
            for qid in escolhidos if qid == "Q9"]


def test_importar_regiao_grava_em_volta_das_bases(catalogo, monkeypatch):
    monkeypatch.setattr(osm.traducao, "traduzir_catalogo", lambda *a, **k: {})
    catalogo.execute("UPDATE viagem SET cidade_base = 'exemplo:cidade-1', raio_km = 50 WHERE id = 1")
    catalogo.commit()
    pedidos = []

    def buscar(url, params, timeout):
        pedidos.append(params["data"])
        return RESPOSTA

    assert osm.precisa(catalogo, 1)
    assert osm.importar_regiao(catalogo, 1, buscar=buscar, detalhar=_detalhar_falso) == 3
    assert len(pedidos) == 1 and "[bbox:35.4643,139.4144,35.9147,139.9690]" in pedidos[0]
    linha = catalogo.execute("SELECT nome, tipo, categoria FROM atracao WHERE chave = 'osm:node/1'").fetchone()
    assert dict(linha) == {"nome": "Small Museum", "tipo": "museu", "categoria": "cultura"}
    # Com a tag `wikidata`: nome e resumo do Wikidata; chave, tipo, popularidade e ponto do OSM.
    santuario = dict(catalogo.execute("SELECT nome, descricao, tipo, popularidade, latitude FROM atracao "
                                      "WHERE chave = 'osm:node/2'").fetchone())
    assert santuario == {"nome": "Santuário Nove", "descricao": "Santuário xintoísta do bairro.",
                         "tipo": "santuario", "popularidade": osm.POPULARIDADE_COM_WIKI, "latitude": 35.70}
    assert not osm.precisa(catalogo, 1)
    assert osm.precisa(catalogo, 1, date.today().replace(year=date.today().year + 1))
    # Rodar de novo atualiza os mesmos lugares, sem duplicar.
    osm.importar_regiao(catalogo, 1, buscar=buscar, detalhar=_detalhar_falso)
    assert catalogo.execute("SELECT count(*) FROM atracao WHERE chave LIKE 'osm:%'").fetchone()[0] == 3

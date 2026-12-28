import httpx
import pytest

from hermes import banco, catalogo as modulo_catalogo, fotos, recomendacao, vigia
from hermes.fotos import procurar as procurar_de_verdade   # antes de o conftest trocar por um vazio
from hermes.provedores import http, wikimedia
from hermes.provedores.base import Fonte, ImagemImportada, LugarImportado

ABERTA = Fonte(provedor="openstreetmap", tipo="aberta", confianca="media")
MUSEU = {"chave": "osm:node/1", "nome": "Museu do Farol", "latitude": -27.60, "longitude": -48.55,
         "cidade": "Cidade Exemplo", "tags": {"tourism": "museum"}}


def _arquivo(titulo, lat=None, lon=None, categorias=(), descricao="", largura=1600, altura=1000, **info):
    pagina = {"title": f"File:{titulo}", "categories": [{"title": f"Category:{c}"} for c in categorias],
              "imageinfo": [{"mime": "image/jpeg", "width": largura, "height": altura,
                             "descriptionurl": f"https://commons.wikimedia.org/wiki/File:{titulo}",
                             "extmetadata": {"Artist": {"value": "<a href='x'>Fulana</a>"},
                                             "LicenseShortName": {"value": "CC BY-SA 4.0"},
                                             "ImageDescription": {"value": descricao}}, **info}]}
    if lat is not None:
        pagina["coordinates"] = [{"lat": lat, "lon": lon}]
    return pagina


@pytest.mark.parametrize("arquivo", [
    _arquivo("Museu do Farol 01.jpg", -27.601, -48.551),
    _arquivo("Museu do Faról, Cidade Exemplo.jpg"),                                # sem posição, com a cidade
])
def test_aceita_foto_do_lugar(arquivo):
    assert fotos.avaliar(MUSEU, arquivo)


@pytest.mark.parametrize("arquivo", [
    _arquivo("Praia vizinha.jpg", -27.6001, -48.5501),                             # ao lado, outro assunto
    _arquivo("Praia vizinha.jpg", -27.6001, -48.5501, descricao="Vista perto do Museu do Farol"),
    _arquivo("Restaurante ao lado do Museu do Farol.jpg", -27.6001, -48.5501),
    _arquivo("Rua do Museu do Farol.jpg", -27.6001, -48.5501),
    _arquivo("Mapa do Museu do Farol.png", -27.6001, -48.5501),
    _arquivo("Museu do Faroleiro.jpg", -27.6001, -48.5501),                        # outro nome
    _arquivo("Museu do Farol.jpg", -12.0, -38.5),                                  # homônimo em outra cidade
    _arquivo("Museu do Farol.jpg"),                                                # nada diz de que cidade é
    _arquivo("Museu do Farol.jpg", -27.6, -48.55, largura=300),
    _arquivo("Museu do Farol.svg", -27.6, -48.55, mime="image/svg+xml"),
    _arquivo("Museu do Farol.jpg", -27.6, -48.55, extmetadata={}),                 # sem licença
    _arquivo("Museu do Farol.png", -27.6, -48.55, categorias=["Locator maps of Cidade Exemplo"]),
    _arquivo("Amigos no Museu do Farol.jpg", -27.6, -48.55),
    _arquivo("Almoço no Museu do Farol.jpg", -27.6, -48.55),                       # evento e gente, não o lugar
    _arquivo("Loja Tal Museu do Farol.jpg", -27.6, -48.55),                        # a loja, com o nome do lugar
])
def test_recusa_foto_que_nao_e_do_lugar(arquivo):
    assert fotos.avaliar(MUSEU, arquivo) is None


def test_imagem_do_artigo_precisa_citar_o_lugar():
    def serve(arquivo):
        return fotos.avaliar(MUSEU, arquivo, fotos.DO_ARTIGO)
    assert serve(_arquivo("DSC01.jpg", categorias=["Museu do Farol"]))
    assert serve(_arquivo("CidadeMuseuFarol.jpg"))
    assert serve(_arquivo("DSC01.jpg", descricao="Fachada do Farol"))
    assert not serve(_arquivo("Leopardus wiedii.jpg", descricao="Margay cat"))
    assert not serve(_arquivo("Praia vizinha.jpg", -27.6, -48.55))
    assert not serve(_arquivo("Museu do Farol.png", categorias=["Unidentified logos"]))


def test_nome_generico_nao_identifica():
    assert not any(map(fotos.identifica, ["Mirante", "mirante leste", "Bairro de Centro", "Ecomuseu", "Museu (2)"]))
    assert fotos.identifica("Mirante do Cachorro")


def test_categoria_do_lugar():
    pagina = {"title": "Category:Museu do Farol", "categoryinfo": {"files": 4}, "categories": [
        {"title": "Category:Museums in Cidade Exemplo"}]}
    assert fotos.categoria_do_lugar(MUSEU, pagina)
    assert not fotos.categoria_do_lugar(MUSEU, {**pagina, "coordinates": [{"lat": -12.0, "lon": -38.5}]})
    assert not fotos.categoria_do_lugar(MUSEU, {**pagina, "categories": [{"title": "Category:Museums in Portugal"}]})
    assert not fotos.categoria_do_lugar(MUSEU, {**pagina, "categoryinfo": {"files": 0}})


@pytest.fixture
def commons(monkeypatch):
    """Commons falsa: arquivos por nome; `busca` e `perto` são o que as consultas por título e por posição devolvem."""
    dados = {"arquivos": {}, "busca": [], "perto": [], "categorias": {}, "conteudo": {}}
    monkeypatch.setattr(wikimedia, "entidades_wikidata", lambda qids: {})
    monkeypatch.setattr(wikimedia, "imagens_dos_artigos", lambda idioma, titulos: {})
    monkeypatch.setattr(wikimedia, "arquivos_commons",
                        lambda nomes: {n: dados["arquivos"][n] for n in nomes if n in dados["arquivos"]})
    monkeypatch.setattr(wikimedia, "categorias_commons",
                        lambda nomes: {n: dados["categorias"][n] for n in nomes if n in dados["categorias"]})
    monkeypatch.setattr(wikimedia, "arquivos_da_categoria", lambda nome: dados["conteudo"][nome])
    monkeypatch.setattr(wikimedia, "arquivos_perto", lambda lat, lon, raio: dados["perto"])

    def pelo_titulo(nome, limite, cidade=None):
        if isinstance(dados["busca"], Exception):
            raise dados["busca"]
        return dados["busca"]

    monkeypatch.setattr(wikimedia, "arquivos_pelo_titulo", pelo_titulo)
    return dados


def test_procurar_escolhe_a_foto_do_lugar_e_recusa_a_vizinha(commons):
    commons["busca"] = ["Praia vizinha.jpg", "Museu do Farol.jpg"]
    commons["arquivos"] = {"Praia vizinha.jpg": _arquivo("Praia vizinha.jpg", -27.6, -48.55, largura=4000),
                           "Museu do Farol.jpg": _arquivo("Museu do Farol.jpg", -27.6, -48.55)}
    achadas, sem_resposta = procurar_de_verdade([MUSEU])
    foto = achadas["osm:node/1"]
    assert (foto.arquivo, foto.autor, foto.licenca) == ("Museu do Farol.jpg", "Fulana", "CC BY-SA 4.0")
    assert foto.pagina.endswith("File:Museu do Farol.jpg") and "0 m do ponto" in foto.evidencia
    commons["busca"] = ["Praia vizinha.jpg"]
    assert procurar_de_verdade([MUSEU]) == ({}, set())


def test_procurar_pela_categoria_e_pela_etiqueta_do_osm(commons):
    commons["categorias"] = {"Museu do Farol": {"title": "Category:Museu do Farol", "categoryinfo": {"files": 2},
                                                "coordinates": [{"lat": -27.6, "lon": -48.55}]}}
    commons["conteudo"] = {"Museu do Farol": [
        _arquivo("Lustre do farol.jpg", largura=4000), _arquivo("Museu, farol e jardim.jpg"),
        _arquivo("Pombo.jpg", descricao="Pombo no Museu do Farol", largura=4000)]}
    assert procurar_de_verdade([MUSEU])[0]["osm:node/1"].arquivo == "Museu, farol e jardim.jpg"
    commons["arquivos"] = {"Fachada.jpg": _arquivo("Fachada.jpg")}
    com_etiqueta = {**MUSEU, "tags": {"image": "https://commons.wikimedia.org/wiki/File:Fachada.jpg"}}
    assert procurar_de_verdade([com_etiqueta])[0]["osm:node/1"].arquivo == "Fachada.jpg"


def test_busca_ocupada_deixa_o_lugar_para_depois(commons):
    commons["busca"] = wikimedia.ErroMediaWiki("cirrussearch-too-busy-error")
    assert procurar_de_verdade([MUSEU]) == ({}, {"osm:node/1"})


# --- Rede -----------------------------------------------------------------------

def _respostas(monkeypatch, *respostas):
    esperas, fila = [], list(respostas)
    monkeypatch.setattr(http.time, "sleep", esperas.append)
    monkeypatch.setattr(http.httpx, "get", lambda url, **k: httpx.Response(
        fila[0][0], headers=fila[0][1], json=fila.pop(0)[2], request=httpx.Request("GET", url)))
    return esperas


def test_429_espera_o_retry_after_e_repete(monkeypatch):
    esperas = _respostas(monkeypatch, (429, {"Retry-After": "7"}, {}),
                         (200, {}, {"query": {"search": [{"title": "File:A.jpg"}]}}))
    assert wikimedia.arquivos_pelo_titulo("Museu do Farol", 50) == ["A.jpg"]
    assert esperas == [7.0, wikimedia.PAUSA_API]


def test_429_com_espera_longa_desiste(monkeypatch):
    esperas = _respostas(monkeypatch, (429, {"Retry-After": "3600"}, {}))
    with pytest.raises(httpx.HTTPStatusError):
        wikimedia.arquivos_pelo_titulo("Museu do Farol", 50)
    assert esperas == []


def test_busca_ocupada_repete_e_depois_desiste(monkeypatch):
    ocupada = (200, {}, {"error": {"code": "cirrussearch-too-busy-error"}})
    esperas = _respostas(monkeypatch, ocupada, ocupada, ocupada)
    with pytest.raises(wikimedia.ErroMediaWiki):
        wikimedia.arquivos_pelo_titulo("Museu do Farol", 50)
    assert [e for e in esperas if e != wikimedia.PAUSA_API] == list(wikimedia.ESPERAS_OCUPADO)


def test_recusa_foto_na_categoria_de_outro_lugar():
    lugar = {**MUSEU, "vizinhos": frozenset({"mercado publico"})}
    trocada = ("Museu do Farol.jpg", -27.6, -48.55)
    assert fotos.avaliar(lugar, _arquivo(*trocada, ["Mercado Público (Cidade Exemplo)"])) is None
    assert fotos.avaliar(lugar, _arquivo(*trocada, ["Mercado Público", "Museu do Farol"]))


def test_pendentes_conhece_os_vizinhos(catalogo):
    _gravar(catalogo, _lugar("osm:node/1", "Museu do Farol"), _lugar("osm:node/2", "Mercado Público"))
    lugar = next(l for l in fotos.pendentes(catalogo, "JP") if l["chave"] == "osm:node/1")
    assert "mercado publico" in lugar["vizinhos"] and "museu do farol" not in lugar["vizinhos"]


def test_nome_comum_usa_a_posicao(commons):
    commons["busca"] = [f"Museu do Farol do Funchal {n}.jpg" for n in range(fotos.MAXIMO_POR_NOME)]
    commons["perto"] = ["Praia vizinha.jpg", "Museu do Farol.jpg"]
    commons["arquivos"] = {"Museu do Farol.jpg": _arquivo("Museu do Farol.jpg", -27.6, -48.55)}
    assert procurar_de_verdade([MUSEU])[0]["osm:node/1"].arquivo == "Museu do Farol.jpg"


# --- Banco ----------------------------------------------------------------------

def _lugar(chave, nome, imagem=None, descricao=None, provedor="wikipedia-pt", tipo=None):
    return LugarImportado(chave=chave, nome=nome, categoria="cultura", tipo=tipo, fonte=ABERTA,
                          conteudo_bruto={"tags": {}}, descricao=descricao, imagem=imagem,
                          fonte_descricao=Fonte(provedor, "aberta", "alta") if descricao else None,
                          latitude=35.7, longitude=139.7, popularidade=0.3)


def _gravar(conexao, *lugares):
    modulo_catalogo.gravar_lugares(conexao, "JP", "openstreetmap", list(lugares))


def _url(conexao, chave="osm:node/1"):
    return [l["url"] for l in conexao.execute("SELECT url FROM imagem WHERE chave = ?", (chave,))]


def test_completar_grava_e_a_reimportacao_nao_perde(catalogo, monkeypatch):
    _gravar(catalogo, _lugar("osm:node/1", "Museu do Farol"), _lugar("osm:node/2", "Museu Vazio"),
            _lugar("osm:node/3", "Museu Ocupado"))
    foto = fotos.Foto("Museu do Farol.jpg", "nome no título", "Fulana", "CC BY-SA 4.0", "https://exemplo/pagina")
    monkeypatch.setattr(fotos, "procurar", lambda lugares, progresso: (
        {"osm:node/1": foto} if any(l["chave"] == "osm:node/1" for l in lugares) else {}, {"osm:node/3"}))
    assert fotos.completar(catalogo, "JP") == 1
    linha = dict(catalogo.execute(
        "SELECT i.autor, i.licenca, f.url, f.provedor FROM imagem i JOIN fonte f ON f.id = i.fonte_id "
        "WHERE i.chave = 'osm:node/1'").fetchone())
    assert linha == {"autor": "Fulana", "licenca": "CC BY-SA 4.0", "url": "https://exemplo/pagina",
                     "provedor": fotos.PROVEDOR}
    # Procurado sem achar espera a validade; sem resposta volta na próxima rodada.
    esperando = {l["chave"] for l in fotos.pendentes(catalogo, "JP")}
    assert "osm:node/3" in esperando and not {"osm:node/1", "osm:node/2"} & esperando

    _gravar(catalogo, _lugar("osm:node/1", "Museu do Farol"))
    assert _url(catalogo) == [wikimedia.url_imagem("Museu do Farol.jpg")]
    # Limpeza de fontes da importação do país: a fonte da foto continua.
    modulo_catalogo.gravar_pais(catalogo, "JP", [], [])
    assert catalogo.execute("SELECT COUNT(*) FROM fonte WHERE provedor = ?", (fotos.PROVEDOR,)).fetchone()[0] == 1
    # O provedor passou a ter foto: vale a dele, sem duplicar.
    oficial = ImagemImportada("https://exemplo/oficial.jpg", Fonte("wikimedia-commons", "aberta", "alta"))
    _gravar(catalogo, _lugar("osm:node/1", "Museu do Farol", oficial))
    assert _url(catalogo) == ["https://exemplo/oficial.jpg"]
    # E a foto que veio do provedor continua saindo quando ele deixa de ter.
    _gravar(catalogo, _lugar("osm:node/1", "Museu do Farol"))
    assert _url(catalogo) == []


def test_laco_da_vigia_completa_o_que_ja_estava_gravado(catalogo, monkeypatch):
    _gravar(catalogo, _lugar("osm:node/1", "Museu do Farol"))
    foto = fotos.Foto("Museu do Farol.jpg", "nome no título", None, "CC0", None)
    monkeypatch.setattr(fotos, "procurar", lambda lugares, progresso: ({"osm:node/1": foto}, set()))
    vigia.completar_fotos(catalogo)
    assert _url(catalogo) == [wikimedia.url_imagem("Museu do Farol.jpg")]


def test_sem_foto_e_sem_descricao_fica_por_ultimo(catalogo):
    generica = "Museu em Tóquio, Japão."
    _gravar(catalogo, _lugar("osm:node/1", "Alfa"),
            _lugar("osm:node/2", "Beta", descricao=generica, provedor="wikidata-descricao-pt"),
            _lugar("osm:node/3", "Gama", descricao="Farol de 1890 com vista para a baía."))
    catalogo.execute("UPDATE atracao SET popularidade = 500 WHERE chave = 'osm:node/1'")
    catalogo.commit()
    deck = recomendacao.montar_deck(catalogo, 1, quantidade=500)
    vazios = [c["vazio"] for c in deck]
    assert vazios == sorted(vazios)                               # todos os vazios depois dos outros
    situacao = {c["chave"]: c["vazio"] for c in deck}             # e ninguém some
    assert (situacao["osm:node/1"], situacao["osm:node/2"], situacao["osm:node/3"]) == (True, True, False)
    recomendacao.reagir(catalogo, 1, "osm:node/1", "curtir")
    assert [c["chave"] for c in recomendacao.listar_cards(catalogo, 1, reacao="curtir")] == ["osm:node/1"]


def test_ranking_do_tipo_poe_os_vazios_no_fim(catalogo):
    _gravar(catalogo, _lugar("osm:node/1", "Alfa", tipo="jardim"),
            _lugar("osm:node/2", "Beta", tipo="jardim", descricao="Jardim de 1920 com casa de chá."))
    catalogo.execute("UPDATE atracao SET popularidade = 500 WHERE chave = 'osm:node/1'")
    cards = [c for c in recomendacao.listar_cards(catalogo, 1) if c["chave"].startswith("osm:")]
    assert [c["nome"] for c in recomendacao.ranking_tipo(cards, "jardim", None)] == ["Beta", "Alfa"]


def test_banco_da_versao_anterior_ganha_a_tabela(conexao):
    assert banco.versao(conexao) == 24
    assert conexao.execute("SELECT COUNT(*) FROM busca_foto").fetchone()[0] == 0

"""Destinos vigiados sem data: busca por origem na janela de 1 a 6 meses, custo total com o
trajeto até o aeroporto, recorde e aviso para o Discord."""

import json
import sqlite3
from datetime import date

from hermes import banco, destinos, recomendacao, vigia

ORIGENS = {
    "PLU": {"nome": "Pampulha", "ida_volta": 100, "como": "app até o aeroporto"},
    "CNF": {"nome": "Confins", "ida_volta": 320, "como": "ônibus até Confins"},
    "GRU": {"nome": "Guarulhos", "ida_volta": 620, "como": "ônibus até Guarulhos"},
}


def _kiwi(precos, chamadas=None):
    """`precos[(origem, destino)]`: preço da passagem; origem ausente não acha voo."""
    def buscar(url, ferramenta, argumentos):
        if chamadas is not None:
            chamadas.append(argumentos)
        preco = precos.get((argumentos["flyFrom"], argumentos["flyTo"]))
        if preco is None:
            return {"currency": "BRL", "itineraries": []}
        origem = argumentos["flyFrom"]
        return {"currency": "BRL", "itineraries": [
            {"price": preco, "bookingUrl": f"https://kiwi/{origem}-{argumentos['flyTo']}",
             "outbound": {"route": [origem, "CGH"], "departureTime": "2027-01-14T08:00"},
             "inbound": {"route": ["CGH", origem], "departureTime": "2027-01-16T19:00"}},
            {"price": preco + 100, "outbound": {"route": [origem, "X", "CGH"]}, "inbound": {}}]}
    return buscar


def _dia(conexao, numero, precos, monkeypatch):
    monkeypatch.setattr(destinos, "carregar_origens", lambda: ORIGENS)
    conexao.execute("DELETE FROM cotacao")
    return vigia.rodar(conexao, {}, date(2026, 12, numero), _kiwi(precos))


def test_origens_do_exemplo_quando_nao_ha_as_do_usuario(tmp_path, monkeypatch):
    monkeypatch.setattr(destinos, "CAMINHO_ORIGENS", tmp_path / "origens.json")
    origens = destinos.carregar_origens()
    assert {"CNF", "GRU"} <= set(origens) and "_fonte" not in origens
    assert origens["CNF"]["ida_volta"] > 0 and origens["GRU"]["ida_volta"] > origens["CNF"]["ida_volta"]
    # Com o arquivo do usuário em data/, vale ele.
    (tmp_path / "origens.json").write_text('{"PLU": {"nome": "Pampulha", "ida_volta": 0}}', encoding="utf-8")
    assert destinos.carregar_origens() == {"PLU": {"nome": "Pampulha", "ida_volta": 0}}


def test_busca_cada_origem_e_escolhe_pelo_total(conexao):
    lista = destinos.listar(conexao)
    assert [(d["nome"], d["destino"], d["origens"]) for d in lista] == [
        ("Japão", "TYO", "CNF,GRU"), ("São Paulo", "SAO", "CNF"), ("Florianópolis", "FLN", "CNF,GRU")]
    chamadas = []
    curitiba = {**lista[2], "nome": "Curitiba", "destino": "CWB", "origens": "PLU,CNF,GRU"}
    # Guarulhos tem a passagem mais barata (451), mas o ônibus até SP (620) a deixa em 1.071;
    # Confins (739 + 320 = 1.059) sai mais barato no total; Pampulha (1.640 + 100) perde.
    achado = destinos.buscar_menor(conexao, curitiba, date(2026, 11, 14),
                                   _kiwi({("PLU", "CWB"): 1640, ("CNF", "CWB"): 739, ("GRU", "CWB"): 451}, chamadas),
                                   ORIGENS)
    assert [c["flyFrom"] for c in chamadas] == ["PLU", "CNF", "GRU"]
    assert (achado["origem"], achado["preco"], achado["terra"], achado["total"]) == ("CNF", 739, 320, 1059)
    argumentos = chamadas[0]
    assert argumentos["departureDate"] == "14/12/2026" and argumentos["departureDateTo"] == "13/05/2027"
    assert argumentos["nights_in_dst_from"] == 2 and argumentos["nights_in_dst_to"] == 5


def test_avisa_so_abaixo_do_menor_total_ja_registrado(conexao, monkeypatch):
    conexao.execute("UPDATE alvo_preco SET ativo = 0 WHERE id != 2")      # só São Paulo
    conexao.execute("UPDATE alvo_preco SET origens = 'PLU,CNF' WHERE id = 2")
    precos = {("PLU", "SAO"): 900, ("CNF", "SAO"): 341}
    assert _dia(conexao, 1, precos, monkeypatch) == []                  # 661 no total: ponto de partida
    assert _dia(conexao, 2, precos, monkeypatch) == []                  # igual: nada
    novos = _dia(conexao, 3, {**precos, ("CNF", "SAO"): 300}, monkeypatch)
    assert len(novos) == 1 and novos[0].startswith("São Paulo: saindo de Confins, ida 14/01 e volta 16/01, direto.")
    assert "Menor custo já visto: R$ 620 (passagem R$ 300 + ônibus até Confins R$ 320). Antes: R$ 661." in novos[0]
    # A passagem de Pampulha cai, mas o total (550 + 100 = 650) não bate o recorde de 620: nada.
    assert _dia(conexao, 4, {("PLU", "SAO"): 550, ("CNF", "SAO"): 400}, monkeypatch) == []
    sp = destinos.listar(conexao)[1]
    assert (sp["ultimo"]["origem"], sp["ultimo"]["total"]) == ("PLU", 650) and sp["recorde"]["total"] == 620
    assert sp["dias_acompanhados"] == 4
    pendentes = vigia.pendentes_discord(conexao)
    assert [(p["viagem"], p["alvo_id"], p["viagem_id"]) for p in pendentes] == [("São Paulo", 2, None)]
    assert pendentes[0]["fala"] == "São Paulo chegou ao menor custo já visto: 620 reais, com a passagem."
    # Desligado, o destino não é mais buscado.
    destinos.ativar(conexao, 2, False)
    assert _dia(conexao, 5, {("CNF", "SAO"): 10}, monkeypatch) == []
    assert destinos.listar(conexao)[1]["dias_acompanhados"] == 4


def test_migracao_deixa_aviso_sem_viagem(tmp_path):
    """Banco na versão 15: o aviso tinha viagem obrigatória; a 16 refaz a tabela sem perder nada."""
    caminho = tmp_path / "hermes.db"
    conexao = banco.conectar(caminho)
    conexao.execute("INSERT INTO pais (codigo, nome, moeda) VALUES ('JP', 'Japão', 'JPY')")
    conexao.execute("INSERT INTO viagem (id, pais, nome, criado_em) VALUES (1, 'JP', 'Japão', '2026-11-14')")
    conexao.execute("DROP TABLE aviso")
    conexao.execute("DROP TABLE preco_alvo")
    conexao.execute("CREATE TABLE aviso (id INTEGER PRIMARY KEY, viagem_id INTEGER NOT NULL REFERENCES viagem(id), "
                    "tipo TEXT NOT NULL, chave TEXT NOT NULL, texto TEXT NOT NULL, link TEXT, criado_em TEXT NOT NULL, "
                    "lido INTEGER NOT NULL DEFAULT 0, discord_em TEXT, UNIQUE (viagem_id, tipo, chave))")
    conexao.execute("INSERT INTO aviso (viagem_id, tipo, chave, texto, criado_em) VALUES (1, 'prazo', 'x', 'Antigo', 'h')")
    conexao.execute("UPDATE versao_esquema SET versao = 15")
    conexao.commit()
    conexao.close()
    conexao = banco.conectar(caminho)
    assert banco.versao(conexao) == banco.VERSAO_ESQUEMA
    assert [a["texto"] for a in vigia.avisos(conexao)] == ["Antigo"]
    assert vigia.avisar(conexao, None, "preco", "d1", "Novo", alvo_id=1)
    assert not vigia.avisar(conexao, None, "preco", "d1", "Novo", alvo_id=1)       # repetido: não
    assert {a["texto"] for a in vigia.avisos(conexao)} == {"Antigo", "Novo"}
    assert {l["name"] for l in conexao.execute("PRAGMA table_info(preco_alvo)")} >= {"terra", "total", "ida_sai", "volta_chega"}
    conexao.close()
    assert sqlite3.connect(caminho).execute("PRAGMA foreign_key_check").fetchall() == []


def test_migracao_17_preenche_o_total(tmp_path):
    caminho = tmp_path / "hermes.db"
    conexao = banco.conectar(caminho)
    conexao.execute("DROP TABLE preco_alvo")
    conexao.execute("CREATE TABLE preco_alvo (alvo_id INTEGER NOT NULL, dia TEXT NOT NULL, preco INTEGER NOT NULL, "
                    "link TEXT, origem TEXT, ida TEXT, volta TEXT, PRIMARY KEY (alvo_id, dia))")
    conexao.execute("INSERT INTO preco_alvo (alvo_id, dia, preco) VALUES (2, '2026-11-14', 341)")
    conexao.execute("UPDATE versao_esquema SET versao = 16")
    conexao.commit()
    conexao.close()
    conexao = banco.conectar(caminho)
    linha = conexao.execute("SELECT preco, terra, total FROM preco_alvo").fetchone()
    assert tuple(linha) == (341, 0, 341)


COM_TREM = {"CNF": {"nome": "Confins", "ida_volta": 320, "como": "ônibus até Confins",
                    "trem": {"por_trecho": 85, "como": "trem até BH", "ida_voo_entre": ["23:45", "06:00"],
                             "volta_chega_entre": ["22:00", "05:00"], "ida_horario": ["15:16", "20:45"],
                             "volta_horario": ["07:00", "12:30"]}, "horas": 5.5}}


def _voo(preco, ida_sai, volta_chega, link=None):
    return {"price": preco, "bookingUrl": link,
            "outbound": {"route": ["CNF", "FLN"], "departureTime": ida_sai},
            "inbound": {"route": ["FLN", "CNF"], "departureTime": f"{volta_chega[:10]}T12:00", "arrivalTime": volta_chega}}


# O de R$ 598 chega na hora do trem (598 + 245 = 843); o de R$ 574 é o menor com ônibus (894 contra 918).
VOOS = {"currency": "BRL", "itineraries": [_voo(598, "2027-02-15T17:20", "2027-02-17T22:35", "https://kiwi/trem"),
                                           _voo(574, "2027-02-15T17:20", "2027-02-17T20:05", "https://kiwi/onibus")]}


def test_opcoes_de_trajeto_seguem_o_horario_do_voo():
    def opcoes(ida_sai, volta_chega, dados=COM_TREM["CNF"], onibus=320):
        return destinos.opcoes_trajeto({"ida_sai": ida_sai, "volta_chega": volta_chega}, dados, onibus)

    def resumo(*argumentos):
        return [(o["nome"], o["valor"], o["no_total"]) for o in opcoes(*argumentos)]
    so_onibus = [("Ônibus", 320, True)]
    # Voo de dia: o trem não serve.
    assert resumo("2027-01-14T10:00", "2027-01-20T15:00") == so_onibus
    assert resumo("2027-01-14T23:50", "2027-01-20T12:00") == [*so_onibus, ("Trem na ida", 245, False)]
    assert resumo("2027-01-14T10:00", "2027-01-20T22:35") == [*so_onibus, ("Trem na volta", 245, False)]
    assert resumo("2027-01-15T02:30", "2027-01-20T23:10") == [
        *so_onibus, ("Trem na ida", 245, False), ("Trem na volta", 245, False), ("Trem na ida e na volta", 170, False)]
    # Voo sem horário, origem sem trem e aeroporto sem custo.
    assert resumo(None, None) == so_onibus
    assert resumo("2027-01-15T02:30", "2027-01-20T23:10", {"ida_volta": 320}) == so_onibus
    assert resumo("2027-01-15T02:30", "2027-01-20T23:10", {}, 0) == []


def test_trecho_traz_valor_viagem_e_espera():
    voo = {"ida_sai": "2027-01-15T02:30", "volta_chega": "2027-01-20T22:35"}
    ida, volta = destinos.opcoes_trajeto(voo, COM_TREM["CNF"], 320)[-1]["trechos"]
    # O trem chega às 20h45 para o voo das 2h30; na volta, o voo pousa às 22h35 e o trem sai às 7h.
    assert (ida["valor"], ida["minutos"], ida["espera"]) == (85, 329, 345)
    assert (volta["valor"], volta["minutos"], volta["espera"], volta["como"]) == (85, 330, 505, "trem até BH")
    # Custo ímpar: os trechos somam o total. Sem horário do trem, a espera não é inventada.
    sem_horario = {"horas": 5.5, "trem": {k: v for k, v in COM_TREM["CNF"]["trem"].items() if "horario" not in k}}
    onibus, _, _, trem = destinos.opcoes_trajeto(voo, sem_horario, 321)
    assert [(t["valor"], t["minutos"], t["espera"]) for t in onibus["trechos"]] == [(160, 330, None), (161, 330, None)]
    assert [(t["minutos"], t["espera"]) for t in trem["trechos"]] == [(None, None)] * 2


def test_total_e_escolha_usam_onibus_nos_dois_sentidos(conexao):
    alvo = {"origens": "CNF", "destino": "FLN", "dias_de": 30, "dias_ate": 180, "noites_min": 2, "noites_max": 5}
    achado = destinos.buscar_menor(conexao, alvo, date(2026, 12, 28), lambda *_: VOOS, COM_TREM)
    assert (achado["preco"], achado["terra"], achado["total"]) == (574, 320, 894)
    assert achado["terra_como"] == "ônibus até Confins"


def test_ficha_mostra_o_trem_fora_do_total(conexao, monkeypatch):
    monkeypatch.setattr(destinos, "carregar_origens", lambda: COM_TREM)
    alvo = {**destinos.listar(conexao)[2], "origens": "CNF"}
    so_o_do_trem = {**VOOS, "itineraries": VOOS["itineraries"][:1]}
    destinos.conferir(conexao, alvo, date(2026, 12, 27), lambda *_: so_o_do_trem)
    ultimo = destinos.listar(conexao)[2]["ultimo"]
    assert (ultimo["terra"], ultimo["total"]) == (320, 918)
    assert [(o["nome"], o["valor"], o["no_total"]) for o in ultimo["trajetos"]] == [
        ("Ônibus", 320, True), ("Trem na volta", 245, False)]
    # No dia seguinte aparece o voo mais barato de ônibus: o trem some e o aviso traz a mesma conta.
    aviso = destinos.conferir(conexao, alvo, date(2026, 12, 28), lambda *_: VOOS)
    assert "R$ 894 (passagem R$ 574 + ônibus até Confins R$ 320). Antes: R$ 918." in aviso["texto"]
    assert "894 reais" in aviso["fala"]
    assert [o["nome"] for o in destinos.listar(conexao)[2]["ultimo"]["trajetos"]] == ["Ônibus"]


def _gravar_antigo(conexao, dia, preco, terra, volta="2027-02-17"):
    conexao.execute("INSERT INTO preco_alvo (alvo_id, dia, preco, terra, total, link, origem, ida, volta) "
                    "VALUES (3, ?, ?, ?, ?, 'antigo', 'CNF', '2027-02-15', ?)", (dia, preco, terra, preco + terra, volta))


def test_historico_antigo_passa_para_a_conta_de_onibus(conexao, monkeypatch):
    monkeypatch.setattr(destinos, "carregar_origens", lambda: COM_TREM)
    alvo = destinos.listar(conexao)[2]
    chave = destinos._consulta(alvo, "CNF", date(2026, 12, 28))[1]  # noqa: SLF001
    conexao.execute("INSERT INTO cotacao (chave, resposta, consultado_em) VALUES (?, ?, '2026-12-28T00:06:12')",
                    (chave, json.dumps(VOOS)))
    _gravar_antigo(conexao, "2026-12-25", 700, 320)    # já era de ônibus: fica
    _gravar_antigo(conexao, "2026-12-26", 600, 170)    # trem nos dois sentidos, sem a busca guardada
    _gravar_antigo(conexao, "2026-12-28", 598, 245)    # com a busca guardada: escolhe de novo
    assert destinos.refazer_historico(conexao) == 2
    dias = [tuple(l) for l in conexao.execute("SELECT dia, preco, terra, total, link, volta_chega FROM preco_alvo ORDER BY dia")]
    assert dias == [("2026-12-25", 700, 320, 1020, "antigo", None), ("2026-12-26", 600, 320, 920, "antigo", None),
                    ("2026-12-28", 574, 320, 894, "https://kiwi/onibus", "2027-02-17T20:05")]
    assert destinos.listar(conexao)[2]["recorde"]["total"] == 894
    # Repetir (a cada vez que o servidor sobe) não muda nada.
    assert destinos.refazer_historico(conexao) == 0
    assert [tuple(l) for l in conexao.execute(
        "SELECT dia, preco, terra, total, link, volta_chega FROM preco_alvo ORDER BY dia")] == dias


def test_dia_de_onibus_ganha_so_o_horario_do_voo(conexao, monkeypatch):
    monkeypatch.setattr(destinos, "carregar_origens", lambda: COM_TREM)
    chave = destinos._consulta(destinos.listar(conexao)[2], "CNF", date(2026, 12, 28))[1]  # noqa: SLF001
    conexao.execute("INSERT INTO cotacao (chave, resposta, consultado_em) VALUES (?, ?, 'h')", (chave, json.dumps(VOOS)))
    _gravar_antigo(conexao, "2026-12-28", 598, 320)
    assert destinos.refazer_historico(conexao) == 0
    ultimo = destinos.listar(conexao)[2]["ultimo"]
    assert (ultimo["total"], ultimo["link"], ultimo["volta_chega"]) == (918, "antigo", "2027-02-17T22:35")
    assert ultimo["trajetos"][1]["valor"] == 245


def test_trem_das_origens_e_coerente():
    # O arquivo real (data/origens.json) fica fora do git; sem ele vale o exemplo, sem trem.
    origens = destinos.carregar_origens()
    for origem in origens.values():
        if not isinstance(origem, dict) or "trem" not in origem:
            continue
        trem = origem["trem"]
        assert 0 < trem["por_trecho"] * 2 < origem["ida_volta"]
        assert len(trem["ida_voo_entre"]) == 2 and len(trem["volta_chega_entre"]) == 2


def test_destino_desligado_some_dos_avisos(conexao):
    vigia.avisar(conexao, None, "preco", "1", "Ligado", alvo_id=1)
    vigia.avisar(conexao, None, "preco", "2", "Desligado", alvo_id=2)
    destinos.ativar(conexao, 2, False)
    assert [a["texto"] for a in vigia.avisos(conexao)] == ["Ligado"]


def test_destino_ligado_ao_catalogo_e_foto(catalogo):
    paises = {"JP": {"nome": "Japão"}}
    assert destinos.no_catalogo(catalogo, "Japão", paises) == {"pais": "JP", "cidade": None}
    cidade = catalogo.execute("SELECT chave, nome FROM cidade LIMIT 1").fetchone()
    assert destinos.no_catalogo(catalogo, cidade["nome"], paises) == {"pais": "JP", "cidade": cidade["chave"]}
    assert destinos.no_catalogo(catalogo, "Atlântida", paises) == {"pais": None, "cidade": None}


def test_foto_do_destino_e_a_do_lugar_mais_conhecido(catalogo):
    lugares = [l["chave"] for l in catalogo.execute("SELECT chave FROM atracao WHERE pais = 'JP' ORDER BY chave LIMIT 3")]
    catalogo.execute("DELETE FROM imagem")
    for ordem, chave in enumerate(lugares):
        catalogo.execute("INSERT INTO imagem (entidade, chave, url) VALUES ('atracao', ?, ?)", (chave, f"foto{ordem}"))
        catalogo.execute("UPDATE atracao SET popularidade = ?, tipo = ? WHERE chave = ?",
                         (100 + ordem, "arranha_ceu" if ordem == 2 else None, chave))
    assert recomendacao.foto_destaque(catalogo, "JP")["url"] == "foto1"
    assert recomendacao.foto_destaque(catalogo, "JP", viagem_id=1) is None
    recomendacao.reagir(catalogo, 1, lugares[0], "curtir")
    assert recomendacao.foto_destaque(catalogo, "JP", viagem_id=1)["url"] == "foto0"

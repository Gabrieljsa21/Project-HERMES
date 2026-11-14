"""Destinos vigiados sem data: busca por origem na janela de 1 a 6 meses, custo total com o
trajeto até o aeroporto, recorde e aviso para o Discord."""

import sqlite3
from datetime import date

from hermes import banco, destinos, vigia

ORIGENS = {
    "PLU": {"nome": "Cidade", "ida_volta": 100, "como": "app até o aeroporto"},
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


def test_origens_do_config_tem_os_tres_aeroportos():
    origens = destinos.carregar_origens()
    assert {"PLU", "CNF", "GRU"} <= set(origens)
    assert origens["PLU"]["ida_volta"] == 0                             # o usuário fica perto do aeroporto
    assert origens["CNF"]["ida_volta"] > 0 and origens["GRU"]["ida_volta"] > origens["CNF"]["ida_volta"]


def test_busca_cada_origem_e_escolhe_pelo_total(conexao):
    lista = destinos.listar(conexao)
    assert [(d["nome"], d["destino"], d["origens"]) for d in lista] == [
        ("Japão", "TYO", "PLU,CNF,GRU"), ("São Paulo", "SAO", "PLU,CNF"), ("Curitiba", "CWB", "PLU,CNF,GRU")]
    chamadas = []
    curitiba = lista[2]
    # Guarulhos tem a passagem mais barata (451), mas o ônibus até SP (620) a deixa em 1.071;
    # Confins (739 + 320 = 1.059) sai mais barato no total; Cidade (1.640 + 100) perde.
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
    precos = {("PLU", "SAO"): 900, ("CNF", "SAO"): 341}
    assert _dia(conexao, 1, precos, monkeypatch) == []                  # 661 no total: ponto de partida
    assert _dia(conexao, 2, precos, monkeypatch) == []                  # igual: nada
    novos = _dia(conexao, 3, {**precos, ("CNF", "SAO"): 300}, monkeypatch)
    assert len(novos) == 1 and novos[0].startswith("São Paulo: saindo de Confins, ida 14/01 e volta 16/01, direto.")
    assert "Menor custo já visto: R$ 620 (passagem R$ 300 + ônibus até Confins R$ 320). Antes: R$ 661." in novos[0]
    # A passagem de Cidade cai, mas o total (550 + 100 = 650) não bate o recorde de 620: nada.
    assert _dia(conexao, 4, {("PLU", "SAO"): 550, ("CNF", "SAO"): 400}, monkeypatch) == []
    sp = destinos.listar(conexao)[1]
    assert (sp["ultimo"]["origem"], sp["ultimo"]["total"]) == ("PLU", 650) and sp["recorde"]["total"] == 620
    assert sp["dias_acompanhados"] == 4
    pendentes = vigia.pendentes_discord(conexao)
    assert [(p["viagem"], p["alvo_id"], p["viagem_id"]) for p in pendentes] == [("São Paulo", 2, None)]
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
    assert {l["name"] for l in conexao.execute("PRAGMA table_info(preco_alvo)")} >= {"terra", "total"}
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

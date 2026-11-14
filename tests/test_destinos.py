"""Destinos vigiados sem data: busca na janela de 1 a 6 meses, recorde e aviso para o Discord."""

import sqlite3
from datetime import date

from hermes import banco, destinos, vigia


def _kiwi(precos, chamadas=None):
    def buscar(url, ferramenta, argumentos):
        if chamadas is not None:
            chamadas.append(argumentos)
        preco = precos[argumentos["flyTo"]]
        return {"currency": "BRL", "itineraries": [
            {"price": preco, "bookingUrl": f"https://kiwi/{argumentos['flyTo']}",
             "outbound": {"route": ["CNF", "CGH"], "departureTime": "2027-01-14T08:00"},
             "inbound": {"route": ["CGH", "CNF"], "departureTime": "2027-01-16T19:00"}},
            {"price": preco + 100, "outbound": {"route": ["PLU", "CNF", "CGH"]}, "inbound": {}}]}
    return buscar


def _dia(conexao, numero, precos):
    conexao.execute("DELETE FROM cotacao")
    return vigia.rodar(conexao, {}, date(2026, 12, numero), _kiwi(precos))


def test_destinos_padrao_e_busca_na_janela(conexao):
    lista = destinos.listar(conexao)
    assert [(d["nome"], d["destino"], d["origens"]) for d in lista] == [
        ("Japão", "TYO", "PLU,CNF,GRU"), ("São Paulo", "SAO", "PLU,CNF"), ("Curitiba", "CWB", "PLU,CNF,GRU")]
    chamadas = []
    achado = destinos.buscar_menor(conexao, lista[1], date(2026, 11, 14), _kiwi({"SAO": 341}, chamadas))
    assert achado == {"preco": 341, "link": "https://kiwi/SAO", "origem": "CNF", "rota": ["CNF", "CGH"],
                      "ida": "2027-01-14", "volta": "2027-01-16"}
    argumentos = chamadas[0]
    assert argumentos["departureDate"] == "14/12/2026" and argumentos["departureDateTo"] == "13/05/2027"
    assert argumentos["nights_in_dst_from"] == 2 and argumentos["nights_in_dst_to"] == 5
    assert argumentos["flyFrom"] == "PLU,CNF"


def test_avisa_so_abaixo_do_menor_ja_registrado(conexao):
    precos = {"TYO": 7739, "SAO": 341, "CWB": 451}
    assert _dia(conexao, 1, precos) == []                              # primeiro dia: ponto de partida
    assert _dia(conexao, 2, precos) == []                              # igual: nada
    novos = _dia(conexao, 3, {**precos, "SAO": 300})
    assert len(novos) == 1 and novos[0].startswith("São Paulo: passagem saindo de Belo Horizonte (Confins)")
    assert "ida 14/01 e volta 16/01, direto" in novos[0] and "R$ 300 (antes: R$ 341)" in novos[0]
    assert _dia(conexao, 4, {**precos, "SAO": 320}) == []              # subiu, mas abaixo do primeiro: nada
    sp = destinos.listar(conexao)[1]
    assert sp["ultimo"]["preco"] == 320 and sp["recorde"]["preco"] == 300 and sp["dias_acompanhados"] == 4
    pendentes = vigia.pendentes_discord(conexao)
    assert [(p["viagem"], p["alvo_id"], p["viagem_id"]) for p in pendentes] == [("São Paulo", 2, None)]
    assert vigia.avisos(conexao)[0]["link"] == "https://kiwi/SAO"
    # Desligado, o destino não é mais buscado.
    destinos.ativar(conexao, 2, False)
    assert _dia(conexao, 5, {**precos, "SAO": 100}) == []
    assert destinos.listar(conexao)[1]["dias_acompanhados"] == 4


def test_migracao_deixa_aviso_sem_viagem(tmp_path):
    """Banco na versão 15: o aviso tinha viagem obrigatória; a 16 refaz a tabela sem perder nada."""
    caminho = tmp_path / "hermes.db"
    conexao = banco.conectar(caminho)
    conexao.execute("INSERT INTO pais (codigo, nome, moeda) VALUES ('JP', 'Japão', 'JPY')")
    conexao.execute("INSERT INTO viagem (id, pais, nome, criado_em) VALUES (1, 'JP', 'Japão', '2026-11-14')")
    conexao.execute("DROP TABLE aviso")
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
    conexao.close()
    assert sqlite3.connect(caminho).execute("PRAGMA foreign_key_check").fetchall() == []

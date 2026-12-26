"""Do pedido solto ("Japão", "Quioto") à viagem: acha o destino no catálogo e as viagens que
já existem para ele. Usado por `POST /api/planejar`, o pedido da Gala (GAIA).

Só procura; quem cria a viagem é a rota, pelo mesmo caminho do botão "Começar".
"""

import sqlite3

from hermes import banco
from hermes.eventos import _normalizar as normalizar


def achar_destino(conexao: sqlite3.Connection, paises: dict, texto: str) -> dict | None:
    """`{"pais", "cidade", "nome"}` do país ou da cidade com esse nome, sem ligar para acento e
    maiúscula ("Quioto, Japão" vale Quioto). Entre cidades de mesmo nome, a mais populosa.
    `cidade` é None quando o destino é o país todo; None se nada bate."""
    for pedaco in (texto, texto.split(",")[0]):
        alvo = normalizar(pedaco)
        if not alvo:
            continue
        for codigo, dados in paises.items():
            if normalizar(dados["nome"]) == alvo:
                return {"pais": codigo, "cidade": None, "nome": dados["nome"]}
        with banco.trava:
            cidades = conexao.execute(
                "SELECT chave, pais, nome FROM cidade ORDER BY populacao DESC NULLS LAST, chave").fetchall()
        for cidade in cidades:
            if cidade["pais"] in paises and normalizar(cidade["nome"]) == alvo:
                return {"pais": cidade["pais"], "cidade": cidade["chave"], "nome": cidade["nome"]}
    return None


def viagens_com_nome(conexao: sqlite3.Connection, texto: str) -> list[dict]:
    """Viagens cujo nome é exatamente o que foi dito ("Japão 2027")."""
    alvo = normalizar(texto)
    with banco.trava:
        linhas = conexao.execute("SELECT id, nome FROM viagem ORDER BY id DESC").fetchall()
    return [dict(linha) for linha in linhas if alvo and normalizar(linha["nome"]) == alvo]


def viagens_do_destino(conexao: sqlite3.Connection, pais: str, cidade: str | None) -> list[dict]:
    """Viagens ao país ou, com `cidade`, as que têm essa cidade entre as bases."""
    consulta = "SELECT id, nome FROM viagem WHERE pais = ?"
    valores: list = [pais]
    if cidade:
        consulta += " AND (cidade_base = ? OR id IN (SELECT viagem_id FROM viagem_base WHERE cidade = ?))"
        valores += [cidade, cidade]
    with banco.trava:
        return [dict(linha) for linha in conexao.execute(consulta + " ORDER BY id DESC", valores)]

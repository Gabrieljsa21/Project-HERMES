"""Importação do catálogo: provedores -> camada bruta -> catálogo tratado.

A reimportação atualiza nome, coordenadas e descrição pela chave persistente
e nunca toca em `reacao`, `perfil_viagem` nem `viagem`.
"""

import json
import sqlite3
from datetime import datetime

from hermes.provedores import provedores_do_pais
from hermes.provedores.base import Fonte


def _agora() -> str:
    return datetime.now().isoformat(timespec="seconds")


def _gravar_fonte(conexao: sqlite3.Connection, fonte: Fonte) -> int:
    cursor = conexao.execute(
        "INSERT INTO fonte (provedor, url, licenca, autor, trecho, tipo, confianca, verificado_em) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (fonte.provedor, fonte.url, fonte.licenca, fonte.autor, fonte.trecho,
         fonte.tipo, fonte.confianca, fonte.verificado_em),
    )
    return cursor.lastrowid


def importar_lugares(conexao: sqlite3.Connection, pais: str, config_pais: dict) -> int:
    """Importa as atrações do país pelos provedores habilitados. Devolve quantas gravou."""
    total = 0
    agora = _agora()
    for provedor in provedores_do_pais("lugares", config_pais):
        fontes_gravadas: dict[Fonte, int] = {}
        for lugar in provedor.buscar(pais):
            conexao.execute(
                "INSERT INTO importacao_bruta (provedor, chave_externa, conteudo, importado_em) "
                "VALUES (?, ?, ?, ?) ON CONFLICT(provedor, chave_externa) "
                "DO UPDATE SET conteudo = excluded.conteudo, importado_em = excluded.importado_em",
                (provedor.nome, lugar.chave, json.dumps(lugar.conteudo_bruto, ensure_ascii=False), agora),
            )
            if lugar.fonte not in fontes_gravadas:
                fontes_gravadas[lugar.fonte] = _gravar_fonte(conexao, lugar.fonte)
            conexao.execute(
                "INSERT INTO atracao (chave, pais, nome, descricao, categoria, latitude, longitude, "
                "popularidade, fonte_id, atualizado_em) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?) "
                "ON CONFLICT(chave) DO UPDATE SET nome = excluded.nome, descricao = excluded.descricao, "
                "categoria = excluded.categoria, latitude = excluded.latitude, "
                "longitude = excluded.longitude, popularidade = excluded.popularidade, "
                "fonte_id = excluded.fonte_id, atualizado_em = excluded.atualizado_em",
                (lugar.chave, pais, lugar.nome, lugar.descricao, lugar.categoria, lugar.latitude,
                 lugar.longitude, lugar.popularidade, fontes_gravadas[lugar.fonte], agora),
            )
            total += 1
    conexao.commit()
    return total

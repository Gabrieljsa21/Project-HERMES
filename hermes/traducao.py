"""Tradução das descrições para português do Brasil.

O texto original continua no catálogo (`atracao.descricao`, com a fonte em
`proveniencia_campo`); a tradução fica em `traducao`, com o hash do original.
Se a fonte mudar o texto numa reimportação, o hash deixa de bater, o card
volta a mostrar o original e a próxima tradução refaz só esse texto.

Uso avulso: `uv run python -m hermes.traducao JP`.
"""

import hashlib
import json
import os
import sqlite3
import sys
from datetime import datetime

from hermes import banco, llm
from hermes.provedores.base import Progresso

# O gpt-oss-20b inverte nomes ("Okayama Castelo", "Kasai Rinkai Parque") e erra
# concordância; o 120b acertou o mesmo lote (comparação de 2026-11-03).
MODELO = os.environ.get("HERMES_MODELO_TRADUCAO", "openai/gpt-oss-120b")
LOTE = 8
# Teto por rodada, para uma importação nunca gastar a cota do dia de uma vez;
# o que sobrar é traduzido na próxima importação ou rodada avulsa.
MAXIMO_POR_RODADA = int(os.environ.get("HERMES_TRADUCOES_POR_RODADA", "120"))

INSTRUCOES = (
    "Você traduz descrições de lugares turísticos para português do Brasil, com redação natural de "
    "enciclopédia. Regras: traduza tudo o que é língua comum, inclusive glosas entre aspas (lit. '...') e "
    "termos como Mount, Lake, Park, Temple, Shrine, Castle; use os nomes consagrados em português quando "
    "existirem (Tóquio, Quioto, Hiroxima, Monte Fuji); mantenha como estão os nomes próprios sem forma "
    "portuguesa, os caracteres japoneses e as romanizações; não acrescente, não resuma e não remova "
    "informação; não use travessão. Responda só com JSON {\"traducoes\": [...]} com a mesma quantidade e "
    "ordem dos textos recebidos."
)


def hash_texto(texto: str) -> str:
    return hashlib.sha256(texto.encode("utf-8")).hexdigest()


def traducao_plausivel(original: str, traduzido) -> bool:
    """Descarta resposta vazia, que não é texto ou de tamanho muito diferente do original."""
    if not isinstance(traduzido, str) or not traduzido.strip():
        return False
    proporcao = len(traduzido) / max(len(original), 1)
    return 0.5 <= proporcao <= 2.0


def traduzir_textos(textos: list[str], modelo: str = MODELO) -> list[str | None]:
    """Traduz um lote; posições com resposta implausível voltam como None."""
    resposta = llm.chamar_json([
        {"role": "system", "content": INSTRUCOES},
        {"role": "user", "content": json.dumps({"textos": textos}, ensure_ascii=False)},
    ], modelo)
    traducoes = resposta.get("traducoes")
    if not isinstance(traducoes, list) or len(traducoes) != len(textos):
        return [None] * len(textos)
    # O modelo às vezes troca o hífen comum pelo hífen inseparável (U+2011).
    return [t.strip().replace("\u2011", "-") if traducao_plausivel(o, t) else None
            for o, t in zip(textos, traducoes)]


def pendentes(conexao: sqlite3.Connection, pais: str) -> list[tuple[str, str]]:
    """(chave, descrição) das atrações com texto fora do português e sem tradução válida."""
    with banco.trava:
        linhas = conexao.execute(
            "SELECT a.chave, a.descricao, tr.hash_original FROM atracao a "
            "JOIN proveniencia_campo pc ON pc.entidade = 'atracao' AND pc.chave = a.chave AND pc.campo = 'descricao' "
            "JOIN fonte f ON f.id = pc.fonte_id "
            "LEFT JOIN traducao tr ON tr.entidade = 'atracao' AND tr.chave = a.chave "
            "AND tr.campo = 'descricao' AND tr.idioma = 'pt' "
            "WHERE a.pais = ? AND a.descricao IS NOT NULL AND f.provedor NOT LIKE '%-pt'",
            (pais,),
        ).fetchall()
    return [(l["chave"], l["descricao"]) for l in linhas if l["hash_original"] != hash_texto(l["descricao"])]


def traduzir_catalogo(conexao: sqlite3.Connection, pais: str,
                      progresso: Progresso = lambda mensagem: None, modelo: str = MODELO) -> dict:
    """Traduz o que falta. Sem chave do Groq, não faz nada (o card mostra o original)."""
    fila = pendentes(conexao, pais)[:MAXIMO_POR_RODADA]
    if not fila:
        return {"traduzidas": 0, "falhas": 0}
    if not llm.disponivel():
        progresso("Tradução pulada: nenhuma chave do Groq configurada")
        return {"traduzidas": 0, "falhas": len(fila)}
    traduzidas = falhas = 0
    for inicio in range(0, len(fila), LOTE):
        lote = fila[inicio:inicio + LOTE]
        progresso(f"Traduzindo descrições {inicio + len(lote)}/{len(fila)}")
        try:
            resultados = traduzir_textos([texto for _, texto in lote], modelo)
        except llm.LimiteDiario:
            progresso("Tradução pausada: limite diário do Groq; o resto fica para a próxima rodada")
            return {"traduzidas": traduzidas, "falhas": falhas, "pausada": True}
        except Exception:  # noqa: BLE001  (um lote ruim não interrompe os outros)
            resultados = [None] * len(lote)
        agora = datetime.now().isoformat(timespec="seconds")
        with banco.trava:
            for (chave, original), traduzido in zip(lote, resultados):
                if traduzido is None:
                    falhas += 1
                    continue
                conexao.execute(
                    "INSERT INTO traducao (entidade, chave, campo, idioma, hash_original, texto, modelo, criado_em) "
                    "VALUES ('atracao', ?, 'descricao', 'pt', ?, ?, ?, ?) "
                    "ON CONFLICT(entidade, chave, campo, idioma) DO UPDATE SET hash_original = excluded.hash_original, "
                    "texto = excluded.texto, modelo = excluded.modelo, criado_em = excluded.criado_em",
                    (chave, hash_texto(original), traduzido, modelo, agora),
                )
                traduzidas += 1
            conexao.commit()
    return {"traduzidas": traduzidas, "falhas": falhas}


if __name__ == "__main__":
    pais = sys.argv[1] if len(sys.argv) > 1 else "JP"
    print(traduzir_catalogo(banco.conectar(), pais, lambda mensagem: print(mensagem, flush=True)))

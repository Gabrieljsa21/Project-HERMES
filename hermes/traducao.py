"""Tradução das descrições para português do Brasil.

O texto original continua no catálogo (`atracao.descricao`, com a fonte em
`proveniencia_campo`); a tradução fica em `traducao`, com o hash do original.
Se a fonte mudar o texto numa reimportação, o hash deixa de bater, o card
volta a mostrar o original e a próxima tradução refaz só esse texto.

Texto do Wikivoyage (guia de viagem, longo e com seções) não é traduzido ao
pé da letra: o LLM escreve um resumo curto para o card, só com o que o texto
diz (o que é, o que dá para fazer, quando ir). Texto de enciclopédia que fala
de população, área ou decreto (`enciclopedico`), em qualquer língua, também
vira resumo para viajante, em vez de tradução literal; o hash desses resumos
leva o prefixo `viajante:`, para a tradução literal de antes deixar de valer.

Uso avulso: `uv run python -m hermes.traducao JP`.
"""

import hashlib
import json
import os
import re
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


INSTRUCOES_GUIA = (
    "Você resume trechos do Wikivoyage para o card de um planejador de viagens, em português do Brasil. "
    "Para cada texto, escreva de 2 a 4 frases para um viajante: o que é o lugar e o que dá para fazer lá; "
    "se o texto disser a melhor época, a temporada ou um cuidado importante (ex.: só dá para subir em certos "
    "meses), inclua. Use só o que está no texto, não invente nem encha frase: se o texto não diz o que fazer, "
    "diga só o que o lugar é. Deixe de fora população, área, divisão "
    "administrativa, como chegar, onde comer e onde dormir. Use os nomes consagrados em português quando "
    "existirem (Tóquio, Monte Fuji) e mantenha os outros nomes próprios como estão. Não use travessão. "
    "Responda só com JSON {\"resumos\": [...]} com a mesma quantidade e ordem dos textos recebidos."
)
INSTRUCOES_ENCICLOPEDIA = INSTRUCOES_GUIA.replace("trechos do Wikivoyage", "trechos da Wikipedia").replace(
    "Deixe de fora população, área, divisão administrativa,",
    "Deixe de fora população, área, medidas, decretos, divisão administrativa, bairros vizinhos,")
# Sinais de texto escrito para enciclopédia, não para viajante.
ENCICLOPEDICO = re.compile(
    r"popula[çc][ãa]o|population|habitantes|inhabitants|km²|km2\b|surface area|\bcenso\b|census|densidade demogr|"
    r"subprefeitura|distrito administrativo|\bdecreto\b|hectare|-acre\b|\bacres\b|square kilomet|square mile", re.IGNORECASE)
# Resumo com isto ainda fala como enciclopédia: é descartado e pedido de novo.
PROIBIDO_NO_RESUMO = re.compile(r"popula[çc][ãa]o|habitantes|km²|km2\b|hectare|-acre\b|\bacres\b|square kilomet", re.IGNORECASE)
MAXIMO_FALHAS = 3
LOTE_GUIA = 1  # em lote, o modelo às vezes junta ou pula um texto e o lote inteiro se perde
TAMANHO_RESUMO = (60, 900)


def eh_guia(provedor: str | None) -> bool:
    return bool(provedor) and provedor.startswith("wikivoyage-")


def enciclopedico(texto: str, provedor: str | None) -> bool:
    return provedor is not None and provedor.startswith("wikipedia-") and bool(ENCICLOPEDICO.search(texto))


def hash_texto(texto: str) -> str:
    return hashlib.sha256(texto.encode("utf-8")).hexdigest()


def hash_alvo(texto: str, provedor: str | None) -> str:
    """Hash guardado com a tradução: o do resumo para viajante tem prefixo próprio."""
    return hash_texto("viajante:" + texto) if enciclopedico(texto, provedor) else hash_texto(texto)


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


def resumir_guias(textos: list[str], modelo: str = MODELO, instrucoes: str = INSTRUCOES_GUIA) -> list[str | None]:
    """Resume um lote de textos do Wikivoyage (ou da Wikipedia, com `INSTRUCOES_ENCICLOPEDIA`);
    resposta implausível volta como None."""
    resposta = llm.chamar_json([
        {"role": "system", "content": instrucoes},
        {"role": "user", "content": json.dumps({"textos": [sem_medidas(t) for t in textos]}, ensure_ascii=False)},
    ], modelo)
    resumos = resposta.get("resumos")
    if not isinstance(resumos, list) or len(resumos) != len(textos):
        return [None] * len(textos)
    return [limpar_resumo(r) for r in resumos]


def sem_medidas(texto: str) -> str:
    """O texto sem as frases de área ou população, para o modelo não ter o que repetir;
    o texto inteiro se o que sobra for curto demais para um resumo."""
    frases = [f for f in re.split(r"(?<=[.!?])\s+", texto.strip()) if not PROIBIDO_NO_RESUMO.search(f)]
    limpo = " ".join(frases)
    return limpo if len(limpo) >= TAMANHO_RESUMO[0] else texto


def limpar_resumo(resumo) -> str | None:
    """O resumo sem as frases que ainda falam de população ou área (o modelo insiste em
    "abrange 12.400 hectares" mesmo instruído a deixar de fora); None se o que sobra for
    curto ou longo demais."""
    if not isinstance(resumo, str):
        return None
    texto = resumo.strip().replace("\u2011", "-").replace("\u202f", " ")
    frases = [f for f in re.split(r"(?<=[.!?])\s+", texto) if not PROIBIDO_NO_RESUMO.search(f)]
    limpo = " ".join(frases).strip()
    minimo, maximo = TAMANHO_RESUMO
    return limpo if minimo <= len(limpo) <= maximo else None


def _resumir_com_nova_tentativa(funcao, textos: list[str], modelo: str) -> list[str | None]:
    """Um texto por pedido: resumo descartado ganha uma segunda chance na hora."""
    resultado = funcao(textos, modelo)
    if len(textos) == 1 and resultado[0] is None:
        resultado = funcao(textos, modelo)
    return resultado


def resumir_enciclopedia(textos: list[str], modelo: str = MODELO) -> list[str | None]:
    return resumir_guias(textos, modelo, INSTRUCOES_ENCICLOPEDIA)


def pendentes(conexao: sqlite3.Connection, pais: str) -> list[tuple[str, str, str]]:
    """(chave, descrição, provedor) das atrações com texto fora do português, de
    guia de viagem ou de enciclopédia, sem tradução (ou resumo) válida. Bairro só
    entra se for de um tema: os outros não viram card. Fica de fora o texto que
    já falhou `MAXIMO_FALHAS` vezes."""
    with banco.trava:
        linhas = conexao.execute(
            "SELECT a.chave, a.descricao, f.provedor, tr.hash_original, tr.texto, "
            "(SELECT tentativas FROM traducao_falha tf WHERE tf.chave = a.chave) AS tentativas, "
            "(SELECT hash_original FROM traducao_falha tf WHERE tf.chave = a.chave) AS hash_falha "
            "FROM atracao a "
            "JOIN proveniencia_campo pc ON pc.entidade = 'atracao' AND pc.chave = a.chave AND pc.campo = 'descricao' "
            "JOIN fonte f ON f.id = pc.fonte_id "
            "LEFT JOIN traducao tr ON tr.entidade = 'atracao' AND tr.chave = a.chave "
            "AND tr.campo = 'descricao' AND tr.idioma = 'pt' "
            "WHERE a.pais = ? AND a.descricao IS NOT NULL AND a.oculto IS NULL "
            "AND (a.tipo IS NOT 'bairro' OR a.chave IN (SELECT chave FROM atracao_tema))",
            (pais,),
        ).fetchall()
    fila = []
    for l in linhas:
        alvo = hash_alvo(l["descricao"], l["provedor"])
        resumo = eh_guia(l["provedor"]) or enciclopedico(l["descricao"], l["provedor"])
        if not (resumo or not l["provedor"].endswith("-pt")):
            continue
        # Resumo guardado que ainda fala de população ou área também refaz.
        valido = l["hash_original"] == alvo and not (resumo and PROIBIDO_NO_RESUMO.search(l["texto"] or ""))
        desistiu = l["hash_falha"] == alvo and (l["tentativas"] or 0) >= MAXIMO_FALHAS
        if not valido and not desistiu:
            fila.append((l["chave"], l["descricao"], l["provedor"]))
    return fila


def _registrar_falha(conexao: sqlite3.Connection, chave: str, alvo: str) -> None:
    conexao.execute(
        "INSERT INTO traducao_falha (chave, hash_original, tentativas) VALUES (?, ?, 1) "
        "ON CONFLICT(chave, hash_original) DO UPDATE SET tentativas = tentativas + 1", (chave, alvo))
    conexao.execute("DELETE FROM traducao_falha WHERE chave = ? AND hash_original != ?", (chave, alvo))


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
    guias = [item for item in fila if eh_guia(item[2])]
    enciclopedia = [item for item in fila if enciclopedico(item[1], item[2])]
    comuns = [item for item in fila if not eh_guia(item[2]) and not enciclopedico(item[1], item[2])]
    lotes = ([(guias[i:i + LOTE_GUIA], resumir_guias) for i in range(0, len(guias), LOTE_GUIA)]
             + [(enciclopedia[i:i + LOTE_GUIA], resumir_enciclopedia) for i in range(0, len(enciclopedia), LOTE_GUIA)]
             + [(comuns[i:i + LOTE], traduzir_textos) for i in range(0, len(comuns), LOTE)])
    feitos = 0
    for lote, funcao in lotes:
        feitos += len(lote)
        progresso(f"Traduzindo descrições {feitos}/{len(fila)}")
        try:
            resultados = _resumir_com_nova_tentativa(funcao, [texto for _, texto, _ in lote], modelo)
        except llm.LimiteDiario:
            progresso("Tradução pausada: limite diário do Groq; o resto fica para a próxima rodada")
            return {"traduzidas": traduzidas, "falhas": falhas, "pausada": True}
        except Exception:  # noqa: BLE001  (um lote ruim não interrompe os outros)
            resultados = [None] * len(lote)
        agora = datetime.now().isoformat(timespec="seconds")
        with banco.trava:
            for (chave, original, provedor), traduzido in zip(lote, resultados):
                if traduzido is None:
                    falhas += 1
                    _registrar_falha(conexao, chave, hash_alvo(original, provedor))
                    continue
                conexao.execute(
                    "INSERT INTO traducao (entidade, chave, campo, idioma, hash_original, texto, modelo, criado_em) "
                    "VALUES ('atracao', ?, 'descricao', 'pt', ?, ?, ?, ?) "
                    "ON CONFLICT(entidade, chave, campo, idioma) DO UPDATE SET hash_original = excluded.hash_original, "
                    "texto = excluded.texto, modelo = excluded.modelo, criado_em = excluded.criado_em",
                    (chave, hash_alvo(original, provedor), traduzido, modelo, agora),
                )
                traduzidas += 1
            conexao.commit()
    return {"traduzidas": traduzidas, "falhas": falhas}


if __name__ == "__main__":
    pais = sys.argv[1] if len(sys.argv) > 1 else "JP"
    print(traduzir_catalogo(banco.conectar(), pais, lambda mensagem: print(mensagem, flush=True)))

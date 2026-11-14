"""Acesso ao LLM (Groq, API compatível com OpenAI).

O LLM traduz e explica; nunca é fonte de preço, horário ou distância (ver
docs/ARQUITETURA.md, "Princípio central"). A exceção controlada é a data da
próxima edição de um evento: o modelo pesquisa na web (`chamar_json(...,
busca_web=True)`, ferramenta `browser_search` do gpt-oss) e devolve a URL que
confirma, guardada como fonte.

Chaves, na ordem de uso:
1. `HERMES_GROQ_API_KEY` (conta só do HERMES, opcional);
2. `GROQ_API_KEY_LLM_EXTRAS` (contas extras da GAIA, "chave" ou "email:chave" separadas por vírgula).

A conta principal da GAIA (`GROQ_API_KEY_LLM`) nunca é usada: em 2026-11-03 a
tradução do catálogo esgotou o limite diário de tokens do gpt-oss-120b em
todas as contas, inclusive a principal, e a Gala depende dela.

As variáveis vêm do ambiente, do `.env` do HERMES e, se faltarem, do `.env`
da GAIA (`PROJETO_GAIA_DIR`, padrão: `Project-GAIA` ao lado do HERMES; a
pasta antiga `Project G.A.I.A/assistant` só vale se a nova não existir).
Nenhuma chave é gravada em log.
"""

import json
import os
import re
import time
from pathlib import Path

import httpx

from hermes.config import RAIZ

URL_GROQ = "https://api.groq.com/openai/v1/chat/completions"
MODELOS_COM_RACIOCINIO = ("openai/gpt-oss-",)
RODADAS = 3            # voltas pela lista de contas quando todas estão no limite por minuto
ESPERA_MAXIMA_S = 30


class SemChaveLLM(RuntimeError):
    pass


class LimiteDiario(RuntimeError):
    """Todas as contas bateram o limite diário de tokens do modelo: insistir só piora."""


def _ler_env(caminho: Path) -> dict[str, str]:
    valores = {}
    if not caminho.is_file():
        return valores
    for linha in caminho.read_text(encoding="utf-8").splitlines():
        achado = re.match(r"\s*([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*?)\s*$", linha)
        if achado and not linha.lstrip().startswith("#"):
            valores[achado.group(1)] = achado.group(2).strip('"').strip("'")
    return valores


def pasta_gaia() -> Path:
    """`PROJETO_GAIA_DIR`, ou `Project-GAIA` ao lado do HERMES (onde a GAIA fica desde
    2026-11-14), ou a pasta antiga (`Project G.A.I.A/assistant`), se só ela existir."""
    if os.environ.get("PROJETO_GAIA_DIR"):
        return Path(os.environ["PROJETO_GAIA_DIR"])
    nova, antiga = RAIZ.parent / "Project-GAIA", RAIZ.parent / "Project G.A.I.A" / "assistant"
    return antiga if not nova.is_dir() and antiga.is_dir() else nova


def _ambiente() -> dict[str, str]:
    pasta_gaia_atual = pasta_gaia()
    # Prioridade: ambiente do processo > .env do HERMES > .env da GAIA.
    return {**_ler_env(pasta_gaia_atual / ".env"), **_ler_env(RAIZ / ".env"), **os.environ}


def chaves() -> list[str]:
    ambiente = _ambiente()
    lista = [ambiente.get("HERMES_GROQ_API_KEY", "")]
    lista += [item.split(":", 1)[-1] for item in ambiente.get("GROQ_API_KEY_LLM_EXTRAS", "").split(",")]
    vistas, resultado = set(), []
    for chave in (c.strip() for c in lista):
        if chave and chave not in vistas:
            vistas.add(chave)
            resultado.append(chave)
    return resultado


def disponivel() -> bool:
    return bool(chaves())


def extrair_json(texto: str) -> dict:
    """JSON da resposta, tolerando cercas de código e texto em volta (a busca web não aceita modo JSON)."""
    inicio, fim = texto.find("{"), texto.rfind("}")
    if inicio < 0 or fim <= inicio:
        raise ValueError("Resposta sem JSON")
    return json.loads(texto[inicio:fim + 1])


def chamar_json(mensagens: list[dict], modelo: str, max_tokens: int = 4000, busca_web: bool = False) -> dict:
    """Pede uma resposta em JSON, trocando de conta quando uma bate o limite (429) ou é recusada.

    Com `busca_web`, o modelo pesquisa na web antes de responder (ferramenta
    `browser_search` do gpt-oss no Groq); o modo JSON não vale junto com
    ferramentas, então o JSON é extraído do texto."""
    lista = chaves()
    if not lista:
        raise SemChaveLLM("Nenhuma chave do Groq encontrada (HERMES_GROQ_API_KEY ou .env da GAIA).")
    corpo = {"model": modelo, "messages": mensagens, "temperature": 0.2, "max_tokens": max_tokens}
    if busca_web:
        corpo.update({"tools": [{"type": "browser_search"}], "tool_choice": "required"})
    else:
        corpo["response_format"] = {"type": "json_object"}
    if modelo.startswith(MODELOS_COM_RACIOCINIO):
        corpo["reasoning_effort"] = "low"
    ultimo_erro = "sem resposta"
    for rodada in range(RODADAS):
        espera = 0.0
        limites_diarios = 0
        for chave in lista:
            resposta = httpx.post(URL_GROQ, json=corpo, timeout=180 if busca_web else 90,
                                  headers={"Authorization": f"Bearer {chave}"})
            if resposta.status_code in (401, 403, 429, 500, 502, 503):
                ultimo_erro = f"HTTP {resposta.status_code}"
                if resposta.status_code == 429:
                    espera = max(espera, _segundos(resposta.headers.get("Retry-After")))
                    if "tokens per day" in resposta.text:
                        limites_diarios += 1
                continue
            resposta.raise_for_status()
            conteudo = resposta.json()["choices"][0]["message"]["content"] or ""
            return extrair_json(conteudo) if busca_web else json.loads(conteudo)
        if limites_diarios == len(lista):
            raise LimiteDiario(f"Limite diário de tokens do {modelo} esgotado em todas as contas do HERMES")
        # Todas no limite por minuto: espera o tempo pedido e tenta a rodada de novo.
        if rodada < RODADAS - 1 and espera:
            time.sleep(min(espera, ESPERA_MAXIMA_S))
    raise RuntimeError(f"Groq indisponível em todas as contas ({ultimo_erro})")


def _segundos(valor: str | None) -> float:
    try:
        return max(float(valor), 1.0)
    except (TypeError, ValueError):
        return 10.0

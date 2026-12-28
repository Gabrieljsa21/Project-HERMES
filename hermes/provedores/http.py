"""Cliente HTTP compartilhado pelos provedores.

As APIs da Wikimedia exigem um User-Agent com contato e devolvem 429 quando
recebem consultas rápidas demais; o cliente respeita `Retry-After` e tenta de
novo com espera crescente.
"""

import time

import httpx

from hermes import __version__

USER_AGENT = f"HERMES/{__version__} (https://github.com/Gabrieljsa21/Project-HERMES; uso pessoal)"
TENTATIVAS = 4
ESPERA_MAXIMA = 120.0   # `Retry-After` maior que isso vira erro: quem chamou tenta em outra rodada


def obter_json(url: str, params: dict, timeout: float = 90) -> dict:
    espera = 5.0
    for tentativa in range(TENTATIVAS):
        resposta = httpx.get(url, params=params, headers={"User-Agent": USER_AGENT},
                             timeout=timeout, follow_redirects=True)
        if resposta.status_code in (429, 500, 502, 503, 504) and tentativa < TENTATIVAS - 1:
            retry_after = resposta.headers.get("Retry-After", "")
            pedida = float(retry_after) if retry_after.isdigit() else espera
            if pedida <= ESPERA_MAXIMA:
                time.sleep(pedida)
                espera *= 2
                continue
        resposta.raise_for_status()
        return resposta.json()
    raise RuntimeError(f"Sem resposta de {url}")

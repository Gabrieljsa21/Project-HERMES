"""Ponto de entrada: `uv run hermes` ou `pythonw -m hermes.main` (pela GAIA)."""

import sys

import uvicorn

from hermes.api import criar_app
from hermes.config import HOST, PORTA, RAIZ


def _garantir_saida() -> None:
    """Sob `pythonw` (aberto pela GAIA) não existe console: `sys.stdout` e
    `sys.stderr` são None e o uvicorn quebra ao configurar o log. A saída vai
    para `logs/hermes.log`."""
    if sys.stdout is not None and sys.stderr is not None:
        return
    pasta = RAIZ / "logs"
    pasta.mkdir(exist_ok=True)
    arquivo = open(pasta / "hermes.log", "a", encoding="utf-8", buffering=1)  # noqa: SIM115
    sys.stdout = sys.stdout or arquivo
    sys.stderr = sys.stderr or arquivo


def main() -> None:
    _garantir_saida()
    uvicorn.run(criar_app(), host=HOST, port=PORTA)


if __name__ == "__main__":
    main()

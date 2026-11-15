"""Ponto de entrada: `uv run hermes` ou `pythonw -m hermes.main` (pela GAIA).

Log em `%LOCALAPPDATA%\\Ecossistema\\HERMES\\Logs` (ver `registro.py`).
"""

import logging

import uvicorn

from hermes import registro, vigia
from hermes.api import criar_app
from hermes.config import HOST, PORTA


def main() -> None:
    # Antes de tudo: com `pythonw` não há console, e o log pega print, stderr e exceções.
    registro.configurar("HERMES")
    logging.getLogger("uvicorn.access").setLevel(logging.WARNING)  # uma linha por requisição enche o log
    app = criar_app()
    vigia.iniciar(app.state.conexao, app.state.paises)
    logging.getLogger(__name__).info("HERMES em http://%s:%s", HOST, PORTA)
    # `log_config=None`: o uvicorn usa o log do HERMES, no mesmo arquivo e formato.
    uvicorn.run(app, host=HOST, port=PORTA, log_config=None)


if __name__ == "__main__":
    main()

"""Ponto de entrada: `uv run hermes` ou `pythonw -m hermes.main` (pela GAIA).

Log em `%LOCALAPPDATA%\\Ecossistema\\HERMES\\Logs` (ver `registro.py`).
"""

import atexit
import datetime
import logging
import os
from pathlib import Path

import uvicorn

from hermes import celular, registro, vigia
from hermes.api import criar_app
from hermes.config import HOST, PASTA_DADOS, PORTA

log = logging.getLogger(__name__)

# Existe enquanto o servidor roda. Processo morto (Gerenciador de Tarefas, `taskkill`) não
# deixa linha no log; o arquivo que sobra conta isso na próxima vez.
MARCA_RODANDO = PASTA_DADOS / "rodando.txt"


def marcar_inicio(marca: Path = MARCA_RODANDO) -> None:
    if marca.exists():
        anterior = marca.read_text(encoding="utf-8").strip()
        log.warning("A execução anterior (%s) terminou sem encerrar: o processo foi morto.", anterior)
    marca.parent.mkdir(parents=True, exist_ok=True)
    marca.write_text(f"pid {os.getpid()}, desde {datetime.datetime.now():%Y-%m-%d %H:%M:%S}", encoding="utf-8")

    def encerrar() -> None:
        marca.unlink(missing_ok=True)
        log.info("HERMES encerrado")

    atexit.register(encerrar)


def main() -> None:
    # Antes de tudo: com `pythonw` não há console, e o log pega print, stderr e exceções.
    registro.configurar("HERMES")
    logging.getLogger("uvicorn.access").setLevel(logging.WARNING)  # uma linha por requisição enche o log
    marcar_inicio()
    app = criar_app()
    vigia.iniciar(app.state.conexao, app.state.paises)
    log.info("HERMES em http://%s:%s", HOST, PORTA)
    if HOST == "127.0.0.1":
        celular.iniciar(app, PORTA)
    # `log_config=None`: o uvicorn usa o log do HERMES, no mesmo arquivo e formato.
    servidor = uvicorn.Server(uvicorn.Config(app, host=HOST, port=PORTA, log_config=None))
    app.state.encerrar = lambda: setattr(servidor, "should_exit", True)   # `POST /api/encerrar`
    servidor.run()


if __name__ == "__main__":
    main()

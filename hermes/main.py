"""Ponto de entrada: `uv run hermes` ou `pythonw -m hermes.main` (pela GAIA)."""

import sys

import uvicorn

from hermes import vigia
from hermes.api import criar_app
from hermes.config import HOST, PORTA, RAIZ


class _Duplicador:
    """Escreve no console (se houver) e no arquivo de log ao mesmo tempo."""

    def __init__(self, *destinos):
        self.destinos = [d for d in destinos if d is not None]

    def write(self, texto: str) -> int:
        for destino in self.destinos:
            try:
                destino.write(texto)
            except (OSError, ValueError):
                pass  # console que não existe mais não derruba o servidor
        return len(texto)

    def flush(self) -> None:
        for destino in self.destinos:
            try:
                destino.flush()
            except (OSError, ValueError):
                pass

    def isatty(self) -> bool:
        return False


def _garantir_saida() -> None:
    """Toda a saída também vai para `logs/hermes.log`. Aberto pela GAIA com
    `pythonw`, o processo não tem console visível: `sys.stdout`/`sys.stderr`
    podem ser None (o uvicorn quebra ao configurar o log) ou apontar para um
    console escondido, e sem o arquivo um erro do servidor sumiria."""
    pasta = RAIZ / "logs"
    pasta.mkdir(exist_ok=True)
    arquivo = open(pasta / "hermes.log", "a", encoding="utf-8", buffering=1)  # noqa: SIM115
    sys.stdout = _Duplicador(sys.stdout, arquivo)
    sys.stderr = _Duplicador(sys.stderr, arquivo)


def main() -> None:
    _garantir_saida()
    app = criar_app()
    vigia.iniciar(app.state.conexao, app.state.paises)
    uvicorn.run(app, host=HOST, port=PORTA)


if __name__ == "__main__":
    main()

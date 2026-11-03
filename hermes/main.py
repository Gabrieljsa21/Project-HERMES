"""Ponto de entrada: `uv run hermes`."""

import uvicorn

from hermes.api import criar_app
from hermes.config import HOST, PORTA


def main() -> None:
    uvicorn.run(criar_app(), host=HOST, port=PORTA)


if __name__ == "__main__":
    main()

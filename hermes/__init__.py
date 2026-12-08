"""HERMES: planejador de viagens pessoal do ecossistema GAIA."""

from importlib.metadata import PackageNotFoundError, version

try:
    __version__ = version("hermes")   # fonte única: o `pyproject.toml` (a constante à mão ficou na 0.31.0)
except PackageNotFoundError:
    __version__ = "0.0.0"

"""Provedores de dados. Importar este pacote registra todos os provedores."""

from hermes.provedores import cidades, lugares  # noqa: F401  (registra os provedores)
from hermes.provedores.base import (
    CidadeImportada,
    Fonte,
    ImagemImportada,
    LugarImportado,
    provedores_do_pais,
    provedores_registrados,
    registrar,
)

__all__ = [
    "CidadeImportada", "Fonte", "ImagemImportada", "LugarImportado",
    "provedores_do_pais", "provedores_registrados", "registrar",
]

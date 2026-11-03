"""Provedores de dados. Importar este pacote registra todos os provedores."""

from hermes.provedores import lugares  # noqa: F401  (registra os provedores)
from hermes.provedores.base import (
    Fonte,
    LugarImportado,
    provedores_do_pais,
    provedores_registrados,
    registrar,
)

__all__ = ["Fonte", "LugarImportado", "provedores_do_pais", "provedores_registrados", "registrar"]

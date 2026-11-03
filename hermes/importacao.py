"""Importação do catálogo em segundo plano, uma por país de cada vez.

A consulta completa ao Wikidata leva alguns minutos; a API devolve na hora e
o frontend acompanha o andamento por `estado(pais)`.
"""

import sqlite3
import threading
from datetime import datetime

from hermes.catalogo import importar_pais


class Importacoes:
    def __init__(self, conexao: sqlite3.Connection, paises: dict):
        self.conexao = conexao
        self.paises = paises
        self._estados: dict[str, dict] = {}
        self._trava = threading.Lock()

    def estado(self, pais: str) -> dict:
        with self._trava:
            return dict(self._estados.get(pais, {"situacao": "parada"}))

    def _atualizar(self, pais: str, **campos) -> None:
        with self._trava:
            self._estados.setdefault(pais, {}).update(campos)

    def iniciar(self, pais: str) -> bool:
        """Começa a importação; devolve False se já houver uma rodando para o país."""
        with self._trava:
            if self._estados.get(pais, {}).get("situacao") == "importando":
                return False
            self._estados[pais] = {"situacao": "importando", "mensagem": "Começando",
                                   "inicio": datetime.now().isoformat(timespec="seconds")}
        threading.Thread(target=self._rodar, args=(pais,), daemon=True, name=f"importacao-{pais}").start()
        return True

    def _rodar(self, pais: str) -> None:
        try:
            resultado = importar_pais(self.conexao, pais, self.paises[pais],
                                      lambda mensagem: self._atualizar(pais, mensagem=mensagem))
            self._atualizar(pais, situacao="concluida", mensagem="Catálogo atualizado", resultado=resultado,
                            fim=datetime.now().isoformat(timespec="seconds"))
        except Exception as erro:  # noqa: BLE001  (o erro vai para a tela, não derruba o servidor)
            self._atualizar(pais, situacao="erro", mensagem=f"{type(erro).__name__}: {erro}",
                            fim=datetime.now().isoformat(timespec="seconds"))

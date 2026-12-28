"""Tarefas em segundo plano: importação do catálogo e pesquisa por tema.

Cada uma leva de segundos a alguns minutos; a API devolve na hora e o
frontend acompanha o andamento por `estado(chave)`. Só uma tarefa por chave
roda de cada vez ("JP" para a importação, "JP/temas" para a pesquisa).
"""

import sqlite3
import threading
from collections.abc import Callable
from datetime import datetime

from hermes.catalogo import importar_pais
from hermes.temas import pesquisar_pendentes

Trabalho = Callable[[Callable[[str], None]], dict]


class Importacoes:
    def __init__(self, conexao: sqlite3.Connection, paises: dict):
        self.conexao = conexao
        self.paises = paises
        self._estados: dict[str, dict] = {}
        self._trava = threading.Lock()

    def estado(self, chave: str) -> dict:
        with self._trava:
            return dict(self._estados.get(chave, {"situacao": "parada"}))

    def _atualizar(self, chave: str, **campos) -> None:
        with self._trava:
            self._estados.setdefault(chave, {}).update(campos)

    def _iniciar(self, chave: str, trabalho: Trabalho, mensagem_final: str) -> bool:
        """Começa a tarefa; devolve False se já houver uma rodando com a mesma chave."""
        with self._trava:
            if self._estados.get(chave, {}).get("situacao") == "importando":
                return False
            self._estados[chave] = {"situacao": "importando", "mensagem": "Começando",
                                    "inicio": datetime.now().isoformat(timespec="seconds")}
        threading.Thread(target=self._rodar, args=(chave, trabalho, mensagem_final),
                         daemon=True, name=f"tarefa-{chave}").start()
        return True

    def _rodar(self, chave: str, trabalho: Trabalho, mensagem_final: str) -> None:
        try:
            resultado = trabalho(lambda mensagem: self._atualizar(chave, mensagem=mensagem))
            self._atualizar(chave, situacao="concluida", mensagem=mensagem_final, resultado=resultado,
                            fim=datetime.now().isoformat(timespec="seconds"))
        except Exception as erro:  # noqa: BLE001  (o erro vai para a tela, não derruba o servidor)
            self._atualizar(chave, situacao="erro", mensagem=f"{type(erro).__name__}: {erro}",
                            fim=datetime.now().isoformat(timespec="seconds"))

    def iniciar(self, pais: str) -> bool:
        """Importação do catálogo do país."""
        def trabalho(progresso):
            resultado = importar_pais(self.conexao, pais, self.paises[pais], progresso)
            self.completar_fotos(pais)
            return resultado

        return self._iniciar(pais, trabalho, "Catálogo atualizado")

    def completar_fotos(self, pais: str) -> bool:
        """Foto da Commons para os lugares do país que não têm. Leva minutos (uma consulta por vez),
        por isso é tarefa à parte: a importação termina sem esperar por ela."""
        from hermes import fotos
        return self._iniciar(f"{pais}/fotos",
                             lambda progresso: {"fotos": fotos.completar(self.conexao, pais, progresso)},
                             "Fotos conferidas")

    def conferir_edicoes(self, viagem_id: int, pais: str) -> bool:
        """Datas e local da próxima edição dos eventos curtidos da viagem (pesquisa na web)."""
        from hermes import edicoes
        return self._iniciar(f"viagem/{viagem_id}/edicoes",
                             lambda progresso: edicoes.atualizar(self.conexao, viagem_id, self.paises[pais], pais,
                                                                 progresso),
                             "Datas conferidas")

    def conferir_praticos(self, viagem_id: int, pais: str) -> bool:
        """Dias de fechamento, horários e reservas dos lugares curtidos da viagem (pesquisa na web)."""
        from hermes import pratico
        return self._iniciar(f"viagem/{viagem_id}/praticos",
                             lambda progresso: pratico.atualizar(self.conexao, viagem_id, self.paises[pais], pais,
                                                                 progresso),
                             "Horários e reservas conferidos")

    def conferir_osm(self, viagem_id: int, pais: str) -> bool:
        """Lugares do OpenStreetMap em volta de cada base da viagem (Overpass), completados pelo Wikidata."""
        from hermes import osm

        def trabalho(progresso):
            gravados = osm.importar_regiao(self.conexao, viagem_id, progresso, config_pais=self.paises.get(pais))
            self.completar_fotos(pais)
            return {"gravados": gravados}

        return self._iniciar(f"viagem/{viagem_id}/osm", trabalho, "Lugares do OpenStreetMap importados")

    def pesquisar_temas(self, pais: str) -> bool:
        """Pesquisa dos principais pontos e dos temas de interesse que faltam no país."""
        return self._iniciar(f"{pais}/temas",
                             lambda progresso: pesquisar_pendentes(self.conexao, pais, self.paises[pais], progresso),
                             "Pesquisa concluída")

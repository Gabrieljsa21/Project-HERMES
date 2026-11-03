"""Contrato dos provedores de dados.

Um provedor só busca e devolve dados com a fonte de cada um. Ele não grava
no banco nem conhece o motor de recomendação: quem grava é `hermes.catalogo`.
Para adicionar uma fonte, crie a classe, decore com `@registrar` e habilite o
nome dela no país em `config/paises.json`.
"""

from dataclasses import dataclass, field
from datetime import date
from typing import Protocol

TIPOS_PROVEDOR = ("lugares", "eventos", "imagens", "clima", "cambio")


@dataclass(frozen=True)
class Fonte:
    provedor: str
    tipo: str            # oficial, aberta, estimativa, extraido_llm, exemplo
    confianca: str       # alta, media, baixa
    url: str | None = None
    licenca: str | None = None
    autor: str | None = None
    trecho: str | None = None
    verificado_em: str = field(default_factory=lambda: date.today().isoformat())


@dataclass(frozen=True)
class LugarImportado:
    chave: str           # persistente: "wikidata:Q123", "osm:node/456"
    nome: str
    categoria: str
    fonte: Fonte
    conteudo_bruto: dict
    descricao: str | None = None
    latitude: float | None = None
    longitude: float | None = None
    popularidade: float = 0.0


class ProvedorLugares(Protocol):
    nome: str

    def buscar(self, pais: str) -> list[LugarImportado]: ...


_REGISTRO: dict[str, dict[str, type]] = {tipo: {} for tipo in TIPOS_PROVEDOR}


def registrar(tipo: str, nome: str):
    """Decorador que registra a classe do provedor sob `tipo` e `nome`."""
    if tipo not in _REGISTRO:
        raise ValueError(f"Tipo de provedor desconhecido: {tipo}")

    def decorar(classe):
        classe.nome = nome
        _REGISTRO[tipo][nome] = classe
        return classe

    return decorar


def provedores_registrados() -> dict[str, list[str]]:
    return {tipo: sorted(nomes) for tipo, nomes in _REGISTRO.items()}


def provedores_do_pais(tipo: str, config_pais: dict) -> list:
    """Instancia os provedores de `tipo` habilitados para o país, na ordem configurada."""
    nomes = config_pais.get("provedores", {}).get(tipo, [])
    desconhecidos = [nome for nome in nomes if nome not in _REGISTRO[tipo]]
    if desconhecidos:
        raise ValueError(f"Provedores de {tipo} não registrados: {', '.join(desconhecidos)}")
    return [_REGISTRO[tipo][nome]() for nome in nomes]

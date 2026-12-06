"""Contrato dos provedores de dados.

Um provedor só busca e devolve dados com a fonte de cada um. Ele não grava
no banco nem conhece o motor de recomendação: quem grava é `hermes.catalogo`.
Para adicionar uma fonte, crie a classe, decore com `@registrar` e habilite o
nome dela no país em `config/paises.json`.
"""

from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date
from typing import Protocol

TIPOS_PROVEDOR = ("cidades", "lugares", "eventos", "imagens", "clima", "cambio")

# Recebe uma mensagem curta de andamento ("Santuários: 60 lugares").
Progresso = Callable[[str], None]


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
class ImagemImportada:
    url: str
    fonte: Fonte         # autor, licença e página da imagem


@dataclass(frozen=True)
class CidadeImportada:
    chave: str
    nome: str
    fonte: Fonte
    latitude: float
    longitude: float
    populacao: int | None = None
    regiao_chave: str | None = None
    regiao_nome: str | None = None


@dataclass(frozen=True)
class LugarImportado:
    chave: str           # persistente: "wikidata:Q123", "osm:node/456"
    nome: str
    categoria: str       # uma das chaves de hermes.categorias.CATEGORIAS
    fonte: Fonte
    conteudo_bruto: dict
    tipo: str | None = None   # uma das chaves de hermes.tipos.TIPOS
    descricao: str | None = None
    fonte_descricao: Fonte | None = None
    imagem: ImagemImportada | None = None
    latitude: float | None = None
    longitude: float | None = None
    popularidade: float = 0.0
    meses: tuple[int, ...] = ()   # evento: meses em que costuma acontecer (1 a 12)
    # Divisões administrativas que contêm o lugar (cadeia P131 do Wikidata, "wikidata:Q...").
    administrativos: frozenset[str] = frozenset()
    regiao_chave: str | None = None   # primeiro nível administrativo (prefeitura, estado)
    regiao_nome: str | None = None


class ProvedorCidades(Protocol):
    nome: str

    def buscar(self, pais: str, config_pais: dict, progresso: Progresso) -> list[CidadeImportada]: ...


class ProvedorLugares(Protocol):
    nome: str

    def buscar(self, pais: str, config_pais: dict, progresso: Progresso) -> list[LugarImportado]: ...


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

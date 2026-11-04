"""Importação do catálogo: provedores -> camada bruta -> catálogo tratado.

A busca nos provedores (lenta, pela rede) acontece fora da trava do banco; a
gravação acontece de uma vez, numa transação. A reimportação atualiza nome,
coordenadas, descrição e foto pela chave persistente e nunca toca em
`reacao`, `perfil_viagem` nem `viagem`.
"""

import json
import math
import sqlite3
from datetime import datetime

from hermes import banco
from hermes.categorias import CATEGORIAS
from hermes.provedores import provedores_do_pais
from hermes.provedores.base import CidadeImportada, Fonte, LugarImportado, Progresso
from hermes.traducao import traduzir_catalogo

# Atração a mais de 80 km de qualquer cidade importada fica sem cidade.
DISTANCIA_MAXIMA_CIDADE_KM = 80


def _agora() -> str:
    return datetime.now().isoformat(timespec="seconds")


def distancia_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Distância em linha reta (haversine)."""
    raio = 6371.0
    dlat, dlon = math.radians(lat2 - lat1), math.radians(lon2 - lon1)
    a = (math.sin(dlat / 2) ** 2
         + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(dlon / 2) ** 2)
    return 2 * raio * math.asin(math.sqrt(a))


def cidade_mais_proxima(latitude, longitude, cidades: list[CidadeImportada]) -> str | None:
    if latitude is None or longitude is None or not cidades:
        return None
    distancia, chave = min((distancia_km(latitude, longitude, c.latitude, c.longitude), c.chave) for c in cidades)
    return chave if distancia <= DISTANCIA_MAXIMA_CIDADE_KM else None


class _Fontes:
    """Grava cada fonte distinta uma única vez por importação."""

    def __init__(self, conexao: sqlite3.Connection):
        self.conexao = conexao
        self.ids: dict[Fonte, int] = {}

    def id(self, fonte: Fonte | None) -> int | None:
        if fonte is None:
            return None
        if fonte not in self.ids:
            self.ids[fonte] = self.conexao.execute(
                "INSERT INTO fonte (provedor, url, licenca, autor, trecho, tipo, confianca, verificado_em) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (fonte.provedor, fonte.url, fonte.licenca, fonte.autor, fonte.trecho,
                 fonte.tipo, fonte.confianca, fonte.verificado_em),
            ).lastrowid
        return self.ids[fonte]


def buscar_pais(pais: str, config_pais: dict, progresso: Progresso) -> tuple[list[CidadeImportada], list[tuple[str, LugarImportado]]]:
    """Consulta todos os provedores do país (rede, sem tocar no banco)."""
    cidades = [cidade for provedor in provedores_do_pais("cidades", config_pais)
               for cidade in provedor.buscar(pais, config_pais, progresso)]
    lugares = [(provedor.nome, lugar) for provedor in provedores_do_pais("lugares", config_pais)
               for lugar in provedor.buscar(pais, config_pais, progresso)]
    return cidades, lugares


def _gravar_lugar(conexao: sqlite3.Connection, fontes: "_Fontes", pais: str, provedor: str,
                  lugar: LugarImportado, cidades: list[CidadeImportada], agora: str) -> bool:
    """Grava um lugar (bruto, atração, proveniência e foto). Chamar dentro da trava."""
    if lugar.categoria not in CATEGORIAS:
        return False
    conexao.execute(
        "INSERT INTO importacao_bruta (provedor, chave_externa, conteudo, importado_em) "
        "VALUES (?, ?, ?, ?) ON CONFLICT(provedor, chave_externa) "
        "DO UPDATE SET conteudo = excluded.conteudo, importado_em = excluded.importado_em",
        (provedor, lugar.chave, json.dumps(lugar.conteudo_bruto, ensure_ascii=False), agora),
    )
    conexao.execute(
        "INSERT INTO atracao (chave, pais, cidade, nome, descricao, categoria, tipo, latitude, longitude, "
        "popularidade, fonte_id, atualizado_em, meses) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?) "
        "ON CONFLICT(chave) DO UPDATE SET cidade = excluded.cidade, nome = excluded.nome, "
        "descricao = excluded.descricao, categoria = excluded.categoria, tipo = excluded.tipo, "
        "latitude = excluded.latitude, longitude = excluded.longitude, "
        "popularidade = excluded.popularidade, fonte_id = excluded.fonte_id, "
        "atualizado_em = excluded.atualizado_em, meses = excluded.meses",
        (lugar.chave, pais, cidade_mais_proxima(lugar.latitude, lugar.longitude, cidades),
         lugar.nome, lugar.descricao, lugar.categoria, lugar.tipo, lugar.latitude, lugar.longitude,
         lugar.popularidade, fontes.id(lugar.fonte), agora,
         ",".join(str(m) for m in lugar.meses) or None),
    )
    conexao.execute("DELETE FROM proveniencia_campo WHERE entidade = 'atracao' AND chave = ?", (lugar.chave,))
    if lugar.fonte_descricao:
        conexao.execute(
            "INSERT INTO proveniencia_campo (entidade, chave, campo, fonte_id) VALUES ('atracao', ?, 'descricao', ?)",
            (lugar.chave, fontes.id(lugar.fonte_descricao)),
        )
    conexao.execute("DELETE FROM imagem WHERE entidade = 'atracao' AND chave = ?", (lugar.chave,))
    if lugar.imagem:
        fonte_imagem = lugar.imagem.fonte
        conexao.execute(
            "INSERT INTO imagem (entidade, chave, url, autor, licenca, fonte_id) VALUES ('atracao', ?, ?, ?, ?, ?)",
            (lugar.chave, lugar.imagem.url, fonte_imagem.autor, fonte_imagem.licenca, fontes.id(fonte_imagem)),
        )
    return True


def gravar_pais(conexao: sqlite3.Connection, pais: str, cidades: list[CidadeImportada],
                lugares: list[tuple[str, LugarImportado]]) -> dict:
    """Grava cidades, regiões e atrações numa transação. Devolve as contagens."""
    agora = _agora()
    with banco.trava:
        fontes = _Fontes(conexao)
        for cidade in cidades:
            if cidade.regiao_chave:
                conexao.execute(
                    "INSERT INTO regiao (chave, pais, nome) VALUES (?, ?, ?) "
                    "ON CONFLICT(chave) DO UPDATE SET nome = excluded.nome",
                    (cidade.regiao_chave, pais, cidade.regiao_nome or cidade.regiao_chave),
                )
            conexao.execute(
                "INSERT INTO cidade (chave, pais, regiao, nome, latitude, longitude, populacao, fonte_id) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?) ON CONFLICT(chave) DO UPDATE SET regiao = excluded.regiao, "
                "nome = excluded.nome, latitude = excluded.latitude, longitude = excluded.longitude, "
                "populacao = excluded.populacao, fonte_id = excluded.fonte_id",
                (cidade.chave, pais, cidade.regiao_chave, cidade.nome, cidade.latitude, cidade.longitude,
                 cidade.populacao, fontes.id(cidade.fonte)),
            )

        gravadas = sum(_gravar_lugar(conexao, fontes, pais, provedor, lugar, cidades, agora)
                       for provedor, lugar in lugares)
        # Fontes de importações anteriores que nada mais referencia.
        conexao.execute(
            "DELETE FROM fonte WHERE id NOT IN ("
            + " UNION ".join(f"SELECT fonte_id FROM {tabela} WHERE fonte_id IS NOT NULL"
                             for tabela in ("regiao", "cidade", "atracao", "evento", "imagem", "proveniencia_campo",
                                           "atracao_tema"))
            + ")"
        )
        conexao.commit()
    return {"cidades": len(cidades), "atracoes": gravadas}


def cidades_gravadas(conexao: sqlite3.Connection, pais: str) -> list[CidadeImportada]:
    """Cidades já no banco, só com o necessário para achar a mais próxima de um lugar."""
    fonte = Fonte(provedor="banco", tipo="aberta", confianca="alta")
    with banco.trava:
        linhas = conexao.execute(
            "SELECT chave, nome, latitude, longitude FROM cidade WHERE pais = ? AND latitude IS NOT NULL", (pais,)
        ).fetchall()
    return [CidadeImportada(l["chave"], l["nome"], fonte, l["latitude"], l["longitude"]) for l in linhas]


def gravar_lugares(conexao: sqlite3.Connection, pais: str, provedor: str, lugares: list[LugarImportado]) -> int:
    """Grava lugares avulsos (pesquisa por tema) sem tocar nas cidades. Devolve quantos gravou."""
    cidades = cidades_gravadas(conexao, pais)
    agora = _agora()
    with banco.trava:
        fontes = _Fontes(conexao)
        gravadas = sum(_gravar_lugar(conexao, fontes, pais, provedor, lugar, cidades, agora) for lugar in lugares)
        conexao.commit()
    return gravadas


def importar_pais(conexao: sqlite3.Connection, pais: str, config_pais: dict,
                  progresso: Progresso = lambda mensagem: None) -> dict:
    cidades, lugares = buscar_pais(pais, config_pais, progresso)
    progresso("Gravando o catálogo")
    resultado = gravar_pais(conexao, pais, cidades, lugares)
    return {**resultado, **traduzir_catalogo(conexao, pais, progresso)}

"""Motor de recomendação: perfil de viagem e ordem do deck.

Determinístico, sem LLM. Cada categoria tem um peso (1,0 de partida) que as
reações ajustam. O deck ordena os cards ainda sem reação por peso da
categoria × popularidade, penaliza categorias repetidas em sequência e, a
cada cinco cards, mostra um de exploração: o lugar mais famoso da categoria
de menor peso, para o perfil não se fechar no que já foi curtido.
"""

import math
import sqlite3
import unicodedata
from datetime import datetime

from hermes import banco
from hermes.catalogo import distancia_km
from hermes.categorias import CATEGORIAS
from hermes.traducao import hash_texto

PESO_INICIAL = 1.0
PESO_INTERESSE = 1.6          # categorias marcadas na pergunta inicial
PESO_MINIMO, PESO_MAXIMO = 0.2, 3.0

# Quanto cada reação muda o peso da categoria do card.
AJUSTES = {
    "curtir": 0.25,
    "talvez": 0.10,
    "ja_conheco": 0.10,       # gosta do tipo de lugar, só não precisa voltar
    "descartar": -0.15,
}
AJUSTE_DETALHES = 0.05        # abrir os detalhes conta como meio interesse
TIPOS_REACAO = tuple(AJUSTES)

INTERVALO_EXPLORACAO = 5      # 1 card de exploração a cada 5
PENALIDADE_REPETICAO = 0.8    # por card da mesma categoria já escolhido no lote
PENALIDADE_SEGUIDA = 0.7      # mesma categoria do card anterior


def _agora() -> str:
    return datetime.now().isoformat(timespec="seconds")


def _normalizar(texto: str) -> str:
    sem_acento = unicodedata.normalize("NFKD", texto or "").encode("ascii", "ignore").decode()
    return sem_acento.lower()


# --- Perfil -----------------------------------------------------------------

def pesos(conexao: sqlite3.Connection) -> dict[str, float]:
    with banco.trava:
        gravados = {linha["categoria"]: linha["peso"]
                    for linha in conexao.execute("SELECT categoria, peso FROM perfil_viagem")}
    return {categoria: gravados.get(categoria, PESO_INICIAL) for categoria in CATEGORIAS}


def perfil_definido(conexao: sqlite3.Connection) -> bool:
    with banco.trava:
        return conexao.execute("SELECT 1 FROM perfil_viagem LIMIT 1").fetchone() is not None


def definir_interesses(conexao: sqlite3.Connection, categorias: list[str]) -> dict[str, float]:
    """Pergunta inicial: as categorias escolhidas começam acima das outras."""
    desconhecidas = set(categorias) - set(CATEGORIAS)
    if desconhecidas:
        raise ValueError(f"Categorias desconhecidas: {', '.join(sorted(desconhecidas))}")
    with banco.trava:
        conexao.executemany(
            "INSERT INTO perfil_viagem (categoria, peso, atualizado_em) VALUES (?, ?, ?) "
            "ON CONFLICT(categoria) DO UPDATE SET peso = excluded.peso, atualizado_em = excluded.atualizado_em",
            [(c, PESO_INTERESSE if c in categorias else PESO_INICIAL, _agora()) for c in CATEGORIAS],
        )
        conexao.commit()
    return pesos(conexao)


def _ajustar(conexao: sqlite3.Connection, categoria: str, delta: float) -> None:
    atual = pesos(conexao)[categoria]
    novo = min(PESO_MAXIMO, max(PESO_MINIMO, atual + delta))
    conexao.execute(
        "INSERT INTO perfil_viagem (categoria, peso, atualizado_em) VALUES (?, ?, ?) "
        "ON CONFLICT(categoria) DO UPDATE SET peso = excluded.peso, atualizado_em = excluded.atualizado_em",
        (categoria, round(novo, 4), _agora()),
    )


# --- Reações ----------------------------------------------------------------

def _categoria(conexao: sqlite3.Connection, chave: str) -> str:
    linha = conexao.execute("SELECT categoria FROM atracao WHERE chave = ?", (chave,)).fetchone()
    if linha is None:
        raise KeyError(chave)
    return linha["categoria"]


def _reacao_atual(conexao: sqlite3.Connection, viagem_id: int, chave: str) -> str | None:
    linha = conexao.execute(
        "SELECT tipo FROM reacao WHERE viagem_id = ? AND entidade = 'atracao' AND chave = ?",
        (viagem_id, chave),
    ).fetchone()
    return linha["tipo"] if linha else None


def _historico(conexao: sqlite3.Connection, viagem_id: int, chave: str, tipo: str) -> None:
    conexao.execute(
        "INSERT INTO reacao_historico (viagem_id, entidade, chave, tipo, criado_em) VALUES (?, 'atracao', ?, ?, ?)",
        (viagem_id, chave, tipo, _agora()),
    )


def reagir(conexao: sqlite3.Connection, viagem_id: int, chave: str, tipo: str) -> None:
    """Grava a reação. Trocar de reação desfaz o ajuste da anterior antes de aplicar o novo."""
    if tipo not in AJUSTES:
        raise ValueError(f"Reação desconhecida: {tipo}")
    with banco.trava:
        categoria = _categoria(conexao, chave)
        anterior = _reacao_atual(conexao, viagem_id, chave)
        conexao.execute(
            "INSERT INTO reacao (viagem_id, entidade, chave, tipo, criado_em) VALUES (?, 'atracao', ?, ?, ?) "
            "ON CONFLICT(viagem_id, entidade, chave) DO UPDATE SET tipo = excluded.tipo, criado_em = excluded.criado_em",
            (viagem_id, chave, tipo, _agora()),
        )
        _historico(conexao, viagem_id, chave, tipo)
        _ajustar(conexao, categoria, AJUSTES[tipo] - AJUSTES.get(anterior, 0.0))
        conexao.commit()


def desfazer(conexao: sqlite3.Connection, viagem_id: int, chave: str) -> bool:
    """Remove a reação (o card volta ao deck). Devolve False se não havia reação."""
    with banco.trava:
        anterior = _reacao_atual(conexao, viagem_id, chave)
        if anterior is None:
            return False
        conexao.execute(
            "DELETE FROM reacao WHERE viagem_id = ? AND entidade = 'atracao' AND chave = ?", (viagem_id, chave)
        )
        _historico(conexao, viagem_id, chave, "desfeita")
        _ajustar(conexao, _categoria(conexao, chave), -AJUSTES[anterior])
        conexao.commit()
    return True


def registrar_detalhes(conexao: sqlite3.Connection, viagem_id: int, chave: str) -> bool:
    """Sinal fraco de interesse; conta uma vez por card e viagem."""
    with banco.trava:
        categoria = _categoria(conexao, chave)
        ja_contou = conexao.execute(
            "SELECT 1 FROM reacao_historico WHERE viagem_id = ? AND chave = ? AND tipo = 'detalhes'",
            (viagem_id, chave),
        ).fetchone()
        if ja_contou:
            return False
        _historico(conexao, viagem_id, chave, "detalhes")
        _ajustar(conexao, categoria, AJUSTE_DETALHES)
        conexao.commit()
    return True


# --- Cards ------------------------------------------------------------------

_CONSULTA_CARDS = """
SELECT a.chave, a.nome, a.descricao, a.categoria, a.latitude, a.longitude, a.popularidade,
       c.nome AS cidade, r.nome AS regiao,
       f.provedor AS fonte_provedor, f.url AS fonte_url, f.licenca AS fonte_licenca,
       fd.provedor AS descricao_provedor, fd.url AS descricao_url, fd.licenca AS descricao_licenca,
       i.url AS imagem_url, i.autor AS imagem_autor, i.licenca AS imagem_licenca, fi.url AS imagem_pagina,
       re.tipo AS reacao, tr.texto AS traducao_texto, tr.hash_original AS traducao_hash,
       tr.modelo AS traducao_modelo
FROM atracao a
LEFT JOIN cidade c ON c.chave = a.cidade
LEFT JOIN regiao r ON r.chave = c.regiao
LEFT JOIN fonte f ON f.id = a.fonte_id
LEFT JOIN proveniencia_campo pc ON pc.entidade = 'atracao' AND pc.chave = a.chave AND pc.campo = 'descricao'
LEFT JOIN fonte fd ON fd.id = pc.fonte_id
LEFT JOIN imagem i ON i.id = (SELECT MIN(id) FROM imagem WHERE entidade = 'atracao' AND chave = a.chave)
LEFT JOIN fonte fi ON fi.id = i.fonte_id
LEFT JOIN traducao tr ON tr.entidade = 'atracao' AND tr.chave = a.chave AND tr.campo = 'descricao' AND tr.idioma = 'pt'
LEFT JOIN reacao re ON re.viagem_id = :viagem AND re.entidade = 'atracao' AND re.chave = a.chave
WHERE a.pais = :pais
"""


def _card(linha: sqlite3.Row) -> dict:
    dados = dict(linha)
    # Tradução só vale para a versão do texto de onde ela saiu.
    traduzida = (dados["traducao_texto"] is not None and dados["descricao"] is not None
                 and dados["traducao_hash"] == hash_texto(dados["descricao"]))
    return {
        "chave": dados["chave"],
        "nome": dados["nome"],
        "descricao": dados["traducao_texto"] if traduzida else dados["descricao"],
        "traducao": {"modelo": dados["traducao_modelo"]} if traduzida else None,
        "categoria": dados["categoria"],
        "categoria_nome": CATEGORIAS.get(dados["categoria"], dados["categoria"]),
        "cidade": dados["cidade"],
        "regiao": dados["regiao"],
        "latitude": dados["latitude"],
        "longitude": dados["longitude"],
        "popularidade": dados["popularidade"],
        "reacao": dados["reacao"],
        "fonte": {"provedor": dados["fonte_provedor"], "url": dados["fonte_url"], "licenca": dados["fonte_licenca"]},
        "fonte_descricao": ({"provedor": dados["descricao_provedor"], "url": dados["descricao_url"],
                             "licenca": dados["descricao_licenca"]} if dados["descricao_provedor"] else None),
        "imagem": ({"url": dados["imagem_url"], "autor": dados["imagem_autor"], "licenca": dados["imagem_licenca"],
                    "pagina": dados["imagem_pagina"]} if dados["imagem_url"] else None),
    }


def regiao_da_viagem(conexao: sqlite3.Connection, viagem_id: int) -> dict:
    """País e, se a viagem tiver, cidade base (nome e coordenadas) e raio em km."""
    linha = conexao.execute(
        "SELECT v.pais, v.raio_km, c.nome AS base_nome, c.latitude AS base_lat, c.longitude AS base_lon "
        "FROM viagem v LEFT JOIN cidade c ON c.chave = v.cidade_base WHERE v.id = ?",
        (viagem_id,),
    ).fetchone()
    if linha is None:
        raise KeyError(viagem_id)
    return dict(linha)


def _na_regiao(card: dict, regiao: dict) -> bool:
    if regiao["base_lat"] is None or not regiao["raio_km"]:
        return True
    return card["distancia_km"] is not None and card["distancia_km"] <= regiao["raio_km"]


def _combina(card: dict, categoria: str | None, busca: str | None) -> bool:
    if categoria and card["categoria"] != categoria:
        return False
    if busca:
        alvo = _normalizar(" ".join(filter(None, [card["nome"], card["descricao"], card["cidade"], card["regiao"]])))
        return all(palavra in alvo for palavra in _normalizar(busca).split())
    return True


def listar_cards(conexao: sqlite3.Connection, viagem_id: int, categoria: str | None = None,
                 busca: str | None = None, reacao: str | None = None) -> list[dict]:
    """Cards do país da viagem com a reação atual; `reacao="sem"` só os ainda sem reação.

    Com cidade base, cada card ganha `distancia_km` e, sem filtro de reação
    (o deck), só entram os que estão dentro do raio. A lista de uma reação
    (a seleção) mostra tudo o que já recebeu aquela reação, mesmo fora do raio.
    """
    with banco.trava:
        regiao = regiao_da_viagem(conexao, viagem_id)
        linhas = conexao.execute(_CONSULTA_CARDS + " ORDER BY a.popularidade DESC, a.nome",
                                 {"viagem": viagem_id, "pais": regiao["pais"]}).fetchall()
    cards = [_card(linha) for linha in linhas]
    for card in cards:
        card["distancia_km"] = (
            round(distancia_km(regiao["base_lat"], regiao["base_lon"], card["latitude"], card["longitude"]))
            if regiao["base_lat"] is not None and card["latitude"] is not None else None)
    if reacao in (None, "sem"):
        cards = [c for c in cards if _na_regiao(c, regiao)]
    if reacao == "sem":
        cards = [c for c in cards if c["reacao"] is None]
    elif reacao:
        cards = [c for c in cards if c["reacao"] == reacao]
    return [c for c in cards if _combina(c, categoria, busca)]


def _categorias_recentes(conexao: sqlite3.Connection, viagem_id: int, quantidade: int = 4) -> list[str]:
    with banco.trava:
        linhas = conexao.execute(
            "SELECT a.categoria FROM reacao_historico h JOIN atracao a ON a.chave = h.chave "
            "WHERE h.viagem_id = ? AND h.tipo IN ('curtir', 'talvez', 'ja_conheco', 'descartar') "
            "ORDER BY h.id DESC LIMIT ?",
            (viagem_id, quantidade),
        ).fetchall()
    return [linha["categoria"] for linha in linhas]


def montar_deck(conexao: sqlite3.Connection, viagem_id: int, quantidade: int = 8,
                categoria: str | None = None, busca: str | None = None,
                excluir: frozenset[str] = frozenset()) -> list[dict]:
    """Próximos cards do deck, já na ordem de exibição."""
    candidatos = [c for c in listar_cards(conexao, viagem_id, categoria, busca, reacao="sem")
                  if c["chave"] not in excluir]
    if not candidatos:
        return []
    perfil = pesos(conexao)
    maior = max(math.log1p(c["popularidade"]) for c in candidatos) or 1.0

    def nota_base(card: dict) -> float:
        nota = perfil[card["categoria"]] * (0.35 + 0.65 * math.log1p(card["popularidade"]) / maior)
        if card["imagem"] is None:
            nota *= 0.85
        if card["descricao"] is None:
            nota *= 0.9
        return nota

    filtrado = bool(categoria or busca)
    recentes = _categorias_recentes(conexao, viagem_id)
    contagem = {c: recentes.count(c) for c in CATEGORIAS}
    anterior = recentes[0] if recentes else None
    escolhidos: list[dict] = []
    restantes = sorted(candidatos, key=nota_base, reverse=True)

    while restantes and len(escolhidos) < quantidade:
        posicao = len(escolhidos) + 1
        if not filtrado and posicao % INTERVALO_EXPLORACAO == 0:
            disponiveis = {c["categoria"] for c in restantes}
            alvo = min(disponiveis, key=lambda cat: (perfil[cat], cat))
            card = max((c for c in restantes if c["categoria"] == alvo), key=lambda c: c["popularidade"])
            card = {**card, "exploracao": True}
        else:
            def nota(c: dict) -> float:
                valor = nota_base(c) * PENALIDADE_REPETICAO ** contagem.get(c["categoria"], 0)
                return valor * (PENALIDADE_SEGUIDA if c["categoria"] == anterior and not filtrado else 1.0)
            card = {**max(restantes, key=nota), "exploracao": False}
        restantes = [c for c in restantes if c["chave"] != card["chave"]]
        contagem[card["categoria"]] = contagem.get(card["categoria"], 0) + 1
        anterior = card["categoria"]
        escolhidos.append(card)
    return escolhidos

"""Motor de recomendação: perfil de viagem e ordem do deck.

Determinístico, sem LLM. Cada categoria tem um peso (1,0 de partida) que as
reações ajustam.

O deck tem dois tipos de card:
- **tipo**: uma pergunta por tipo substituível ("Quer visitar um aquário?")
  ou grupo de tipos (templo ou santuário), com uma prévia dos melhores da
  região. Vêm primeiro: os lugares desses tipos não viram card próprio, só
  entram pelo ranking da pergunta (e somem com um "não");
- **lugar**: os eventos, os lugares sem tipo substituível (Shibuya Crossing,
  cultura pop) e os dos temas de interesse, qualquer que seja o tipo. Bairro
  só vira card se for de um tema de interesse; nos outros casos ele aparece
  como "fica em" nos cards dos lugares perto dele. Ordenados por peso da
  categoria × popularidade, sem repetir categoria em sequência e, a cada
  cinco, um de exploração (o mais famoso da categoria de menor peso).
"""

import math
import re
import sqlite3
import unicodedata
from datetime import datetime

from hermes import banco
from hermes.catalogo import distancia_km
from hermes.categorias import CATEGORIAS
from hermes.config import carregar_paises
from hermes.tipos import (RESPOSTAS_TIPO, TEMAS, TIPOS, pergunta_do_tipo, perguntas, substituivel,
                          texto_da_pergunta, tipos_da_pergunta)
from hermes.traducao import hash_alvo, hash_texto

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

OPCOES_NA_PREVIA = 3          # lugares mostrados no card da pergunta
RAIO_BAIRRO_KM = 1.0          # "fica em <bairro>": bairro mais perto, até esta distância
TAMANHO_MAXIMO_ORIGINAL = 600  # texto sem tradução (guia longo) é cortado no card
PESO_FAMA_NO_RANKING = 0.7    # o resto do ranking é proximidade da cidade base
# Templo ou santuário de `omikuji_classico` (config do país) sobe no ranking: o
# Senso-ji passa o Santuário Yasukuni, mais famoso na Wikipedia.
BONUS_OMIKUJI = 0.2
# Resposta a uma pergunta de tipo mexe no peso da categoria como a reação equivalente.
REACAO_DA_RESPOSTA = {"sim": "curtir", "talvez": "talvez", "nao": "descartar"}
# Lugar de um tema de interesse sobe no deck mesmo sem fama na Wikipedia
# (loja ou fliperama achado só no OpenStreetMap tem popularidade 0).
BONUS_TEMA_DE_INTERESSE = 1.3
FAMA_MINIMA_TEMA = 0.8
# Os curiosos são centenas (101 em volta de Tóquio): sobem pelo bônus, sem a fama mínima, que
# poria todos na frente dos lugares mais famosos.
TEMAS_SEM_FAMA_MINIMA = {"curiosos"}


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
SELECT a.chave, a.nome, a.descricao, a.categoria, a.tipo, a.latitude, a.longitude, a.popularidade, a.meses,
       (SELECT GROUP_CONCAT(tema) FROM atracao_tema WHERE chave = a.chave) AS temas,
       (SELECT ft.url FROM atracao_tema t JOIN fonte ft ON ft.id = t.fonte_id
        WHERE t.chave = a.chave AND t.tema = 'curiosos') AS curioso_url,
       c.nome AS cidade, r.nome AS regiao,
       f.provedor AS fonte_provedor, f.url AS fonte_url, f.licenca AS fonte_licenca,
       fd.provedor AS descricao_provedor, fd.url AS descricao_url, fd.licenca AS descricao_licenca,
       i.url AS imagem_url, i.autor AS imagem_autor, i.licenca AS imagem_licenca, fi.url AS imagem_pagina,
       re.tipo AS reacao, tr.texto AS traducao_texto, tr.hash_original AS traducao_hash,
       tr.modelo AS traducao_modelo
FROM atracao a
LEFT JOIN cidade c ON c.chave = a.cidade
LEFT JOIN regiao r ON r.chave = COALESCE(a.regiao, c.regiao)
LEFT JOIN fonte f ON f.id = a.fonte_id
LEFT JOIN proveniencia_campo pc ON pc.entidade = 'atracao' AND pc.chave = a.chave AND pc.campo = 'descricao'
LEFT JOIN fonte fd ON fd.id = pc.fonte_id
LEFT JOIN imagem i ON i.id = (SELECT MIN(id) FROM imagem WHERE entidade = 'atracao' AND chave = a.chave)
LEFT JOIN fonte fi ON fi.id = i.fonte_id
LEFT JOIN traducao tr ON tr.entidade = 'atracao' AND tr.chave = a.chave AND tr.campo = 'descricao' AND tr.idioma = 'pt'
LEFT JOIN reacao re ON re.viagem_id = :viagem AND re.entidade = 'atracao' AND re.chave = a.chave
WHERE a.pais = :pais AND a.oculto IS NULL
"""


# "Museu em Florianópolis, Santa Catarina.": a descrição curta do Wikidata que só repete tipo e cidade.
_SO_TIPO_E_LUGAR = re.compile(r"(?:\w+ ){1,4}(?:em|no|na|nos|nas|in|at) [A-ZÀ-Þ][^.;]{0,60}\.?")


def _descricao_vazia(texto: str | None, provedor: str | None) -> bool:
    """Sem descrição, ou com uma que não diz nada além do tipo e da cidade."""
    return not texto or ((provedor or "").startswith("wikidata-descricao")
                         and _SO_TIPO_E_LUGAR.fullmatch(texto.strip()) is not None)


def _cortar(texto: str | None) -> str | None:
    """Texto original longo (guia do Wikivoyage ainda sem resumo) até a última frase que cabe."""
    if not texto or len(texto) <= TAMANHO_MAXIMO_ORIGINAL:
        return texto
    trecho = texto[:TAMANHO_MAXIMO_ORIGINAL].split("\n\n")[0]
    fim = trecho.rfind(". ")
    return (trecho[:fim + 1] if fim > 0 else trecho) + " (...)"


def _card(linha: sqlite3.Row) -> dict:
    dados = dict(linha)
    # Tradução só vale para a versão do texto de onde ela saiu (a literal de antes
    # continua valendo até o resumo para viajante chegar).
    traduzida = (dados["traducao_texto"] is not None and dados["descricao"] is not None
                 and dados["traducao_hash"] in (hash_texto(dados["descricao"]),
                                                hash_alvo(dados["descricao"], dados["descricao_provedor"])))
    return {
        "especie": "lugar",
        "chave": dados["chave"],
        "nome": dados["nome"],
        "tipo": dados["tipo"],
        "tipo_nome": TIPOS[dados["tipo"]].nome if dados["tipo"] in TIPOS else None,
        "temas": sorted(dados["temas"].split(",")) if dados["temas"] else [],
        "curioso_url": dados["curioso_url"],
        "descricao": dados["traducao_texto"] if traduzida else _cortar(dados["descricao"]),
        "traducao": {"modelo": dados["traducao_modelo"]} if traduzida else None,
        "categoria": dados["categoria"],
        "categoria_nome": CATEGORIAS.get(dados["categoria"], dados["categoria"]),
        "cidade": dados["cidade"],
        "regiao": dados["regiao"],
        "latitude": dados["latitude"],
        "longitude": dados["longitude"],
        "popularidade": dados["popularidade"],
        "meses": [int(m) for m in dados["meses"].split(",")] if dados["meses"] else [],
        "reacao": dados["reacao"],
        "fonte": {"provedor": dados["fonte_provedor"], "url": dados["fonte_url"], "licenca": dados["fonte_licenca"]},
        "fonte_descricao": ({"provedor": dados["descricao_provedor"], "url": dados["descricao_url"],
                             "licenca": dados["descricao_licenca"]} if dados["descricao_provedor"] else None),
        "imagem": ({"url": dados["imagem_url"], "autor": dados["imagem_autor"], "licenca": dados["imagem_licenca"],
                    "pagina": dados["imagem_pagina"]} if dados["imagem_url"] else None),
        # Sem foto e sem texto que ajude a decidir: fica por último no deck e no ranking.
        "vazio": not dados["imagem_url"] and _descricao_vazia(dados["descricao"], dados["descricao_provedor"]),
    }


def foto_destaque(conexao: sqlite3.Connection, pais: str, cidade: str | None = None,
                  viagem_id: int | None = None) -> dict | None:
    """A foto que representa um destino na tela: o lugar mais conhecido com foto, entre os curtidos
    da viagem, os da cidade ou os do país. Arranha-céu fica de fora: a foto mostra só o prédio."""
    filtro, valores = "a.pais = ?", [pais]
    if viagem_id is not None:
        filtro += (" AND a.chave IN (SELECT chave FROM reacao WHERE viagem_id = ? "
                   "AND entidade = 'atracao' AND tipo = 'curtir')")
        valores.append(viagem_id)
    if cidade is not None:
        filtro += " AND a.cidade = ?"
        valores.append(cidade)
    with banco.trava:
        linha = conexao.execute(
            "SELECT a.nome AS lugar, i.url, i.autor, i.licenca, f.url AS pagina FROM atracao a "
            "JOIN imagem i ON i.id = (SELECT MIN(id) FROM imagem WHERE entidade = 'atracao' AND chave = a.chave) "
            f"LEFT JOIN fonte f ON f.id = i.fonte_id WHERE {filtro} AND a.oculto IS NULL "
            "AND COALESCE(a.tipo, '') != 'arranha_ceu' ORDER BY a.popularidade DESC, a.chave LIMIT 1", valores).fetchone()
    return dict(linha) if linha else None


DIAS_PADRAO = 7


def regiao_da_viagem(conexao: sqlite3.Connection, viagem_id: int) -> dict:
    """País e, se a viagem tiver, cidade base (nome e coordenadas) e raio em km.

    `bases` lista todas as bases da viagem, na ordem: a cidade base e as de `viagem_base`,
    cada uma com nome, coordenadas, raio e dias. Sem cidade base, fica vazia (o país todo).
    """
    with banco.trava:
        linha = conexao.execute(
            "SELECT v.pais, v.raio_km, v.cidade_base, v.ano, v.mes, v.dias, c.nome AS base_nome, "
            "c.latitude AS base_lat, c.longitude AS base_lon "
            "FROM viagem v LEFT JOIN cidade c ON c.chave = v.cidade_base WHERE v.id = ?",
            (viagem_id,),
        ).fetchone()
        if linha is None:
            raise KeyError(viagem_id)
        extras = conexao.execute(
            "SELECT b.cidade, b.raio_km, b.dias, c.nome, c.latitude AS lat, c.longitude AS lon "
            "FROM viagem_base b JOIN cidade c ON c.chave = b.cidade WHERE b.viagem_id = ? ORDER BY b.ordem",
            (viagem_id,)).fetchall()
    regiao = dict(linha)
    regiao["bases"] = []
    if regiao["base_lat"] is not None:
        total = regiao["dias"] or DIAS_PADRAO
        regiao["bases"] = [{"cidade": regiao["cidade_base"], "nome": regiao["base_nome"], "lat": regiao["base_lat"],
                            "lon": regiao["base_lon"], "raio_km": regiao["raio_km"],
                            "dias": max(1, total - sum(e["dias"] for e in extras))}]
        regiao["bases"] += [dict(e) for e in extras]
    return regiao


def base_mais_perto(regiao: dict, latitude: float | None, longitude: float | None) -> tuple[int | None, int]:
    """(distância em km, índice da base) da base que atende o ponto: a mais perto entre as que o
    têm dentro do raio; fora de todas, a mais perto. Sem bases ou sem coordenada: (None, 0)."""
    if not regiao["bases"] or latitude is None:
        return None, 0
    distancias = [distancia_km(b["lat"], b["lon"], latitude, longitude) for b in regiao["bases"]]
    dentro = [i for i, b in enumerate(regiao["bases"]) if b["raio_km"] and distancias[i] <= b["raio_km"]]
    indice = min(dentro or range(len(distancias)), key=lambda i: distancias[i])
    return round(distancias[indice]), indice


def fora_da_regiao(regiao: dict, distancia: int | None, indice: int) -> bool:
    """O ponto fica fora do raio de todas as bases (com base e raio definidos)."""
    if not regiao["bases"] or not regiao["raio_km"] or distancia is None:
        return False
    return distancia > regiao["bases"][indice]["raio_km"]


def na_regiao(card: dict, regiao: dict) -> bool:
    if not regiao["bases"] or not regiao["raio_km"]:
        return True
    return card["distancia_km"] is not None and not fora_da_regiao(regiao, card["distancia_km"], card["base"])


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
    regiao = regiao_da_viagem(conexao, viagem_id)
    with banco.trava:
        linhas = conexao.execute(_CONSULTA_CARDS + " ORDER BY a.popularidade DESC, a.nome",
                                 {"viagem": viagem_id, "pais": regiao["pais"]}).fetchall()
    # Erros conhecidos da pesquisa (lugar fechado, evento extinto) ficam fora de tudo.
    config_pais = _config_pais(regiao["pais"])
    ignorados = config_pais.get("ignorar", {})
    omikuji = set((config_pais.get("omikuji_classico") or {}).get("lugares", []))
    cards = [{**_card(linha), "omikuji": linha["chave"] in omikuji}
             for linha in linhas if linha["chave"] not in ignorados]
    _marcar_bairros(cards)
    for card in cards:
        # Com mais de uma base, vale a base que atende o lugar (`base`: a posição dela na viagem).
        card["distancia_km"], card["base"] = base_mais_perto(regiao, card["latitude"], card["longitude"])
    if reacao in (None, "sem"):
        cards = [c for c in cards if na_regiao(c, regiao)]
    if reacao == "sem":
        cards = [c for c in cards if c["reacao"] is None]
    elif reacao:
        cards = [c for c in cards if c["reacao"] == reacao]
    return [c for c in cards if _combina(c, categoria, busca)]


def _marcar_bairros(cards: list[dict]) -> None:
    """`bairro`: nome do bairro mais perto do lugar, até `RAIO_BAIRRO_KM`."""
    bairros = [c for c in cards if c["tipo"] == "bairro" and c["latitude"] is not None]
    for card in cards:
        card["bairro"] = None
        if card["tipo"] == "bairro" or card["latitude"] is None:
            continue
        perto = [(distancia_km(card["latitude"], card["longitude"], b["latitude"], b["longitude"]), b["nome"])
                 for b in bairros]
        perto = [item for item in perto if item[0] <= RAIO_BAIRRO_KM]
        if perto:
            card["bairro"] = min(perto)[1]


def _categorias_recentes(conexao: sqlite3.Connection, viagem_id: int, quantidade: int = 4) -> list[str]:
    with banco.trava:
        linhas = conexao.execute(
            "SELECT a.categoria FROM reacao_historico h JOIN atracao a ON a.chave = h.chave "
            "WHERE h.viagem_id = ? AND h.tipo IN ('curtir', 'talvez', 'ja_conheco', 'descartar') "
            "ORDER BY h.id DESC LIMIT ?",
            (viagem_id, quantidade),
        ).fetchall()
    return [linha["categoria"] for linha in linhas]


def interesses(conexao: sqlite3.Connection) -> set[str]:
    with banco.trava:
        return {linha["tema"] for linha in conexao.execute("SELECT tema FROM interesse_tema")}


def individuais(cards: list[dict], temas_de_interesse: set[str]) -> set[str]:
    """Chaves dos lugares que viram card próprio.

    Lugar de tema de interesse sempre vira (o museu do Ghibli não é "um museu
    qualquer"). Fora isso, tipo substituível entra pela pergunta do tipo e
    bairro não vira card (só diz onde os outros lugares ficam)."""
    interesse = temas_de_interesse & set(TEMAS)
    return {
        c["chave"] for c in cards
        if interesse.intersection(c["temas"]) or (not substituivel(c["tipo"]) and c["tipo"] != "bairro")
    }


def ranking_tipo(cards: list[dict], pergunta: str, raio_km: int | None) -> list[dict]:
    """Lugares da pergunta (um tipo ou um grupo de tipos) na região, do melhor
    para o pior: fama e proximidade da cidade base, mais o bônus do omikuji clássico. Sem foto e
    sem descrição, por último."""
    tipos = tipos_da_pergunta(pergunta)
    do_tipo = [c for c in cards if c["tipo"] in tipos]
    if not do_tipo:
        return []
    maior = max(math.log1p(c["popularidade"]) for c in do_tipo) or 1.0

    def nota(c: dict) -> float:
        fama = math.log1p(c["popularidade"]) / maior
        perto = 1 - c["distancia_km"] / raio_km if raio_km and c["distancia_km"] is not None else 1.0
        bonus = BONUS_OMIKUJI if c.get("omikuji") else 0.0
        return PESO_FAMA_NO_RANKING * fama + (1 - PESO_FAMA_NO_RANKING) * perto + bonus

    # Fama de 1 a 5 estrelas dentro do tipo, do menos ao mais conhecido da região (artigos da
    # Wikipedia, em escala log). Não é avaliação de visitante; ajuda a comparar as opções.
    menor = min(math.log1p(c["popularidade"]) for c in do_tipo)

    def estrelas(c: dict) -> int:
        if maior == menor:
            return 3
        return 1 + round(4 * (math.log1p(c["popularidade"]) - menor) / (maior - menor))

    return [{**c, "escolhido": c["reacao"] == "curtir", "fama_estrelas": estrelas(c)}
            for c in sorted(do_tipo, key=lambda c: (not c.get("vazio"), nota(c)), reverse=True)]


def respostas_tipo(conexao: sqlite3.Connection, viagem_id: int) -> dict[str, dict]:
    with banco.trava:
        return {linha["tipo"]: dict(linha) for linha in conexao.execute(
            "SELECT tipo, resposta, escolha FROM reacao_tipo WHERE viagem_id = ?", (viagem_id,))}


def _config_pais(pais: str) -> dict:
    return carregar_paises().get(pais, {})


def normalizar_pergunta(chave: str) -> str:
    """Aceita a pergunta ou um tipo dela ("templo" -> "templo_santuario")."""
    if chave in perguntas():
        return chave
    pergunta = pergunta_do_tipo(chave)
    if pergunta is None:
        raise KeyError(chave)
    return pergunta


def _card_tipo(pergunta: str, ranking: list[dict], perfil: dict[str, float], config_pais: dict) -> dict:
    melhor = ranking[0]
    return {
        "especie": "tipo",
        "chave": f"tipo:{pergunta}",
        "tipo": pergunta,
        "nome": perguntas()[pergunta].nome,
        "pergunta": texto_da_pergunta(pergunta, config_pais),
        "categoria": melhor["categoria"],
        "categoria_nome": CATEGORIAS.get(melhor["categoria"], melhor["categoria"]),
        "imagem": next((c["imagem"] for c in ranking if c["imagem"]), None),
        "total": len(ranking),
        "opcoes": [{campo: c[campo] for campo in ("chave", "nome", "cidade", "distancia_km", "imagem")}
                   for c in ranking[:OPCOES_NA_PREVIA]],
        "nota": perfil[melhor["categoria"]] * math.log1p(melhor["popularidade"]),
        "vazio": melhor["vazio"],   # o ranking põe os vazios no fim: se o primeiro é, todos são
    }


def responder_tipo(conexao: sqlite3.Connection, viagem_id: int, tipo: str, resposta: str) -> None:
    """Grava a resposta. "Sim" sem nenhum lugar do tipo já curtido curte o primeiro do ranking."""
    tipo = normalizar_pergunta(tipo)
    if resposta not in RESPOSTAS_TIPO:
        raise ValueError(f"Resposta desconhecida: {resposta}")
    regiao = regiao_da_viagem(conexao, viagem_id)
    ranking = ranking_tipo(listar_cards(conexao, viagem_id), tipo, regiao["raio_km"])
    if not ranking:
        raise KeyError(tipo)
    with banco.trava:
        anterior = respostas_tipo(conexao, viagem_id).get(tipo)
        escolha = anterior["escolha"] if anterior else None
        if resposta == "sim" and not any(c["escolhido"] for c in ranking):
            escolha = ranking[0]["chave"]
            conexao.execute(
                "INSERT INTO reacao (viagem_id, entidade, chave, tipo, criado_em) VALUES (?, 'atracao', ?, 'curtir', ?) "
                "ON CONFLICT(viagem_id, entidade, chave) DO UPDATE SET tipo = 'curtir'",
                (viagem_id, escolha, _agora()),
            )
        conexao.execute(
            "INSERT INTO reacao_tipo (viagem_id, tipo, resposta, escolha, criado_em) VALUES (?, ?, ?, ?, ?) "
            "ON CONFLICT(viagem_id, tipo) DO UPDATE SET resposta = excluded.resposta, escolha = excluded.escolha, "
            "criado_em = excluded.criado_em",
            (viagem_id, tipo, resposta, escolha, _agora()),
        )
        _historico(conexao, viagem_id, f"tipo:{tipo}", resposta)
        delta = AJUSTES[REACAO_DA_RESPOSTA[resposta]]
        if anterior:
            delta -= AJUSTES[REACAO_DA_RESPOSTA[anterior["resposta"]]]
        _ajustar(conexao, ranking[0]["categoria"], delta)
        conexao.commit()


def desfazer_tipo(conexao: sqlite3.Connection, viagem_id: int, tipo: str) -> bool:
    """Apaga a resposta (a pergunta volta ao deck) e a curtida automática, se ainda for dela."""
    tipo = normalizar_pergunta(tipo)
    with banco.trava:
        anterior = respostas_tipo(conexao, viagem_id).get(tipo)
        if anterior is None:
            return False
        if anterior["escolha"]:
            conexao.execute(
                "DELETE FROM reacao WHERE viagem_id = ? AND entidade = 'atracao' AND chave = ? AND tipo = 'curtir'",
                (viagem_id, anterior["escolha"]),
            )
        conexao.execute("DELETE FROM reacao_tipo WHERE viagem_id = ? AND tipo = ?", (viagem_id, tipo))
        _historico(conexao, viagem_id, f"tipo:{tipo}", "desfeita")
        tipos = sorted(tipos_da_pergunta(tipo))
        categoria = conexao.execute(
            f"SELECT categoria FROM atracao WHERE tipo IN ({','.join('?' * len(tipos))}) LIMIT 1",
            tipos).fetchone()["categoria"]
        _ajustar(conexao, categoria, -AJUSTES[REACAO_DA_RESPOSTA[anterior["resposta"]]])
        conexao.commit()
    return True


def montar_deck(conexao: sqlite3.Connection, viagem_id: int, quantidade: int = 8,
                categoria: str | None = None, busca: str | None = None,
                excluir: frozenset[str] = frozenset()) -> list[dict]:
    """Próximos cards do deck, já na ordem de exibição: primeiro as perguntas de tipo, depois os lugares.
    Quem não tem foto nem descrição vem depois de todos os outros."""
    todos = listar_cards(conexao, viagem_id)
    cards_proprios = individuais(todos, interesses(conexao))
    candidatos = [c for c in todos if c["chave"] in cards_proprios and c["reacao"] is None
                  and c["chave"] not in excluir and _combina(c, categoria, busca)]
    perfil = pesos(conexao)

    # Perguntas de tipo: só sem busca por texto (a busca procura lugares).
    cards_pergunta: list[dict] = []
    if not busca:
        regiao = regiao_da_viagem(conexao, viagem_id)
        config_pais = _config_pais(regiao["pais"])
        respondidos = respostas_tipo(conexao, viagem_id)
        # Só perguntas com algum lugar que não virou card próprio: se o único
        # museu da região é o do tema de interesse, perguntar "quer visitar um
        # museu?" sobra.
        abertas = {pergunta_do_tipo(c["tipo"]) for c in todos
                   if substituivel(c["tipo"]) and c["chave"] not in cards_proprios}
        for pergunta in sorted(abertas):
            if pergunta in respondidos or f"tipo:{pergunta}" in excluir:
                continue
            ranking = ranking_tipo(todos, pergunta, regiao["raio_km"])
            if ranking and (not categoria or ranking[0]["categoria"] == categoria):
                cards_pergunta.append(_card_tipo(pergunta, ranking, perfil, config_pais))
        cards_pergunta.sort(key=lambda p: p["nota"], reverse=True)

    lugares = _ordenar_lugares(conexao, viagem_id, candidatos, perfil, quantidade, bool(categoria or busca),
                               interesses(conexao))
    # `sorted` é estável: dentro de cada metade, a ordem continua a mesma.
    return sorted(cards_pergunta + lugares, key=lambda c: c["vazio"])[:quantidade]


def _ordenar_lugares(conexao: sqlite3.Connection, viagem_id: int, candidatos: list[dict],
                     perfil: dict[str, float], quantidade: int, filtrado: bool,
                     temas_de_interesse: set[str]) -> list[dict]:
    """Os próximos `quantidade` lugares: nota, variedade de categoria e exploração."""
    if not candidatos:
        return []
    maior = max(math.log1p(c["popularidade"]) for c in candidatos) or 1.0

    def nota_base(card: dict) -> float:
        fama = 0.35 + 0.65 * math.log1p(card["popularidade"]) / maior
        if do_interesse := temas_de_interesse.intersection(card["temas"]):
            minima = FAMA_MINIMA_TEMA if do_interesse - TEMAS_SEM_FAMA_MINIMA else 0.0
            fama = max(fama, minima) * BONUS_TEMA_DE_INTERESSE
        nota = perfil[card["categoria"]] * fama
        if card["imagem"] is None:
            nota *= 0.85
        if card["descricao"] is None:
            nota *= 0.9
        return nota

    recentes = _categorias_recentes(conexao, viagem_id)
    contagem = {c: recentes.count(c) for c in CATEGORIAS}
    anterior = recentes[0] if recentes else None
    escolhidos: list[dict] = []
    ordenados = sorted(candidatos, key=nota_base, reverse=True)
    restantes = [c for c in ordenados if not c["vazio"]]
    vazios = [c for c in ordenados if c["vazio"]]

    while (restantes or vazios) and len(escolhidos) < quantidade:
        if not restantes:
            restantes, vazios = vazios, []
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

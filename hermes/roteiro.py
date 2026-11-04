"""Fase 3: roteiro dia a dia.

Determinístico, sem LLM. Entram os lugares curtidos (inclusive o escolhido de
cada tipo) e os eventos curtidos que acontecem no mês da viagem. Cada item tem
uma duração pelo tipo (`DURACAO_H`: parque temático é o dia inteiro, templo é
uma hora e meia) e a distância da cidade base.

1. Lugares a mais de `LIMITE_BATE_VOLTA_KM` da base viram **bate-voltas**:
   agrupados com os vizinhos (até `RAIO_GRUPO_KM` entre si) num dia só, com o
   tempo de ida e volta descontado. No máximo `FRACAO_BATE_VOLTA` dos dias,
   pelos mais importantes; os outros vão para "não coube".
2. O resto se agrupa por proximidade: cada dia começa pelo item mais
   importante que sobrou e puxa o vizinho mais perto enquanto couber nas
   `HORAS_DIA` (no dia da chegada e no da partida, `HORAS_DIA_CURTO`).
3. O que não coube vai para "não coube", do mais ao menos importante.

Ajustes do usuário ficam em `roteiro_ajuste`: mover um item para outro dia
(fica travado lá) ou tirar do roteiro. O roteiro é refeito a cada consulta,
respeitando os ajustes.
"""

import math
import sqlite3
from urllib.parse import quote

from hermes import banco, edicoes, quando, recomendacao
from hermes.catalogo import distancia_km

DURACAO_H = {
    "parque_tematico": 9, "montanha": 7, "parque_nacional": 7, "evento": 6, "onsen": 4, "zoologico": 4,
    "praia": 4, "lago": 3, "cachoeira": 3, "aquario": 3, "museu": 2.5, "castelo": 2.5, "bairro": 2,
    "sitio_arqueologico": 2, "centro_comercial": 2, "jardim": 1.5, "parque": 1.5, "torre": 1.5, "mercado": 1.5,
    "santuario": 1.5, "templo": 1.5, "arranha_ceu": 1, "igreja": 1, "ponte": 0.5,
}
DURACAO_PADRAO_H = 1.0      # loja, café, fliperama: o que não tem tipo
FRACAO_BATE_VOLTA = 1 / 3    # no máximo um terço dos dias vira bate-volta; o resto fica na cidade
HORAS_DIA = 9
HORAS_DIA_CURTO = 4          # chegada e partida
DIAS_PADRAO = 7
LIMITE_BATE_VOLTA_KM = 50
RAIO_GRUPO_KM = 30
VELOCIDADE_CIDADE_KMH = 25   # trem, metrô e caminhada dentro da cidade
VELOCIDADE_TREM_KMH = 90     # trem até um bate-volta


def _horas_de_deslocamento(km: float, longe: bool = False) -> float:
    return max(0.25, km / (VELOCIDADE_TREM_KMH if longe else VELOCIDADE_CIDADE_KMH))


def _itens(conexao: sqlite3.Connection, viagem_id: int, mes: int | None, regiao: dict) -> list[dict]:
    """Curtidos da viagem com duração, distância da base e importância."""
    curtidos = recomendacao.listar_cards(conexao, viagem_id, reacao="curtir")
    marcados = quando.imperdiveis(conexao, viagem_id)
    gravadas = edicoes.edicoes(conexao, edicoes.ano_da_viagem(conexao, viagem_id))
    itens = []
    for card in curtidos:
        if card["latitude"] is None:
            continue
        evento = card["tipo"] == "evento"
        periodos = None
        if evento:
            edicao = gravadas.get(card["chave"])
            meses = edicoes.meses_da_edicao(edicao) if edicao and edicao.get("inicio") else card["meses"]
            if mes not in meses:
                continue
            periodos = [p for p in edicoes.periodos(edicao) if int(p[0][5:7]) == mes] if edicao and edicao.get("inicio") else None
            if edicao and edicao.get("latitude") is not None:
                card = {**card, "latitude": edicao["latitude"], "longitude": edicao["longitude"]}
        distancia = (distancia_km(regiao["base_lat"], regiao["base_lon"], card["latitude"], card["longitude"])
                     if regiao["base_lat"] is not None else 0.0)
        importancia = (100 if card["chave"] in marcados else 10 if evento else 0) + math.log1p(card["popularidade"])
        itens.append({
            "chave": card["chave"], "nome": card["nome"], "tipo": card["tipo"], "tipo_nome": card["tipo_nome"],
            "categoria_nome": card["categoria_nome"], "imagem": card["imagem"], "latitude": card["latitude"],
            "longitude": card["longitude"], "cidade": card["cidade"], "bairro": card.get("bairro"),
            "distancia_base_km": round(distancia), "horas": DURACAO_H.get(card["tipo"], DURACAO_PADRAO_H),
            "importancia": importancia, "evento_periodos": periodos,
        })
    return itens


def _perto(a: dict, b: dict) -> float:
    return distancia_km(a["latitude"], a["longitude"], b["latitude"], b["longitude"])


def _montar_dia(sementes: list[dict], livres: list[dict], capacidade: float, longe: bool) -> tuple[list[dict], float]:
    """Começa pelas sementes e puxa o vizinho mais perto enquanto couber. Tira dos livres o que usar."""
    dia = list(sementes)
    horas = sum(i["horas"] for i in dia) + sum(_horas_de_deslocamento(_perto(a, b)) for a, b in zip(dia, dia[1:]))
    if longe and dia:
        horas += 2 * _horas_de_deslocamento(dia[0]["distancia_base_km"], longe=True)
    while livres and dia:
        ultimo = dia[-1]
        candidatos = [i for i in livres if not longe or _perto(i, dia[0]) <= RAIO_GRUPO_KM]
        if not candidatos:
            break
        vizinho = min(candidatos, key=lambda i: _perto(ultimo, i))
        extra = vizinho["horas"] + _horas_de_deslocamento(_perto(ultimo, vizinho))
        if horas + extra > capacidade:
            break
        dia.append(vizinho)
        livres.remove(vizinho)
        horas += extra
    return dia, horas


def _link_mapa(itens: list[dict]) -> str | None:
    if not itens:
        return None
    pontos = "/".join(f"{i['latitude']:.5f},{i['longitude']:.5f}" for i in itens)
    return f"https://www.google.com/maps/dir/{quote(pontos, safe='/,.-')}"


def ajustes(conexao: sqlite3.Connection, viagem_id: int) -> dict[str, int]:
    """chave -> dia (0: fora do roteiro)."""
    with banco.trava:
        return {l["chave"]: l["dia"] for l in conexao.execute(
            "SELECT chave, dia FROM roteiro_ajuste WHERE viagem_id = ?", (viagem_id,))}


def montar(conexao: sqlite3.Connection, viagem_id: int, config_pais: dict) -> dict:
    regiao = recomendacao.regiao_da_viagem(conexao, viagem_id)
    with banco.trava:
        viagem = dict(conexao.execute("SELECT dias, mes FROM viagem WHERE id = ?", (viagem_id,)).fetchone())
    numero_dias = viagem["dias"] or DIAS_PADRAO
    mes, mes_escolhido = viagem["mes"], viagem["mes"] is not None
    if mes is None:
        mes = quando.avaliar(conexao, viagem_id, config_pais, normais=lambda *a: {})["recomendados"][0]
    itens = _itens(conexao, viagem_id, mes, regiao)
    marcados_dia = ajustes(conexao, viagem_id)
    removidos = [i for i in itens if marcados_dia.get(i["chave"]) == 0]
    itens = [i for i in itens if marcados_dia.get(i["chave"]) != 0]

    capacidade = {d: HORAS_DIA for d in range(1, numero_dias + 1)}
    if numero_dias > 1:
        capacidade[1] = capacidade[numero_dias] = HORAS_DIA_CURTO
    dias = {d: [] for d in capacidade}
    tipo_dia = {d: "cidade" for d in capacidade}

    # Itens travados pelo usuário entram primeiro, no dia escolhido.
    for item in [i for i in itens if marcados_dia.get(i["chave"], 0) in dias]:
        dias[marcados_dia[item["chave"]]].append({**item, "travado": True})
    livres = sorted([i for i in itens if marcados_dia.get(i["chave"], 0) not in dias],
                    key=lambda i: -i["importancia"])

    # Bate-voltas: dias do meio, a partir do segundo, do mais importante ao menos.
    meio = [d for d in dias if d not in (1, numero_dias)] or list(dias)
    longe = [i for i in livres if i["distancia_base_km"] > LIMITE_BATE_VOLTA_KM]
    vagas = max(1, round(numero_dias * FRACAO_BATE_VOLTA))
    for dia in meio:
        if not longe or dias[dia] or vagas == 0:
            continue
        vagas -= 1
        semente = longe.pop(0)
        livres.remove(semente)
        grupo_livres = [i for i in longe]
        escolhidos, _ = _montar_dia([semente], grupo_livres, capacidade[dia], longe=True)
        for item in escolhidos[1:]:
            longe.remove(item)
            livres.remove(item)
        dias[dia] = escolhidos
        tipo_dia[dia] = "bate-volta"

    # Cidade: cada dia vazio (ou com espaço) puxa os vizinhos do mais importante que sobrou.
    perto = [i for i in livres if i["distancia_base_km"] <= LIMITE_BATE_VOLTA_KM]
    ordem_dias = meio + [d for d in dias if d not in meio]
    for dia in ordem_dias:
        if tipo_dia[dia] == "bate-volta" or not perto:
            continue
        sementes = dias[dia] or [perto.pop(0)]
        escolhidos, _ = _montar_dia(sementes, perto, capacidade[dia], longe=False)
        dias[dia] = escolhidos

    usados = {i["chave"] for lista in dias.values() for i in lista}
    nao_coube = sorted([i for i in itens if i["chave"] not in usados], key=lambda i: -i["importancia"])

    saida_dias = []
    for numero, lista in dias.items():
        horas = sum(i["horas"] for i in lista) + sum(_horas_de_deslocamento(_perto(a, b)) for a, b in zip(lista, lista[1:]))
        if tipo_dia[numero] == "bate-volta" and lista:
            horas += 2 * _horas_de_deslocamento(lista[0]["distancia_base_km"], longe=True)
        lugares = [i["bairro"] or i["cidade"] for i in lista if i["bairro"] or i["cidade"]]
        principal = max(set(lugares), key=lugares.count) if lugares else None
        rotulo = ("Chegada" if numero == 1 and numero_dias > 1 else
                  "Partida" if numero == numero_dias and numero_dias > 1 else
                  f"Bate-volta: {lista[0]['cidade'] or lista[0]['nome']}" if tipo_dia[numero] == "bate-volta" and lista
                  else principal or "Livre")
        saida_dias.append({
            "numero": numero, "tipo": tipo_dia[numero], "titulo": rotulo, "horas": round(horas, 1),
            "capacidade": capacidade[numero], "itens": [_publico(i) for i in lista], "mapa": _link_mapa(lista),
        })

    avisos = [dado["texto"] for chave, dado in config_pais.get("restricoes", {}).items()
              if mes not in dado["meses"] and any(i["chave"] == chave for i in itens)]
    return {
        "dias": saida_dias, "nao_coube": [_publico(i) for i in nao_coube], "removidos": [_publico(i) for i in removidos],
        "mes": mes, "mes_nome": quando.NOMES_MES[mes - 1], "mes_escolhido": mes_escolhido,
        "numero_dias": numero_dias, "cidade": regiao["base_nome"], "avisos": avisos,
    }


def _publico(item: dict) -> dict:
    campos = ("chave", "nome", "tipo", "tipo_nome", "categoria_nome", "imagem", "cidade", "bairro",
              "distancia_base_km", "horas", "evento_periodos", "latitude", "longitude")
    return {**{c: item.get(c) for c in campos}, "travado": item.get("travado", False)}


def ajustar(conexao: sqlite3.Connection, viagem_id: int, chave: str, dia: int | None) -> None:
    """dia > 0: trava o item nesse dia; 0: tira do roteiro; None: volta ao automático."""
    with banco.trava:
        if dia is None:
            conexao.execute("DELETE FROM roteiro_ajuste WHERE viagem_id = ? AND chave = ?", (viagem_id, chave))
        else:
            conexao.execute(
                "INSERT INTO roteiro_ajuste (viagem_id, chave, dia) VALUES (?, ?, ?) "
                "ON CONFLICT(viagem_id, chave) DO UPDATE SET dia = excluded.dia", (viagem_id, chave, dia))
        conexao.commit()

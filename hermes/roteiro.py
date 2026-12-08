"""Fase 3: roteiro dia a dia.

Determinístico, sem LLM. Entram os lugares curtidos (inclusive o escolhido de
cada tipo) e os eventos curtidos que acontecem nas datas da viagem. Cada item tem
uma duração pelo tipo (`DURACAO_H`: parque temático é o dia inteiro, templo é
uma hora e meia) e a distância da base que o atende.

Datas: cada dia tem a sua data. Com a chegada definida (`viagem.inicio`), valem
as datas dela; sem, o roteiro usa uma chegada sugerida (a véspera do primeiro
evento curtido do mês da viagem, ou o dia 10) e avisa que é sugestão.

Bases: a viagem pode ter mais de uma (`viagem_base`). Os dias se dividem entre
elas, na ordem; cada lugar pertence à base que o atende e só entra nos dias
dela. O primeiro dia de cada base seguinte é o do deslocamento, com menos horas.
`sugerir_bases` propõe os dias de cada base pelas horas dos lugares curtidos nela
(mínimo de 2) e a ordem que põe os eventos com data no período em que a viagem está
na base deles; a tela aplica com um clique (o mesmo PATCH de "Destino").

Dentro de cada base:
1. Itens com dia certo entram primeiro: o que o usuário travou e os eventos com
   data oficial (`evento_edicao`), no dia em que acontecem.
2. Lugares a mais de `LIMITE_BATE_VOLTA_KM` da base viram **bate-voltas**:
   agrupados com os vizinhos (até `RAIO_GRUPO_KM` entre si) num dia só, com o
   tempo de ida e volta descontado. No máximo `FRACAO_BATE_VOLTA` dos dias,
   pelos mais importantes; os outros vão para "não coube".
3. O resto se agrupa por proximidade: cada dia começa pelo item mais
   importante que sobrou e puxa o vizinho mais perto enquanto couber nas
   `HORAS_DIA` (no dia da chegada e no da partida, `HORAS_DIA_CURTO`).
4. O que não coube vai para "não coube", do mais ao menos importante.

Dias da semana (`hermes.pratico`): um lugar não entra no dia em que fecha, e o
que só funciona em alguns dias (encontro de carros de sexta e sábado) só entra
neles, quando a viagem tem algum.

Modo da noite (`viagem.noturno`, "Sou da noite"): cada dia, menos o da partida,
ganha um bloco de `HORAS_NOITE` com os lugares da noite (vida noturna, bairros
de bares e o distrito da luz vermelha, mirantes e torres para a vista noturna),
perto de onde o dia termina. Sem o modo, esses lugares entram de dia.

Ajustes do usuário ficam em `roteiro_ajuste`: mover um item para outro dia
(fica travado lá) ou tirar do roteiro. O roteiro é refeito a cada consulta,
respeitando os ajustes.
"""

import itertools
import math
import sqlite3
import unicodedata
from datetime import date, timedelta
from urllib.parse import quote

from hermes import banco, edicoes, pratico, quando, recomendacao
from hermes.catalogo import distancia_km

DURACAO_H = {
    "parque_tematico": 9, "montanha": 7, "parque_nacional": 7, "evento": 6, "onsen": 4, "zoologico": 4,
    "praia": 4, "lago": 3, "cachoeira": 3, "aquario": 3, "museu": 2.5, "castelo": 2.5, "bairro": 2,
    "sitio_arqueologico": 2, "centro_comercial": 2, "jardim": 1.5, "parque": 1.5, "torre": 1.5, "mercado": 1.5,
    "museu_comida": 1.5, "rua_de_comida": 1.5, "rua_comercial": 1.5,
    "santuario": 1.5, "templo": 1.5, "arranha_ceu": 1, "igreja": 1, "ponte": 0.5,
}
DURACAO_PADRAO_H = 1.0      # loja, café, fliperama: o que não tem tipo
FRACAO_BATE_VOLTA = 1 / 3    # no máximo um terço dos dias vira bate-volta; o resto fica na cidade
HORAS_DIA = 9
HORAS_DIA_CURTO = 4          # chegada e partida
DIAS_PADRAO = recomendacao.DIAS_PADRAO
LIMITE_BATE_VOLTA_KM = 50
RAIO_GRUPO_KM = 30
VELOCIDADE_CIDADE_KMH = 25   # trem, metrô e caminhada dentro da cidade
VELOCIDADE_TREM_KMH = 90     # trem até um bate-volta
VELOCIDADE_ENTRE_BASES_KMH = 150   # trem-bala ou avião entre duas bases, de porta a porta
HORAS_EMBARQUE = 1.5         # sair do hotel, estação ou aeroporto, entrar no outro hotel
HORAS_NOITE = 4              # das 20h à meia-noite (ou mais, para quem dorme pouco)
HORA_DA_NOITE = 21           # lugar que fecha antes disso não entra no bloco da noite
TIPOS_NOITE = ("torre", "arranha_ceu")          # a vista à noite vale mais que de dia
PALAVRAS_NOITE = ("bar", "izakaya", "karaok", "yokocho", "club", "pub", "night")
DIAS_SEMANA = ["segunda", "terça", "quarta", "quinta", "sexta", "sábado", "domingo"]
PLURAL_SEMANA = ["às segundas", "às terças", "às quartas", "às quintas", "às sextas", "aos sábados", "aos domingos"]
FOLGA_AVISO_DIAS = 10        # evento que passa a até tantos dias das datas da viagem vira aviso
MINIMO_DIAS_BASE = 2         # nenhuma base sugerida com menos de 2 dias (o dia da troca come metade)
MAXIMO_BASES_ORDEM = 6       # acima disso, testar todas as ordens fica caro: só os dias são sugeridos
HORA_INICIO_DIA = 9.0        # o dia sai do hotel às 9h
HORA_INICIO_NOITE = 20.0
MAXIMO_PERMUTAR = 7          # até tantos lugares no dia, testa todas as ordens; acima, 2-opt
PESO_FORA_DO_HORARIO = 10    # horas de penalidade por lugar que a ordem deixa fora do horário
MINUTOS_BASE_NOVA = 120      # acima de 2 h de trem por trecho, o bate-volta vira aviso de base nova
HORAS_SEM_VOO_DEPOIS_MERGULHO = 24   # DAN/PADI: 18 a 24 h entre o último mergulho e o voo
TIPOS_ALTITUDE = ("montanha",)
PALAVRAS_ALTITUDE = ("fuji", "hakone", "nikko", "kusatsu", "takayama", "kamikochi")
PALAVRAS_ESCOLA_MERGULHO = ("escola", "school", "dive center", "diving center", "centro de mergulho", "padi", "ssi")


def _sem_acento(texto: str) -> str:
    return unicodedata.normalize("NFKD", texto or "").encode("ascii", "ignore").decode().lower()


def _data_curta(iso: str) -> str:
    return f"{iso[8:10]}/{iso[5:7]}"


def eh_noturno(card: dict, config_pais: dict) -> bool:
    """Lugar que rende mais à noite: tema de vida noturna, torre ou arranha-céu (vista), bar ou
    karaokê pelo nome, ou um dos lugares da noite do país (`lugares_noturnos`: Kabukichō, Golden Gai)."""
    if "vida_noturna" in (card.get("temas") or []) or card.get("tipo") in TIPOS_NOITE:
        return True
    nome = _sem_acento(card.get("nome", ""))
    palavras = nome.replace("-", " ").split()
    if any(p in palavras or (len(p) > 4 and p in nome) for p in PALAVRAS_NOITE):
        return True
    return any(_sem_acento(lugar) in nome for lugar in config_pais.get("lugares_noturnos", []))


def _fecha_cedo(horario: str | None) -> bool:
    """O lugar fecha antes do bloco da noite ("10:00-20:00"). Quem fecha de madrugada ("18:00-02:00") não."""
    if not horario:
        return False
    abre, fecha = (int(parte.split(":")[0]) for parte in horario.split("-"))
    return abre < fecha < HORA_DA_NOITE


def _horas_de_deslocamento(km: float, longe: bool = False) -> float:
    return max(0.25, km / (VELOCIDADE_TREM_KMH if longe else VELOCIDADE_CIDADE_KMH))


def minutos_de_trem(config_pais: dict, de: str | None, para: str | None) -> int | None:
    """Minutos de trem por trecho entre duas cidades, pela tabela do país (`trens`: [cidade, cidade,
    minutos], nos dois sentidos). None quando a tabela não tem o par."""
    a, b = _sem_acento(de or ""), _sem_acento(para or "")
    if not a or not b or a == b:
        return None
    return next((minutos for x, y, minutos in config_pais.get("trens", [])
                 if {_sem_acento(x), _sem_acento(y)} == {a, b}), None)


def _ida_bate_volta(item: dict) -> float:
    """Horas de um trecho até o bate-volta: o trem da tabela, se tem; senão, a distância a 90 km/h."""
    if item.get("trem_min"):
        return item["trem_min"] / 60
    return _horas_de_deslocamento(item["distancia_base_km"], longe=True)


def _janela(horario: str | None) -> tuple[float, float] | None:
    """"10:00-17:30" -> (10.0, 17.5); quem fecha de madrugada ("18:00-02:00") passa de 24."""
    try:
        abre, fecha = (int(p.strip()[:2]) + int(p.strip()[3:5]) / 60 for p in horario.split("-"))
    except (AttributeError, ValueError):
        return None
    return abre, fecha + 24 if fecha <= abre else fecha


def _agenda(ordem: list[dict], inicio_h: float) -> tuple[list[float], float, list[dict]]:
    """Horas de chegada a cada lugar nessa ordem, o custo (deslocamento, espera pela abertura e
    penalidade) e os lugares que ficam fora do horário de visita."""
    hora, custo, chegadas, fora = inicio_h, 0.0, [], []
    for anterior, item in zip([None] + ordem, ordem):
        if anterior:
            ida = _horas_de_deslocamento(_perto(anterior, item))
            hora, custo = hora + ida, custo + ida
        janela = _janela(item.get("horario"))
        if janela and hora < janela[0]:
            custo += janela[0] - hora
            hora = janela[0]
        chegadas.append(hora)
        if janela and hora + min(item["horas"], janela[1] - janela[0]) > janela[1] + 0.01:
            fora.append(item)
        hora += item["horas"]
    return chegadas, custo + PESO_FORA_DO_HORARIO * len(fora), fora


def ordenar_dia(lista: list[dict], inicio_h: float) -> tuple[list[dict], list[float], list[dict]]:
    """A ordem de visita do dia que respeita o horário de cada lugar e anda menos: todas as ordens
    até `MAXIMO_PERMUTAR` lugares, 2-opt acima disso. Devolve (ordem, chegadas, fora do horário)."""
    if len(lista) < 2:
        chegadas, _, fora = _agenda(lista, inicio_h)
        return list(lista), chegadas, fora
    if len(lista) <= MAXIMO_PERMUTAR:
        melhor = min(itertools.permutations(lista), key=lambda o: _agenda(list(o), inicio_h)[1])
        ordem = list(melhor)
    else:
        ordem, custo, melhorou = list(lista), _agenda(lista, inicio_h)[1], True
        while melhorou:
            melhorou = False
            for i in range(len(ordem) - 1):
                for j in range(i + 1, len(ordem)):
                    nova = ordem[:i] + ordem[i:j + 1][::-1] + ordem[j + 1:]
                    custo_novo = _agenda(nova, inicio_h)[1]
                    if custo_novo < custo - 1e-9:
                        ordem, custo, melhorou = nova, custo_novo, True
    chegadas, _, fora = _agenda(ordem, inicio_h)
    return ordem, chegadas, fora


def _hora_texto(hora: float) -> str:
    minutos = round(hora * 60) % (24 * 60)
    return f"{minutos // 60:02d}:{minutos % 60:02d}"


def _altitude(item: dict) -> bool:
    nome = _sem_acento(item.get("nome", ""))
    return item.get("tipo") in TIPOS_ALTITUDE or any(p in nome for p in PALAVRAS_ALTITUDE)


def _eventos_com_data(conexao: sqlite3.Connection, viagem_id: int) -> list[tuple[dict, list[tuple[str, str]]]]:
    """Eventos curtidos com edição datada: (card, períodos)."""
    gravadas = edicoes.edicoes(conexao, edicoes.ano_da_viagem(conexao, viagem_id))
    resultado = []
    for card in recomendacao.listar_cards(conexao, viagem_id, reacao="curtir"):
        edicao = gravadas.get(card["chave"]) if card["tipo"] == "evento" else None
        if edicao and edicao.get("inicio"):
            resultado.append((card, edicoes.periodos(edicao)))
    return resultado


def inicio_sugerido(conexao: sqlite3.Connection, viagem_id: int, mes: int) -> date:
    """Chegada sugerida: a véspera do primeiro evento curtido do mês, ou o dia 10."""
    ano = edicoes.ano_da_viagem(conexao, viagem_id)
    inicios = sorted(p[0] for _, periodos in _eventos_com_data(conexao, viagem_id)
                     for p in periodos if int(p[0][5:7]) == mes)
    if inicios:
        return date.fromisoformat(inicios[0]) - timedelta(days=1)
    return date(ano, mes, 10)


def _itens(conexao: sqlite3.Connection, viagem_id: int, regiao: dict, config_pais: dict,
           inicio: date, fim: date) -> tuple[list[dict], list[str]]:
    """Curtidos da viagem com duração, base, distância e importância; e os avisos de eventos
    que passam perto das datas da viagem, mas fora delas."""
    curtidos = recomendacao.listar_cards(conexao, viagem_id, reacao="curtir")
    marcados = quando.imperdiveis(conexao, viagem_id)
    gravadas = edicoes.edicoes(conexao, edicoes.ano_da_viagem(conexao, viagem_id))
    praticos = pratico.todos(conexao)
    meses_da_viagem = {inicio.month, fim.month}
    itens, quase = [], []
    for card in curtidos:
        if card["latitude"] is None:
            continue
        evento = card["tipo"] == "evento"
        periodos = None
        distancia, base = card["distancia_km"], card["base"]
        if evento:
            edicao = gravadas.get(card["chave"])
            if edicao and edicao.get("inicio"):
                todos = edicoes.periodos(edicao)
                periodos = [p for p in todos if p[0] <= fim.isoformat() and p[1] >= inicio.isoformat()]
                if not periodos:
                    for comeco, termino in todos:
                        folga = min(abs((date.fromisoformat(comeco) - fim).days),
                                    abs((inicio - date.fromisoformat(termino)).days))
                        if folga <= FOLGA_AVISO_DIAS:
                            datas = _data_curta(comeco) if comeco == termino else f"{_data_curta(comeco)} a {_data_curta(termino)}"
                            quase.append(f"{card['nome']} ({datas}) fica a {folga} "
                                         f"{'dia' if folga == 1 else 'dias'} das datas da viagem: mude a chegada para pegar.")
                    continue
                if edicao.get("latitude") is not None:
                    card = {**card, "latitude": edicao["latitude"], "longitude": edicao["longitude"]}
                    distancia, base = recomendacao.base_mais_perto(regiao, card["latitude"], card["longitude"])
            elif not meses_da_viagem & set(card["meses"]):
                continue
        sabido = praticos.get(card["chave"], {})
        # Dias da semana que o país já sabe (`melhores_dias`: os encontros do Daikoku são de sexta e
        # sábado), quando a pesquisa não trouxe.
        nome = _sem_acento(card["nome"])
        dias_do_pais = next((dias for lugar, dias in (config_pais or {}).get("melhores_dias", {}).items()
                             if _sem_acento(lugar) in nome), [])
        importancia = (100 if card["chave"] in marcados else 10 if evento else 0) + math.log1p(card["popularidade"])
        itens.append({
            "chave": card["chave"], "nome": card["nome"], "tipo": card["tipo"], "tipo_nome": card["tipo_nome"],
            "categoria_nome": card["categoria_nome"], "imagem": card["imagem"], "latitude": card["latitude"],
            "longitude": card["longitude"], "cidade": card["cidade"], "bairro": card.get("bairro"),
            "base": base, "distancia_base_km": distancia or 0,
            "horas": DURACAO_H.get(card["tipo"], DURACAO_PADRAO_H),
            "importancia": importancia, "evento_periodos": periodos,
            "noturno": not evento and eh_noturno(card, config_pais or {}) and not _fecha_cedo(sabido.get("horario")),
            # Evento com data não depende do dia da semana: vale a data.
            "fecha": [] if periodos else sabido.get("fecha", []),
            "melhor": [] if periodos else sabido.get("melhor") or dias_do_pais,
            "horario": sabido.get("horario"), "reserva": sabido.get("reserva", False),
            "antecedencia_dias": sabido.get("antecedencia_dias"), "reserva_como": sabido.get("como"),
            "reserva_url": sabido.get("fonte_url"),
            "mergulho": "mergulho" in (card.get("temas") or []),
        })
    return itens, quase


def _perto(a: dict, b: dict) -> float:
    return distancia_km(a["latitude"], a["longitude"], b["latitude"], b["longitude"])


def _montar_dia(sementes: list[dict], livres: list[dict], capacidade: float, longe: bool,
                numero: int) -> tuple[list[dict], float]:
    """Começa pelas sementes e puxa o vizinho mais perto que pode ir no dia `numero`, enquanto
    couber. Tira dos livres o que usar."""
    dia = list(sementes)
    horas = sum(i["horas"] for i in dia) + sum(_horas_de_deslocamento(_perto(a, b)) for a, b in zip(dia, dia[1:]))
    if longe and dia:
        horas += 2 * _ida_bate_volta(dia[0])
    while livres and dia:
        ultimo = dia[-1]
        candidatos = [i for i in livres if numero in i["dias_ok"] and (not longe or _perto(i, dia[0]) <= RAIO_GRUPO_KM)]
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
        viagem = dict(conexao.execute("SELECT dias, mes, noturno, inicio FROM viagem WHERE id = ?",
                                      (viagem_id,)).fetchone())
    numero_dias = viagem["dias"] or DIAS_PADRAO
    datas_definidas = viagem["inicio"] is not None
    if datas_definidas:
        inicio = date.fromisoformat(viagem["inicio"])
        mes, mes_escolhido = inicio.month, True
    else:
        mes, mes_escolhido = viagem["mes"], viagem["mes"] is not None
        if mes is None:
            mes = quando.avaliar(conexao, viagem_id, config_pais, normais=lambda *a: {})["recomendados"][0]
        inicio = inicio_sugerido(conexao, viagem_id, mes)
    fim = inicio + timedelta(days=numero_dias - 1)
    numeros = list(range(1, numero_dias + 1))
    data_do_dia = {d: inicio + timedelta(days=d - 1) for d in numeros}

    # Bases: os dias de cada uma, na ordem. Sem base (país todo), tudo é a "base 0".
    bases = regiao["bases"]
    base_do_dia, dia = {}, 1
    for indice, base in enumerate(bases):
        for _ in range(base["dias"]):
            if dia <= numero_dias:
                base_do_dia[dia] = indice
                dia += 1
    for resto in range(dia, numero_dias + 1):
        base_do_dia[resto] = max(len(bases) - 1, 0)
    troca = {d for d in numeros if d > 1 and base_do_dia[d] != base_do_dia[d - 1]}

    capacidade = {d: HORAS_DIA for d in numeros}
    for d in troca:
        de, para = bases[base_do_dia[d - 1]], bases[base_do_dia[d]]
        trem = minutos_de_trem(config_pais, de["nome"], para["nome"])
        viagem_h = (trem / 60 if trem else
                    distancia_km(de["lat"], de["lon"], para["lat"], para["lon"]) / VELOCIDADE_ENTRE_BASES_KMH) + HORAS_EMBARQUE
        capacidade[d] = max(HORAS_DIA_CURTO, round((HORAS_DIA - viagem_h) * 2) / 2)
    if numero_dias > 1:
        capacidade[1] = capacidade[numero_dias] = HORAS_DIA_CURTO

    itens, avisos = _itens(conexao, viagem_id, regiao, config_pais, inicio, fim)
    noturno = bool(viagem["noturno"])
    marcados_dia = ajustes(conexao, viagem_id)
    removidos = [i for i in itens if marcados_dia.get(i["chave"]) == 0]
    itens = [i for i in itens if marcados_dia.get(i["chave"]) != 0]

    # Dias em que cada item pode entrar: os da base dele, menos os dias da semana em que fecha.
    # Se ele só funciona em alguns dias da semana e a viagem tem algum, só nesses.
    for item in itens:
        da_base = [d for d in numeros if base_do_dia[d] == item["base"]]
        abertos = [d for d in da_base if data_do_dia[d].weekday() not in item["fecha"]]
        bons = [d for d in abertos if data_do_dia[d].weekday() in item["melhor"]]
        if item["melhor"] and not bons and da_base:
            avisos.append(f"{item['nome']} funciona {quando.juntar([PLURAL_SEMANA[d] for d in item['melhor']])}, "
                          f"e a viagem não passa por {bases[item['base']]['nome'] if bases else 'lá'} nesses dias.")
        item["dias_ok"] = set(bons or abertos)
        # Mergulho: nada de voo nas 24 h seguintes. O último dia de mergulho fica antes da véspera da partida.
        if item["mergulho"] and numero_dias > 1:
            item["dias_ok"] = {d for d in item["dias_ok"]
                               if d <= numero_dias - 1 - math.ceil(HORAS_SEM_VOO_DEPOIS_MERGULHO / 24)}
        # Trem até o bate-volta pela tabela do país; longe demais para ir e voltar no dia vira aviso.
        if item["distancia_base_km"] > LIMITE_BATE_VOLTA_KM:
            base_nome = bases[item["base"]]["nome"] if bases else regiao.get("base_nome")
            # A cidade do card às vezes é a província ("Kusatsu Onsen", em "Nagano"): vale também a
            # cidade da tabela que aparece no nome.
            no_nome = next((c for par in config_pais.get("trens", []) for c in par[:2]
                            if _sem_acento(c) in _sem_acento(item["nome"])), None)
            pela_cidade = minutos_de_trem(config_pais, base_nome, item["cidade"])
            item["trem_min"] = pela_cidade or minutos_de_trem(config_pais, base_nome, no_nome)
            if item["trem_min"] and item["trem_min"] > MINUTOS_BASE_NOVA:
                onde = item["cidade"] if pela_cidade else no_nome
                avisos.append(f"{item['nome']} fica a {item['trem_min'] // 60}h{item['trem_min'] % 60:02d} de trem de "
                              f"{base_nome} por trecho: vale dormir em {onde} (nova base em \"Destino\").")

    for indice, base in enumerate(bases[1:], start=1):
        if not any(i["base"] == indice for i in itens):
            avisos.append(f"Nenhum lugar curtido perto de {base['nome']} ainda: volte a \"Descobrir\", que agora "
                          f"mostra os lugares de lá.")

    dias = {d: [] for d in numeros}
    tipo_dia = {d: "cidade" for d in numeros}

    # Dia certo: o que o usuário travou e os eventos com data oficial, no dia em que acontecem.
    sem_dia = set()
    for item in sorted(itens, key=lambda i: -i["importancia"]):
        ajuste = marcados_dia.get(item["chave"], 0)
        if ajuste in dias:
            dias[ajuste].append({**item, "travado": True})
            if data_do_dia[ajuste].weekday() in item["fecha"]:
                avisos.append(f"{item['nome']} costuma fechar {PLURAL_SEMANA[data_do_dia[ajuste].weekday()]}, e o dia "
                              f"{ajuste} é {DIAS_SEMANA[data_do_dia[ajuste].weekday()]}.")
        elif item["evento_periodos"]:
            possiveis = [d for d in numeros
                         if any(p[0] <= data_do_dia[d].isoformat() <= p[1] for p in item["evento_periodos"])]
            na_base = [d for d in possiveis if base_do_dia[d] == item["base"]]
            if not na_base:
                onde = bases[base_do_dia[possiveis[0]]]["nome"]
                avisos.append(f"{item['nome']} é no dia {_data_curta(data_do_dia[possiveis[0]].isoformat())}, perto de "
                              f"{bases[item['base']]['nome']}, mas nesse dia a viagem está em {onde}: troque a ordem "
                              f"ou os dias das bases.")
                sem_dia.add(item["chave"])
                continue
            # Entre os dias do evento: um em que ele cabe, de preferência no fim de semana (em feira de
            # vários dias, os primeiros costumam ser só para o setor) e o menos cheio (dois eventos
            # no mesmo fim de semana se dividem).
            carga = {d: sum(i["horas"] for i in dias[d]) for d in na_base}
            escolhido = min(na_base, key=lambda d: (carga[d] + item["horas"] > capacidade[d],
                                                    data_do_dia[d].weekday() < 5, carga[d], d))
            dias[escolhido].append({**item, "data_fixa": True})
    for d in numeros:
        if any(i["distancia_base_km"] > LIMITE_BATE_VOLTA_KM for i in dias[d]):
            tipo_dia[d] = "bate-volta"
    colocados = {i["chave"] for lista in dias.values() for i in lista}

    noites = {d: [] for d in numeros}
    for indice in sorted(set(base_do_dia.values())):
        do_trecho = [d for d in numeros if base_do_dia[d] == indice]
        livres = sorted([i for i in itens if i["base"] == indice and i["chave"] not in colocados
                         and i["chave"] not in sem_dia], key=lambda i: -i["importancia"])
        # No modo da noite, os lugares da noite saem do dia e esperam o bloco da noite.
        noite_livres = [i for i in livres if noturno and i["noturno"] and i["distancia_base_km"] <= LIMITE_BATE_VOLTA_KM]
        livres = [i for i in livres if i not in noite_livres]

        # Bate-voltas: dias do meio do trecho, do mais importante ao menos.
        meio = [d for d in do_trecho if d not in (1, numero_dias) and d not in troca] or do_trecho
        longe = [i for i in livres if i["distancia_base_km"] > LIMITE_BATE_VOLTA_KM]
        vagas = max(1, round(len(do_trecho) * FRACAO_BATE_VOLTA))
        for d in meio:
            if tipo_dia[d] == "bate-volta":         # já tem um evento longe: puxa os vizinhos dele
                antes = list(longe)
                dias[d], _ = _montar_dia(dias[d], longe, capacidade[d], longe=True, numero=d)
                livres = [i for i in livres if i in longe or i not in antes]
                vagas -= 1
                continue
            semente = next((i for i in longe if d in i["dias_ok"]), None)
            if semente is None or dias[d] or vagas <= 0:
                continue
            vagas -= 1
            longe.remove(semente)
            livres.remove(semente)
            antes = list(longe)
            dias[d], _ = _montar_dia([semente], longe, capacidade[d], longe=True, numero=d)
            livres = [i for i in livres if i in longe or i not in antes]
            tipo_dia[d] = "bate-volta"

        # Cidade: cada dia vazio (ou com espaço) puxa os vizinhos do mais importante que sobrou.
        perto = [i for i in livres if i["distancia_base_km"] <= LIMITE_BATE_VOLTA_KM]
        for d in meio + [d for d in do_trecho if d not in meio]:
            if tipo_dia[d] == "bate-volta" or not perto:
                continue
            sementes = dias[d]
            if not sementes:
                # Começa pelo mais importante que cabe no dia: o Disney (dia inteiro) não vai para a chegada.
                cabe = next((i for i in perto if i["horas"] <= capacidade[d] and d in i["dias_ok"]), None)
                if cabe is None:
                    continue
                perto.remove(cabe)
                sementes = [cabe]
            dias[d], _ = _montar_dia(sementes, perto, capacidade[d], longe=False, numero=d)

        # Noite: a partir do lugar onde o dia termina (ou da base), puxa o lugar da noite mais perto.
        for d in [d for d in do_trecho if d != numero_dias or numero_dias == 1]:
            da_noite = [i for i in noite_livres if d in i["dias_ok"]]
            if not da_noite:
                continue
            referencia = dias[d][-1] if dias[d] and tipo_dia[d] == "cidade" else None
            semente = min(da_noite, key=lambda i: _perto(referencia, i)) if referencia else da_noite[0]
            noite_livres.remove(semente)
            noites[d], _ = _montar_dia([semente], noite_livres, HORAS_NOITE, longe=False, numero=d)

    usados = {i["chave"] for lista in list(dias.values()) + list(noites.values()) for i in lista}
    nao_coube = sorted([i for i in itens if i["chave"] not in usados], key=lambda i: -i["importancia"])

    saida_dias = []
    for numero, lista in dias.items():
        # Ordem de visita pelo horário de cada lugar, a partir da hora em que o dia começa: a chegada e
        # o dia da troca começam mais tarde; o bate-volta, depois do trem.
        ida = _ida_bate_volta(lista[0]) if tipo_dia[numero] == "bate-volta" and lista else 0
        comeca = HORA_INICIO_DIA + ida + (HORAS_DIA - capacidade[numero] if numero == 1 or numero in troca else 0)
        lista, chegadas, fora = ordenar_dia(lista, comeca)
        lista = [{**i, "hora": _hora_texto(h)} for i, h in zip(lista, chegadas)]
        avisos += [f"{i['nome']} abre {i['horario']}: no dia {numero} não coube no horário de visita; troque de dia "
                   f"ou tire outro lugar." for i in fora]
        noite, chegadas_noite, fora_noite = ordenar_dia(noites[numero], HORA_INICIO_NOITE)
        noites[numero] = [{**i, "hora": _hora_texto(h)} for i, h in zip(noite, chegadas_noite)]
        avisos += [f"{i['nome']} abre {i['horario']}: não coube no bloco da noite do dia {numero}." for i in fora_noite]
        horas = sum(i["horas"] for i in lista) + sum(_horas_de_deslocamento(_perto(a, b)) for a, b in zip(lista, lista[1:]))
        horas += 2 * ida
        lugares = [i["bairro"] or i["cidade"] for i in lista if i["bairro"] or i["cidade"]]
        principal = max(set(lugares), key=lugares.count) if lugares else None
        rotulo = ("Chegada" if numero == 1 and numero_dias > 1 else
                  "Partida" if numero == numero_dias and numero_dias > 1 else
                  f"{bases[base_do_dia[numero - 1]]['nome']} → {bases[base_do_dia[numero]]['nome']}" if numero in troca else
                  f"Bate-volta: {lista[0]['cidade'] or lista[0]['nome']}" if tipo_dia[numero] == "bate-volta" and lista
                  else principal or "Livre")
        noite = noites[numero]
        horas_noite = sum(i["horas"] for i in noite) + sum(_horas_de_deslocamento(_perto(a, b))
                                                           for a, b in zip(noite, noite[1:]))
        saida_dias.append({
            "numero": numero, "tipo": "troca" if numero in troca else tipo_dia[numero], "titulo": rotulo,
            "data": data_do_dia[numero].isoformat(), "semana": DIAS_SEMANA[data_do_dia[numero].weekday()],
            "base": bases[base_do_dia[numero]]["nome"] if len(bases) > 1 else None,
            "base_indice": base_do_dia[numero],
            "horas": round(horas, 1), "capacidade": capacidade[numero], "itens": [_publico(i) for i in lista],
            "mapa": _link_mapa(lista + noite),
            "noite": [_publico(i) for i in noite], "horas_noite": round(horas_noite, 1),
        })

    # Mergulho: nada de altitude (Fuji, Hakone) logo depois, e o curso de certificação ocupa dias.
    dias_mergulho = {d for d, lista in dias.items() if any(i["mergulho"] for i in lista)}
    for d in sorted(dias_mergulho):
        avisos += [f"{i['nome']} (dia {d + 1}) fica em altitude logo depois do mergulho do dia {d}: espere 24 h "
                   f"antes de subir." for i in dias.get(d + 1, []) if _altitude(i)]
    if any(i["mergulho"] and any(p in _sem_acento(i["nome"]) for p in PALAVRAS_ESCOLA_MERGULHO) for i in itens):
        avisos.append("O curso de certificação de mergulho (Open Water) ocupa 3 a 4 dias; a teoria pode ser feita "
                      "online antes da viagem (eLearning da PADI ou SSI), e aí sobram 2 a 3 dias de mar.")
    if len(bases) > 1 and config_pais.get("dica_troca_base"):
        avisos.append(config_pais["dica_troca_base"])
    avisos += [dado["texto"] for chave, dado in config_pais.get("restricoes", {}).items()
               if mes not in dado["meses"] and any(i["chave"] == chave for i in itens)]
    # Feriado curto que cai nos dias da viagem (Golden Week, Obon, Carnaval), pelo dia exato.
    avisos += [f"Nas datas da viagem: {achado['temporada']['texto']}"
               for achado in quando.temporadas_na_viagem(
                   [t for t in config_pais.get("temporadas", []) if t.get("datas")], inicio, numero_dias)
               if achado["pega"] and achado["temporada"]["efeito"] < 0]
    # Lugares da noite descartados na região: o modo da noite oferece trazer de volta.
    descartados = []
    if noturno:
        descartados = [_publico({**c, "horas": DURACAO_H.get(c["tipo"], DURACAO_PADRAO_H),
                                 "distancia_base_km": c["distancia_km"] or 0, "evento_periodos": None})
                       for c in recomendacao.listar_cards(conexao, viagem_id, reacao="descartar")
                       if c["tipo"] != "evento" and eh_noturno(c, config_pais) and recomendacao.na_regiao(c, regiao)]
    primeiro = {i: min(d for d in numeros if base_do_dia[d] == i) for i in set(base_do_dia.values())}
    return {
        "noturno": noturno, "horas_noite": HORAS_NOITE, "noite_descartados": descartados,
        "dias": saida_dias, "nao_coube": [_publico(i) for i in nao_coube], "removidos": [_publico(i) for i in removidos],
        "mes": mes, "mes_nome": quando.NOMES_MES[mes - 1], "mes_escolhido": mes_escolhido,
        "inicio": inicio.isoformat(), "fim": fim.isoformat(), "datas_definidas": datas_definidas,
        "numero_dias": numero_dias,
        "cidade": quando.juntar([b["nome"] for b in bases]) if bases else None,
        "bases": [{"nome": b["nome"], "dias": sum(1 for d in numeros if base_do_dia[d] == i),
                   "primeiro_dia": primeiro.get(i)} for i, b in enumerate(bases)] if len(bases) > 1 else [],
        "avisos": list(dict.fromkeys(avisos)),
        "sugestao_bases": sugerir_bases(bases, itens, inicio, numero_dias),
        "praticos_pendentes": len(pratico.pendentes(conexao, viagem_id)),
    }


def _dias_por_peso(pesos: list[float], total: int) -> list[int] | None:
    """Divide `total` dias entre as bases pelo peso de cada uma (maiores restos), com no mínimo
    `MINIMO_DIAS_BASE` em cada (1 se a viagem não comporta). None sem peso nenhum."""
    if not sum(pesos):
        return None
    minimo = MINIMO_DIAS_BASE if total >= MINIMO_DIAS_BASE * len(pesos) else 1
    livres = total - minimo * len(pesos)
    if livres < 0:
        return None
    cotas = [livres * p / sum(pesos) for p in pesos]
    dias = [minimo + int(c) for c in cotas]
    for indice in sorted(range(len(pesos)), key=lambda i: -(cotas[i] - int(cotas[i])))[:total - sum(dias)]:
        dias[indice] += 1
    return dias


def sugerir_bases(bases: list[dict], itens: list[dict], inicio: date, numero_dias: int) -> dict | None:
    """Noites e ordem sugeridas para as bases, ou None se já estão assim (ou se não há o que sugerir).

    Dias: proporcionais às horas dos lugares curtidos de cada base (o evento imperdível conta em
    dobro), no mínimo 2 por base. Ordem: a que põe mais eventos com data no período em que a
    viagem está na base deles; empate fica com a ordem atual, a menos mexida."""
    if len(bases) < 2 or len(bases) > MAXIMO_BASES_ORDEM:
        return None
    pesos = [sum(i["horas"] * (2 if i["importancia"] >= 100 else 1) for i in itens if i["base"] == indice)
             for indice in range(len(bases))]
    dias = _dias_por_peso(pesos, numero_dias) or [b["dias"] for b in bases]
    datados = [i for i in itens if i["evento_periodos"]]

    def eventos_na_base(ordem: tuple[int, ...]) -> list[dict]:
        acertos, dia = [], inicio
        for indice in ordem:
            fim = dia + timedelta(days=dias[indice] - 1)
            acertos += [i for i in datados if i["base"] == indice
                        and any(p[0] <= fim.isoformat() and p[1] >= dia.isoformat() for p in i["evento_periodos"])]
            dia = fim + timedelta(days=1)
        return acertos

    atual = tuple(range(len(bases)))
    melhor = min(itertools.permutations(atual),
                 key=lambda ordem: (-len(eventos_na_base(ordem)), sum(a != b for a, b in zip(ordem, atual))))
    if list(melhor) == list(atual) and dias == [b["dias"] for b in bases]:
        return None
    partes = []
    if dias != [b["dias"] for b in bases]:
        partes.append("os dias seguem os lugares curtidos em cada cidade")
    if list(melhor) != list(atual):
        nomes = quando.juntar([f"{i['nome']} ({_data_curta(i['evento_periodos'][0][0])})" for i in eventos_na_base(melhor)])
        partes.append(f"a ordem pega {nomes} na cidade certa")
    motivo = quando.juntar(partes)
    return {"bases": [{"indice": i, "nome": bases[i]["nome"], "cidade": bases[i]["cidade"],
                       "raio_km": bases[i]["raio_km"], "dias": dias[i]} for i in melhor],
            "motivo": motivo[0].upper() + motivo[1:] + "."}


def _publico(item: dict) -> dict:
    campos = ("chave", "nome", "tipo", "tipo_nome", "categoria_nome", "imagem", "cidade", "bairro",
              "distancia_base_km", "horas", "evento_periodos", "latitude", "longitude", "horario",
              "antecedencia_dias", "reserva_como", "reserva_url", "hora")
    return {**{c: item.get(c) for c in campos}, "travado": item.get("travado", False),
            "data_fixa": item.get("data_fixa", False), "reserva": bool(item.get("reserva")),
            "fecha": item.get("fecha") or [], "melhor": item.get("melhor") or []}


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

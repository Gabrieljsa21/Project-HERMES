"""Fase 2: quando ir. Avalia os 12 meses para a viagem e aponta os conflitos.

Determinístico, sem LLM. Cada mês soma:
- os eventos curtidos (+3) e marcados como talvez (+1) que acontecem nele;
- as temporadas do país (`temporadas` em `config/paises.json`: florada,
  feriados lotados, chuvas, tufões), com efeito +1 ou -1. Temporada que pega
  só uns dias do mês (`meses_parciais`: Golden Week em abril, ano-novo em
  dezembro) não muda a nota e aparece como "pode pegar";
- o clima de cada base (`hermes.clima`): calor forte, frio ou mês chuvoso
  em qualquer uma delas (com mais de uma base, o aviso diz em qual)
  tiram 1 ponto cada. A chuva não conta de novo num mês em que uma temporada
  já a explica (`cobre: "chuva"`, como a estação das chuvas).

Os conflitos são o que não dá para ter na mesma viagem: eventos curtidos em
meses diferentes, um evento num mês ruim (Comiket de agosto em plena época de
tufões) e lugares curtidos que só funcionam em certos meses (a subida do
Monte Fuji, em `restricoes`).
"""

import sqlite3
from datetime import date, timedelta

from hermes import banco, clima, edicoes, recomendacao
from hermes.catalogo import distancia_km

NOMES_MES = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro",
             "outubro", "novembro", "dezembro"]
PESO_EVENTO = {"curtir": 3, "talvez": 1}
PESO_IMPERDIVEL = 8      # evento marcado como imperdível manda na escolha do mês
CALOR_FORTE = 30.0      # máxima média do mês, °C
FRIO = 3.0              # mínima média do mês, °C
CHUVA_FORTE_MM = 180    # chuva do mês; o número de dias com chuva da reanálise conta garoa demais
RECOMENDADOS = 3


def pascoa(ano: int) -> date:
    """Domingo de Páscoa (algoritmo anônimo gregoriano), base do Carnaval."""
    a, b, c = ano % 19, ano // 100, ano % 100
    d, e = b // 4, b % 4
    g = (8 * b + 13) // 25
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 19 * l) // 433
    mes = (h + l - 7 * m + 90) // 25
    return date(ano, mes, (h + l - 7 * m + 33 * mes + 19) % 32)


def periodos_da_temporada(temporada: dict, ano: int) -> list[tuple[date, date]]:
    """Os dias exatos de uma temporada curta (`datas` na config) no ano e no anterior (o
    ano-novo de 29/12 a 03/01 começa no ano anterior). O Carnaval vai do sábado à quarta de
    cinzas, pela Páscoa. Sem `datas`, nenhum."""
    datas = temporada.get("datas")
    if not datas:
        return []
    periodos = []
    for referencia in (ano - 1, ano):
        if datas == "carnaval":
            domingo = pascoa(referencia)
            periodos.append((domingo - timedelta(days=50), domingo - timedelta(days=46)))
            continue
        inicio = date(referencia, int(datas["inicio"][:2]), int(datas["inicio"][3:]))
        fim = date(referencia, int(datas["fim"][:2]), int(datas["fim"][3:]))
        periodos.append((inicio, fim if fim >= inicio else fim.replace(year=referencia + 1)))
    return periodos


def temporadas_na_viagem(temporadas: list[dict], chegada: date, dias: int) -> list[dict]:
    """As temporadas com dia exato que a viagem pega (rótulo, efeito, período e texto) e as que
    ela evita, no mês dela (`pega` falso)."""
    partida = chegada + timedelta(days=max(dias - 1, 0))
    resultado = []
    for temporada in temporadas:
        for inicio, fim in periodos_da_temporada(temporada, partida.year):
            if inicio <= partida and fim >= chegada:
                resultado.append({"temporada": temporada, "inicio": inicio, "fim": fim, "pega": True})
                break
        else:
            perto = [(i, f) for i, f in periodos_da_temporada(temporada, partida.year)
                     if {i.month, f.month} & {chegada.month, partida.month}]
            if perto:
                resultado.append({"temporada": temporada, "inicio": perto[0][0], "fim": perto[0][1], "pega": False})
    return resultado


def _dia_mes(dia: date) -> str:
    return f"{dia.day:02d}/{dia.month:02d}"


def juntar(nomes: list[str]) -> str:
    return nomes[0] if len(nomes) == 1 else f"{', '.join(nomes[:-1])} e {nomes[-1]}"


def _avisos_de_clima(normais: list[tuple[str | None, dict | None]], chuva_explicada: bool) -> list[dict]:
    """Um aviso por problema (calor, frio, chuva), com a base onde ele é pior. `normais`:
    (nome da base, normal do mês) de cada base; o nome só aparece com mais de uma."""
    validas = [(nome, n) for nome, n in normais if n]
    em = (lambda nome: f" em {nome}" if nome and len(validas) > 1 else "")
    avisos = []
    quentes = [(n["tmax"], nome) for nome, n in validas if n["tmax"] is not None and n["tmax"] >= CALOR_FORTE]
    if quentes:
        tmax, nome = max(quentes)
        avisos.append({"texto": f"Calor forte{em(nome)}: máxima média de {round(tmax)} °C.", "efeito": -1,
                       "origem": "clima", "rotulo": "calor forte"})
    frios = [(n["tmin"], nome) for nome, n in validas if n["tmin"] is not None and n["tmin"] <= FRIO]
    if frios:
        tmin, nome = min(frios)
        avisos.append({"texto": f"Frio{em(nome)}: mínima média de {round(tmin)} °C.", "efeito": -1, "origem": "clima",
                       "rotulo": "frio"})
    chuvosos = [(n["chuva_mm"], nome) for nome, n in validas
                if n["chuva_mm"] is not None and n["chuva_mm"] >= CHUVA_FORTE_MM]
    if not chuva_explicada and chuvosos:
        chuva, nome = max(chuvosos)
        avisos.append({"texto": f"Mês chuvoso{em(nome)}: {chuva:.0f} mm de chuva no mês.", "efeito": -1,
                       "origem": "clima", "rotulo": "mês chuvoso"})
    return avisos


def _escolhidos(conexao: sqlite3.Connection, viagem_id: int) -> list[dict]:
    """Eventos e lugares curtidos ou marcados como talvez, mesmo fora do raio."""
    return [c for reacao in PESO_EVENTO for c in recomendacao.listar_cards(conexao, viagem_id, reacao=reacao)]


def imperdiveis(conexao: sqlite3.Connection, viagem_id: int) -> set[str]:
    with banco.trava:
        return {l["chave"] for l in conexao.execute(
            "SELECT chave FROM evento_imperdivel WHERE viagem_id = ?", (viagem_id,))}


def _com_edicao(evento: dict, edicao: dict | None, regiao: dict, marcados: set[str]) -> dict:
    """O evento com a próxima edição (datas, local, fonte), se houver, e o peso no mês."""
    dados = {**evento, "imperdivel": evento["chave"] in marcados, "edicao": None}
    if edicao and edicao.get("inicio"):
        distancia, base = recomendacao.base_mais_perto(regiao, edicao.get("latitude"), edicao.get("longitude"))
        dados["edicao"] = {campo: edicao[campo] for campo in ("inicio", "fim", "local", "cidade", "situacao", "fonte_url")}
        dados["edicao"]["distancia_km"] = distancia
        dados["edicao"]["fora"] = recomendacao.fora_da_regiao(regiao, distancia, base)
        dados["edicao"]["base_nome"] = regiao["bases"][base]["nome"] if regiao["bases"] else None
        dados["edicao"]["raio_km"] = regiao["bases"][base]["raio_km"] if regiao["bases"] else None
        dados["edicao"]["periodos"] = [{"inicio": i, "fim": f} for i, f in edicoes.periodos(edicao)]
        dados["meses"] = edicoes.meses_da_edicao(edicao)
    dados["peso"] = PESO_IMPERDIVEL if dados["imperdivel"] else PESO_EVENTO[evento["reacao"]]
    # Edição fora do raio (AnimeJapan 2027 em Osaka, numa viagem a partir de Tóquio): vale um bate-volta
    # longo, então pesa como "talvez", a menos que seja imperdível.
    if dados["edicao"] and dados["edicao"]["fora"] and not dados["imperdivel"]:
        dados["peso"] = PESO_EVENTO["talvez"]
    return dados


def avaliar(conexao: sqlite3.Connection, viagem_id: int, config_pais: dict,
            normais=clima.normais_mensais) -> dict:
    regiao = recomendacao.regiao_da_viagem(conexao, viagem_id)
    escolhidos = _escolhidos(conexao, viagem_id)
    ano = edicoes.ano_da_viagem(conexao, viagem_id)
    gravadas, marcados = edicoes.edicoes(conexao, ano), imperdiveis(conexao, viagem_id)
    eventos = [_com_edicao(c, gravadas.get(c["chave"]), regiao, marcados)
               for c in escolhidos if c["tipo"] == "evento"]
    eventos = [e for e in eventos if e["meses"]]
    restricoes = {chave: dado for chave, dado in config_pais.get("restricoes", {}).items()
                  if any(c["chave"] == chave for c in escolhidos)}
    # Clima de cada base; o da primeira é o que a tela mostra no mês.
    climas, erro_clima = [], None
    for base in regiao["bases"]:
        try:
            climas.append((base["nome"], normais(conexao, base["lat"], base["lon"])))
        except Exception as erro:  # noqa: BLE001  (sem clima, o resto da avaliação continua valendo)
            erro_clima = f"Clima indisponível agora ({type(erro).__name__})."
    clima_mes = climas[0][1] if climas else {}

    # Temporada com `tema` (água boa para mergulho) só vale para quem tem o interesse; com
    # `cidades`, só para viagem com uma delas de destino (o Brasil é grande demais para
    # o inverno de Curitiba valer em Noronha). Sem destino, as regionais ficam de fora.
    interesses = recomendacao.interesses(conexao)
    temporadas = [t for t in config_pais.get("temporadas", [])
                  if (not t.get("tema") or t["tema"] in interesses)
                  and (not t.get("cidades") or {b["cidade"] for b in regiao["bases"]} & set(t["cidades"]))]

    meses = []
    for numero in range(1, 13):
        avisos = [{"texto": t["texto"], "efeito": t["efeito"], "origem": "temporada", "rotulo": t["nome"]}
                  for t in temporadas if numero in t["meses"]]
        avisos += [{"texto": t["texto"], "efeito": 0, "origem": "temporada", "rotulo": t["nome"], "parcial": True}
                   for t in temporadas if numero in t.get("meses_parciais", [])]
        chuva_explicada = any(numero in t["meses"] + t.get("meses_parciais", []) and t.get("cobre") == "chuva"
                              for t in temporadas)
        avisos += _avisos_de_clima([(nome, c.get(numero)) for nome, c in climas], chuva_explicada)
        do_mes = [{"chave": e["chave"], "nome": e["nome"], "reacao": e["reacao"], "imperdivel": e["imperdivel"],
                   "peso": e["peso"]} for e in eventos if numero in e["meses"]]
        sem_restricao = [dado["texto"] for dado in restricoes.values() if numero not in dado["meses"]]
        nota = sum(e["peso"] for e in do_mes) + sum(a["efeito"] for a in avisos)
        meses.append({"mes": numero, "nome": NOMES_MES[numero - 1], "nota": nota, "clima": clima_mes.get(numero),
                      "eventos": do_mes, "avisos": avisos, "restricoes": sem_restricao})

    ordem = sorted(meses, key=lambda m: (-m["nota"], -len(m["eventos"]), m["mes"]))
    recomendados = [m["mes"] for m in ordem[:RECOMENDADOS]]
    with banco.trava:
        viagem = conexao.execute("SELECT dias, inicio FROM viagem WHERE id = ?", (viagem_id,)).fetchone()
    dias = viagem["dias"] or 7
    return {
        "cidade": juntar([b["nome"] for b in regiao["bases"]]) if regiao["bases"] else None,
        "ano": ano,
        "mes_escolhido": regiao.get("mes"),
        # Linhas do calendário: as temporadas que valem para a viagem, na ordem da config.
        "temporadas": [{"nome": t["nome"], "texto": t["texto"], "efeito": t["efeito"], "meses": t["meses"],
                        "meses_parciais": t.get("meses_parciais", []), "tema": t.get("tema")} for t in temporadas],
        "erro_clima": erro_clima,
        "recomendados": recomendados,
        "planos": planos(eventos, meses, dias, regiao, temporadas),
        "dias": dias,
        "inicio": viagem["inicio"],
        "meses": meses,
        "conflitos": _conflitos(eventos, meses, restricoes, recomendados, regiao),
        # Os eventos curtidos, com a próxima edição e se é imperdível (lista da tela).
        "eventos": [{campo: e[campo] for campo in ("chave", "nome", "reacao", "meses", "imperdivel", "edicao", "imagem")}
                    for e in sorted(eventos, key=lambda e: (not e["imperdivel"], e["meses"][0]))],
        "edicoes_pendentes": len(edicoes.pendentes(conexao, viagem_id)),
        "fontes": {
            "clima": f"Open-Meteo, média {clima.PERIODO[0][:4]} a {clima.PERIODO[1][:4]} (CC BY 4.0)" if clima_mes else None,
            "temporadas": config_pais.get("fonte_temporadas"),
            "eventos": ("Datas das próximas edições pesquisadas na web por IA, com o link da fonte; sem edição "
                        "achada, vale o mês tradicional sugerido por IA."),
        },
    }


def _janelas(evento: dict) -> list[tuple[int, str | None, str | None]]:
    """(mês, início, fim) de cada edição do evento; sem edição achada, um por mês tradicional."""
    edicao = evento["edicao"]
    if edicao and edicao.get("periodos"):
        return [(int(p["inicio"][5:7]), p["inicio"], p["fim"]) for p in edicao["periodos"]]
    return [(mes, None, None) for mes in evento["meses"]]


def _juntos(a: tuple, b: tuple, dias: int) -> bool:
    """Duas edições cabem na mesma viagem: com datas, se começam a menos de `dias` uma da outra; sem, no mesmo mês."""
    if a[1] and b[1]:
        return abs((date.fromisoformat(a[1]) - date.fromisoformat(b[1])).days) < dias
    return a[0] == b[0]


def _pelo_dia_exato(plano: dict, mes: dict, temporadas: list[dict], dias: int) -> None:
    """Com a chegada do plano, as temporadas curtas (Golden Week, Obon, Carnaval) contam pelos dias
    da viagem, não pelo mês: a viagem de 10 a 16 de maio não pega a Golden Week, que o mês inteiro
    de maio carregava. Ajusta a nota, as listas e a justificativa do plano."""
    justificativa = []
    for achado in temporadas_na_viagem([t for t in temporadas if t.get("datas")],
                                       date.fromisoformat(plano["chegada"]), dias):
        temporada, rotulo = achado["temporada"], achado["temporada"]["nome"]
        for lista in (plano["boas"], plano["ruins"], plano["parciais"]):
            if rotulo in lista:
                lista.remove(rotulo)
        if mes["mes"] in temporada["meses"]:
            plano["nota"] -= temporada["efeito"]
        periodo = f"{rotulo} ({_dia_mes(achado['inicio'])} a {_dia_mes(achado['fim'])})"
        if achado["pega"]:
            (plano["boas"] if temporada["efeito"] > 0 else plano["ruins"]).append(rotulo)
            plano["nota"] += temporada["efeito"]
            justificativa.append(f"Pega: {periodo}.")
        else:
            justificativa.append(f"Evita: {periodo}.")
    plano["justificativa"] = " ".join(justificativa) or None


def planos(eventos: list[dict], meses: list[dict], dias: int, regiao: dict,
           temporadas: list[dict] | None = None) -> list[dict]:
    """Um plano por evento curtido (e por edição dele): a viagem em volta daquele evento, com os outros
    eventos curtidos que cabem junto na mesma janela de dias, o que o mês tem de bom e de ruim e a
    data de chegada sugerida. Planos com os mesmos eventos no mesmo mês viram um só."""
    por_numero = {m["mes"]: m for m in meses}
    curtidos = [e for e in eventos if e["reacao"] == "curtir" or e["imperdivel"]]
    vistos, resultado = set(), []
    for ancora in curtidos:
        for janela in _janelas(ancora):
            grupo = [(ancora, janela)]
            for outro in curtidos:
                if outro is ancora:
                    continue
                junto = next((j for j in _janelas(outro) if _juntos(janela, j, dias)), None)
                if junto:
                    grupo.append((outro, junto))
            chave = (janela[0], frozenset(e["chave"] for e, _ in grupo))
            if chave in vistos:
                continue
            vistos.add(chave)
            mes = por_numero[janela[0]]
            inicios = [j[1] for _, j in grupo if j[1]]
            chegada = (date.fromisoformat(min(inicios)) - timedelta(days=1)).isoformat() if inicios else None
            resultado.append({
                "mes": janela[0], "mes_nome": NOMES_MES[janela[0] - 1], "nota": mes["nota"], "chegada": chegada,
                "eventos": [{"chave": e["chave"], "nome": e["nome"], "imperdivel": e["imperdivel"], "inicio": j[1],
                             "fim": j[2], "fora_da_regiao": bool(e["edicao"] and e["edicao"]["fora"])}
                            for e, j in sorted(grupo, key=lambda par: par[1][1] or "")],
                "boas": [a["rotulo"] for a in mes["avisos"] if a["efeito"] > 0],
                "ruins": [a["rotulo"] for a in mes["avisos"] if a["efeito"] < 0],
                "parciais": [a["rotulo"] for a in mes["avisos"] if a.get("parcial")],
                "imperdivel": any(e["imperdivel"] for e, _ in grupo), "justificativa": None,
            })
            if chegada:
                _pelo_dia_exato(resultado[-1], mes, temporadas or [], dias)
    # Planos que são parte de outro maior (mesmo mês, menos eventos) saem: "Fuji Rock" some se há "Fuji Rock + Hanabi".
    maiores = [p for p in resultado if not any(
        o is not p and o["mes"] == p["mes"] and {e["chave"] for e in p["eventos"]} < {e["chave"] for e in o["eventos"]}
        for o in resultado)]
    maiores.sort(key=lambda p: (not p["imperdivel"], -len(p["eventos"]), -p["nota"], p["mes"]))
    return maiores


def _datas(edicao: dict) -> str:
    inicio, fim = edicao["inicio"], edicao["fim"] or edicao["inicio"]
    formato = lambda d: f"{d[8:10]}/{d[5:7]}"  # noqa: E731
    return formato(inicio) if inicio == fim else f"{formato(inicio)} a {formato(fim)}"


def _conflitos(eventos: list[dict], meses: list[dict], restricoes: dict, recomendados: list[int],
               regiao: dict) -> list[dict]:
    por_numero = {m["mes"]: m for m in meses}
    conflitos = []
    curtidos = [e for e in eventos if e["reacao"] == "curtir" or e["imperdivel"]]

    # Imperdíveis que não cabem juntos: o conflito mais sério, vem primeiro.
    marcados = [e for e in eventos if e["imperdivel"]]
    if len(marcados) > 1 and not set.intersection(*(set(e["meses"]) for e in marcados)):
        lista = juntar([f"{e['nome']} ({juntar([NOMES_MES[m - 1] for m in e['meses']])})" for e in marcados])
        conflitos.append({"tipo": "imperdiveis",
                          "texto": f"Seus imperdíveis caem em meses diferentes: {lista}. Escolha um deles."})

    # Edição fora da região da viagem (a AnimeJapan 2027 é em Osaka, não em Tóquio).
    for evento in curtidos:
        edicao = evento["edicao"]
        if edicao and edicao["fora"]:
            onde = ", ".join(filter(None, [edicao["local"], edicao["cidade"]]))
            conflitos.append({"tipo": "fora_da_regiao", "texto": (
                f"{evento['nome']} ({_datas(edicao)}) é em {onde}, a {edicao['distancia_km']} km de "
                f"{edicao['base_nome']}: fora do raio de {edicao['raio_km']} km. Dá para incluir "
                f"{edicao['cidade'] or 'essa cidade'} como mais uma base da viagem, em \"Destino\".")})

    # Eventos curtidos que não cabem na mesma viagem.
    if curtidos and not set.intersection(*(set(e["meses"]) for e in curtidos)):
        cheio = max(meses, key=lambda m: (sum(e["reacao"] == "curtir" for e in m["eventos"]), m["nota"]))
        cabem = [e["nome"] for e in cheio["eventos"] if e["reacao"] == "curtir"]
        lista = juntar([f"{e['nome']} ({juntar([NOMES_MES[m - 1] for m in e['meses']])})" for e in curtidos])
        conflitos.append({
            "tipo": "eventos",
            "texto": (f"Os eventos que você curtiu acontecem em meses diferentes: {lista}. Uma viagem só pega "
                      f"no máximo {len(cabem)} deles juntos ({juntar(cabem)}, em {cheio['nome']})."),
        })

    # Evento curtido cujo mês tem temporada ou clima ruim.
    for evento in curtidos:
        melhor = max(evento["meses"], key=lambda m: por_numero[m]["nota"])
        for numero in evento["meses"]:
            avisos = por_numero[numero]["avisos"]
            ruins = [a["rotulo"] for a in avisos if a["efeito"] < 0]
            talvez = [a["rotulo"] for a in avisos if a.get("parcial") and a["texto"]]
            if not ruins and not talvez:
                continue
            partes = []
            if ruins:
                partes.append(f"pega {juntar(ruins)}")
            if talvez:
                partes.append(f"pode pegar {juntar(talvez)}")
            alternativa = f" Em {NOMES_MES[melhor - 1]} também tem." if melhor != numero else ""
            conflitos.append({
                "tipo": "evento_mes_ruim",
                "texto": f"{evento['nome']} em {NOMES_MES[numero - 1]} {', e '.join(partes)}.{alternativa}",
            })

    # Lugar curtido que só funciona em certos meses, fora dos recomendados.
    for dado in restricoes.values():
        fora = [m for m in recomendados if m not in dado["meses"]]
        if fora:
            conflitos.append({
                "tipo": "lugar",
                "texto": f"{dado['texto']} Entre os meses recomendados, isso pesa em "
                         f"{juntar([NOMES_MES[m - 1] for m in fora])}.",
            })
    return conflitos

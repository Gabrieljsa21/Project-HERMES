"""Fase 2: quando ir. Avalia os 12 meses para a viagem e aponta os conflitos.

Determinístico, sem LLM. Cada mês soma:
- os eventos curtidos (+3) e marcados como talvez (+1) que acontecem nele;
- as temporadas do país (`temporadas` em `config/paises.json`: florada,
  feriados lotados, chuvas, tufões), com efeito +1 ou -1. Temporada que pega
  só uns dias do mês (`meses_parciais`: Golden Week em abril, ano-novo em
  dezembro) não muda a nota e aparece como "pode pegar";
- o clima da cidade base (`hermes.clima`): calor forte, frio ou mês chuvoso
  tiram 1 ponto cada. A chuva não conta de novo num mês em que uma temporada
  já a explica (`cobre: "chuva"`, como a estação das chuvas).

Os conflitos são o que não dá para ter na mesma viagem: eventos curtidos em
meses diferentes, um evento num mês ruim (Comiket de agosto em plena época de
tufões) e lugares curtidos que só funcionam em certos meses (a subida do
Monte Fuji, em `restricoes`).
"""

import sqlite3

from hermes import clima, recomendacao

NOMES_MES = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro",
             "outubro", "novembro", "dezembro"]
PESO_EVENTO = {"curtir": 3, "talvez": 1}
CALOR_FORTE = 30.0      # máxima média do mês, °C
FRIO = 3.0              # mínima média do mês, °C
CHUVA_FORTE_MM = 180    # chuva do mês; o número de dias com chuva da reanálise conta garoa demais
RECOMENDADOS = 3


def juntar(nomes: list[str]) -> str:
    return nomes[0] if len(nomes) == 1 else f"{', '.join(nomes[:-1])} e {nomes[-1]}"


def _avisos_de_clima(normal: dict | None, chuva_explicada: bool) -> list[dict]:
    if not normal:
        return []
    avisos = []
    if normal["tmax"] is not None and normal["tmax"] >= CALOR_FORTE:
        avisos.append({"texto": f"Calor forte: máxima média de {normal['tmax']:.0f} °C.", "efeito": -1, "origem": "clima",
                       "rotulo": "calor forte"})
    if normal["tmin"] is not None and normal["tmin"] <= FRIO:
        avisos.append({"texto": f"Frio: mínima média de {normal['tmin']:.0f} °C.", "efeito": -1, "origem": "clima",
                       "rotulo": "frio"})
    if not chuva_explicada and normal["chuva_mm"] is not None and normal["chuva_mm"] >= CHUVA_FORTE_MM:
        avisos.append({"texto": f"Mês chuvoso: {normal['chuva_mm']:.0f} mm de chuva no mês.", "efeito": -1,
                       "origem": "clima", "rotulo": "mês chuvoso"})
    return avisos


def _escolhidos(conexao: sqlite3.Connection, viagem_id: int) -> list[dict]:
    """Eventos e lugares curtidos ou marcados como talvez, mesmo fora do raio."""
    return [c for reacao in PESO_EVENTO for c in recomendacao.listar_cards(conexao, viagem_id, reacao=reacao)]


def avaliar(conexao: sqlite3.Connection, viagem_id: int, config_pais: dict,
            normais=clima.normais_mensais) -> dict:
    regiao = recomendacao.regiao_da_viagem(conexao, viagem_id)
    escolhidos = _escolhidos(conexao, viagem_id)
    eventos = [c for c in escolhidos if c["tipo"] == "evento" and c["meses"]]
    restricoes = {chave: dado for chave, dado in config_pais.get("restricoes", {}).items()
                  if any(c["chave"] == chave for c in escolhidos)}
    clima_mes, erro_clima = {}, None
    if regiao["base_lat"] is not None:
        try:
            clima_mes = normais(conexao, regiao["base_lat"], regiao["base_lon"])
        except Exception as erro:  # noqa: BLE001  (sem clima, o resto da avaliação continua valendo)
            erro_clima = f"Clima indisponível agora ({type(erro).__name__})."

    # Temporada com `tema` (água boa para mergulho) só vale para quem tem o interesse; com
    # `cidades`, só para viagem com uma delas de destino (o Brasil é grande demais para
    # o inverno de Curitiba valer em Noronha). Sem destino, as regionais ficam de fora.
    interesses = recomendacao.interesses(conexao)
    temporadas = [t for t in config_pais.get("temporadas", [])
                  if (not t.get("tema") or t["tema"] in interesses)
                  and (not t.get("cidades") or regiao["cidade_base"] in t["cidades"])]

    meses = []
    for numero in range(1, 13):
        avisos = [{"texto": t["texto"], "efeito": t["efeito"], "origem": "temporada", "rotulo": t["nome"]}
                  for t in temporadas if numero in t["meses"]]
        avisos += [{"texto": t["texto"], "efeito": 0, "origem": "temporada", "rotulo": t["nome"], "parcial": True}
                   for t in temporadas if numero in t.get("meses_parciais", [])]
        chuva_explicada = any(numero in t["meses"] + t.get("meses_parciais", []) and t.get("cobre") == "chuva"
                              for t in temporadas)
        avisos += _avisos_de_clima(clima_mes.get(numero), chuva_explicada)
        do_mes = [{"chave": e["chave"], "nome": e["nome"], "reacao": e["reacao"]}
                  for e in eventos if numero in e["meses"]]
        sem_restricao = [dado["texto"] for dado in restricoes.values() if numero not in dado["meses"]]
        nota = sum(PESO_EVENTO[e["reacao"]] for e in do_mes) + sum(a["efeito"] for a in avisos)
        meses.append({"mes": numero, "nome": NOMES_MES[numero - 1], "nota": nota, "clima": clima_mes.get(numero),
                      "eventos": do_mes, "avisos": avisos, "restricoes": sem_restricao})

    ordem = sorted(meses, key=lambda m: (-m["nota"], -len(m["eventos"]), m["mes"]))
    recomendados = [m["mes"] for m in ordem[:RECOMENDADOS]]
    return {
        "cidade": regiao["base_nome"],
        # Linhas do calendário: as temporadas que valem para a viagem, na ordem da config.
        "temporadas": [{"nome": t["nome"], "texto": t["texto"], "efeito": t["efeito"], "meses": t["meses"],
                        "meses_parciais": t.get("meses_parciais", []), "tema": t.get("tema")} for t in temporadas],
        "erro_clima": erro_clima,
        "recomendados": recomendados,
        "meses": meses,
        "conflitos": _conflitos(eventos, meses, restricoes, recomendados),
        "fontes": {
            "clima": f"Open-Meteo, média {clima.PERIODO[0][:4]} a {clima.PERIODO[1][:4]} (CC BY 4.0)" if clima_mes else None,
            "temporadas": config_pais.get("fonte_temporadas"),
            "eventos": "Meses dos eventos sugeridos por IA; confira as datas oficiais.",
        },
    }


def _conflitos(eventos: list[dict], meses: list[dict], restricoes: dict, recomendados: list[int]) -> list[dict]:
    por_numero = {m["mes"]: m for m in meses}
    conflitos = []
    curtidos = [e for e in eventos if e["reacao"] == "curtir"]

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

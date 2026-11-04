"""Clima de cada mês no destino, pela média de dez anos do Open-Meteo.

Usa o arquivo histórico (dados diários de reanálise) do ponto da cidade base:
temperatura máxima e mínima média, chuva do mês, dias com chuva (1 mm ou
mais) e neve do mês. O resultado fica em `clima_mensal`, por coordenada
arredondada, e não é buscado de novo: média de dez anos não muda de uma
semana para outra. Cache sem a neve (gravado antes da 0.10.0) é refeito.

Dados: Open-Meteo (CC BY 4.0), sem chave.
"""

import sqlite3
from collections import defaultdict
from datetime import datetime

from hermes import banco
from hermes.provedores.http import obter_json

URL_ARQUIVO = "https://archive-api.open-meteo.com/v1/archive"
PERIODO = ("2015-01-01", "2024-12-31")
ANOS = 10
CHUVA_MINIMA_MM = 1.0   # dia com menos que isso não conta como dia de chuva
CAMPOS = ("tmax", "tmin", "chuva_mm", "dias_chuva", "neve_cm")


def _arredondar(valor: float) -> float:
    return round(valor, 2)


def calcular_normais(diario: dict) -> dict[int, dict]:
    """Médias por mês (1 a 12) a partir da resposta diária do Open-Meteo."""
    soma = defaultdict(lambda: {"tmax": [], "tmin": [], "chuva": 0.0, "dias_chuva": 0, "neve": 0.0})
    neve_diaria = diario.get("snowfall_sum") or [None] * len(diario["time"])
    for dia, tmax, tmin, chuva, neve in zip(diario["time"], diario["temperature_2m_max"],
                                            diario["temperature_2m_min"], diario["precipitation_sum"], neve_diaria):
        mes = int(dia[5:7])
        if tmax is not None:
            soma[mes]["tmax"].append(tmax)
        if tmin is not None:
            soma[mes]["tmin"].append(tmin)
        if chuva is not None:
            soma[mes]["chuva"] += chuva
            soma[mes]["dias_chuva"] += chuva >= CHUVA_MINIMA_MM
        if neve is not None:
            soma[mes]["neve"] += neve
    return {
        mes: {
            "tmax": round(sum(d["tmax"]) / len(d["tmax"]), 1) if d["tmax"] else None,
            "tmin": round(sum(d["tmin"]) / len(d["tmin"]), 1) if d["tmin"] else None,
            "chuva_mm": round(d["chuva"] / ANOS),
            "dias_chuva": round(d["dias_chuva"] / ANOS),
            "neve_cm": round(d["neve"] / ANOS, 1),
        }
        for mes, d in sorted(soma.items())
    }


def normais_mensais(conexao: sqlite3.Connection, latitude: float, longitude: float) -> dict[int, dict]:
    """Normais do ponto, do cache ou do Open-Meteo (uma consulta, só na primeira vez)."""
    lat, lon = _arredondar(latitude), _arredondar(longitude)
    with banco.trava:
        linhas = conexao.execute(
            f"SELECT mes, {', '.join(CAMPOS)} FROM clima_mensal WHERE latitude = ? AND longitude = ?",
            (lat, lon)).fetchall()
    if len(linhas) == 12 and all(l["neve_cm"] is not None for l in linhas):
        return {l["mes"]: {k: l[k] for k in CAMPOS} for l in linhas}

    resposta = obter_json(URL_ARQUIVO, {
        "latitude": lat, "longitude": lon, "start_date": PERIODO[0], "end_date": PERIODO[1],
        "daily": "temperature_2m_max,temperature_2m_min,precipitation_sum,snowfall_sum", "timezone": "auto",
    }, timeout=60)
    normais = calcular_normais(resposta["daily"])
    agora = datetime.now().isoformat(timespec="seconds")
    with banco.trava:
        conexao.executemany(
            "INSERT INTO clima_mensal (latitude, longitude, mes, tmax, tmin, chuva_mm, dias_chuva, neve_cm, periodo, "
            "atualizado_em) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?) ON CONFLICT(latitude, longitude, mes) DO UPDATE SET "
            "tmax = excluded.tmax, tmin = excluded.tmin, chuva_mm = excluded.chuva_mm, "
            "dias_chuva = excluded.dias_chuva, neve_cm = excluded.neve_cm, periodo = excluded.periodo, "
            "atualizado_em = excluded.atualizado_em",
            [(lat, lon, mes, n["tmax"], n["tmin"], n["chuva_mm"], n["dias_chuva"], n["neve_cm"],
              f"{PERIODO[0][:4]}-{PERIODO[1][:4]}", agora) for mes, n in normais.items()],
        )
        conexao.commit()
    return normais

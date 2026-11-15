"""Destinos vigiados: a viagem mais barata para um destino, sem data marcada.

Pedido do usuário (2026-11-14): "pode checar preço das viagens p japao, sp e curitiba, e me
informar sempre q tiver um menor preço menor q o menor preço registrado", saindo de Cidade
(o aeroporto mais perto de casa), de BH ou de SP, "de 1 a 6 meses p
frente". E depois: "teria de considerar o custo p ir ate confins e guarulhos, vou de ônibus, seria
de onibus".

Cada destino (`alvo_preco`) tem as origens (códigos IATA separados por vírgula), o destino
(código ou nome que a Kiwi entende), a faixa de noites e a janela de partida em dias a partir
de hoje. Uma vez por dia, a vigia faz uma busca na Kiwi por origem, com a janela inteira
(`departureDate` a `departureDateTo`, `nights_in_dst_from/to`), e soma ao preço da passagem o
custo de ir e voltar de casa até aquele aeroporto (`config/origens.json`: ônibus até Confins e
Guarulhos, app até o aeroporto de Cidade). Vale o menor **total**: uma passagem R$ 300 mais
barata saindo de Guarulhos perde para Confins se o ônibus até São Paulo custa R$ 620.

O total do dia fica em `preco_alvo`, e o aviso sai quando ele fica abaixo de todos os dias
anteriores registrados para esse destino. O primeiro dia é só o ponto de partida. O aviso vai
para o Discord pela GAIA, como o das viagens com data.

Os destinos padrão (Japão, São Paulo e Curitiba) nascem no esquema; a tela inicial liga e
desliga cada um.
"""

import json
import logging
import sqlite3
from datetime import date, timedelta
from pathlib import Path

from hermes import banco, cotacoes
from hermes.config import RAIZ

log = logging.getLogger(__name__)

CAMINHO_ORIGENS = RAIZ / "config" / "origens.json"


def carregar_origens(caminho: Path = CAMINHO_ORIGENS) -> dict:
    """IATA -> {nome, ida_volta (R$), horas (por trecho), como}. Origem sem dado custa 0."""
    try:
        dados = json.loads(caminho.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return {codigo: valor for codigo, valor in dados.items() if not codigo.startswith("_")}


def _data(valor: str | None) -> str:
    return f"{valor[8:10]}/{valor[5:7]}" if valor else "?"


def _reais(valor: int) -> str:
    return f"R$ {valor:,.0f}".replace(",", ".")


def listar(conexao: sqlite3.Connection, so_ativos: bool = False) -> list[dict]:
    """Destinos vigiados, com o melhor do último dia e o recorde (pelo total, com o trajeto até o aeroporto)."""
    origens = carregar_origens()
    with banco.trava:
        alvos = [dict(l) for l in conexao.execute(
            "SELECT * FROM alvo_preco" + (" WHERE ativo = 1" if so_ativos else "") + " ORDER BY id")]
        for alvo in alvos:
            dias = [dict(l) for l in conexao.execute(
                "SELECT dia, preco, terra, total, link, origem, ida, volta FROM preco_alvo WHERE alvo_id = ? "
                "ORDER BY dia", (alvo["id"],))]
            for dia in dias:
                dia["origem_nome"] = origens.get(dia["origem"], {}).get("nome", dia["origem"])
            alvo["ultimo"] = dias[-1] if dias else None
            alvo["recorde"] = min(dias, key=lambda d: (d["total"], d["dia"])) if dias else None
            alvo["dias_acompanhados"] = len(dias)
            alvo["ativo"] = bool(alvo["ativo"])
            alvo["origens_nomes"] = [origens.get(o, {}).get("nome", o) for o in alvo["origens"].split(",")]
    return alvos


def ativar(conexao: sqlite3.Connection, alvo_id: int, ativo: bool) -> None:
    with banco.trava:
        conexao.execute("UPDATE alvo_preco SET ativo = ? WHERE id = ?", (int(ativo), alvo_id))
        conexao.commit()


def _buscar_origem(conexao: sqlite3.Connection, alvo: dict, origem: str, hoje: date, buscar) -> dict | None:
    """O voo de ida e volta mais barato saindo de `origem` na janela, ou None."""
    inicio, fim = hoje + timedelta(days=alvo["dias_de"]), hoje + timedelta(days=alvo["dias_ate"])
    argumentos = {
        "flyFrom": origem, "flyTo": alvo["destino"], "departureDate": inicio.strftime("%d/%m/%Y"),
        "departureDateTo": fim.strftime("%d/%m/%Y"),
        "returnDate": (inicio + timedelta(days=alvo["noites_min"])).strftime("%d/%m/%Y"),
        "returnDateTo": (fim + timedelta(days=alvo["noites_max"])).strftime("%d/%m/%Y"),
        "nights_in_dst_from": alvo["noites_min"], "nights_in_dst_to": alvo["noites_max"],
        "adults": 1, "currency": "BRL", "locale": "pt", "sort": "price",
    }
    chave = "kiwi-janela:" + json.dumps(argumentos, sort_keys=True)
    resposta, _ = cotacoes._com_cache(conexao, chave, lambda: buscar(cotacoes.URL_KIWI, "search-flight", argumentos))  # noqa: SLF001
    opcoes = [i for i in resposta.get("itineraries") or [] if cotacoes.valor(i.get("price"))]
    if not opcoes:
        return None
    melhor = min(opcoes, key=lambda i: cotacoes.valor(i["price"]))
    ida, volta = melhor.get("outbound") or {}, melhor.get("inbound") or {}
    rota = ida.get("route") or []
    return {"preco": round(cotacoes.valor(melhor["price"])), "link": melhor.get("bookingUrl"),
            "origem": rota[0] if rota else origem, "rota": rota,
            "ida": (ida.get("departureTime") or "")[:10] or None, "volta": (volta.get("departureTime") or "")[:10] or None}


def buscar_menor(conexao: sqlite3.Connection, alvo: dict, hoje: date, buscar=cotacoes.chamar_mcp,
                 origens: dict | None = None) -> dict | None:
    """A opção de menor custo total (passagem + ida e volta de casa até o aeroporto), entre as
    origens do destino, ou None se a Kiwi não achou nada. Uma origem que falha não para as outras."""
    origens = carregar_origens() if origens is None else origens
    candidatos = []
    for codigo in [o.strip() for o in alvo["origens"].split(",") if o.strip()]:
        try:
            achado = _buscar_origem(conexao, alvo, codigo, hoje, buscar)
        except Exception:  # noqa: BLE001
            log.warning("Kiwi falhou para %s -> %s", codigo, alvo["destino"], exc_info=True)
            continue
        if achado is None:
            continue
        trajeto = origens.get(achado["origem"]) or origens.get(codigo) or {}
        achado["terra"] = int(trajeto.get("ida_volta", 0))
        achado["terra_como"] = trajeto.get("como")
        achado["origem_nome"] = trajeto.get("nome", achado["origem"])
        achado["total"] = achado["preco"] + achado["terra"]
        candidatos.append(achado)
    return min(candidatos, key=lambda c: c["total"]) if candidatos else None


def conferir(conexao: sqlite3.Connection, alvo: dict, hoje: date, buscar=cotacoes.chamar_mcp,
             origens: dict | None = None) -> dict | None:
    """Busca o destino, guarda o melhor total do dia e devolve {texto, link, chave} se ele é o
    menor já registrado (abaixo de todos os dias anteriores)."""
    achado = buscar_menor(conexao, alvo, hoje, buscar, origens)
    if achado is None:
        return None
    with banco.trava:
        anteriores = [l["total"] for l in conexao.execute(
            "SELECT total FROM preco_alvo WHERE alvo_id = ? AND dia < ?", (alvo["id"], hoje.isoformat()))]
        conexao.execute(
            "INSERT INTO preco_alvo (alvo_id, dia, preco, terra, total, link, origem, ida, volta) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?) ON CONFLICT(alvo_id, dia) DO UPDATE SET preco = excluded.preco, "
            "terra = excluded.terra, total = excluded.total, link = excluded.link, origem = excluded.origem, "
            "ida = excluded.ida, volta = excluded.volta WHERE excluded.total < preco_alvo.total",
            (alvo["id"], hoje.isoformat(), achado["preco"], achado["terra"], achado["total"], achado["link"],
             achado["origem"], achado["ida"], achado["volta"]))
        conexao.commit()
    if not anteriores or achado["total"] >= min(anteriores):
        return None
    partes = [f"saindo de {achado['origem_nome']}"]
    if achado["ida"]:
        partes.append(f"ida {_data(achado['ida'])}" + (f" e volta {_data(achado['volta'])}" if achado["volta"] else ""))
    if achado["rota"]:
        escalas = max(len(achado["rota"]) - 2, 0)
        partes.append("direto" if not escalas else f"{escalas} escala" + ("s" if escalas > 1 else ""))
    conta = f"passagem {_reais(achado['preco'])}"
    if achado["terra"]:
        conta += f" + {achado['terra_como'] or 'trajeto até o aeroporto'} {_reais(achado['terra'])}"
    texto = (f"{alvo['nome']}: {', '.join(partes)}. Menor custo já visto: {_reais(achado['total'])} "
             f"({conta}). Antes: {_reais(min(anteriores))}.")
    return {"texto": texto, "link": achado["link"], "chave": f"{hoje.isoformat()}:{achado['total']}"}


def rodar(conexao: sqlite3.Connection, hoje: date, avisar, buscar=cotacoes.chamar_mcp) -> list[str]:
    """Confere os destinos ativos. `avisar(alvo_id, chave, texto, link)` grava o aviso e devolve
    True se ele é novo. Devolve os textos dos avisos novos."""
    novos = []
    origens = carregar_origens()
    for alvo in listar(conexao, so_ativos=True):
        try:
            aviso = conferir(conexao, alvo, hoje, buscar, origens)
        except Exception:  # noqa: BLE001  (Kiwi fora do ar num destino não para os outros)
            log.warning("Destino %s não conferido", alvo["nome"], exc_info=True)
            continue
        if aviso and avisar(alvo["id"], aviso["chave"], aviso["texto"], aviso["link"]):
            novos.append(aviso["texto"])
    return novos

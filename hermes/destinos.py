"""Destinos vigiados: a viagem mais barata para um destino, sem data marcada.

Pedido do usuário (2026-11-14): "pode checar preço das viagens p japao, sp e curitiba, e me
informar sempre q tiver um menor preço menor q o menor preço registrado", saindo dos
aeroportos que ele escolher, "de 1 a 6 meses p frente", somando o custo de ir de casa até
cada aeroporto.

Cada destino (`alvo_preco`) tem as origens (códigos IATA separados por vírgula), o destino
(código ou nome que a Kiwi entende), a faixa de noites e a janela de partida em dias a partir
de hoje. Uma vez por dia, a vigia faz uma busca na Kiwi por origem, com a janela inteira
(`departureDate` a `departureDateTo`, `nights_in_dst_from/to`), e soma ao preço da passagem o
custo de ir e voltar de casa até aquele aeroporto (`data/origens.json`, fora do git; sem ele,
`config/origens.exemplo.json`). Vale o menor **total**: uma passagem R$ 300 mais
barata saindo de Guarulhos perde para Confins se o ônibus até São Paulo custa R$ 620.

O total do dia fica em `preco_alvo`, e o aviso sai quando ele fica abaixo de todos os dias
anteriores registrados para esse destino. O primeiro dia é só o ponto de partida. O aviso vai
para o Discord pela GAIA, como o das viagens com data.

Os destinos padrão (Japão, São Paulo e Florianópolis, que entrou no lugar de Curitiba) nascem no esquema; a tela inicial liga e
desliga cada um.
"""

import json
import logging
import sqlite3
from datetime import date, timedelta
from pathlib import Path

from hermes import banco, cotacoes
from hermes.config import CAMINHO_ORIGENS, CAMINHO_ORIGENS_EXEMPLO
from hermes.formato import numero, reais

log = logging.getLogger(__name__)


def reais_falados(valor: int) -> str:
    """O valor como a Gala fala: "4.200 reais" (o "R$" a voz lê letra por letra)."""
    return f"{numero(valor)} reais"


def carregar_origens(caminho: Path | None = None) -> dict:
    """IATA -> {nome, ida_volta (R$), horas (por trecho), como, trem?}. Origem sem dado custa 0.
    `trem` (BH): {por_trecho, como, ida_voo_entre, volta_chega_entre}, ver `_trajeto`."""
    if caminho is None:
        caminho = CAMINHO_ORIGENS if CAMINHO_ORIGENS.exists() else CAMINHO_ORIGENS_EXEMPLO
    try:
        dados = json.loads(caminho.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return {codigo: valor for codigo, valor in dados.items() if not codigo.startswith("_")}


def _data(valor: str | None) -> str:
    return f"{valor[8:10]}/{valor[5:7]}" if valor else "?"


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


def no_catalogo(conexao: sqlite3.Connection, nome: str, paises: dict) -> dict:
    """País e cidade do catálogo com o nome do destino ("Japão" é país; "São Paulo", cidade), ou nada."""
    for codigo, dados in paises.items():
        if dados["nome"] == nome:
            return {"pais": codigo, "cidade": None}
    with banco.trava:
        linha = conexao.execute("SELECT pais, chave FROM cidade WHERE nome = ? ORDER BY populacao DESC LIMIT 1",
                                (nome,)).fetchone()
    return {"pais": linha["pais"], "cidade": linha["chave"]} if linha else {"pais": None, "cidade": None}


def ativar(conexao: sqlite3.Connection, alvo_id: int, ativo: bool) -> None:
    with banco.trava:
        conexao.execute("UPDATE alvo_preco SET ativo = ? WHERE id = ?", (int(ativo), alvo_id))
        conexao.commit()


def _buscar_origem(conexao: sqlite3.Connection, alvo: dict, origem: str, hoje: date, buscar) -> list[dict]:
    """Os voos de ida e volta saindo de `origem` na janela (o trajeto até o aeroporto, que
    depende do horário de cada um, decide qual sai mais barato no total)."""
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
    opcoes = []
    for item in resposta.get("itineraries") or []:
        if not cotacoes.valor(item.get("price")):
            continue
        ida, volta = item.get("outbound") or {}, item.get("inbound") or {}
        rota = ida.get("route") or []
        opcoes.append({"preco": round(cotacoes.valor(item["price"])), "link": item.get("bookingUrl"),
                       "origem": rota[0] if rota else origem, "rota": rota,
                       "ida": (ida.get("departureTime") or "")[:10] or None,
                       "volta": (volta.get("departureTime") or "")[:10] or None,
                       "ida_sai": ida.get("departureTime"), "volta_chega": volta.get("arrivalTime")})
    return opcoes


def _no_intervalo(momento: str | None, intervalo: list[str] | None) -> bool:
    """Se a hora de `momento` (ISO) cai em [inicio, fim], com o intervalo podendo virar a meia-noite."""
    if not momento or not intervalo or len(momento) < 16:
        return False
    hora, (inicio, fim) = momento[11:16], intervalo
    return inicio <= hora <= fim if inicio <= fim else hora >= inicio or hora <= fim


def _trajeto(opcao: dict, dados: dict) -> tuple[int, str | None]:
    """Custo e descrição de ir e voltar de casa até o aeroporto para este voo. O trem (um por dia
    em cada sentido) substitui o ônibus no trecho em que o horário do voo combina com ele."""
    trem = dados.get("trem") or {}
    onibus = int(dados.get("ida_volta", 0))
    na_ida = _no_intervalo(opcao.get("ida_sai"), trem.get("ida_voo_entre"))
    na_volta = _no_intervalo(opcao.get("volta_chega"), trem.get("volta_chega_entre"))
    if not (na_ida or na_volta):
        return onibus, dados.get("como")
    custo = (trem["por_trecho"] if na_ida else onibus / 2) + (trem["por_trecho"] if na_volta else onibus / 2)
    como = trem["como"] if na_ida and na_volta else f"{trem['como']} na {'ida' if na_ida else 'volta'}, ônibus na outra"
    return round(custo), como


def buscar_menor(conexao: sqlite3.Connection, alvo: dict, hoje: date, buscar=cotacoes.chamar_mcp,
                 origens: dict | None = None) -> dict | None:
    """A opção de menor custo total (passagem + ida e volta de casa até o aeroporto), entre as
    origens do destino, ou None se a Kiwi não achou nada. Uma origem que falha não para as outras."""
    origens = carregar_origens() if origens is None else origens
    candidatos = []
    for codigo in [o.strip() for o in alvo["origens"].split(",") if o.strip()]:
        try:
            opcoes = _buscar_origem(conexao, alvo, codigo, hoje, buscar)
        except Exception:  # noqa: BLE001
            log.warning("Kiwi falhou para %s -> %s", codigo, alvo["destino"], exc_info=True)
            continue
        for achado in opcoes:
            dados = origens.get(achado["origem"]) or origens.get(codigo) or {}
            achado["terra"], achado["terra_como"] = _trajeto(achado, dados)
            achado["origem_nome"] = dados.get("nome", achado["origem"])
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
    conta = f"passagem {reais(achado['preco'], 0)}"
    if achado["terra"]:
        conta += f" + {achado['terra_como'] or 'trajeto até o aeroporto'} {reais(achado['terra'], 0)}"
    texto = (f"{alvo['nome']}: {', '.join(partes)}. Menor custo já visto: {reais(achado['total'], 0)} "
             f"({conta}). Antes: {reais(min(anteriores), 0)}.")
    fala = f"{alvo['nome']} chegou ao menor custo já visto: {reais_falados(achado['total'])}, com a passagem."
    return {"texto": texto, "link": achado["link"], "chave": f"{hoje.isoformat()}:{achado['total']}", "fala": fala}


def rodar(conexao: sqlite3.Connection, hoje: date, avisar, buscar=cotacoes.chamar_mcp) -> list[str]:
    """Confere os destinos ativos. `avisar(alvo_id, chave, texto, link, fala)` grava o aviso e devolve
    True se ele é novo. Devolve os textos dos avisos novos."""
    novos = []
    origens = carregar_origens()
    for alvo in listar(conexao, so_ativos=True):
        try:
            aviso = conferir(conexao, alvo, hoje, buscar, origens)
        except Exception:  # noqa: BLE001  (Kiwi fora do ar num destino não para os outros)
            log.warning("Destino %s não conferido", alvo["nome"], exc_info=True)
            continue
        if aviso and avisar(alvo["id"], aviso["chave"], aviso["texto"], aviso["link"], aviso["fala"]):
            novos.append(aviso["texto"])
    return novos

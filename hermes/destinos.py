"""Destinos vigiados: passagem mais barata para um destino, sem data marcada.

Pedido do usuário (2026-11-14): "pode checar preço das viagens p japao, sp e curitiba, e me
informar sempre q tiver um menor preço menor q o menor preço registrado", saindo de Cidade
(o aeroporto mais perto de casa), de BH ou de SP, "de 1 a 6 meses p
frente".

Cada destino (`alvo_preco`) tem as origens (códigos IATA separados por vírgula), o destino
(código ou nome que a Kiwi entende), a faixa de noites e a janela de partida em dias a partir
de hoje. Uma vez por dia, a vigia faz uma busca só por destino na Kiwi, com a janela inteira
(`departureDate` a `departureDateTo`, `nights_in_dst_from/to`), guarda o menor preço do dia em
`preco_alvo` e cria um aviso quando ele fica abaixo de todos os dias anteriores registrados
para esse destino. O primeiro dia é só o ponto de partida. O aviso de preço vai para o
Discord pela GAIA, como o das viagens com data.

Os destinos padrão (Japão, São Paulo e Curitiba) nascem no esquema; os dados ficam na tabela,
e a tela inicial liga e desliga cada um.
"""

import json
import sqlite3
from datetime import date, timedelta

from hermes import banco, cotacoes

# Nome de cada aeroporto que pode aparecer como origem, para o texto do aviso.
AEROPORTOS = {
    "PLU": "Cidade", "CNF": "Belo Horizonte (Confins)", "PLU": "Belo Horizonte (Pampulha)",
    "GRU": "São Paulo (Guarulhos)", "CGH": "São Paulo (Congonhas)", "VCP": "Campinas (Viracopos)",
}


def _data(valor: str | None) -> str:
    return f"{valor[8:10]}/{valor[5:7]}" if valor else "?"


def _reais(valor: int) -> str:
    return f"R$ {valor:,.0f}".replace(",", ".")


def listar(conexao: sqlite3.Connection, so_ativos: bool = False) -> list[dict]:
    """Destinos vigiados, com o menor preço de hoje (ou do último dia) e o recorde."""
    with banco.trava:
        alvos = [dict(l) for l in conexao.execute(
            "SELECT * FROM alvo_preco" + (" WHERE ativo = 1" if so_ativos else "") + " ORDER BY id")]
        for alvo in alvos:
            dias = [dict(l) for l in conexao.execute(
                "SELECT dia, preco, link, origem, ida, volta FROM preco_alvo WHERE alvo_id = ? ORDER BY dia",
                (alvo["id"],))]
            alvo["ultimo"] = dias[-1] if dias else None
            alvo["recorde"] = min(dias, key=lambda d: (d["preco"], d["dia"])) if dias else None
            alvo["dias_acompanhados"] = len(dias)
            alvo["ativo"] = bool(alvo["ativo"])
    return alvos


def ativar(conexao: sqlite3.Connection, alvo_id: int, ativo: bool) -> None:
    with banco.trava:
        conexao.execute("UPDATE alvo_preco SET ativo = ? WHERE id = ?", (int(ativo), alvo_id))
        conexao.commit()


def buscar_menor(conexao: sqlite3.Connection, alvo: dict, hoje: date, buscar=cotacoes.chamar_mcp) -> dict | None:
    """O voo de ida e volta mais barato do destino na janela, ou None se a Kiwi não achou nada."""
    inicio, fim = hoje + timedelta(days=alvo["dias_de"]), hoje + timedelta(days=alvo["dias_ate"])
    argumentos = {
        "flyFrom": alvo["origens"], "flyTo": alvo["destino"], "departureDate": inicio.strftime("%d/%m/%Y"),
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
            "origem": rota[0] if rota else None, "rota": rota,
            "ida": (ida.get("departureTime") or "")[:10] or None, "volta": (volta.get("departureTime") or "")[:10] or None}


def conferir(conexao: sqlite3.Connection, alvo: dict, hoje: date, buscar=cotacoes.chamar_mcp) -> dict | None:
    """Busca o destino, guarda o menor preço do dia e devolve {texto, link} se ele é o menor já
    registrado (abaixo de todos os dias anteriores)."""
    achado = buscar_menor(conexao, alvo, hoje, buscar)
    if achado is None:
        return None
    with banco.trava:
        anteriores = [l["preco"] for l in conexao.execute(
            "SELECT preco FROM preco_alvo WHERE alvo_id = ? AND dia < ?", (alvo["id"], hoje.isoformat()))]
        conexao.execute(
            "INSERT INTO preco_alvo (alvo_id, dia, preco, link, origem, ida, volta) VALUES (?, ?, ?, ?, ?, ?, ?) "
            "ON CONFLICT(alvo_id, dia) DO UPDATE SET preco = excluded.preco, link = excluded.link, "
            "origem = excluded.origem, ida = excluded.ida, volta = excluded.volta WHERE excluded.preco < preco_alvo.preco",
            (alvo["id"], hoje.isoformat(), achado["preco"], achado["link"], achado["origem"], achado["ida"],
             achado["volta"]))
        conexao.commit()
    if not anteriores or achado["preco"] >= min(anteriores):
        return None
    partes = []
    if achado["origem"]:
        partes.append(f"saindo de {AEROPORTOS.get(achado['origem'], achado['origem'])}")
    if achado["ida"]:
        partes.append(f"ida {_data(achado['ida'])}" + (f" e volta {_data(achado['volta'])}" if achado["volta"] else ""))
    if achado["rota"]:
        escalas = max(len(achado["rota"]) - 2, 0)
        partes.append("direto" if not escalas else f"{escalas} escala" + ("s" if escalas > 1 else ""))
    detalhe = f" {', '.join(partes)}," if partes else ""
    texto = (f"{alvo['nome']}: passagem{detalhe} no menor preço já visto: {_reais(achado['preco'])} "
             f"(antes: {_reais(min(anteriores))}).")
    return {"texto": texto, "link": achado["link"], "chave": f"{hoje.isoformat()}:{achado['preco']}"}


def rodar(conexao: sqlite3.Connection, hoje: date, avisar, buscar=cotacoes.chamar_mcp) -> list[str]:
    """Confere os destinos ativos. `avisar(alvo_id, chave, texto, link)` grava o aviso e devolve
    True se ele é novo. Devolve os textos dos avisos novos."""
    novos = []
    for alvo in listar(conexao, so_ativos=True):
        try:
            aviso = conferir(conexao, alvo, hoje, buscar)
        except Exception:  # noqa: BLE001  (Kiwi fora do ar num destino não para os outros)
            continue
        if aviso and avisar(alvo["id"], aviso["chave"], aviso["texto"], aviso["link"]):
            novos.append(aviso["texto"])
    return novos


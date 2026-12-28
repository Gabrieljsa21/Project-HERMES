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

O total conta sempre ônibus na ida e na volta. O trem até o aeroporto (`trem` da origem) exige
uma noite de espera, então nunca entra no total nem na escolha do voo: quando o horário do voo
do dia combina com ele, a ficha o mostra entre as opções de trajeto (`opcoes_trajeto`).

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
    `trem` (BH): {por_trecho, como, ida_voo_entre, volta_chega_entre} e, se souber, ida_horario e
    volta_horario ([saída, chegada]), ver `opcoes_trajeto`."""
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
                "SELECT dia, preco, terra, total, link, origem, ida, volta, ida_sai, volta_chega FROM preco_alvo "
                "WHERE alvo_id = ? ORDER BY dia", (alvo["id"],))]
            for dia in dias:
                dados = origens.get(dia["origem"], {})
                dia["origem_nome"] = dados.get("nome", dia["origem"])
                dia["trajetos"] = opcoes_trajeto(dia, dados, dia["terra"])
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


def _consulta(alvo: dict, origem: str, hoje: date) -> tuple[dict, str]:
    """Os argumentos da busca na Kiwi para a janela que começa em `hoje`, e a chave dela no cache."""
    inicio, fim = hoje + timedelta(days=alvo["dias_de"]), hoje + timedelta(days=alvo["dias_ate"])
    argumentos = {
        "flyFrom": origem, "flyTo": alvo["destino"], "departureDate": inicio.strftime("%d/%m/%Y"),
        "departureDateTo": fim.strftime("%d/%m/%Y"),
        "returnDate": (inicio + timedelta(days=alvo["noites_min"])).strftime("%d/%m/%Y"),
        "returnDateTo": (fim + timedelta(days=alvo["noites_max"])).strftime("%d/%m/%Y"),
        "nights_in_dst_from": alvo["noites_min"], "nights_in_dst_to": alvo["noites_max"],
        "adults": 1, "currency": "BRL", "locale": "pt", "sort": "price",
    }
    return argumentos, "kiwi-janela:" + json.dumps(argumentos, sort_keys=True)


def _buscar_origem(conexao: sqlite3.Connection, alvo: dict, origem: str, hoje: date, buscar) -> list[dict]:
    """Os voos de ida e volta saindo de `origem` na janela."""
    argumentos, chave = _consulta(alvo, origem, hoje)
    resposta, _ = cotacoes._com_cache(conexao, chave, lambda: buscar(cotacoes.URL_KIWI, "search-flight", argumentos))  # noqa: SLF001
    return _opcoes(resposta, origem)


def _opcoes(resposta: dict, origem: str) -> list[dict]:
    opcoes = []
    for item in resposta.get("itineraries") or []:
        if not cotacoes.valor(item.get("price")):
            continue
        ida, volta = item.get("outbound") or {}, item.get("inbound") or {}
        rota = ida.get("route") or []
        opcoes.append({"preco": round(cotacoes.valor(item["price"])), "link": item.get("bookingUrl"),
                       "origem": rota[0] if rota else origem, "buscada": origem, "rota": rota,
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


def _minutos(de: str, ate: str) -> int:
    """Minutos de uma hora do dia ("23:10") até a próxima vez que o relógio marca a outra."""
    (h1, m1), (h2, m2) = (map(int, hora.split(":")) for hora in (de, ate))
    return ((h2 * 60 + m2) - (h1 * 60 + m1)) % 1440


def opcoes_trajeto(voo: dict, dados: dict, onibus: int) -> list[dict]:
    """As formas de ir e voltar de casa até o aeroporto que servem para o horário deste voo:
    [{nome, valor, no_total, trechos: [{sentido, meio, valor, minutos, espera, como}]}].

    A primeira é o ônibus nos dois sentidos (`onibus`, a que conta no total). O trem (um por dia em
    cada sentido) entra no trecho em que combina com o voo; `espera` são os minutos no aeroporto
    entre um e outro, ou None sem o horário do trem na origem. Trajeto sem custo não tem opções."""
    if not onibus:
        return []
    trem = dados.get("trem") or {}
    minutos = round(dados["horas"] * 60) if dados.get("horas") else None
    de_onibus = [{"sentido": sentido, "meio": "ônibus", "valor": valor, "minutos": minutos, "espera": None,
                  "como": dados.get("como")} for sentido, valor in (("ida", onibus // 2), ("volta", onibus - onibus // 2))]

    def de_trem(sentido: str) -> dict:
        horario = trem.get(f"{sentido}_horario")
        espera = None
        if horario:
            espera = (_minutos(horario[1], voo["ida_sai"][11:16]) if sentido == "ida"
                      else _minutos(voo["volta_chega"][11:16], horario[0]))
        return {"sentido": sentido, "meio": "trem", "valor": trem["por_trecho"],
                "minutos": _minutos(*horario) if horario else None, "espera": espera, "como": trem["como"]}

    ida = de_trem("ida") if _no_intervalo(voo.get("ida_sai"), trem.get("ida_voo_entre")) else None
    volta = de_trem("volta") if _no_intervalo(voo.get("volta_chega"), trem.get("volta_chega_entre")) else None
    opcoes = [("Ônibus", de_onibus)]
    if ida:
        opcoes.append(("Trem na ida", [ida, de_onibus[1]]))
    if volta:
        opcoes.append(("Trem na volta", [de_onibus[0], volta]))
    if ida and volta:
        opcoes.append(("Trem na ida e na volta", [ida, volta]))
    return [{"nome": nome, "valor": sum(t["valor"] for t in trechos), "no_total": nome == "Ônibus", "trechos": trechos}
            for nome, trechos in opcoes]


def _menor_de_onibus(opcoes: list[dict], origens: dict) -> dict | None:
    """O voo de menor total (passagem + ônibus de ida e volta até o aeroporto de onde ele sai)."""
    for opcao in opcoes:
        dados = origens.get(opcao["origem"]) or origens.get(opcao["buscada"]) or {}
        opcao["terra"], opcao["terra_como"] = int(dados.get("ida_volta", 0)), dados.get("como")
        opcao["origem_nome"] = dados.get("nome", opcao["origem"])
        opcao["total"] = opcao["preco"] + opcao["terra"]
    return min(opcoes, key=lambda o: o["total"]) if opcoes else None


def _com_trem(terra: int, dados: dict) -> bool:
    """Se `terra` é um custo da conta antiga (até a 0.42.1), que punha o trem no lugar do ônibus."""
    trem = dados.get("trem")
    if not trem:
        return False
    return terra in (round(trem["por_trecho"] + int(dados["ida_volta"]) / 2), trem["por_trecho"] * 2)


def refazer_historico(conexao: sqlite3.Connection, origens: dict | None = None) -> int:
    """Passa os dias gravados até a 0.42.1 para a conta de ônibus nos dois sentidos e devolve quantos
    mudaram. A escolha do dia é refeita com as respostas da Kiwi que o cache guardou; sem elas, fica
    o voo gravado, com o ônibus. Os outros dias só ganham o horário do voo. Repetir não muda nada."""
    origens = carregar_origens() if origens is None else origens
    mudaram = 0
    with banco.trava:
        linhas = [dict(l) for l in conexao.execute(
            "SELECT p.*, a.destino, a.origens, a.noites_min, a.noites_max, a.dias_de, a.dias_ate FROM preco_alvo p "
            "JOIN alvo_preco a ON a.id = p.alvo_id WHERE p.ida_sai IS NULL")]
        for linha in linhas:
            opcoes = []
            for codigo in [o.strip() for o in linha["origens"].split(",") if o.strip()]:
                guardada = conexao.execute("SELECT resposta FROM cotacao WHERE chave = ?",
                                           (_consulta(linha, codigo, date.fromisoformat(linha["dia"]))[1],)).fetchone()
                opcoes += _opcoes(json.loads(guardada["resposta"]), codigo) if guardada else []
            voo = ("preco", "origem", "ida", "volta")
            gravado = next((o for o in opcoes if all(o[c] == linha[c] for c in voo)), None)
            if _com_trem(linha["terra"], origens.get(linha["origem"]) or {}):
                sem_horario = {**{c: linha[c] for c in (*voo, "link")}, "buscada": linha["origem"]}
                novo = _menor_de_onibus([*opcoes, sem_horario], origens)
                mudaram += 1
            elif gravado:
                novo = {**gravado, "terra": linha["terra"], "total": linha["total"], "link": linha["link"]}
            else:
                continue
            conexao.execute(
                "UPDATE preco_alvo SET preco = ?, terra = ?, total = ?, link = ?, origem = ?, ida = ?, volta = ?, "
                "ida_sai = ?, volta_chega = ? WHERE alvo_id = ? AND dia = ?",
                (novo["preco"], novo["terra"], novo["total"], novo["link"], novo["origem"], novo["ida"], novo["volta"],
                 novo.get("ida_sai"), novo.get("volta_chega"), linha["alvo_id"], linha["dia"]))
        conexao.commit()
    if mudaram:
        log.info("Histórico dos destinos: %s dias passados para a conta de ônibus nos dois sentidos", mudaram)
    return mudaram


def buscar_menor(conexao: sqlite3.Connection, alvo: dict, hoje: date, buscar=cotacoes.chamar_mcp,
                 origens: dict | None = None) -> dict | None:
    """A opção de menor custo total (passagem + ônibus de ida e volta até o aeroporto), entre as
    origens do destino, ou None se a Kiwi não achou nada. Uma origem que falha não para as outras."""
    origens = carregar_origens() if origens is None else origens
    candidatos = []
    for codigo in [o.strip() for o in alvo["origens"].split(",") if o.strip()]:
        try:
            candidatos += _buscar_origem(conexao, alvo, codigo, hoje, buscar)
        except Exception:  # noqa: BLE001
            log.warning("Kiwi falhou para %s -> %s", codigo, alvo["destino"], exc_info=True)
    return _menor_de_onibus(candidatos, origens)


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
            "INSERT INTO preco_alvo (alvo_id, dia, preco, terra, total, link, origem, ida, volta, ida_sai, volta_chega) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?) ON CONFLICT(alvo_id, dia) DO UPDATE SET preco = excluded.preco, "
            "terra = excluded.terra, total = excluded.total, link = excluded.link, origem = excluded.origem, "
            "ida = excluded.ida, volta = excluded.volta, ida_sai = excluded.ida_sai, "
            "volta_chega = excluded.volta_chega WHERE excluded.total < preco_alvo.total",
            (alvo["id"], hoje.isoformat(), achado["preco"], achado["terra"], achado["total"], achado["link"],
             achado["origem"], achado["ida"], achado["volta"], achado["ida_sai"], achado["volta_chega"]))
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

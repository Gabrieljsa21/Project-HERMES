"""O que saber para visitar cada lugar curtido: dias em que fecha, dias em que vale ir,
horário e se precisa de reserva ou ingresso antecipado.

O LLM pesquisa na web, em lotes de `LOTE` lugares, e devolve os dados com a URL que os
comprova. Fica em `pratico`, por lugar (vale para todas as viagens), e é refeito depois de
`VALIDADE_DIAS`. O roteiro usa os dias da semana (não marca um museu na segunda em que ele
fecha, nem o encontro de carros numa terça) e a lista "Antes de ir" usa as reservas.

Tipos de lugar aberto, que não fecham nem vendem ingresso (`TIPOS_SEM_PESQUISA`: bairro,
ponte, praia), não são pesquisados.
"""

import json
import re
import sqlite3
from datetime import date, datetime

from hermes import banco, llm, recomendacao
from hermes.provedores.base import Progresso
from hermes.traducao import MODELO

VALIDADE_DIAS = 60
LOTE = 5
TIPOS_SEM_PESQUISA = {"bairro", "ponte", "praia", "lago", "cachoeira"}
ANTECEDENCIA_MAXIMA = 400

PEDIDO = (
    "Hoje é {hoje}. Pesquise na web o que um turista precisa saber para visitar cada lugar ou evento da lista "
    "abaixo ({pais}). Prefira o site oficial de cada um. Responda só com JSON: {{\"itens\": [{{\"n\": número do "
    "item na lista, \"fecha\": dias da semana em que o lugar fecha toda semana, como números (0 = segunda, 1 = "
    "terça, 2 = quarta, 3 = quinta, 4 = sexta, 5 = sábado, 6 = domingo), ou [] se abre todos os dias ou é um lugar "
    "aberto, \"melhor\": dias da semana em que funciona ou vale a pena ir, quando são só alguns (um encontro de "
    "carros que acontece nas noites de sexta e sábado: [4, 5]), ou [], \"horario\": horário de visita no formato "
    "\"HH:MM-HH:MM\" ou null, \"reserva\": true se é preciso reservar ou comprar ingresso com antecedência (só "
    "vende antecipado, tem horário marcado ou costuma esgotar), senão false, \"antecedencia_dias\": com quantos "
    "dias de antecedência a venda ou a reserva abre, ou convém comprar (número), ou null, \"como\": uma frase "
    "curta em português do Brasil dizendo como e quando reservar, ou null, \"fonte\": URL da página que mostra "
    "isso, ou null}}]}}. Não invente: o que não achar fica [] ou null.\n\nLista:\n{lista}"
)


def _dias(valor) -> list[int]:
    if not isinstance(valor, list):
        return []
    return sorted({int(d) for d in valor if isinstance(d, (int, float)) and not isinstance(d, bool) and 0 <= d <= 6})


def validar(item: dict) -> dict:
    """Limpa a resposta de um lugar: só o que tem formato válido fica."""
    fecha, melhor = _dias(item.get("fecha")), _dias(item.get("melhor"))
    if len(fecha) >= 6:          # "fecha quase todo dia" é o caso de `melhor`, ou erro
        fecha = []
    if len(melhor) == 7:
        melhor = []
    fecha = [d for d in fecha if d not in melhor]
    horario = item.get("horario")
    if not isinstance(horario, str) or not re.fullmatch(r"\d{1,2}:\d{2}-\d{1,2}:\d{2}", horario.strip()):
        horario = None
    antecedencia = item.get("antecedencia_dias")
    if isinstance(antecedencia, bool) or not isinstance(antecedencia, (int, float)) \
            or not 0 <= antecedencia <= ANTECEDENCIA_MAXIMA:
        antecedencia = None
    como = item.get("como")
    fonte = item.get("fonte")
    return {
        "fecha": fecha, "melhor": melhor, "horario": horario.strip() if horario else None,
        "reserva": item.get("reserva") is True,
        "antecedencia_dias": int(antecedencia) if antecedencia is not None else None,
        "como": como.strip()[:240] if isinstance(como, str) and como.strip() else None,
        "fonte_url": fonte if isinstance(fonte, str) and fonte.startswith("http") else None,
    }


def todos(conexao: sqlite3.Connection) -> dict[str, dict]:
    """chave -> o que se sabe do lugar, com `fecha` e `melhor` já como listas."""
    with banco.trava:
        linhas = conexao.execute("SELECT * FROM pratico").fetchall()
    resultado = {}
    for linha in linhas:
        dado = dict(linha)
        dado["fecha"] = json.loads(dado["fecha"] or "[]")
        dado["melhor"] = json.loads(dado["melhor"] or "[]")
        dado["reserva"] = bool(dado["reserva"])
        resultado[dado["chave"]] = dado
    return resultado


def gravar(conexao: sqlite3.Connection, chave: str, dado: dict, agora: str | None = None) -> None:
    agora = agora or datetime.now().isoformat(timespec="seconds")
    with banco.trava:
        conexao.execute(
            "INSERT INTO pratico (chave, fecha, melhor, horario, reserva, antecedencia_dias, como, fonte_url, "
            "verificado_em) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?) ON CONFLICT(chave) DO UPDATE SET fecha = excluded.fecha, "
            "melhor = excluded.melhor, horario = excluded.horario, reserva = excluded.reserva, "
            "antecedencia_dias = excluded.antecedencia_dias, como = excluded.como, fonte_url = excluded.fonte_url, "
            "verificado_em = excluded.verificado_em",
            (chave, json.dumps(dado["fecha"]), json.dumps(dado["melhor"]), dado["horario"], int(dado["reserva"]),
             dado["antecedencia_dias"], dado["como"], dado["fonte_url"], agora))
        conexao.commit()


def pendentes(conexao: sqlite3.Connection, viagem_id: int, hoje: date | None = None) -> list[dict]:
    """Lugares e eventos curtidos da viagem sem pesquisa recente, dos mais famosos aos menos."""
    hoje = hoje or date.today()
    sabidos = todos(conexao)
    faltam = []
    for card in recomendacao.listar_cards(conexao, viagem_id, reacao="curtir"):
        if card["tipo"] in TIPOS_SEM_PESQUISA or card["latitude"] is None:
            continue
        dado = sabidos.get(card["chave"])
        if dado is None or (hoje - datetime.fromisoformat(dado["verificado_em"]).date()).days > VALIDADE_DIAS:
            faltam.append(card)
    return faltam


def atualizar(conexao: sqlite3.Connection, viagem_id: int, config_pais: dict, pais: str,
              progresso: Progresso = lambda mensagem: None) -> dict:
    """Pesquisa o que falta, em lotes. Devolve quantos lugares pesquisou e quantos pedem reserva."""
    fila = pendentes(conexao, viagem_id)
    pesquisados = reservas = 0
    for comeco in range(0, len(fila), LOTE):
        lote = fila[comeco:comeco + LOTE]
        progresso(f"Conferindo horários e reservas: {comeco + len(lote)}/{len(fila)}")
        lista = "\n".join(f"{n}. {c['nome']}" + (f" ({c['cidade']})" if c["cidade"] else "")
                          for n, c in enumerate(lote, start=1))
        try:
            resposta = llm.chamar_json([{"role": "user", "content": PEDIDO.format(
                hoje=date.today().isoformat(), pais=config_pais.get("nome", pais), lista=lista)}],
                MODELO, max_tokens=4000, busca_web=True)
        except llm.LimiteDiario:
            progresso("Conferência pausada: limite diário do Groq")
            break
        except Exception:  # noqa: BLE001  (um lote ruim não para os outros; fica para a próxima)
            continue
        for item in resposta.get("itens") or []:
            numero = item.get("n") if isinstance(item, dict) else None
            if not isinstance(numero, int) or not 1 <= numero <= len(lote):
                continue
            dado = validar(item)
            gravar(conexao, lote[numero - 1]["chave"], dado)
            pesquisados += 1
            reservas += dado["reserva"]
    return {"pesquisados": pesquisados, "reservas": reservas}

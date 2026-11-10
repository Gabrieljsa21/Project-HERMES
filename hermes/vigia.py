"""Vigia: uma vez por dia, confere o preço da passagem das viagens com data e os prazos
da lista "Antes de ir", e deixa avisos para o usuário.

- **Preço** (`viagem.alerta_preco`): consulta a Kiwi para as datas da viagem, guarda o menor
  preço do dia em `preco_voo` e avisa quando ele fica pelo menos `QUEDA_MINIMA` abaixo do
  menor preço já visto para as mesmas datas.
- **Prazos**: avisa uma vez quando a data de um item de "Antes de ir" chega.

Os avisos ficam em `aviso` (a tela inicial e as etapas mostram os não lidos). Com
`HERMES_DISCORD_WEBHOOK` no ambiente ou no `.env`, cada aviso novo também vai para o Discord.

Roda numa thread do servidor (`iniciar`), que acorda de hora em hora e só trabalha quando o
dia mudou. Viagem que já começou não é mais vigiada.
"""

import sqlite3
import threading
import time
from datetime import date, datetime

import httpx

from hermes import antes, banco, cotacoes, llm

QUEDA_MINIMA = 0.05
INTERVALO_S = 3600
ESPERA_INICIAL_S = 90


def avisar(conexao: sqlite3.Connection, viagem_id: int, tipo: str, chave: str, texto: str,
           link: str | None = None) -> bool:
    """Cria o aviso; False se já existia um igual (mesma viagem, tipo e chave)."""
    with banco.trava:
        cursor = conexao.execute(
            "INSERT OR IGNORE INTO aviso (viagem_id, tipo, chave, texto, link, criado_em) VALUES (?, ?, ?, ?, ?, ?)",
            (viagem_id, tipo, chave, texto, link, datetime.now().isoformat(timespec="seconds")))
        conexao.commit()
        return cursor.rowcount > 0


def avisos(conexao: sqlite3.Connection, viagem_id: int | None = None) -> list[dict]:
    """Avisos não lidos, do mais novo ao mais antigo."""
    with banco.trava:
        return [dict(l) for l in conexao.execute(
            "SELECT a.id, a.viagem_id, v.nome AS viagem, a.tipo, a.texto, a.link, a.criado_em FROM aviso a "
            "JOIN viagem v ON v.id = a.viagem_id WHERE a.lido = 0 AND (? IS NULL OR a.viagem_id = ?) "
            "ORDER BY a.id DESC", (viagem_id, viagem_id))]


def marcar_lido(conexao: sqlite3.Connection, aviso_id: int) -> None:
    with banco.trava:
        conexao.execute("UPDATE aviso SET lido = 1 WHERE id = ?", (aviso_id,))
        conexao.commit()


def _reais(valor: int) -> str:
    return f"R$ {valor:,.0f}".replace(",", ".")


def _viagens_futuras(conexao: sqlite3.Connection, hoje: date) -> list[dict]:
    with banco.trava:
        return [dict(l) for l in conexao.execute(
            "SELECT id, nome, pais, inicio, alerta_preco FROM viagem WHERE inicio IS NOT NULL AND inicio > ?",
            (hoje.isoformat(),))]


def conferir_preco(conexao: sqlite3.Connection, viagem: dict, config_pais: dict, hoje: date,
                   buscar=cotacoes.chamar_mcp) -> str | None:
    """Consulta a passagem da viagem, guarda o preço do dia e devolve o texto do aviso se caiu."""
    consulta = cotacoes.consulta_do_voo(conexao, viagem["id"], config_pais)
    if consulta is None:
        return None
    lista, _ = cotacoes.voos(conexao, consulta["origem"], consulta["destino"], consulta["ida"], consulta["volta"],
                             consulta["adultos"], buscar)
    if not lista:
        return None
    cotacoes.registrar_preco(conexao, viagem["id"], consulta, lista, hoje)
    atual = min(v["preco"] for v in lista)
    # Sem histórico das mesmas datas (ou a consulta mudou), hoje é só o ponto de partida.
    mesmos = [p["preco"] for p in cotacoes.historico_precos(conexao, viagem["id"]) if p["dia"] < hoje.isoformat()]
    if not mesmos or atual > min(mesmos) * (1 - QUEDA_MINIMA):
        return None
    texto = (f"{viagem['nome']}: a passagem de {consulta['origem']} para {consulta['destino']} caiu para "
             f"{_reais(atual)} (o menor preço visto antes era {_reais(min(mesmos))}).")
    link = min(lista, key=lambda v: v["preco"]).get("link")
    return texto if avisar(conexao, viagem["id"], "preco", f"{hoje.isoformat()}:{atual}", texto, link) else None


def conferir_prazos(conexao: sqlite3.Connection, viagem: dict, config_pais: dict, hoje: date) -> list[str]:
    """Avisa, uma vez por item, quando a data de um item de "Antes de ir" chega."""
    novos = []
    for item in antes.montar(conexao, viagem["id"], config_pais, hoje)["itens"]:
        if item["situacao"] != "agora":
            continue
        quando = f"{item['data'][8:10]}/{item['data'][5:7]}"
        texto = (f"{viagem['nome']}: {item['nome']}, reservar a partir de {quando}." if item["tipo"] == "reserva"
                 else f"{viagem['nome']}: {item['nome']}, até {quando}.")
        if item["texto"]:
            texto += f" {item['texto']}"
        if avisar(conexao, viagem["id"], "prazo", item["chave"], texto, item["url"]):
            novos.append(texto)
    return novos


def _enviar_discord(textos: list[str]) -> None:
    endereco = llm._ambiente().get("HERMES_DISCORD_WEBHOOK")  # noqa: SLF001  (mesma leitura de .env do LLM)
    if not endereco or not textos:
        return
    try:
        httpx.post(endereco, json={"content": "\n".join(f"✈️ {t}" for t in textos)[:1900]}, timeout=20)
    except httpx.HTTPError:
        pass  # sem Discord, o aviso continua na tela do HERMES


def rodar(conexao: sqlite3.Connection, paises: dict, hoje: date | None = None, buscar=cotacoes.chamar_mcp,
          enviar=_enviar_discord) -> list[str]:
    """Uma passada por todas as viagens futuras. Devolve os textos dos avisos novos."""
    hoje = hoje or date.today()
    novos = []
    for viagem in _viagens_futuras(conexao, hoje):
        config_pais = paises.get(viagem["pais"], {})
        if viagem["alerta_preco"]:
            try:
                texto = conferir_preco(conexao, viagem, config_pais, hoje, buscar)
                if texto:
                    novos.append(texto)
            except Exception:  # noqa: BLE001  (Kiwi fora do ar: tenta de novo amanhã)
                pass
        try:
            novos += conferir_prazos(conexao, viagem, config_pais, hoje)
        except Exception:  # noqa: BLE001
            pass
    enviar(novos)
    return novos


def iniciar(conexao: sqlite3.Connection, paises: dict) -> threading.Thread:
    """Thread do servidor: uma passada por dia."""
    def laco():
        time.sleep(ESPERA_INICIAL_S)
        ultimo = None
        while True:
            if ultimo != date.today():
                try:
                    rodar(conexao, paises)
                    ultimo = date.today()
                except Exception:  # noqa: BLE001  (a vigia nunca derruba o servidor)
                    pass
            time.sleep(INTERVALO_S)

    thread = threading.Thread(target=laco, daemon=True, name="vigia")
    thread.start()
    return thread


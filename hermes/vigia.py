"""Vigia: uma vez por dia, confere o preço da passagem das viagens com data e os prazos
da lista "Antes de ir", e deixa avisos para o usuário.

- **Preço** (`viagem.alerta_preco`): consulta a Kiwi para as datas da viagem, guarda o menor
  preço do dia em `preco_voo` e avisa quando ele é o menor já registrado pelo HERMES para as
  mesmas datas (abaixo de todos os dias anteriores). O primeiro dia é só o ponto de partida.
- **Prazos**: avisa uma vez quando a data de um item de "Antes de ir" chega.

Os avisos ficam em `aviso` (a tela inicial e as etapas mostram os não lidos) e também vão
para a Caixa de Avisos da GAIA: ela chama `POST /api/vigia` uma vez por dia (o que sobe o
HERMES e roda a passada, se ainda não rodou), pega os avisos ainda não enviados
(`pendentes_discord`, com o `tipo` para o título) e marca cada um como enviado
(`aviso.discord_em`). A caixa decide se eles também saem em toast ou no Discord.

Roda também numa thread do servidor (`iniciar`), que acorda de hora em hora e só trabalha
quando o dia mudou. As duas entradas usam a mesma trava, então a passada do dia não roda duas
vezes ao mesmo tempo. Viagem que já começou não é mais vigiada.
"""

import logging
import sqlite3
import threading
import time
from datetime import date, datetime

from hermes import antes, banco, cotacoes, destinos, fotos, osm
from hermes.formato import reais

log = logging.getLogger(__name__)

INTERVALO_S = 3600
ESPERA_INICIAL_S = 90

_trava_rodada = threading.Lock()


def avisar(conexao: sqlite3.Connection, viagem_id: int | None, tipo: str, chave: str, texto: str,
           link: str | None = None, alvo_id: int | None = None, fala: str | None = None) -> bool:
    """Cria o aviso; False se já existia um igual (mesma viagem ou destino vigiado, tipo e chave)."""
    with banco.trava:
        existe = conexao.execute(
            "SELECT 1 FROM aviso WHERE viagem_id IS ? AND alvo_id IS ? AND tipo = ? AND chave = ?",
            (viagem_id, alvo_id, tipo, chave)).fetchone()
        if existe:
            return False
        conexao.execute(
            "INSERT INTO aviso (viagem_id, alvo_id, tipo, chave, texto, link, criado_em, fala) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (viagem_id, alvo_id, tipo, chave, texto, link, datetime.now().isoformat(timespec="seconds"), fala))
        conexao.commit()
        return True


# Nome de quem gerou o aviso: a viagem ou o destino vigiado.
_ORIGEM = ("SELECT a.id, a.viagem_id, a.alvo_id, COALESCE(v.nome, d.nome) AS viagem, a.tipo, a.texto, a.link, "
           "a.criado_em, COALESCE(a.fala, a.texto) AS fala FROM aviso a LEFT JOIN viagem v ON v.id = a.viagem_id LEFT JOIN alvo_preco d ON d.id = a.alvo_id ")


def avisos(conexao: sqlite3.Connection, viagem_id: int | None = None) -> list[dict]:
    """Avisos não lidos, do mais novo ao mais antigo. Com `viagem_id`, só os daquela viagem.
    Destino que o usuário parou de vigiar não aparece."""
    with banco.trava:
        return [dict(l) for l in conexao.execute(
            _ORIGEM + "WHERE a.lido = 0 AND (? IS NULL OR a.viagem_id = ?) "
            "AND COALESCE(d.ativo, 1) = 1 ORDER BY a.id DESC", (viagem_id, viagem_id))]


def marcar_lido(conexao: sqlite3.Connection, aviso_id: int) -> None:
    with banco.trava:
        conexao.execute("UPDATE aviso SET lido = 1 WHERE id = ?", (aviso_id,))
        conexao.commit()


def pendentes_discord(conexao: sqlite3.Connection) -> list[dict]:
    """Avisos (preço e prazo) que ainda não foram para a GAIA, do mais antigo ao mais novo."""
    with banco.trava:
        return [dict(l) for l in conexao.execute(
            _ORIGEM + "WHERE a.discord_em IS NULL ORDER BY a.id")]


def marcar_enviado_discord(conexao: sqlite3.Connection, aviso_id: int) -> None:
    with banco.trava:
        conexao.execute("UPDATE aviso SET discord_em = ? WHERE id = ?",
                        (datetime.now().isoformat(timespec="seconds"), aviso_id))
        conexao.commit()


MESES = ("janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro",
         "novembro", "dezembro")


def _viagens_futuras(conexao: sqlite3.Connection, hoje: date) -> list[dict]:
    with banco.trava:
        return [dict(l) for l in conexao.execute(
            "SELECT id, nome, pais, inicio, alerta_preco FROM viagem WHERE inicio IS NOT NULL AND inicio > ?",
            (hoje.isoformat(),))]


def conferir_preco(conexao: sqlite3.Connection, viagem: dict, config_pais: dict, hoje: date,
                   buscar=cotacoes.chamar_mcp) -> str | None:
    """Consulta a passagem da viagem, guarda o preço do dia e devolve o texto do aviso se ele é o
    menor já registrado para as mesmas datas."""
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
    anteriores = [p["preco"] for p in cotacoes.historico_precos(conexao, viagem["id"]) if p["dia"] < hoje.isoformat()]
    if not anteriores or atual >= min(anteriores):
        return None
    ida, volta = consulta["ida"].strftime("%d/%m"), consulta["volta"].strftime("%d/%m")
    texto = (f"{viagem['nome']}: passagem de {consulta['origem']} para {consulta['destino']} ({ida} a {volta}) "
             f"no menor preço já visto, {reais(atual, 0)} (antes: {reais(min(anteriores), 0)}).")
    fala = f"A passagem da viagem {viagem['nome']} chegou ao menor preço já visto: {destinos.reais_falados(atual)}."
    link = min(lista, key=lambda v: v["preco"]).get("link")
    return texto if avisar(conexao, viagem["id"], "preco", f"{hoje.isoformat()}:{atual}", texto, link,
                           fala=fala) else None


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
        dia = f"{int(item['data'][8:10])} de {MESES[int(item['data'][5:7]) - 1]}"
        fala = (f"Viagem {viagem['nome']}: já dá para reservar {item['nome']}." if item["tipo"] == "reserva"
                else f"Viagem {viagem['nome']}: {item['nome']} até {dia}.")
        if avisar(conexao, viagem["id"], "prazo", item["chave"], texto, item["url"], fala=fala):
            novos.append(texto)
    return novos


def rodar(conexao: sqlite3.Connection, paises: dict, hoje: date | None = None,
          buscar=cotacoes.chamar_mcp) -> list[str]:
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
                log.warning("Preço da viagem %s não conferido", viagem["id"], exc_info=True)
        try:
            novos += conferir_prazos(conexao, viagem, config_pais, hoje)
        except Exception:  # noqa: BLE001
            log.warning("Prazos da viagem %s não conferidos", viagem["id"], exc_info=True)
        if config_pais.get("osm_regiao") and osm.precisa(conexao, viagem["id"], hoje):
            try:
                osm.importar_regiao(conexao, viagem["id"], config_pais=config_pais)
            except Exception:  # noqa: BLE001  (Overpass fora do ar: tenta de novo amanhã)
                log.warning("OSM da viagem %s não importado", viagem["id"], exc_info=True)
    # Destinos vigiados sem data (Japão, SP, Florianópolis): menor preço de 1 a 6 meses à frente.
    novos += destinos.rodar(conexao, hoje, lambda alvo_id, chave, texto, link, fala=None: avisar(
        conexao, None, "preco", chave, texto, link, alvo_id=alvo_id, fala=fala), buscar)
    log.info("Vigia de %s: %s viagens futuras, %s avisos novos", hoje.isoformat(),
             len(_viagens_futuras(conexao, hoje)), len(novos))
    return novos


def rodar_se_preciso(conexao: sqlite3.Connection, paises: dict) -> bool:
    """A passada de hoje, se ainda não rodou (o dia fica em `vigia_rodada`, para o reinício do
    servidor não repetir as consultas). Devolve True se rodou agora."""
    hoje = date.today().isoformat()
    with _trava_rodada:
        with banco.trava:
            if conexao.execute("SELECT 1 FROM vigia_rodada WHERE dia = ?", (hoje,)).fetchone():
                return False
        rodar(conexao, paises)
        with banco.trava:
            conexao.execute("INSERT OR REPLACE INTO vigia_rodada (dia, fim) VALUES (?, ?)",
                            (hoje, datetime.now().isoformat(timespec="seconds")))
            conexao.commit()
        return True


def completar_fotos(conexao: sqlite3.Connection) -> None:
    """Fotos dos lugares gravados antes da busca na Commons, dos que ficaram sem resposta e dos vencidos.
    Fora de `rodar`: leva minutos, e a GAIA espera a resposta de `POST /api/vigia`."""
    with banco.trava:
        com_lugares = [l["pais"] for l in conexao.execute("SELECT DISTINCT pais FROM atracao ORDER BY pais")]
    for pais in com_lugares:
        try:
            fotos.completar(conexao, pais)
        except Exception:  # noqa: BLE001  (Commons fora do ar: tenta de novo na próxima volta)
            log.warning("Fotos de %s não conferidas", pais, exc_info=True)


def iniciar(conexao: sqlite3.Connection, paises: dict) -> threading.Thread:
    """Thread do servidor: uma passada por dia."""
    def laco():
        time.sleep(ESPERA_INICIAL_S)
        while True:
            try:
                rodar_se_preciso(conexao, paises)
            except Exception:  # noqa: BLE001  (a vigia nunca derruba o servidor)
                log.exception("Falha na vigia diária")
            try:
                completar_fotos(conexao)
            except Exception:  # noqa: BLE001
                log.exception("Falha ao completar as fotos")
            time.sleep(INTERVALO_S)

    thread = threading.Thread(target=laco, daemon=True, name="vigia")
    thread.start()
    return thread

# componente: groq v2 (fonte: Project-GAIA/componentes/contas_groq.py; atualizar com scripts/componentes.py)
"""Rodízio de contas da Groq para LLM e Whisper, só com a biblioteca padrão.

O projeto lê as chaves onde quiser (o `.env` dele, o da GAIA) e entrega a
lista pronta; o componente escolhe a conta, troca quando uma falha e lembra
quem está em pausa:

    contas = Contas(separar_chaves(env.get("MEU_GROQ_API_KEY"), env.get("GROQ_API_KEY_LLM_EXTRAS")))
    dados = contas.chat_json({"model": "openai/gpt-oss-120b", "messages": [...], "reasoning_effort": "low"})
    texto = contas.chat({"model": "...", "messages": [...], "temperature": 0.8})
    fala = contas.transcrever(Path("audio.ogg"))["text"]

Regras (o melhor das quatro versões que existiam: GAIA, CALLIOPE, HERMES e THOTH):

- **Pausa por conta e modelo** (GAIA): o limite do gpt-oss não tira a conta do
  Whisper nem do llama; cada (chave, modelo) tem a sua pausa.
- **Ordem:** as contas livres primeiro, na ordem da lista; as em pausa depois,
  por quem libera antes. Conta esgotada não é tentada de novo a cada pedido.
- **429:** pausa pelo `retry-after` (CALLIOPE) ou, sem ele, pelo "try again in
  1m2s" da mensagem (GAIA); limite "per day" marca a pausa como diária.
- **401 e 403:** a chave sai da roda até o processo reiniciar (CALLIOPE).
- **5xx e erro de rede:** passa para a próxima conta, sem pausa (HERMES, THOTH).
- **Todas em pausa:** espera até `espera_maxima` segundos pela primeira que
  libera e tenta de novo, por até `rodadas` voltas; pausa maior que isso vira
  `GroqIndisponivel` na hora, sem prender quem chamou.
- **Todas no limite diário:** `LimiteDiario` (HERMES, THOTH): insistir só piora.
- **400 e outros 4xx:** `ErroGroq` com o status, para o projeto decidir (o
  gpt-oss às vezes falha no formato pedido e vale tentar de novo).

Sem `httpx` nem `requests`: `urllib` da biblioteca padrão, para servir a
qualquer projeto sem dependência nova. Certificado do Windows (proxy ou
antivírus que inspeciona HTTPS) é com o projeto: `truststore.inject_into_ssl()`
no ponto de entrada vale também para cá.

Nenhuma chave vai para o log: a conta aparece como "conta N", pela posição.

Componente do ecossistema (`Project-GAIA/docs/COMPONENTES.md`): cada projeto
guarda uma cópia idêntica; mudanças vão na fonte e se espalham pelo script.
"""

from __future__ import annotations

import json
import logging
import mimetypes
import re
import threading
import time
import urllib.error
import urllib.request
import uuid
from dataclasses import dataclass, field
from pathlib import Path

log = logging.getLogger(__name__)

URL_BASE = "https://api.groq.com/openai/v1"
MODELO_WHISPER = "whisper-large-v3-turbo"
PAUSA_PADRAO_S = 60.0   # 429 sem retry-after nem tempo na mensagem
AGENTE = "ecossistema-groq/2"   # o "Python-urllib" padrão pode ser barrado pelo Cloudflare


class SemChave(RuntimeError):
    """Nenhuma chave configurada, ou todas recusadas (401/403)."""


class LimiteDiario(RuntimeError):
    """Todas as contas bateram o limite diário do modelo."""


class GroqIndisponivel(RuntimeError):
    """Nenhuma conta respondeu: erro do servidor, rede ou pausa longa demais."""


class ErroGroq(RuntimeError):
    """Pedido recusado pela Groq (400 e outros 4xx): o problema é o pedido, não a conta."""

    def __init__(self, status: int, texto: str) -> None:
        super().__init__(f"Groq HTTP {status}: {texto[:300]}")
        self.status = status
        self.texto = texto


@dataclass
class Resposta:
    status: int
    texto: str = ""
    cabecalhos: dict = field(default_factory=dict)   # nomes em minúsculas

    def json(self):
        return json.loads(self.texto)


def enviar(url: str, chave: str, corpo: bytes, tipo: str, timeout: float) -> Resposta:
    """Um POST com uma chave. Erro HTTP volta como `Resposta`; erro de rede sobe
    como `OSError` (`URLError` e `TimeoutError` são filhos dele)."""
    pedido = urllib.request.Request(url, data=corpo, method="POST", headers={
        "Authorization": f"Bearer {chave}", "Content-Type": tipo, "User-Agent": AGENTE})
    try:
        with urllib.request.urlopen(pedido, timeout=timeout) as r:
            return Resposta(r.status, r.read().decode("utf-8", "replace"), {k.lower(): v for k, v in r.headers.items()})
    except urllib.error.HTTPError as erro:
        with erro:
            return Resposta(erro.code, erro.read().decode("utf-8", "replace"),
                            {k.lower(): v for k, v in (erro.headers or {}).items()})


def multipart(campos: list[tuple[str, str]], nome_arquivo: str, dados: bytes) -> tuple[bytes, str]:
    """Corpo `multipart/form-data` com os campos e o arquivo (`file`), e o tipo com o limite."""
    limite = uuid.uuid4().hex
    partes = [f'--{limite}\r\nContent-Disposition: form-data; name="{nome}"\r\n\r\n{valor}\r\n'.encode()
              for nome, valor in campos]
    tipo_arquivo = mimetypes.guess_type(nome_arquivo)[0] or "application/octet-stream"
    nome_seguro = nome_arquivo.replace('"', "")
    partes.append(f'--{limite}\r\nContent-Disposition: form-data; name="file"; filename="{nome_seguro}"\r\n'
                  f"Content-Type: {tipo_arquivo}\r\n\r\n".encode() + dados + b"\r\n")
    partes.append(f"--{limite}--\r\n".encode())
    return b"".join(partes), f"multipart/form-data; boundary={limite}"


def separar_chaves(*valores: str | None) -> list[str]:
    """Lista de chaves sem repetição, na ordem. Cada valor é uma chave ou uma
    lista separada por vírgula, com ou sem e-mail na frente ("email:chave")."""
    vistas: list[str] = []
    for valor in valores:
        for item in (valor or "").split(","):
            chave = item.split(":", 1)[-1].strip()
            if chave and chave not in vistas:
                vistas.append(chave)
    return vistas


def extrair_json(texto: str) -> dict:
    """JSON da resposta, tolerando cercas de código e texto em volta (com
    ferramentas, como a busca web, o modo JSON não vale)."""
    try:
        return json.loads(texto)
    except (TypeError, ValueError):
        pass
    inicio, fim = (texto or "").find("{"), (texto or "").rfind("}")
    if inicio < 0 or fim <= inicio:
        raise ValueError("Resposta sem JSON")
    return json.loads(texto[inicio:fim + 1])


def segundos_de_espera(resposta: Resposta, padrao: float = PAUSA_PADRAO_S) -> float:
    """Quanto pausar a conta depois de um 429: `retry-after`, senão o tempo da
    mensagem ("Please try again in 7m12.5s"), senão `padrao`."""
    try:
        return max(float(resposta.cabecalhos.get("retry-after")), 1.0)
    except (TypeError, ValueError):
        pass
    achado = re.search(r"try again in (?:(\d+)h)?(?:(\d+)m)?([\d.]+)s", resposta.texto or "")
    if not achado:
        return padrao
    horas, minutos, segundos = (float(g) if g else 0.0 for g in achado.groups())
    return max(horas * 3600 + minutos * 60 + segundos, 1.0)


class Contas:
    """Chaves da Groq em ordem de preferência, com a pausa de cada uma por modelo.

    Uma instância por processo: o estado das pausas vale para todos os pedidos
    (e threads) que a usam."""

    def __init__(self, chaves: list[str], *, espera_maxima: float = 30.0, rodadas: int = 3,
                 timeout: float = 90.0) -> None:
        self.chaves = separar_chaves(*chaves)
        self.espera_maxima = espera_maxima
        self.rodadas = rodadas
        self.timeout = timeout
        self._pausa: dict[tuple[str, str], float] = {}   # (chave, modelo) -> livre em
        self._diaria: set[tuple[str, str]] = set()       # pausas que são do limite diário
        self._recusadas: set[str] = set()
        self._trava = threading.Lock()

    def __len__(self) -> int:
        return len(self.chaves)

    def __bool__(self) -> bool:
        return bool(self.chaves)

    # ---- estado das contas ----

    def _nome(self, chave: str) -> str:
        return f"conta {self.chaves.index(chave) + 1}"

    def livre_em(self, chave: str, modelo: str) -> float:
        return float("inf") if chave in self._recusadas else self._pausa.get((chave, modelo), 0.0)

    def ordem(self, modelo: str) -> list[str]:
        """Contas utilizáveis para o modelo: livres primeiro (na ordem da lista),
        depois as em pausa, por quem libera antes."""
        agora = time.time()
        uteis = [c for c in self.chaves if c not in self._recusadas]
        livres = [c for c in uteis if self.livre_em(c, modelo) <= agora]
        pausadas = sorted((c for c in uteis if self.livre_em(c, modelo) > agora), key=lambda c: self.livre_em(c, modelo))
        return livres + pausadas

    def pausar(self, chave: str, modelo: str, segundos: float, diaria: bool = False) -> None:
        with self._trava:
            self._pausa[(chave, modelo)] = time.time() + segundos
            (self._diaria.add if diaria else self._diaria.discard)((chave, modelo))
        log.warning("Groq: %s no limite %sdo %s; pausa de %.0f s",
                    self._nome(chave), "diário " if diaria else "", modelo, segundos)

    def recusar(self, chave: str, status: int) -> None:
        with self._trava:
            self._recusadas.add(chave)
        log.error("Groq: %s recusada (HTTP %d); fora da roda até reiniciar", self._nome(chave), status)

    def _liberar(self, chave: str, modelo: str) -> None:
        with self._trava:
            self._pausa.pop((chave, modelo), None)
            self._diaria.discard((chave, modelo))

    def _todas_no_limite_diario(self, ordem: list[str], modelo: str) -> bool:
        agora = time.time()
        return bool(ordem) and all((c, modelo) in self._diaria and self.livre_em(c, modelo) > agora for c in ordem)

    # ---- pedido ----

    def pedir(self, caminho: str, modelo: str, corpo: bytes, tipo: str, *, timeout: float | None = None) -> Resposta:
        """POST em `URL_BASE + caminho` com a primeira conta que responder."""
        if not self.chaves:
            raise SemChave("Nenhuma chave da Groq configurada")
        ultimo_erro = "sem resposta"
        for _rodada in range(self.rodadas):
            ordem = self.ordem(modelo)
            if not ordem:
                raise SemChave("Todas as chaves da Groq foram recusadas (401/403)")
            if self._todas_no_limite_diario(ordem, modelo):
                raise LimiteDiario(f"Limite diário do {modelo} esgotado em todas as contas")
            agora = time.time()
            espera = self.livre_em(ordem[0], modelo) - agora
            liberadas_ate = agora + max(espera, 0.0)   # quem libera até o fim da espera entra nesta rodada
            if espera > 0:
                if espera > self.espera_maxima:
                    raise GroqIndisponivel(f"Todas as contas da Groq em pausa no {modelo} por mais {espera:.0f} s")
                log.warning("Groq: todas as contas em pausa no %s; esperando %.0f s", modelo, espera)
                time.sleep(espera)
            for chave in ordem:
                if self.livre_em(chave, modelo) > max(liberadas_ate, time.time()):
                    break   # o resto da lista está em pausa: próxima rodada
                try:
                    resposta = enviar(URL_BASE + caminho, chave, corpo, tipo, timeout or self.timeout)
                except OSError as erro:
                    ultimo_erro = type(erro).__name__
                    log.warning("Groq: %s sem resposta (%s)", self._nome(chave), ultimo_erro)
                    continue
                status = resposta.status
                if status == 429:
                    ultimo_erro = "HTTP 429"
                    self.pausar(chave, modelo, segundos_de_espera(resposta), diaria="per day" in resposta.texto)
                    continue
                if status in (401, 403):
                    ultimo_erro = f"HTTP {status}"
                    self.recusar(chave, status)
                    continue
                if status >= 500:
                    ultimo_erro = f"HTTP {status}"
                    log.warning("Groq: %s com erro do servidor (HTTP %d)", self._nome(chave), status)
                    continue
                if status >= 400:
                    raise ErroGroq(status, resposta.texto)
                self._liberar(chave, modelo)
                return resposta
        if self._todas_no_limite_diario(self.ordem(modelo), modelo):
            raise LimiteDiario(f"Limite diário do {modelo} esgotado em todas as contas")
        raise GroqIndisponivel(f"Groq indisponível em todas as contas ({ultimo_erro})")

    # ---- atalhos ----

    def chat(self, corpo: dict, *, timeout: float | None = None) -> str:
        """Texto da resposta do chat (`corpo` no formato da API da OpenAI)."""
        resposta = self.pedir("/chat/completions", corpo["model"], json.dumps(corpo).encode("utf-8"),
                              "application/json", timeout=timeout)
        return (resposta.json()["choices"][0]["message"].get("content") or "").strip()

    def chat_json(self, corpo: dict, *, timeout: float | None = None) -> dict:
        """Resposta em JSON. Sem ferramentas, liga o modo JSON; com elas (busca
        web), o JSON é tirado do texto."""
        if "tools" not in corpo:
            corpo = {"response_format": {"type": "json_object"}, **corpo}
        return extrair_json(self.chat(corpo, timeout=timeout) or "{}")

    def transcrever(self, arquivo: Path, modelo: str = MODELO_WHISPER, *, idioma: str | None = "pt",
                    formato: str = "json", prompt: str | None = None, palavras: bool = False,
                    timeout: float | None = 300.0) -> dict:
        """Resposta do Whisper como dict (`text`; com `formato="verbose_json"`,
        também `segments`, e com `palavras`, `words`)."""
        arquivo = Path(arquivo)
        campos = [("model", modelo), ("response_format", formato)]
        if idioma:
            campos.append(("language", idioma))
        if prompt:
            campos.append(("prompt", prompt))
        if palavras:
            campos.append(("timestamp_granularities[]", "word"))
        corpo, tipo = multipart(campos, arquivo.name, arquivo.read_bytes())
        return self.pedir("/audio/transcriptions", modelo, corpo, tipo, timeout=timeout).json()

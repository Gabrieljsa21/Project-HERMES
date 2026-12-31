"""Escuta do HERMES no IP do Tailscale, ao lado do 127.0.0.1, para o celular abrir a viagem de qualquer rede.

Até a 0.44.0 o servidor escutava em `0.0.0.0`: quem estivesse na mesma rede (Wi-Fi, VPN de jogo) lia e mudava as
viagens. Agora só os aparelhos do Tailscale do usuário chegam nele. Sem Tailscale, fica só neste PC. Ele pode subir
depois do HERMES ou cair no meio: a thread confere de tempos em tempos e volta a escutar.
"""

import logging
import os
import shutil
import socket
import subprocess
import threading
import time

import uvicorn

log = logging.getLogger(__name__)

CONFERIR_S = 30
_EXE = r"C:\Program Files\Tailscale\tailscale.exe"
_SEM_JANELA = getattr(subprocess, "CREATE_NO_WINDOW", 0)

_ip_atual: str | None = None


def ip_atual() -> str | None:
    """IP em que o celular alcança o HERMES agora, ou None."""
    return _ip_atual


def hosts() -> tuple[str, ...]:
    """Nomes extras que a trava de Host aceita (`guarda_local`)."""
    return (_ip_atual,) if _ip_atual else ()


def ip_do_tailscale() -> str | None:
    exe = _EXE if os.path.exists(_EXE) else shutil.which("tailscale")
    if not exe:
        return None
    try:
        saida = subprocess.run([exe, "ip", "-4"], capture_output=True, text=True, timeout=10, creationflags=_SEM_JANELA)
    except (OSError, subprocess.TimeoutExpired):
        return None
    linhas = saida.stdout.split()
    return linhas[0] if saida.returncode == 0 and linhas else None


def _escutar(app, ip: str, porta: int) -> None:
    """Atende em `ip` até o Tailscale cair ou mudar de endereço."""
    global _ip_atual
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind((ip, porta))
        servidor = uvicorn.Server(uvicorn.Config(app, lifespan="off", log_config=None, timeout_graceful_shutdown=2))
        thread = threading.Thread(target=servidor.run, kwargs={"sockets": [sock]}, daemon=True, name="hermes-tailscale")
        _ip_atual = ip
        thread.start()
        log.info("HERMES no Tailscale em http://%s:%s", ip, porta)
        try:
            while thread.is_alive():
                thread.join(CONFERIR_S)
                if thread.is_alive() and ip_do_tailscale() != ip:
                    log.warning("O Tailscale caiu ou mudou de endereço; refazendo a escuta")
                    break
        finally:
            _ip_atual = None
            servidor.should_exit = True
            thread.join(5)


def _vigiar(app, porta: int) -> None:
    avisado = False
    while True:
        ip = ip_do_tailscale()
        if ip:
            try:
                _escutar(app, ip, porta)
                avisado = False
            except OSError as erro:
                if not avisado:
                    log.warning("O HERMES não escutou no Tailscale (%s:%s): %s", ip, porta, erro)
                avisado = True
        time.sleep(CONFERIR_S)


def iniciar(app, porta: int) -> None:
    threading.Thread(target=_vigiar, args=(app, porta), daemon=True, name="hermes-celular").start()

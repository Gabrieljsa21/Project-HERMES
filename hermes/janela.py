"""Janela própria do HERMES (`python -m hermes.janela`).

Padrão do ecossistema (2026-11-14): página de satélite abre em janela própria do
Windows (WebView2, o motor do Edge, via pywebview), nunca no navegador nem dentro
da GAIA. Mesmo jeito do CLIO e da ARTEMIS.

O HERMES trabalha em segundo plano (a vigia confere a passagem e os prazos uma vez
por dia), então a janela é um processo à parte: fechar a janela não para o
servidor. Se o servidor não estiver de pé, a janela o sobe (`hermes.main`, sem
console) e mostra "Abrindo o HERMES..." até a API responder.

Uma janela só: abrir de novo traz a que já está aberta para a frente. Links para
outros sites (Kiwi, Trivago, Google Maps, fontes) abrem no navegador, onde o
usuário tem a sessão desses sites; os arquivos de "Levar no celular" são baixados
pela própria janela.
"""

import ctypes
import html
import logging
import os
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

from hermes import registro
from hermes.config import PASTA_DADOS, PORTA, RAIZ

log = logging.getLogger(__name__)

TITULO = "HERMES"
ID_APP_WINDOWS = "Nordware.Hermes"   # agrupa a janela na barra de tarefas com o ícone dela
URL = f"http://127.0.0.1:{PORTA}/"
CAMINHO_ICO = RAIZ / "assets" / "icone_hermes.ico"
CAMINHO_PNG = RAIZ / "assets" / "icone_hermes.png"
ESPERA_MAXIMA_S = 60
_FLAGS_SEM_CONSOLE = 0x08000000 | 0x00000200   # CREATE_NO_WINDOW | CREATE_NEW_PROCESS_GROUP

# Tela enquanto o servidor sobe (a janela aparece na hora).
_CARREGANDO = """<!doctype html><html><body style="margin:0;height:100vh;display:flex;align-items:center;
justify-content:center;background:#0d0d0f;color:#8f8d8a;font:15px 'Segoe UI',sans-serif">Abrindo o HERMES...</body></html>"""


def servidor_respondendo() -> bool:
    try:
        with urllib.request.urlopen(f"{URL}api/saude", timeout=1) as resposta:
            return resposta.status == 200
    except OSError:
        return False


def _python_sem_console() -> str:
    pythonw = Path(sys.executable).with_name("pythonw.exe")
    return str(pythonw if pythonw.exists() else sys.executable)


def subir_servidor() -> None:
    """Sobe `hermes.main` num processo à parte, sem console, se ele não estiver respondendo."""
    if servidor_respondendo():
        return
    subprocess.Popen([_python_sem_console(), "-m", "hermes.main"], cwd=str(RAIZ), close_fds=True,
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                     creationflags=_FLAGS_SEM_CONSOLE)


def _janela_existente() -> int:
    return ctypes.windll.user32.FindWindowW(None, TITULO)


def trazer_para_frente(hwnd: int) -> None:
    user32 = ctypes.windll.user32
    user32.ShowWindow(hwnd, 9)   # SW_RESTORE
    user32.SetForegroundWindow(hwnd)


def _garantir_ico() -> None:
    """O Windows pede `.ico` para o ícone da janela; gera do PNG do emblema, se houver."""
    if CAMINHO_ICO.exists() or not CAMINHO_PNG.exists():
        return
    try:
        from PIL import Image
        Image.open(CAMINHO_PNG).save(CAMINHO_ICO, sizes=[(16, 16), (32, 32), (48, 48), (256, 256)])
    except Exception:  # noqa: BLE001  (sem Pillow ou PNG ruim: fica o ícone padrão)
        pass


def _definir_icone() -> None:
    if not CAMINHO_ICO.exists():
        return
    user32 = ctypes.windll.user32
    hwnd = _janela_existente()
    if not hwnd:
        return
    for tamanho, tipo in ((16, 0), (32, 1)):   # ICON_SMALL, ICON_BIG
        handle = user32.LoadImageW(None, str(CAMINHO_ICO), 1, tamanho, tamanho, 0x10)   # IMAGE_ICON, LR_LOADFROMFILE
        if handle:
            user32.SendMessageW(hwnd, 0x80, tipo, handle)   # WM_SETICON


def main() -> None:
    hwnd = _janela_existente()
    if hwnd:
        trazer_para_frente(hwnd)
        return
    import webview

    pasta_logs = registro.configurar("HERMES")
    os.chdir(RAIZ)
    PASTA_DADOS.mkdir(parents=True, exist_ok=True)
    subir_servidor()
    _garantir_ico()
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(ID_APP_WINDOWS)
    except (AttributeError, OSError):
        pass
    webview.settings["ALLOW_DOWNLOADS"] = True                # calendário, mapa e página do roteiro
    webview.settings["OPEN_EXTERNAL_LINKS_IN_BROWSER"] = True  # Kiwi, Trivago, mapas: no navegador
    janela = webview.create_window(TITULO, html=_CARREGANDO, width=520, height=900, min_size=(380, 600),
                                   background_color="#0d0d0f", text_select=True)

    def _quando_abrir():
        _definir_icone()
        limite = time.monotonic() + ESPERA_MAXIMA_S
        while not servidor_respondendo() and time.monotonic() < limite:
            time.sleep(0.3)
        if servidor_respondendo():
            janela.load_url(URL)
        else:
            log.error("Servidor não respondeu em %s s", ESPERA_MAXIMA_S)
            janela.load_html(_CARREGANDO.replace(
                "Abrindo o HERMES...", f"O HERMES não respondeu. Veja o log em {html.escape(str(pasta_logs))}"))

    webview.start(_quando_abrir, gui="edgechromium", private_mode=False, storage_path=str(PASTA_DADOS / "janela"))


if __name__ == "__main__":
    main()

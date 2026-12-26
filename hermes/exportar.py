"""Exporta o roteiro para usar no celular, sem depender do HERMES ligado.

- `ics`: um compromisso de dia inteiro por dia da viagem (título do dia, lugares na ordem e o
  link da rota), para importar no Google Agenda ou no calendário do celular;
- `kml`: um ponto por lugar, em pastas por dia, para importar no Google My Maps (e ver no
  Google Maps do celular, inclusive com o mapa baixado);
- `html`: uma página só, sem scripts nem imagens, com os dias, os links das rotas e a lista
  "Antes de ir";
- `pdf`: a mesma página, em A4 com fundo claro, impressa pelo Edge do Windows sem abrir janela.
"""

import logging
import os
import subprocess
import tempfile
import threading
import time
from datetime import date, datetime, timedelta
from html import escape
from pathlib import Path
from xml.sax.saxutils import escape as escape_xml

from hermes.formato import numero

log = logging.getLogger(__name__)

ESPERA_PDF_S = 60
_SEM_CONSOLE = getattr(subprocess, "CREATE_NO_WINDOW", 0)
_um_pdf_por_vez = threading.Lock()      # cada PDF abre um Edge: dois cliques não abrem dois


def _data_curta(iso: str) -> str:
    return f"{iso[8:10]}/{iso[5:7]}"


def _horas(valor: float) -> str:
    return f"{numero(valor, 2, zeros=False)} h"


def _com_hora(item: dict) -> str:
    """O nome com a hora prevista de chegada na frente, como na tela do roteiro."""
    return f"{item['hora']} {item['nome']}" if item.get("hora") else item["nome"]


def _detalhe(item: dict) -> str:
    partes = [item.get("tipo_nome") or item.get("categoria_nome"), _horas(item["horas"]),
              f"em {item['bairro']}" if item.get("bairro") else item.get("cidade"),
              f"abre {item['horario'].replace('-', ' às ')}" if item.get("horario") else None,
              "reserva antecipada" if item.get("reserva") else None]
    return " · ".join(p for p in partes if p)


def _texto_ics(texto: str) -> str:
    return texto.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")


def _dobrar(linha: str) -> str:
    """Linhas do iCalendar têm no máximo 75 octetos; a continuação começa com espaço."""
    dados, partes = linha.encode("utf-8"), []
    while len(dados) > 73:
        corte = 73
        while (dados[corte] & 0xC0) == 0x80:     # não corta no meio de um caractere
            corte -= 1
        partes.append(dados[:corte].decode("utf-8"))
        dados = dados[corte:]
    partes.append(dados.decode("utf-8"))
    return "\r\n ".join(partes)


def ics(roteiro: dict, nome: str, viagem_id: int) -> str:
    carimbo = datetime.now().strftime("%Y%m%dT%H%M%S")
    linhas = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//HERMES//Roteiro//PT", "CALSCALE:GREGORIAN",
              f"X-WR-CALNAME:{_texto_ics(nome)}"]
    for dia in roteiro["dias"]:
        inicio = date.fromisoformat(dia["data"])
        descricao = [f"{n}. {_com_hora(i)} ({_detalhe(i)})" for n, i in enumerate(dia["itens"], start=1)]
        if dia["noite"]:
            descricao += ["", "Noite:"] + [f"- {_com_hora(i)} ({_detalhe(i)})" for i in dia["noite"]]
        if dia["mapa"]:
            descricao += ["", f"Rota: {dia['mapa']}"]
        linhas += [
            "BEGIN:VEVENT", f"UID:hermes-{viagem_id}-dia-{dia['numero']}@hermes", f"DTSTAMP:{carimbo}",
            f"DTSTART;VALUE=DATE:{inicio.strftime('%Y%m%d')}",
            f"DTEND;VALUE=DATE:{(inicio + timedelta(days=1)).strftime('%Y%m%d')}",
            f"SUMMARY:{_texto_ics(f'{nome} · Dia {dia['numero']}: {dia['titulo']}')}",
            f"DESCRIPTION:{_texto_ics(chr(10).join(descricao) or 'Dia livre')}",
            "TRANSP:TRANSPARENT", "END:VEVENT",
        ]
    linhas.append("END:VCALENDAR")
    return "\r\n".join(_dobrar(l) for l in linhas) + "\r\n"


def kml(roteiro: dict, nome: str) -> str:
    pastas = []
    for dia in roteiro["dias"]:
        pontos = []
        for ordem, item in enumerate(dia["itens"] + dia["noite"], start=1):
            if item.get("latitude") is None:
                continue
            noite = " (noite)" if item in dia["noite"] else ""
            quando = f"Dia {dia['numero']}, {_data_curta(dia['data'])} ({dia['semana']})" + (
                f", às {item['hora']}" if item.get("hora") else "")
            pontos.append(
                f"<Placemark><name>{escape_xml(f'{dia['numero']}.{ordem} {item['nome']}{noite}')}</name>"
                f"<description>{escape_xml(f'{quando} · {_detalhe(item)}')}"
                f"</description><Point><coordinates>{item['longitude']:.6f},{item['latitude']:.6f},0</coordinates></Point>"
                "</Placemark>")
        if pontos:
            titulo = f"Dia {dia['numero']} · {_data_curta(dia['data'])} · {dia['titulo']}"
            pastas.append(f"<Folder><name>{escape_xml(titulo)}</name>{''.join(pontos)}</Folder>")
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<kml xmlns="http://www.opengis.net/kml/2.2"><Document>'
            f"<name>{escape_xml(nome)}</name>{''.join(pastas)}</Document></kml>\n")


_ESTILO = """
body{font-family:system-ui,-apple-system,"Segoe UI",sans-serif;margin:0;padding:16px;background:#0f1320;color:#e8ecf5;line-height:1.45}
main{max-width:720px;margin:0 auto}
h1{font-size:1.4rem;margin:0 0 4px}h2{font-size:1.05rem;margin:0 0 6px;color:#e3c46a}
p.sub{color:#9aa3b8;margin:0 0 16px}
section{background:#171c2e;border:1px solid #262c44;border-radius:12px;padding:12px 14px;margin:0 0 12px}
ol,ul{margin:6px 0 0;padding-left:22px}li{margin:4px 0}
small{color:#9aa3b8}a{color:#8fb4ff}
.noite{margin-top:8px;padding-top:8px;border-top:1px dashed #33395a}
.aviso{color:#ffb86b}.hora{color:#e3c46a}
@page{size:A4;margin:14mm 14mm 16mm;@bottom-right{content:counter(page) " de " counter(pages);font:9pt "Segoe UI",sans-serif;color:#555}}
@media print{
body{background:#fff;color:#111;padding:0;font-size:10.5pt}main{max-width:none}
section{background:#fff;border-color:#bbb;break-inside:avoid}h2{color:#111;break-after:avoid}li{break-inside:avoid}
small,p.sub{color:#444}a{color:#1a3f8f}.hora{color:#7a5a00}.aviso{color:#8a4b00}.noite{border-color:#999}
}
"""


def html(roteiro: dict, antes: dict, nome: str) -> str:
    def item_html(item: dict) -> str:
        hora = f"<span class=\"hora\">{escape(item['hora'])}</span> " if item.get("hora") else ""
        return f"<li><strong>{hora}{escape(item['nome'])}</strong><br><small>{escape(_detalhe(item))}</small></li>"

    blocos = []
    for dia in roteiro["dias"]:
        corpo = (f"<ol>{''.join(item_html(i) for i in dia['itens'])}</ol>" if dia["itens"]
                 else "")
        if dia["noite"]:
            corpo += f"<div class=\"noite\"><small>Noite</small><ul>{''.join(item_html(i) for i in dia['noite'])}</ul></div>"
        if dia["mapa"]:
            corpo += f"<p><a href=\"{escape(dia['mapa'])}\">Abrir a rota do dia no Google Maps</a></p>"
        resumo = " · ".join(p for p in (f"{_horas(dia['horas'])} de passeio" if dia["horas"] else "Dia livre",
                                        escape(dia["base"]) if dia.get("base") else None) if p)
        blocos.append(f"<section><h2>Dia {dia['numero']} · {_data_curta(dia['data'])} ({dia['semana']}) · "
                      f"{escape(dia['titulo'])}</h2><small>{resumo}</small>{corpo}</section>")
    pendencias = [i for i in antes["itens"] if i["situacao"] != "feito"]
    if pendencias:
        linhas = "".join(
            f"<li><strong>{escape(i['nome'])}</strong> · {'a partir de' if i['tipo'] == 'reserva' else 'até'} "
            f"{_data_curta(i['data'])}" + (f"<br><small>{escape(i['texto'])}</small>" if i["texto"] else "")
            + (f" <a href=\"{escape(i['url'])}\">site</a>" if i["url"] else "") + "</li>" for i in pendencias)
        blocos.append(f"<section><h2>Antes de ir</h2><ul>{linhas}</ul></section>")
    avisos = "".join(f"<p class=\"aviso\">{escape(a)}</p>" for a in roteiro["avisos"])
    sugestao = "" if roteiro["datas_definidas"] else " (datas sugeridas)"
    return (
        "<!doctype html><html lang=\"pt-BR\"><head><meta charset=\"utf-8\">"
        "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">"
        f"<title>{escape(nome)}</title><style>{_ESTILO}</style></head><body><main>"
        f"<h1>{escape(nome)}</h1><p class=\"sub\">{roteiro['numero_dias']} dias, de {_data_curta(roteiro['inicio'])} a "
        f"{_data_curta(roteiro['fim'])}{sugestao}" + (f", a partir de {escape(roteiro['cidade'])}" if roteiro["cidade"] else "")
        + f"</p>{avisos}{''.join(blocos)}<p class=\"sub\">Feito pelo HERMES em {date.today().strftime('%d/%m/%Y')}.</p>"
        "</main></body></html>")


class SemPdf(RuntimeError):
    """O PDF não saiu; o texto é o que a tela mostra."""


def _edge() -> Path | None:
    pastas = (os.environ.get(v) for v in ("ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA"))
    caminhos = (Path(p) / "Microsoft" / "Edge" / "Application" / "msedge.exe" for p in pastas if p)
    return next((c for c in caminhos if c.exists()), None)


def pdf(pagina: str) -> bytes:
    """Imprime a página de `html` em PDF com o Edge sem janela, num perfil temporário (o do
    usuário fica intocado). A página e o PDF ficam só na pasta temporária, apagada no fim."""
    edge = _edge()
    if edge is None:
        raise SemPdf("O PDF precisa do Microsoft Edge instalado no PC. Baixe a página.")
    with _um_pdf_por_vez, tempfile.TemporaryDirectory(prefix="hermes-pdf-", ignore_cleanup_errors=True) as pasta:
        origem, destino = Path(pasta) / "roteiro.html", Path(pasta) / "roteiro.pdf"
        origem.write_text(pagina, encoding="utf-8")
        comeco = time.monotonic()
        try:
            saida = subprocess.run(
                [str(edge), "--headless=new", "--disable-gpu", "--no-first-run", "--disable-extensions",
                 "--no-pdf-header-footer", f"--user-data-dir={Path(pasta) / 'perfil'}",
                 f"--print-to-pdf={destino}", origem.as_uri()],
                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
                timeout=ESPERA_PDF_S, creationflags=_SEM_CONSOLE)
        except (OSError, subprocess.TimeoutExpired) as erro:
            log.exception("O Edge não gerou o PDF")
            raise SemPdf("O PDF não ficou pronto. Tente de novo ou baixe a página.") from erro
        dados = destino.read_bytes() if destino.exists() else b""
        if not dados.startswith(b"%PDF"):
            log.error("O Edge saiu com %s e sem PDF: %s", saida.returncode,
                      saida.stderr.decode("utf-8", "replace")[-500:])
            raise SemPdf("O PDF não ficou pronto. Tente de novo ou baixe a página.")
        log.info("PDF do roteiro pronto em %.1f s (%d KB)", time.monotonic() - comeco, len(dados) // 1024)
        return dados

"""Exporta o roteiro para usar no celular, sem depender do HERMES ligado.

- `ics`: um compromisso de dia inteiro por dia da viagem (título do dia, lugares na ordem e o
  link da rota), para importar no Google Agenda ou no calendário do celular;
- `kml`: um ponto por lugar, em pastas por dia, para importar no Google My Maps (e ver no
  Google Maps do celular, inclusive com o mapa baixado);
- `html`: uma página só, sem scripts nem imagens, com os dias, os links das rotas e a lista
  "Antes de ir": dá para salvar no celular ou imprimir em PDF.
"""

from datetime import date, datetime, timedelta
from html import escape
from xml.sax.saxutils import escape as escape_xml


def _data_curta(iso: str) -> str:
    return f"{iso[8:10]}/{iso[5:7]}"


def _horas(valor: float) -> str:
    return f"{valor:g} h".replace(".", ",")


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
        descricao = [f"{n}. {i['nome']} ({_detalhe(i)})" for n, i in enumerate(dia["itens"], start=1)]
        if dia["noite"]:
            descricao += ["", "Noite:"] + [f"- {i['nome']} ({_detalhe(i)})" for i in dia["noite"]]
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
            pontos.append(
                f"<Placemark><name>{escape_xml(f'{dia['numero']}.{ordem} {item['nome']}{noite}')}</name>"
                f"<description>{escape_xml(f'Dia {dia['numero']}, {_data_curta(dia['data'])} ({dia['semana']}) · {_detalhe(item)}')}"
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
.aviso{color:#ffb86b}
@media print{body{background:#fff;color:#111}section{background:#fff;border-color:#bbb}h2{color:#111}small,p.sub{color:#444}a{color:#114}}
"""


def html(roteiro: dict, antes: dict, nome: str) -> str:
    def item_html(item: dict) -> str:
        return f"<li><strong>{escape(item['nome'])}</strong><br><small>{escape(_detalhe(item))}</small></li>"

    blocos = []
    for dia in roteiro["dias"]:
        corpo = (f"<ol>{''.join(item_html(i) for i in dia['itens'])}</ol>" if dia["itens"]
                 else "<small>Dia livre.</small>")
        if dia["noite"]:
            corpo += f"<div class=\"noite\"><small>Noite</small><ul>{''.join(item_html(i) for i in dia['noite'])}</ul></div>"
        if dia["mapa"]:
            corpo += f"<p><a href=\"{escape(dia['mapa'])}\">Abrir a rota do dia no Google Maps</a></p>"
        base = f" · {escape(dia['base'])}" if dia.get("base") else ""
        blocos.append(f"<section><h2>Dia {dia['numero']} · {_data_curta(dia['data'])} ({dia['semana']}) · "
                      f"{escape(dia['titulo'])}</h2><small>{_horas(dia['horas'])} de passeio{base}</small>{corpo}</section>")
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

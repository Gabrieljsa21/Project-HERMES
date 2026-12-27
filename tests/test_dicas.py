"""Toda dica da tela tem título e texto curto (balão do componente dica-web, `frontend/src/dica.js`)."""
import re
from pathlib import Path

TELAS = Path(__file__).resolve().parents[1] / "frontend" / "src"
MAXIMO = 180
# Descrição ou nome cortado na tela: a dica repete o texto inteiro e dispensa título. `info` vem de INFO_*.
SEM_TITULO = {"c.descricao", "info", "d.nome", "v.nome", "viagem.nome"}
TEXTO = r"""'(?:[^'\\]|\\.)*'|`(?:[^`\\]|\\.)*`"""


def dicas():
    """Cada `title=` das telas e cada constante INFO_*, com as partes somadas por `+` já juntas."""
    for arquivo in sorted(TELAS.rglob("*.tsx")):
        fonte = arquivo.read_text(encoding="utf-8")
        for literal in re.findall(r'\btitle="([^"]*)"', fonte):
            yield arquivo.name, literal
        for inicio in re.finditer(r"\btitle=\{", fonte):
            fim, nivel = inicio.end(), 1
            while nivel:
                nivel += {"{": 1, "}": -1}.get(fonte[fim], 0)
                fim += 1
            expressao = fonte[inicio.end():fim - 1]
            if expressao in SEM_TITULO or re.fullmatch(r"INFO\w*", expressao):
                continue
            # Só o que vira dica: a condição (antes do `?`) e as interpolações ficam de fora.
            textos = re.findall(TEXTO, re.sub(r"^[\w.]+(?:\([^)]*\))? \? ", "", expressao)) if "`" not in expressao \
                else [expressao[expressao.index("`") + 1:expressao.rindex("`")]]
            for texto in textos or [f"{expressao}."]:
                if texto.strip("'`"):
                    yield arquivo.name, texto.strip("'`").replace("\\n", "\n")
        for bloco in re.findall(rf"const INFO\w* = ((?:{TEXTO})(?:\s*\+\s*(?:{TEXTO}))*)", fonte):
            yield arquivo.name, "".join(t[1:-1] for t in re.findall(TEXTO, bloco)).replace("\\n", "\n")


def problema(dica: str) -> str:
    primeira, *resto = dica.split("\n")
    titulo = primeira.startswith("# ") or (len(primeira) <= 45 and not re.search(r"^[-•!] |[.,;:]$", primeira))
    if not titulo:
        return "sem título"
    corrido = " ".join(linha for linha in resto if not re.match(r"- [^:]{1,40}: ", linha))
    return f"{len(corrido)} letras corridas" if len(corrido) > MAXIMO else ""


def test_toda_dica_tem_titulo_e_e_curta():
    todas = list(dicas())
    assert len(todas) > 20
    assert not [(arquivo, erro, dica) for arquivo, dica in todas if (erro := problema(dica))]


def test_a_checagem_acusa_dica_ruim():
    assert problema("Explicação solta, que termina em ponto.") == "sem título"
    assert problema("Título\n" + "a" * 181) == "181 letras corridas"

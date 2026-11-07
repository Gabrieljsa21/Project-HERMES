"""Rotas da API e entrega do frontend compilado.

O mesmo frontend serve o navegador (inclusive o celular na rede local) e a
GAIA via WebEngine: o FastAPI entrega `frontend/dist` na raiz e a API em `/api`.
"""

import json
import sqlite3
from datetime import date, datetime, timedelta
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from hermes import __version__, banco, cotacoes, edicoes, llm, quando, recomendacao, roteiro, temas
from hermes.categorias import CATEGORIAS
from hermes.config import CAMINHO_BANCO, PASTA_FRONTEND, carregar_paises
from hermes.importacao import Importacoes
from hermes.provedores import provedores_registrados
from hermes.tipos import DETALHES_TEMA, GRUPOS_TEMA, TEMAS, perguntas, texto_da_pergunta


class Regiao(BaseModel):
    """Onde e quanto tempo: sem cidade base, o deck usa o país todo."""
    dias: int | None = Field(default=None, ge=1, le=90)
    cidade_base: str | None = None
    raio_km: int | None = Field(default=None, ge=5, le=3000)
    ano: int | None = Field(default=None, ge=2024, le=2100)


class MesDaViagem(BaseModel):
    mes: int | None = Field(default=None, ge=1, le=12)


class DatasViagem(BaseModel):
    inicio: date | None = None
    origem: str | None = Field(default=None, max_length=80)


class Escolha(BaseModel):
    tipo: str = Field(pattern="^(hotel|voo)$")
    item: dict | None = None


class ModoNoite(BaseModel):
    noturno: bool


class AjusteRoteiro(BaseModel):
    dia: int | None = Field(default=None, ge=0, le=90)


class NovaViagem(Regiao):
    pais: str
    nome: str


class Interesses(BaseModel):
    categorias: list[str] | None = None   # None: não mexe nos pesos já aprendidos
    temas: list[str] = []


class RespostaTipo(BaseModel):
    tipo: str
    resposta: str


class NovaReacao(BaseModel):
    chave: str
    tipo: str


def criar_app(
    caminho_banco: Path | str = CAMINHO_BANCO,
    paises: dict | None = None,
    pasta_frontend: Path = PASTA_FRONTEND,
) -> FastAPI:
    paises = carregar_paises() if paises is None else paises
    conexao: sqlite3.Connection = banco.conectar(caminho_banco)
    banco.sincronizar_paises(conexao, paises)
    importacoes = Importacoes(conexao, paises)

    app = FastAPI(title="HERMES", version=__version__)
    app.state.conexao = conexao
    app.state.importacoes = importacoes

    def exigir_pais(codigo: str) -> None:
        if codigo not in paises:
            raise HTTPException(404, f"País não configurado: {codigo}")

    def exigir_cidade(pais: str, chave: str | None) -> None:
        if chave is None:
            return
        with banco.trava:
            existe = conexao.execute("SELECT 1 FROM cidade WHERE chave = ? AND pais = ?", (chave, pais)).fetchone()
        if not existe:
            raise HTTPException(422, f"Cidade não encontrada no país: {chave}")

    def exigir_viagem(viagem_id: int) -> dict:
        with banco.trava:
            linha = conexao.execute("SELECT * FROM viagem WHERE id = ?", (viagem_id,)).fetchone()
        if linha is None:
            raise HTTPException(404, f"Viagem não encontrada: {viagem_id}")
        return dict(linha)

    @app.get("/api/saude")
    def saude():
        with banco.trava:
            esquema = banco.versao(conexao)
        return {"status": "ok", "versao": __version__, "esquema": esquema}

    @app.get("/api/categorias")
    def listar_categorias():
        return [{"codigo": codigo, "nome": nome} for codigo, nome in CATEGORIAS.items()]

    # --- Países e catálogo ---------------------------------------------------

    @app.get("/api/paises")
    def listar_paises():
        with banco.trava:
            contagem = {linha["pais"]: linha["total"] for linha in
                        conexao.execute("SELECT pais, COUNT(*) AS total FROM atracao GROUP BY pais")}
        return [{"codigo": codigo, "nome": dados["nome"], "moeda": dados["moeda"],
                 "atracoes": contagem.get(codigo, 0)} for codigo, dados in paises.items()]

    @app.get("/api/provedores")
    def listar_provedores():
        return {
            "registrados": provedores_registrados(),
            "por_pais": {codigo: dados.get("provedores", {}) for codigo, dados in paises.items()},
        }

    @app.get("/api/paises/{codigo}/cidades")
    def listar_cidades(codigo: str):
        """Cidades do país, das mais populosas para as menos (para escolher a cidade base)."""
        exigir_pais(codigo)
        with banco.trava:
            linhas = conexao.execute(
                "SELECT c.chave, c.nome, r.nome AS regiao, c.populacao FROM cidade c "
                "LEFT JOIN regiao r ON r.chave = c.regiao WHERE c.pais = ? "
                "ORDER BY c.populacao DESC NULLS LAST, c.nome", (codigo,)).fetchall()
        return [dict(linha) for linha in linhas]

    @app.post("/api/paises/{codigo}/importar")
    def importar(codigo: str):
        exigir_pais(codigo)
        importacoes.iniciar(codigo)
        return importacoes.estado(codigo)

    @app.get("/api/paises/{codigo}/importacao")
    def estado_importacao(codigo: str):
        exigir_pais(codigo)
        return importacoes.estado(codigo)

    # --- Perfil --------------------------------------------------------------

    @app.get("/api/perfil")
    def perfil():
        return {"definido": recomendacao.perfil_definido(conexao), "pesos": recomendacao.pesos(conexao),
                "temas": temas.interesses(conexao)}

    @app.put("/api/perfil/interesses")
    def definir_interesses(corpo: Interesses):
        try:
            temas.definir_interesses(conexao, corpo.temas)
            if corpo.categorias is not None:
                recomendacao.definir_interesses(conexao, corpo.categorias)
            return {"definido": recomendacao.perfil_definido(conexao), "pesos": recomendacao.pesos(conexao),
                    "temas": corpo.temas}
        except ValueError as erro:
            raise HTTPException(422, str(erro)) from erro

    @app.get("/api/temas")
    def listar_temas():
        return [{"codigo": codigo, "nome": nome, "grupo": DETALHES_TEMA[codigo].grupo,
                 "grupo_nome": GRUPOS_TEMA[DETALHES_TEMA[codigo].grupo]} for codigo, nome in TEMAS.items()]

    @app.get("/api/paises/{codigo}/temas")
    def estado_temas(codigo: str):
        """Andamento da pesquisa por tema no país e o que cada tema já encontrou."""
        exigir_pais(codigo)
        with banco.trava:
            feitos = {l["tema"]: dict(l) for l in conexao.execute(
                "SELECT tema, pesquisado_em, encontrados FROM pesquisa_tema WHERE pais = ?", (codigo,))}
        escolhidos = set(temas.interesses(conexao))
        lista = [{"codigo": temas.TEMA_PRINCIPAIS, "nome": "Principais pontos turísticos", "escolhido": True}]
        lista += [{"codigo": c, "nome": n, "escolhido": c in escolhidos} for c, n in TEMAS.items()]
        return {"tarefa": importacoes.estado(f"{codigo}/temas"),
                "pendentes": temas.pendentes(conexao, codigo),
                "temas": [{**t, **feitos.get(t["codigo"], {})} for t in lista]}

    @app.post("/api/paises/{codigo}/temas/pesquisar")
    def pesquisar_temas(codigo: str):
        """Pesquisa os principais pontos e os temas de interesse que ainda faltam no país."""
        exigir_pais(codigo)
        if temas.pendentes(conexao, codigo):
            importacoes.pesquisar_temas(codigo)
        return importacoes.estado(f"{codigo}/temas")

    # --- Viagens -------------------------------------------------------------

    @app.post("/api/viagens")
    def criar_viagem(corpo: NovaViagem):
        exigir_pais(corpo.pais)
        exigir_cidade(corpo.pais, corpo.cidade_base)
        with banco.trava:
            viagem_id = conexao.execute(
                "INSERT INTO viagem (pais, nome, dias, cidade_base, raio_km, criado_em, ano) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (corpo.pais, corpo.nome.strip() or paises[corpo.pais]["nome"], corpo.dias, corpo.cidade_base,
                 corpo.raio_km if corpo.cidade_base else None, datetime.now().isoformat(timespec="seconds"),
                 corpo.ano),
            ).lastrowid
            conexao.commit()
        return obter_viagem(viagem_id)

    @app.patch("/api/viagens/{viagem_id}")
    def ajustar_viagem(viagem_id: int, corpo: Regiao):
        """Troca dias, cidade base e raio. Cidade base vazia volta ao país todo."""
        viagem = exigir_viagem(viagem_id)
        exigir_cidade(viagem["pais"], corpo.cidade_base)
        with banco.trava:
            conexao.execute(
                "UPDATE viagem SET dias = ?, cidade_base = ?, raio_km = ?, ano = ? WHERE id = ?",
                (corpo.dias, corpo.cidade_base, corpo.raio_km if corpo.cidade_base else None, corpo.ano, viagem_id),
            )
            conexao.commit()
        return obter_viagem(viagem_id)

    @app.delete("/api/viagens/{viagem_id}")
    def excluir_viagem(viagem_id: int):
        """Apaga a viagem e as reações dela. O perfil de viagem (pesos por
        categoria) e os interesses são do usuário e continuam."""
        exigir_viagem(viagem_id)
        with banco.trava:
            for tabela in ("reacao", "reacao_historico", "reacao_tipo", "evento_imperdivel", "roteiro_ajuste"):
                conexao.execute(f"DELETE FROM {tabela} WHERE viagem_id = ?", (viagem_id,))
            conexao.execute("DELETE FROM viagem WHERE id = ?", (viagem_id,))
            conexao.commit()
        return {"ok": True}

    @app.get("/api/viagens")
    def listar_viagens():
        with banco.trava:
            linhas = conexao.execute(
                "SELECT v.*, "
                "(SELECT COUNT(*) FROM reacao r WHERE r.viagem_id = v.id AND r.tipo = 'curtir') AS curtidas, "
                "(SELECT COUNT(*) FROM reacao r WHERE r.viagem_id = v.id) AS reacoes "
                "FROM viagem v ORDER BY v.id DESC"
            ).fetchall()
        return [dict(linha) for linha in linhas]

    @app.get("/api/viagens/{viagem_id}")
    def obter_viagem(viagem_id: int):
        viagem = exigir_viagem(viagem_id)
        with banco.trava:
            contagem = {linha["tipo"]: linha["total"] for linha in conexao.execute(
                "SELECT tipo, COUNT(*) AS total FROM reacao WHERE viagem_id = ? GROUP BY tipo", (viagem_id,))}
            regiao = recomendacao.regiao_da_viagem(conexao, viagem_id)
        return {**viagem, "reacoes": {tipo: contagem.get(tipo, 0) for tipo in recomendacao.TIPOS_REACAO},
                "cidade_base_nome": regiao["base_nome"],
                # Lugares que o deck considera (dentro do raio, ou o país todo).
                "atracoes": len(recomendacao.listar_cards(conexao, viagem_id))}

    @app.get("/api/viagens/{viagem_id}/deck")
    def deck(viagem_id: int, quantidade: int = 8, categoria: str | None = None,
             busca: str | None = None, excluir: str = ""):
        exigir_viagem(viagem_id)
        return recomendacao.montar_deck(conexao, viagem_id, min(quantidade, 30), categoria or None,
                                        busca or None, frozenset(filter(None, excluir.split(","))))

    @app.get("/api/viagens/{viagem_id}/cards")
    def cards(viagem_id: int, reacao: str | None = None, categoria: str | None = None, busca: str | None = None):
        exigir_viagem(viagem_id)
        return recomendacao.listar_cards(conexao, viagem_id, categoria or None, busca or None, reacao or None)

    @app.post("/api/viagens/{viagem_id}/reacoes")
    def reagir(viagem_id: int, corpo: NovaReacao):
        exigir_viagem(viagem_id)
        try:
            recomendacao.reagir(conexao, viagem_id, corpo.chave, corpo.tipo)
        except ValueError as erro:
            raise HTTPException(422, str(erro)) from erro
        except KeyError as erro:
            raise HTTPException(404, f"Atração não encontrada: {corpo.chave}") from erro
        return {"ok": True}

    @app.delete("/api/viagens/{viagem_id}/reacoes/{chave}")
    def desfazer(viagem_id: int, chave: str):
        exigir_viagem(viagem_id)
        if not recomendacao.desfazer(conexao, viagem_id, chave):
            raise HTTPException(404, "Sem reação para desfazer")
        return {"ok": True}

    @app.get("/api/viagens/{viagem_id}/tipos")
    def listar_tipos(viagem_id: int):
        """Perguntas de tipo da região com a resposta (ou None) e o ranking dos lugares."""
        exigir_viagem(viagem_id)
        cards = recomendacao.listar_cards(conexao, viagem_id)
        regiao = recomendacao.regiao_da_viagem(conexao, viagem_id)
        config_pais = paises.get(regiao["pais"], {})
        respostas = recomendacao.respostas_tipo(conexao, viagem_id)
        resultado = []
        for chave, dados in perguntas().items():
            ranking = recomendacao.ranking_tipo(cards, chave, regiao["raio_km"])
            if ranking:
                resultado.append({"tipo": chave, "nome": dados.nome,
                                  "pergunta": texto_da_pergunta(chave, config_pais),
                                  "resposta": respostas.get(chave, {}).get("resposta"), "ranking": ranking[:8]})
        return resultado

    @app.get("/api/viagens/{viagem_id}/quando")
    def quando_ir(viagem_id: int):
        """Fase 2: os 12 meses avaliados para a viagem, os recomendados e os conflitos."""
        exigir_viagem(viagem_id)
        pais = recomendacao.regiao_da_viagem(conexao, viagem_id)["pais"]
        return quando.avaliar(conexao, viagem_id, paises.get(pais, {}))

    @app.put("/api/viagens/{viagem_id}/datas")
    def definir_datas(viagem_id: int, corpo: DatasViagem):
        """Data de chegada e cidade de origem do voo (etapa de hospedagem e custo)."""
        exigir_viagem(viagem_id)
        # Só muda o que veio no pedido: escolher um plano manda só a data, sem apagar a origem.
        campos = corpo.model_fields_set
        with banco.trava:
            if "inicio" in campos:
                conexao.execute("UPDATE viagem SET inicio = ? WHERE id = ?",
                                (corpo.inicio.isoformat() if corpo.inicio else None, viagem_id))
            if "origem" in campos:
                conexao.execute("UPDATE viagem SET origem = ? WHERE id = ?",
                                ((corpo.origem or "").strip() or None, viagem_id))
            conexao.commit()
        return {"ok": True}

    @app.get("/api/viagens/{viagem_id}/hospedagem")
    def ver_hospedagem(viagem_id: int):
        """Fase 4: hotéis (Trivago), passagens (Kiwi) e o orçamento da viagem em faixa."""
        exigir_viagem(viagem_id)
        pais = recomendacao.regiao_da_viagem(conexao, viagem_id)["pais"]
        config_pais = paises.get(pais, {})
        dados_roteiro = roteiro.montar(conexao, viagem_id, config_pais)
        tipos = [i["tipo"] for d in dados_roteiro["dias"] for i in d["itens"]]
        resultado = cotacoes.montar(conexao, viagem_id, config_pais, dados_roteiro["dias"], tipos)
        resultado["sugestao_inicio"] = sugerir_inicio(viagem_id, dados_roteiro)
        resultado["mes_nome"] = dados_roteiro["mes_nome"]
        return resultado

    def sugerir_inicio(viagem_id: int, dados_roteiro: dict) -> str:
        """Chegada sugerida: a véspera do primeiro evento do roteiro, ou o dia 10 do mês da viagem."""
        ano = edicoes.ano_da_viagem(conexao, viagem_id)
        datas = sorted(p[0] for d in dados_roteiro["dias"] for i in d["itens"] for p in (i["evento_periodos"] or []))
        if datas:
            return (date.fromisoformat(datas[0]) - timedelta(days=1)).isoformat()
        return date(ano, dados_roteiro["mes"], 10).isoformat()

    @app.put("/api/viagens/{viagem_id}/escolha")
    def escolher(viagem_id: int, corpo: Escolha):
        """Guarda (ou limpa) o hotel ou a passagem escolhida; o orçamento passa a usar o preço dela."""
        exigir_viagem(viagem_id)
        coluna = "hospedagem" if corpo.tipo == "hotel" else "voo"
        with banco.trava:
            conexao.execute(f"UPDATE viagem SET {coluna} = ? WHERE id = ?",
                            (json.dumps(corpo.item, ensure_ascii=False) if corpo.item else None, viagem_id))
            conexao.commit()
        return {"ok": True}

    @app.put("/api/viagens/{viagem_id}/mes")
    def escolher_mes(viagem_id: int, corpo: MesDaViagem):
        """Mês da viagem escolhido em "Quando ir" (o roteiro usa os eventos desse mês)."""
        exigir_viagem(viagem_id)
        with banco.trava:
            conexao.execute("UPDATE viagem SET mes = ? WHERE id = ?", (corpo.mes, viagem_id))
            conexao.commit()
        return {"ok": True, "mes": corpo.mes}

    @app.get("/api/viagens/{viagem_id}/roteiro")
    def ver_roteiro(viagem_id: int):
        """Fase 3: os dias da viagem com os lugares e eventos curtidos, por proximidade."""
        exigir_viagem(viagem_id)
        pais = recomendacao.regiao_da_viagem(conexao, viagem_id)["pais"]
        return roteiro.montar(conexao, viagem_id, paises.get(pais, {}))

    @app.put("/api/viagens/{viagem_id}/noturno")
    def modo_noite(viagem_id: int, corpo: ModoNoite):
        """Liga o bloco da noite no roteiro. Ligar também marca o interesse "vida noturna" e começa a
        pesquisa de bares, karaokê e ruas da noite que ainda faltam."""
        exigir_viagem(viagem_id)
        pais = recomendacao.regiao_da_viagem(conexao, viagem_id)["pais"]
        with banco.trava:
            conexao.execute("UPDATE viagem SET noturno = ? WHERE id = ?", (int(corpo.noturno), viagem_id))
            conexao.commit()
        if corpo.noturno and "vida_noturna" not in temas.interesses(conexao):
            temas.definir_interesses(conexao, [*temas.interesses(conexao), "vida_noturna"])
            if llm.disponivel():
                importacoes.pesquisar_temas(pais)
        return {"ok": True, "noturno": corpo.noturno}

    @app.put("/api/viagens/{viagem_id}/roteiro/{chave}")
    def ajustar_roteiro(viagem_id: int, chave: str, corpo: AjusteRoteiro):
        """Trava o item num dia, tira do roteiro (dia 0) ou devolve ao automático (dia nulo)."""
        exigir_viagem(viagem_id)
        roteiro.ajustar(conexao, viagem_id, chave, corpo.dia)
        return {"ok": True}

    @app.post("/api/viagens/{viagem_id}/edicoes")
    def conferir_edicoes(viagem_id: int):
        """Começa (em segundo plano) a busca das datas oficiais dos eventos curtidos que faltam."""
        exigir_viagem(viagem_id)
        pais = recomendacao.regiao_da_viagem(conexao, viagem_id)["pais"]
        if llm.disponivel() and edicoes.pendentes(conexao, viagem_id):
            importacoes.conferir_edicoes(viagem_id, pais)
        return importacoes.estado(f"viagem/{viagem_id}/edicoes")

    @app.get("/api/viagens/{viagem_id}/edicoes")
    def estado_edicoes(viagem_id: int):
        exigir_viagem(viagem_id)
        return importacoes.estado(f"viagem/{viagem_id}/edicoes")

    @app.put("/api/viagens/{viagem_id}/imperdiveis/{chave}")
    def marcar_imperdivel(viagem_id: int, chave: str):
        exigir_viagem(viagem_id)
        with banco.trava:
            if conexao.execute("SELECT 1 FROM atracao WHERE chave = ? AND tipo = 'evento'", (chave,)).fetchone() is None:
                raise HTTPException(404, "Evento não encontrado")
            conexao.execute("INSERT OR IGNORE INTO evento_imperdivel (viagem_id, chave) VALUES (?, ?)",
                            (viagem_id, chave))
            conexao.commit()
        return {"ok": True}

    @app.delete("/api/viagens/{viagem_id}/imperdiveis/{chave}")
    def desmarcar_imperdivel(viagem_id: int, chave: str):
        exigir_viagem(viagem_id)
        with banco.trava:
            conexao.execute("DELETE FROM evento_imperdivel WHERE viagem_id = ? AND chave = ?", (viagem_id, chave))
            conexao.commit()
        return {"ok": True}

    @app.post("/api/viagens/{viagem_id}/tipos")
    def responder_tipo(viagem_id: int, corpo: RespostaTipo):
        exigir_viagem(viagem_id)
        try:
            recomendacao.responder_tipo(conexao, viagem_id, corpo.tipo, corpo.resposta)
        except ValueError as erro:
            raise HTTPException(422, str(erro)) from erro
        except KeyError as erro:
            raise HTTPException(404, f"Tipo sem lugares na região: {corpo.tipo}") from erro
        return {"ok": True}

    @app.delete("/api/viagens/{viagem_id}/tipos/{tipo}")
    def desfazer_tipo(viagem_id: int, tipo: str):
        exigir_viagem(viagem_id)
        if not recomendacao.desfazer_tipo(conexao, viagem_id, tipo):
            raise HTTPException(404, "Sem resposta para desfazer")
        return {"ok": True}

    @app.post("/api/viagens/{viagem_id}/detalhes/{chave}")
    def detalhes(viagem_id: int, chave: str):
        exigir_viagem(viagem_id)
        try:
            return {"contou": recomendacao.registrar_detalhes(conexao, viagem_id, chave)}
        except KeyError as erro:
            raise HTTPException(404, f"Atração não encontrada: {chave}") from erro

    # --- Frontend ------------------------------------------------------------

    if (pasta_frontend / "index.html").exists():
        app.mount("/assets", StaticFiles(directory=pasta_frontend / "assets"), name="assets")

        @app.get("/{caminho:path}", include_in_schema=False)
        def frontend(caminho: str):
            arquivo = (pasta_frontend / caminho).resolve()
            if caminho and arquivo.is_file() and arquivo.is_relative_to(pasta_frontend.resolve()):
                return FileResponse(arquivo)
            return FileResponse(pasta_frontend / "index.html")

    return app

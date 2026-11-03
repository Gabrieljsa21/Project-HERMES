"""Rotas da API e entrega do frontend compilado.

O mesmo frontend serve o navegador (inclusive o celular na rede local) e a
GAIA via WebEngine: o FastAPI entrega `frontend/dist` na raiz e a API em `/api`.
"""

import sqlite3
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from hermes import __version__, banco
from hermes.catalogo import importar_lugares
from hermes.config import CAMINHO_BANCO, PASTA_FRONTEND, carregar_paises
from hermes.provedores import provedores_registrados


def criar_app(
    caminho_banco: Path | str = CAMINHO_BANCO,
    paises: dict | None = None,
    pasta_frontend: Path = PASTA_FRONTEND,
) -> FastAPI:
    paises = carregar_paises() if paises is None else paises
    conexao: sqlite3.Connection = banco.conectar(caminho_banco)
    banco.sincronizar_paises(conexao, paises)

    app = FastAPI(title="HERMES", version=__version__)

    @app.get("/api/saude")
    def saude():
        return {"status": "ok", "versao": __version__, "esquema": banco.versao(conexao)}

    @app.get("/api/paises")
    def listar_paises():
        return [{"codigo": codigo, "nome": dados["nome"], "moeda": dados["moeda"]}
                for codigo, dados in paises.items()]

    @app.get("/api/provedores")
    def listar_provedores():
        return {
            "registrados": provedores_registrados(),
            "por_pais": {codigo: dados.get("provedores", {}) for codigo, dados in paises.items()},
        }

    @app.post("/api/paises/{codigo}/importar")
    def importar(codigo: str):
        if codigo not in paises:
            raise HTTPException(404, f"País não configurado: {codigo}")
        return {"importadas": importar_lugares(conexao, codigo, paises[codigo])}

    @app.get("/api/paises/{codigo}/atracoes")
    def listar_atracoes(codigo: str):
        if codigo not in paises:
            raise HTTPException(404, f"País não configurado: {codigo}")
        linhas = conexao.execute(
            "SELECT a.chave, a.nome, a.descricao, a.categoria, a.latitude, a.longitude, "
            "f.provedor AS fonte, f.tipo AS fonte_tipo, f.licenca, f.url AS fonte_url "
            "FROM atracao a LEFT JOIN fonte f ON f.id = a.fonte_id "
            "WHERE a.pais = ? ORDER BY a.popularidade DESC, a.nome",
            (codigo,),
        ).fetchall()
        return [dict(linha) for linha in linhas]

    if (pasta_frontend / "index.html").exists():
        app.mount("/assets", StaticFiles(directory=pasta_frontend / "assets"), name="assets")

        @app.get("/{caminho:path}", include_in_schema=False)
        def frontend(caminho: str):
            arquivo = (pasta_frontend / caminho).resolve()
            if caminho and arquivo.is_file() and arquivo.is_relative_to(pasta_frontend.resolve()):
                return FileResponse(arquivo)
            return FileResponse(pasta_frontend / "index.html")

    return app

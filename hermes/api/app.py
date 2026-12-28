"""Rotas da API e entrega do frontend compilado.

O mesmo frontend serve o navegador (inclusive o celular na rede local) e a
GAIA via WebEngine: o FastAPI entrega `frontend/dist` na raiz e a API em `/api`.
"""

import json
import logging
import socket
import sqlite3
from datetime import date, datetime, timedelta
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from hermes import (__version__, antes, banco, cotacoes, destinos, edicoes, exportar, llm, osm, planejar, pratico, quando,
                    recomendacao, roteiro, temas, vigia)
from hermes.categorias import CATEGORIAS
from hermes.config import CAMINHO_BANCO, PASTA_FRONTEND, PORTA, carregar_paises
from hermes.importacao import Importacoes
from hermes.provedores import provedores_registrados
from hermes.tipos import DETALHES_TEMA, GRUPOS_TEMA, TEMAS, perguntas, texto_da_pergunta

log = logging.getLogger(__name__)

RAIO_PADRAO = 150      # km em volta da cidade base, o mesmo padrão do formulário (`CamposRegiao.tsx`)


class BaseExtra(BaseModel):
    """Mais uma base da viagem, depois da cidade base."""
    cidade: str
    raio_km: int = Field(default=80, ge=5, le=3000)
    dias: int = Field(ge=1, le=60)


class Regiao(BaseModel):
    """Onde e quanto tempo: sem cidade base, o deck usa o país todo. `dias` é o total da
    viagem; cada base extra fica com os dias dela e a cidade base com o resto."""
    dias: int | None = Field(default=None, ge=1, le=90)
    cidade_base: str | None = None
    raio_km: int | None = Field(default=None, ge=5, le=3000)
    ano: int | None = Field(default=None, ge=2024, le=2100)
    bases: list[BaseExtra] | None = None      # None: não mexe nas bases extras


class MesDaViagem(BaseModel):
    mes: int | None = Field(default=None, ge=1, le=12)


class DatasViagem(BaseModel):
    inicio: date | None = None
    origem: str | None = Field(default=None, max_length=80)


class Escolha(BaseModel):
    tipo: str = Field(pattern="^(hotel|voo)$")
    item: dict | None = None
    base: int = Field(default=0, ge=0, le=20)     # de qual base é o hotel (0: a cidade base)


class Feito(BaseModel):
    feito: bool


class Alerta(BaseModel):
    ativo: bool


class ModoNoite(BaseModel):
    noturno: bool


class AjusteRoteiro(BaseModel):
    dia: int | None = Field(default=None, ge=0, le=90)


class NovaViagem(Regiao):
    pais: str
    nome: str


class PedidoViagem(BaseModel):
    """O que o usuário disse à Gala. Dia, mês e ano só quando ele os disse."""
    destino: str = Field(min_length=1, max_length=120)
    dias: int | None = Field(default=None, ge=1, le=90)
    mes: int | None = Field(default=None, ge=1, le=12)
    ano: int | None = Field(default=None, ge=2024, le=2100)
    nova: bool = False      # já respondeu que quer outra viagem no mesmo país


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
    destinos.refazer_historico(conexao)
    importacoes = Importacoes(conexao, paises)

    app = FastAPI(title="HERMES", version=__version__)
    app.state.conexao = conexao
    app.state.importacoes = importacoes
    app.state.paises = paises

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

    def importar_osm_se_preciso(viagem_id: int) -> None:
        """Lugares do OpenStreetMap em volta das bases, em segundo plano, se o país usa o OSM
        (`osm_regiao` em `config/paises.json`) e a região ainda não foi importada."""
        regiao = recomendacao.regiao_da_viagem(conexao, viagem_id)
        if regiao["bases"] and paises.get(regiao["pais"], {}).get("osm_regiao") and osm.precisa(conexao, viagem_id):
            importacoes.conferir_osm(viagem_id, regiao["pais"])

    def gravar_bases(viagem_id: int, pais: str, corpo: Regiao) -> None:
        """Troca as bases extras da viagem pelas do pedido (dentro da trava de quem chama)."""
        if corpo.bases is None:
            return
        if corpo.bases and not corpo.cidade_base:
            raise HTTPException(422, "Defina o destino antes de incluir outra base.")
        if sum(b.dias for b in corpo.bases) >= (corpo.dias or recomendacao.DIAS_PADRAO):
            raise HTTPException(422, "Os dias das outras bases precisam ser menos que o total da viagem.")
        for base in corpo.bases:
            exigir_cidade(pais, base.cidade)
        antigas = {l["cidade"]: l["hospedagem"] for l in conexao.execute(
            "SELECT cidade, hospedagem FROM viagem_base WHERE viagem_id = ?", (viagem_id,))}
        conexao.execute("DELETE FROM viagem_base WHERE viagem_id = ?", (viagem_id,))
        conexao.executemany(
            "INSERT INTO viagem_base (viagem_id, ordem, cidade, raio_km, dias, hospedagem) VALUES (?, ?, ?, ?, ?, ?)",
            [(viagem_id, ordem, b.cidade, b.raio_km, b.dias, antigas.get(b.cidade))
             for ordem, b in enumerate(corpo.bases, start=1)])

    def config_da_viagem(viagem_id: int) -> dict:
        return paises.get(recomendacao.regiao_da_viagem(conexao, viagem_id)["pais"], {})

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

    @app.post("/api/encerrar")
    def encerrar(pedido: Request):
        """Desliga o servidor do jeito limpo (o reinício usa esta rota em vez de matar o processo).
        Só da própria máquina: o servidor escuta na rede de casa por causa do celular."""
        if pedido.client is None or pedido.client.host not in ("127.0.0.1", "::1", "localhost"):
            raise HTTPException(403, "Só da própria máquina")
        desligar = getattr(app.state, "encerrar", None)
        if desligar is None:
            raise HTTPException(409, "Servidor sem desligamento (rodando fora do hermes.main)")
        log.info("Encerrando a pedido de %s", pedido.client.host)
        desligar()
        return {"ok": True}

    @app.get("/api/endereco")
    def endereco():
        """Endereço do HERMES na rede local, para abrir no celular (mesmo Wi-Fi)."""
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sonda:
                sonda.connect(("10.255.255.255", 1))      # não envia nada: só descobre a interface de saída
                ip = sonda.getsockname()[0]
        except OSError:
            return {"url": None}
        return {"url": None if ip.startswith("127.") else f"http://{ip}:{PORTA}"}

    @app.get("/api/avisos")
    def listar_avisos(viagem: int | None = None):
        """Avisos não lidos (passagem que caiu, prazo de reserva que chegou)."""
        return vigia.avisos(conexao, viagem)

    @app.get("/api/destinos")
    def listar_destinos():
        """Destinos vigiados sem data (Japão, SP, Florianópolis), com o menor preço do último dia e o recorde.
        `pais` e `cidade` ligam o destino ao catálogo, para a foto e para começar uma viagem."""
        lista = destinos.listar(conexao)
        for destino in lista:
            destino.update(destinos.no_catalogo(conexao, destino["nome"], paises))
            destino["foto"] = (recomendacao.foto_destaque(conexao, destino["pais"], destino["cidade"])
                               if destino["pais"] else None)
        return lista

    @app.put("/api/destinos/{alvo_id}")
    def ativar_destino(alvo_id: int, corpo: Alerta):
        destinos.ativar(conexao, alvo_id, corpo.ativo)
        return {"ok": True, "ativo": corpo.ativo}

    @app.get("/api/mais-barato")
    def mais_barato(origem: str = "São Paulo", ida: date | None = None, dias: int = Query(14, ge=2, le=60)):
        """Para onde é mais barato voar (Skiplagged), sem país escolhido. Sem data, daqui a dois meses."""
        partida = ida or date.today() + timedelta(days=60)
        try:
            lista, consultado = cotacoes.destinos_baratos(conexao, origem.strip() or "São Paulo", partida,
                                                          partida + timedelta(days=dias))
        except Exception as erro:  # noqa: BLE001
            raise HTTPException(502, f"Skiplagged indisponível agora ({type(erro).__name__}).") from erro
        return {"origem": origem, "ida": partida.isoformat(), "volta": (partida + timedelta(days=dias)).isoformat(),
                "destinos": lista, "consultado": consultado}

    @app.post("/api/vigia")
    def rodar_vigia():
        """Roda a passada de hoje da vigia, se ainda não rodou (a GAIA chama uma vez por dia), e
        devolve os avisos (preço e prazo) que ainda não foram para a Caixa de Avisos da GAIA."""
        vigia.rodar_se_preciso(conexao, paises)
        return vigia.pendentes_discord(conexao)

    @app.post("/api/avisos/{aviso_id}/discord")
    def aviso_no_discord(aviso_id: int):
        vigia.marcar_enviado_discord(conexao, aviso_id)
        return {"ok": True}

    @app.post("/api/avisos/{aviso_id}/lido")
    def aviso_lido(aviso_id: int):
        vigia.marcar_lido(conexao, aviso_id)
        return {"ok": True}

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
            gravar_bases(viagem_id, corpo.pais, corpo)
            conexao.commit()
        importar_osm_se_preciso(viagem_id)
        return obter_viagem(viagem_id)

    @app.post("/api/planejar")
    def planejar_viagem(corpo: PedidoViagem):
        """Pedido da Gala ("planeja uma viagem pro Japão"): acha a viagem que já existe para o
        destino ou cria uma, só com o que foi dito. Viagem existente nunca muda nem se repete.

        `situacao`: "existente" ou "criada" (com `viagem`); "varias" (qual delas?);
        "outra_cidade" (há viagem no país, mas não nessa cidade: só cria com `nova`);
        "sem_catalogo" (falta importar o país) e "sem_destino" (fora do catálogo)."""
        with banco.trava:      # dois pedidos iguais seguidos não criam duas viagens
            achadas = planejar.viagens_com_nome(conexao, corpo.destino)
            destino = planejar.achar_destino(conexao, paises, corpo.destino)
            if not achadas and destino is None:
                return {"situacao": "sem_destino", "paises": [dados["nome"] for dados in paises.values()]}
            if not achadas:
                achadas = planejar.viagens_do_destino(conexao, destino["pais"], destino["cidade"])
            if len(achadas) == 1:
                return {"situacao": "existente", "viagem": achadas[0]}
            if achadas:
                return {"situacao": "varias", "viagens": achadas}
            pais, nome = destino["pais"], destino["nome"]
            no_pais = planejar.viagens_do_destino(conexao, pais, None)
            if no_pais and not corpo.nova:
                return {"situacao": "outra_cidade", "destino": nome, "viagens": no_pais}
            if not conexao.execute("SELECT 1 FROM atracao WHERE pais = ? LIMIT 1", (pais,)).fetchone():
                return {"situacao": "sem_catalogo", "destino": nome, "pais": paises[pais]["nome"]}
            viagem = criar_viagem(NovaViagem(
                pais=pais, nome=nome, dias=corpo.dias, ano=corpo.ano, cidade_base=destino["cidade"],
                raio_km=RAIO_PADRAO if destino["cidade"] else None))
            if corpo.mes:
                escolher_mes(viagem["id"], MesDaViagem(mes=corpo.mes))
        log.info("Viagem %s criada a pedido da Gala", viagem["id"])
        return {"situacao": "criada", "viagem": {"id": viagem["id"], "nome": viagem["nome"]}}

    @app.patch("/api/viagens/{viagem_id}")
    def ajustar_viagem(viagem_id: int, corpo: Regiao):
        """Troca dias, cidade base e raio. Cidade base vazia volta ao país todo."""
        viagem = exigir_viagem(viagem_id)
        exigir_cidade(viagem["pais"], corpo.cidade_base)
        bases_antes = [b["cidade"] for b in recomendacao.regiao_da_viagem(conexao, viagem_id)["bases"]]
        with banco.trava:
            conexao.execute(
                "UPDATE viagem SET dias = ?, cidade_base = ?, raio_km = ?, ano = ? WHERE id = ?",
                (corpo.dias, corpo.cidade_base, corpo.raio_km if corpo.cidade_base else None, corpo.ano, viagem_id),
            )
            if not corpo.cidade_base:
                conexao.execute("DELETE FROM viagem_base WHERE viagem_id = ?", (viagem_id,))
            else:
                gravar_bases(viagem_id, viagem["pais"], corpo)
            conexao.commit()
        if [b["cidade"] for b in recomendacao.regiao_da_viagem(conexao, viagem_id)["bases"]] != bases_antes:
            with banco.trava:
                conexao.execute("UPDATE viagem SET osm_em = NULL WHERE id = ?", (viagem_id,))
                conexao.commit()
        importar_osm_se_preciso(viagem_id)
        return obter_viagem(viagem_id)

    @app.delete("/api/viagens/{viagem_id}")
    def excluir_viagem(viagem_id: int):
        """Apaga a viagem e as reações dela. O perfil de viagem (pesos por
        categoria) e os interesses são do usuário e continuam."""
        exigir_viagem(viagem_id)
        with banco.trava:
            for tabela in ("reacao", "reacao_historico", "reacao_tipo", "evento_imperdivel", "roteiro_ajuste",
                           "viagem_base", "antes_feito", "preco_voo", "aviso"):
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
        return [{**dict(linha), "foto": (
            recomendacao.foto_destaque(conexao, linha["pais"], viagem_id=linha["id"])
            or (linha["cidade_base"] and recomendacao.foto_destaque(conexao, linha["pais"], linha["cidade_base"]))
            or recomendacao.foto_destaque(conexao, linha["pais"]))} for linha in linhas]

    @app.get("/api/viagens/{viagem_id}")
    def obter_viagem(viagem_id: int):
        viagem = exigir_viagem(viagem_id)
        with banco.trava:
            contagem = {linha["tipo"]: linha["total"] for linha in conexao.execute(
                "SELECT tipo, COUNT(*) AS total FROM reacao WHERE viagem_id = ? GROUP BY tipo", (viagem_id,))}
            regiao = recomendacao.regiao_da_viagem(conexao, viagem_id)
        return {**viagem, "reacoes": {tipo: contagem.get(tipo, 0) for tipo in recomendacao.TIPOS_REACAO},
                "cidade_base_nome": regiao["base_nome"],
                "bases": [{"cidade": b["cidade"], "nome": b["nome"], "raio_km": b["raio_km"], "dias": b["dias"]}
                          for b in regiao["bases"][1:]],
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

    @app.get("/api/viagens/{viagem_id}/precos-mes")
    def precos_por_mes(viagem_id: int, meses: str = ""):
        """Diária média prevista por mês e a ida mais barata nos meses pedidos ("4,5,9")."""
        exigir_viagem(viagem_id)
        pais = recomendacao.regiao_da_viagem(conexao, viagem_id)["pais"]
        pedidos = [int(m) for m in meses.split(",") if m.strip().isdigit() and 1 <= int(m) <= 12][:4]
        return cotacoes.precos_por_mes(conexao, viagem_id, paises.get(pais, {}),
                                       edicoes.ano_da_viagem(conexao, viagem_id), pedidos)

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
                if corpo.inicio:      # a data manda no mês e no ano da viagem
                    conexao.execute("UPDATE viagem SET mes = ?, ano = ? WHERE id = ?",
                                    (corpo.inicio.month, corpo.inicio.year, viagem_id))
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
        resultado = cotacoes.montar(conexao, viagem_id, config_pais, dados_roteiro["dias"], tipos,
                                    inicio_sugerido=date.fromisoformat(dados_roteiro["inicio"]))
        # Sem data definida, o roteiro já trabalha com uma chegada sugerida (véspera do primeiro evento).
        resultado["sugestao_inicio"] = dados_roteiro["inicio"]
        resultado["mes_nome"] = dados_roteiro["mes_nome"]
        return resultado

    @app.put("/api/viagens/{viagem_id}/alerta")
    def alerta_de_preco(viagem_id: int, corpo: Alerta):
        """Liga ou desliga o aviso de queda no preço da passagem (conferido uma vez por dia)."""
        exigir_viagem(viagem_id)
        with banco.trava:
            conexao.execute("UPDATE viagem SET alerta_preco = ? WHERE id = ?", (int(corpo.ativo), viagem_id))
            conexao.commit()
        return {"ok": True, "ativo": corpo.ativo}

    @app.put("/api/viagens/{viagem_id}/escolha")
    def escolher(viagem_id: int, corpo: Escolha):
        """Guarda (ou limpa) o hotel ou a passagem escolhida; o orçamento passa a usar o preço dela."""
        exigir_viagem(viagem_id)
        coluna = "hospedagem" if corpo.tipo == "hotel" else "voo"
        valor = json.dumps(corpo.item, ensure_ascii=False) if corpo.item else None
        with banco.trava:
            if corpo.tipo == "hotel" and corpo.base > 0:
                conexao.execute("UPDATE viagem_base SET hospedagem = ? WHERE viagem_id = ? AND ordem = ?",
                                (valor, viagem_id, corpo.base))
            else:
                conexao.execute(f"UPDATE viagem SET {coluna} = ? WHERE id = ?", (valor, viagem_id))
            conexao.commit()
        return {"ok": True}

    @app.put("/api/viagens/{viagem_id}/mes")
    def escolher_mes(viagem_id: int, corpo: MesDaViagem):
        """Mês da viagem escolhido em "Quando ir" (o roteiro usa os eventos desse mês)."""
        exigir_viagem(viagem_id)
        with banco.trava:
            conexao.execute("UPDATE viagem SET mes = ? WHERE id = ?", (corpo.mes, viagem_id))
            # Uma chegada marcada em outro mês deixa de valer: o roteiro volta a sugerir a data.
            conexao.execute("UPDATE viagem SET inicio = NULL WHERE id = ? AND inicio IS NOT NULL "
                            "AND CAST(substr(inicio, 6, 2) AS INTEGER) IS NOT ?", (viagem_id, corpo.mes))
            conexao.commit()
        return {"ok": True, "mes": corpo.mes}

    @app.get("/api/viagens/{viagem_id}/roteiro")
    def ver_roteiro(viagem_id: int):
        """Fase 3: os dias da viagem com os lugares e eventos curtidos, por proximidade."""
        exigir_viagem(viagem_id)
        pais = recomendacao.regiao_da_viagem(conexao, viagem_id)["pais"]
        return roteiro.montar(conexao, viagem_id, paises.get(pais, {}))

    @app.post("/api/viagens/{viagem_id}/praticos")
    def conferir_praticos(viagem_id: int):
        """Começa (em segundo plano) a pesquisa de dias de fechamento, horários e reservas dos curtidos."""
        exigir_viagem(viagem_id)
        pais = recomendacao.regiao_da_viagem(conexao, viagem_id)["pais"]
        if llm.disponivel() and pratico.pendentes(conexao, viagem_id):
            importacoes.conferir_praticos(viagem_id, pais)
        return importacoes.estado(f"viagem/{viagem_id}/praticos")

    @app.get("/api/viagens/{viagem_id}/praticos")
    def estado_praticos(viagem_id: int):
        exigir_viagem(viagem_id)
        return importacoes.estado(f"viagem/{viagem_id}/praticos")

    @app.post("/api/viagens/{viagem_id}/osm")
    def conferir_osm(viagem_id: int):
        """Refaz (em segundo plano) a importação do OpenStreetMap em volta das bases da viagem."""
        exigir_viagem(viagem_id)
        regiao = recomendacao.regiao_da_viagem(conexao, viagem_id)
        if regiao["bases"]:
            importacoes.conferir_osm(viagem_id, regiao["pais"])
        return importacoes.estado(f"viagem/{viagem_id}/osm")

    @app.get("/api/viagens/{viagem_id}/osm")
    def estado_osm(viagem_id: int):
        exigir_viagem(viagem_id)
        return importacoes.estado(f"viagem/{viagem_id}/osm")

    @app.get("/api/viagens/{viagem_id}/antes")
    def antes_de_ir(viagem_id: int):
        """Lista "Antes de ir": reservas do roteiro e itens gerais do país, com a data de cada um."""
        exigir_viagem(viagem_id)
        return antes.montar(conexao, viagem_id, config_da_viagem(viagem_id))

    @app.put("/api/viagens/{viagem_id}/antes/{chave}")
    def marcar_antes(viagem_id: int, chave: str, corpo: Feito):
        exigir_viagem(viagem_id)
        antes.marcar(conexao, viagem_id, chave, corpo.feito)
        return {"ok": True}

    @app.get("/api/viagens/{viagem_id}/exportar/{formato}")
    def exportar_roteiro(viagem_id: int, formato: str):
        """O roteiro num arquivo para o celular: `ics` (calendário), `kml` (Google My Maps), `html` ou `pdf`."""
        viagem = exigir_viagem(viagem_id)
        config_pais = config_da_viagem(viagem_id)
        dados = roteiro.montar(conexao, viagem_id, config_pais)
        nome = viagem["nome"]
        arquivo = "".join(c if c.isalnum() else "-" for c in recomendacao._normalizar(nome)).strip("-") or "roteiro"
        if formato == "ics":
            corpo, tipo = exportar.ics(dados, nome, viagem_id), "text/calendar; charset=utf-8"
        elif formato == "kml":
            corpo, tipo = exportar.kml(dados, nome), "application/vnd.google-earth.kml+xml; charset=utf-8"
        elif formato in ("html", "pdf"):
            lista = antes.montar(conexao, viagem_id, config_pais, dados_roteiro=dados)
            corpo, tipo = exportar.html(dados, lista, nome), "text/html; charset=utf-8"
            if formato == "pdf":
                try:
                    corpo, tipo = exportar.pdf(corpo), "application/pdf"
                except exportar.SemPdf as erro:
                    raise HTTPException(503, str(erro)) from erro
        else:
            raise HTTPException(404, f"Formato desconhecido: {formato}")
        return Response(corpo, media_type=tipo,
                        headers={"Content-Disposition": f'attachment; filename="{arquivo}.{formato}"'})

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
        # Sem isto, a janela guarda a página por horas e mostra a versão antiga depois de atualizar.
        # Os arquivos de /assets têm o hash no nome e podem ficar guardados.
        revalidar = {"Cache-Control": "no-cache"}
        app.mount("/assets", StaticFiles(directory=pasta_frontend / "assets"), name="assets")

        @app.get("/{caminho:path}", include_in_schema=False)
        def frontend(caminho: str):
            arquivo = (pasta_frontend / caminho).resolve()
            if caminho and arquivo.is_file() and arquivo.is_relative_to(pasta_frontend.resolve()):
                return FileResponse(arquivo, headers=revalidar)
            return FileResponse(pasta_frontend / "index.html", headers=revalidar)

    return app

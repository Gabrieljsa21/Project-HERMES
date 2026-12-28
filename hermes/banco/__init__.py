"""Acesso ao SQLite do HERMES."""

import re
import sqlite3
import threading
from pathlib import Path

from hermes.config import CAMINHO_BANCO

VERSAO_ESQUEMA = 24
_ARQUIVO_ESQUEMA = Path(__file__).with_name("esquema.sql")

# Passos para levar um banco da versão anterior até a chave do dicionário.
MIGRACOES = {
    2: ["ALTER TABLE cidade ADD COLUMN populacao INTEGER"],
    3: [],  # tabela `traducao`: tabela nova, já criada pelo CREATE TABLE IF NOT EXISTS do esquema
    4: ["ALTER TABLE viagem ADD COLUMN cidade_base TEXT REFERENCES cidade(chave)",
        "ALTER TABLE viagem ADD COLUMN raio_km INTEGER"],
    5: ["ALTER TABLE atracao ADD COLUMN tipo TEXT"],  # e as tabelas novas de temas e tipos
    # Bancos que chegaram à versão 5 durante o desenvolvimento ficaram sem esta coluna.
    6: ["ALTER TABLE reacao_tipo ADD COLUMN escolha TEXT"],
    # Templo e santuário viraram uma pergunta só: vale o "sim" e a escolha que existir.
    7: ["ALTER TABLE atracao ADD COLUMN meses TEXT",
        "INSERT OR IGNORE INTO reacao_tipo (viagem_id, tipo, resposta, escolha, criado_em) "
        "SELECT viagem_id, 'templo_santuario', resposta, escolha, criado_em FROM reacao_tipo "
        "WHERE tipo IN ('templo', 'santuario') ORDER BY resposta = 'sim' DESC, escolha IS NULL",
        "DELETE FROM reacao_tipo WHERE tipo IN ('templo', 'santuario')"],
    8: [],  # tabela `clima_mensal`: nova, criada pelo CREATE TABLE IF NOT EXISTS do esquema
    9: ["ALTER TABLE clima_mensal ADD COLUMN neve_cm REAL"],
    # Tabelas `evento_edicao` e `evento_imperdivel` vêm do esquema. A pesquisa de eventos
    # passou a pedir mais eventos (feiras de figures, cosplay de rua): refaz as de eventos.
    10: ["DELETE FROM pesquisa_tema WHERE tema LIKE 'eventos:%'",
         "ALTER TABLE viagem ADD COLUMN ano INTEGER"],
    11: ["ALTER TABLE viagem ADD COLUMN mes INTEGER"],  # e a tabela `roteiro_ajuste`, do esquema
    12: ["ALTER TABLE viagem ADD COLUMN inicio TEXT", "ALTER TABLE viagem ADD COLUMN origem TEXT",
         "ALTER TABLE viagem ADD COLUMN hospedagem TEXT", "ALTER TABLE viagem ADD COLUMN voo TEXT"],  # e `cotacao`
    13: ["ALTER TABLE viagem ADD COLUMN noturno INTEGER NOT NULL DEFAULT 0"],
    # Tabelas `viagem_base`, `pratico`, `antes_feito`, `preco_voo` e `aviso` vêm do esquema.
    14: ["ALTER TABLE viagem ADD COLUMN alerta_preco INTEGER NOT NULL DEFAULT 1"],
    # Avisos de preço também vão para o Discord, pela GAIA: guarda quando foram.
    15: ["ALTER TABLE aviso ADD COLUMN discord_em TEXT"],
    # Avisos de destino vigiado não têm viagem: `aviso.viagem_id` passa a aceitar nulo (o SQLite
    # não muda NOT NULL; a tabela é refeita) e ganha `alvo_id`. `alvo_preco` e `preco_alvo` vêm do esquema.
    16: ["CREATE TABLE aviso_novo (id INTEGER PRIMARY KEY, viagem_id INTEGER REFERENCES viagem(id), "
         "alvo_id INTEGER REFERENCES alvo_preco(id), tipo TEXT NOT NULL, chave TEXT NOT NULL, texto TEXT NOT NULL, "
         "link TEXT, criado_em TEXT NOT NULL, lido INTEGER NOT NULL DEFAULT 0, discord_em TEXT, "
         "UNIQUE (viagem_id, tipo, chave))",
         "INSERT INTO aviso_novo (id, viagem_id, tipo, chave, texto, link, criado_em, lido, discord_em) "
         "SELECT id, viagem_id, tipo, chave, texto, link, criado_em, lido, discord_em FROM aviso",
         "DROP TABLE aviso",
         "ALTER TABLE aviso_novo RENAME TO aviso"],
    # O custo de ir e voltar de casa até o aeroporto entra na conta (o usuário vai de ônibus).
    17: ["ALTER TABLE preco_alvo ADD COLUMN terra INTEGER NOT NULL DEFAULT 0",
         "ALTER TABLE preco_alvo ADD COLUMN total INTEGER",
         "UPDATE preco_alvo SET total = preco + terra WHERE total IS NULL"],
    # Região pela cadeia P131 (atração sem cidade) e lugar fechado ou complexo fora dos cards.
    18: ["ALTER TABLE atracao ADD COLUMN regiao TEXT REFERENCES regiao(chave)",
         "ALTER TABLE atracao ADD COLUMN oculto TEXT"],
    19: [],  # tabela `traducao_falha`: nova, já criada pelo CREATE TABLE IF NOT EXISTS do esquema
    # Lugares do OpenStreetMap em volta das bases: quando a região da viagem foi importada.
    20: ["ALTER TABLE viagem ADD COLUMN osm_em TEXT"],
    # A Gala fala o aviso: frase curta, sem código de aeroporto nem data em número.
    21: ["ALTER TABLE aviso ADD COLUMN fala TEXT"],
    22: [],  # tabela `vigia_rodada`: nova, já criada pelo CREATE TABLE IF NOT EXISTS do esquema
    # Horário do voo do dia, para a opção de trem. Os dias antigos: `destinos.refazer_historico`.
    23: ["ALTER TABLE preco_alvo ADD COLUMN ida_sai TEXT", "ALTER TABLE preco_alvo ADD COLUMN volta_chega TEXT"],
    24: [],  # tabela `busca_foto`: nova, já criada pelo CREATE TABLE IF NOT EXISTS do esquema
}

# A API atende cada pedido numa thread e a importação roda em outra; todo
# acesso à conexão compartilhada passa por esta trava.
trava = threading.RLock()


def conectar(caminho: Path | str = CAMINHO_BANCO) -> sqlite3.Connection:
    """Abre o banco, criando o esquema na primeira vez e migrando bancos antigos."""
    if str(caminho) != ":memory:":
        Path(caminho).parent.mkdir(parents=True, exist_ok=True)
    conexao = sqlite3.connect(caminho, check_same_thread=False)
    conexao.row_factory = sqlite3.Row
    conexao.execute("PRAGMA foreign_keys = ON")
    _criar_esquema(conexao)
    return conexao


def _criar_esquema(conexao: sqlite3.Connection) -> None:
    conexao.executescript(_ARQUIVO_ESQUEMA.read_text(encoding="utf-8"))
    linha = conexao.execute("SELECT versao FROM versao_esquema").fetchone()
    if linha is None:
        conexao.execute("INSERT INTO versao_esquema (versao) VALUES (?)", (VERSAO_ESQUEMA,))
    else:
        for alvo in range(linha["versao"] + 1, VERSAO_ESQUEMA + 1):
            for comando in MIGRACOES[alvo]:
                if not _coluna_ja_existe(conexao, comando):
                    conexao.execute(comando)
            conexao.execute("UPDATE versao_esquema SET versao = ?", (alvo,))
    conexao.commit()


def _coluna_ja_existe(conexao: sqlite3.Connection, comando: str) -> bool:
    """Uma tabela que não existia no banco antigo nasce do esquema já com a
    coluna nova; o `ADD COLUMN` da migração então falharia."""
    achado = re.match(r"\s*ALTER TABLE (\w+) ADD COLUMN (\w+)", comando, re.IGNORECASE)
    if not achado:
        return False
    tabela, coluna = achado.groups()
    return any(linha["name"] == coluna for linha in conexao.execute(f"PRAGMA table_info({tabela})"))


def versao(conexao: sqlite3.Connection) -> int:
    return conexao.execute("SELECT versao FROM versao_esquema").fetchone()["versao"]


def sincronizar_paises(conexao: sqlite3.Connection, paises: dict) -> None:
    """Grava os países de `config/paises.json` na tabela `pais`."""
    conexao.executemany(
        "INSERT INTO pais (codigo, nome, moeda) VALUES (?, ?, ?) "
        "ON CONFLICT(codigo) DO UPDATE SET nome = excluded.nome, moeda = excluded.moeda",
        [(codigo, dados["nome"], dados["moeda"]) for codigo, dados in paises.items()],
    )
    conexao.commit()

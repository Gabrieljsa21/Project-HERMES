"""Caminhos e configuração do HERMES.

`config/paises.json` diz quais provedores cada país usa. Adicionar um país ou
uma fonte nova é editar esse arquivo e registrar o provedor; os motores não
mudam.
"""

import json
import os
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
PASTA_DADOS = Path(os.environ.get("HERMES_DADOS", RAIZ / "data"))
CAMINHO_BANCO = PASTA_DADOS / "hermes.db"
CAMINHO_PAISES = RAIZ / "config" / "paises.json"
# Custo de casa até cada aeroporto: o do usuário fica em data/ (fora do git);
# sem ele, vale o exemplo do repositório.
CAMINHO_ORIGENS = PASTA_DADOS / "origens.json"
CAMINHO_ORIGENS_EXEMPLO = RAIZ / "config" / "origens.exemplo.json"
# Spread e IOF somados ao câmbio de referência: o padrão do repositório, ou o do usuário em data/.
CAMINHO_CAMBIO = PASTA_DADOS / "cambio.json"
CAMINHO_CAMBIO_PADRAO = RAIZ / "config" / "cambio.json"
PASTA_FRONTEND = RAIZ / "frontend" / "dist"

# Só este PC; o celular chega pelo IP do Tailscale (`celular.py`). `0.0.0.0` abriria as viagens à rede inteira.
HOST = os.environ.get("HERMES_HOST", "127.0.0.1")
PORTA = int(os.environ.get("HERMES_PORTA", "8790"))


def carregar_paises(caminho: Path = CAMINHO_PAISES) -> dict:
    """Lê `config/paises.json`: código ISO do país -> nome e provedores."""
    with open(caminho, encoding="utf-8") as arquivo:
        return json.load(arquivo)

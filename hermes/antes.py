"""Lista "Antes de ir": o que resolver antes da viagem, com a data de cada item.

Dois tipos de item:
- **reserva**: lugar ou evento do roteiro que pede reserva ou ingresso antecipado
  (`hermes.pratico`). A data é a partir de quando reservar: o dia da visita menos
  a antecedência achada na pesquisa (sem antecedência, `ANTECEDENCIA_PADRAO`);
- **geral**: itens do país (`antes_de_ir` em `config/paises.json`: passaporte,
  passagem, seguro, chip de celular). A data é o prazo: a chegada menos
  `dias_antes`. Item com `cidades` só vale para viagem com uma delas de base.

Cada item tem a situação: "feito" (o usuário marcou), "agora" (a data chegou ou
chega em até `DIAS_AGORA`) ou "depois".
"""

import sqlite3
from datetime import date, timedelta

from hermes import banco, recomendacao, roteiro

ANTECEDENCIA_PADRAO = 30
DIAS_AGORA = 7


def feitos(conexao: sqlite3.Connection, viagem_id: int) -> set[str]:
    with banco.trava:
        return {l["chave"] for l in conexao.execute("SELECT chave FROM antes_feito WHERE viagem_id = ?", (viagem_id,))}


def marcar(conexao: sqlite3.Connection, viagem_id: int, chave: str, feito: bool) -> None:
    with banco.trava:
        if feito:
            conexao.execute("INSERT OR IGNORE INTO antes_feito (viagem_id, chave) VALUES (?, ?)", (viagem_id, chave))
        else:
            conexao.execute("DELETE FROM antes_feito WHERE viagem_id = ? AND chave = ?", (viagem_id, chave))
        conexao.commit()


def montar(conexao: sqlite3.Connection, viagem_id: int, config_pais: dict, hoje: date | None = None,
           dados_roteiro: dict | None = None) -> dict:
    hoje = hoje or date.today()
    dados = dados_roteiro or roteiro.montar(conexao, viagem_id, config_pais)
    chegada = date.fromisoformat(dados["inicio"])
    marcados = feitos(conexao, viagem_id)
    cidades = {b["cidade"] for b in recomendacao.regiao_da_viagem(conexao, viagem_id)["bases"]}

    itens = []
    for geral in config_pais.get("antes_de_ir", []):
        if geral.get("cidades") and not cidades & set(geral["cidades"]):
            continue
        itens.append({"chave": f"geral:{geral['chave']}", "tipo": "geral", "nome": geral["nome"],
                      "texto": geral.get("texto"), "data": chegada - timedelta(days=geral["dias_antes"]),
                      "visita": None, "dia": None, "url": geral.get("url")})
    for dia in dados["dias"]:
        for item in dia["itens"] + dia["noite"]:
            if not item["reserva"]:
                continue
            visita = date.fromisoformat(dia["data"])
            antecedencia = item["antecedencia_dias"] if item["antecedencia_dias"] is not None else ANTECEDENCIA_PADRAO
            itens.append({"chave": item["chave"], "tipo": "reserva", "nome": item["nome"],
                          "texto": item["reserva_como"], "data": visita - timedelta(days=antecedencia),
                          "visita": visita.isoformat(), "dia": dia["numero"], "url": item["reserva_url"]})

    for item in itens:
        item["situacao"] = ("feito" if item["chave"] in marcados else
                            "agora" if item["data"] <= hoje + timedelta(days=DIAS_AGORA) else "depois")
        item["data"] = item["data"].isoformat()
    itens.sort(key=lambda i: (i["situacao"] == "feito", i["data"], i["nome"]))
    return {
        "itens": itens, "inicio": dados["inicio"], "datas_definidas": dados["datas_definidas"],
        "feitos": sum(i["situacao"] == "feito" for i in itens),
        "praticos_pendentes": dados["praticos_pendentes"],
    }

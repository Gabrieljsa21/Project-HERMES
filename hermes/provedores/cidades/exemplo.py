"""Cidades de exemplo, sem rede, para os testes."""

from hermes.provedores.base import CidadeImportada, Fonte, Progresso, registrar

_CIDADES = [
    ("Tóquio", 35.6895, 139.6917, "Tóquio"),
    ("Quioto", 35.0116, 135.7681, "Quioto"),
    ("Osaka", 34.6937, 135.5023, "Osaka"),
]


@registrar("cidades", "exemplo")
class ProvedorCidadesExemplo:
    def buscar(self, pais: str, config_pais: dict, progresso: Progresso) -> list[CidadeImportada]:
        fonte = Fonte(provedor=self.nome, tipo="exemplo", confianca="baixa")
        return [
            CidadeImportada(chave=f"exemplo:cidade-{indice}", nome=nome, fonte=fonte, latitude=latitude,
                            longitude=longitude, regiao_chave=f"exemplo:regiao-{indice}", regiao_nome=regiao)
            for indice, (nome, latitude, longitude, regiao) in enumerate(_CIDADES, start=1)
        ] if pais == "JP" else []

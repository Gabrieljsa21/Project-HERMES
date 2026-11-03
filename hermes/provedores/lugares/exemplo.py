"""Lugares de exemplo, sem rede, para os testes."""

from hermes.provedores.base import Fonte, LugarImportado, Progresso, registrar

_LUGARES = [
    ("Fushimi Inari-taisha", "cultura", 34.9671, 135.7727, 60),
    ("Akihabara", "bairros", 35.6984, 139.7731, 50),
    ("Dotonbori", "gastronomia", 34.6687, 135.5013, 30),
    ("Monte Fuji", "natureza", 35.3606, 138.7274, 140),
    ("Kiyomizu-dera", "cultura", 34.9949, 135.7850, 70),
    ("Tokyo Disneyland", "parques", 35.6329, 139.8804, 40),
]


@registrar("lugares", "exemplo")
class ProvedorExemplo:
    def buscar(self, pais: str, config_pais: dict, progresso: Progresso) -> list[LugarImportado]:
        if pais != "JP":
            return []
        fonte = Fonte(provedor=self.nome, tipo="exemplo", confianca="baixa")
        return [
            LugarImportado(
                chave=f"exemplo:{indice}",
                nome=nome,
                categoria=categoria,
                latitude=latitude,
                longitude=longitude,
                popularidade=popularidade,
                fonte=fonte,
                conteudo_bruto={"nome": nome},
            )
            for indice, (nome, categoria, latitude, longitude, popularidade) in enumerate(_LUGARES, start=1)
        ]

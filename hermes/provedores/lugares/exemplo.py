"""Lugares de exemplo, sem rede, para os testes."""

from hermes.provedores.base import Fonte, LugarImportado, Progresso, registrar

_LUGARES = [
    ("Fushimi Inari-taisha", "cultura", "santuario", 34.9671, 135.7727, 60),
    ("Akihabara", "bairros", "bairro", 35.6984, 139.7731, 50),
    ("Dotonbori", "gastronomia", "bairro", 34.6687, 135.5013, 30),
    ("Monte Fuji", "natureza", "montanha", 35.3606, 138.7274, 140),
    ("Kiyomizu-dera", "cultura", "templo", 34.9949, 135.7850, 70),
    ("Tokyo Disneyland", "parques", "parque_tematico", 35.6329, 139.8804, 40),
    ("Aquário de Sumida", "parques", "aquario", 35.7101, 139.8107, 12),
    ("Kamogawa Sea World", "parques", "aquario", 35.1167, 140.1104, 15),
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
                tipo=tipo,
                latitude=latitude,
                longitude=longitude,
                popularidade=popularidade,
                fonte=fonte,
                conteudo_bruto={"nome": nome},
            )
            for indice, (nome, categoria, tipo, latitude, longitude, popularidade) in enumerate(_LUGARES, start=1)
        ]

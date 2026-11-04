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
    # Sem tipo substituível: viram card próprio.
    ("Cruzamento de Shibuya", "bairros", None, 35.6595, 139.7005, 80),
    ("Museu Ghibli", "cultura_pop", "cultura_pop", 35.6962, 139.5704, 45),
    ("Super Potato", "compras", None, 35.7003, 139.7710, 22),         # a 300 m de Akihabara
    ("Cerimônia do chá em Uji", "cultura", None, 34.8893, 135.8077, 18),
    ("Comiket", "eventos", "evento", 35.6298, 139.7942, 55, (8, 12)),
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
                meses=meses[0] if meses else (),
                fonte=fonte,
                conteudo_bruto={"nome": nome},
            )
            for indice, (nome, categoria, tipo, latitude, longitude, popularidade, *meses)
            in enumerate(_LUGARES, start=1)
        ]

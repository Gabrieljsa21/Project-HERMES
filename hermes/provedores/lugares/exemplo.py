"""Provedor de exemplo da Fase 0.

Devolve três lugares fixos para testar o caminho completo (provedor ->
importação bruta -> catálogo) sem rede. Será substituído pelos provedores
reais (OSM, Wikidata, Wikivoyage) na Fase 1.
"""

from hermes.provedores.base import Fonte, LugarImportado, registrar

_LUGARES = [
    ("Fushimi Inari-taisha", "cultura", "Quioto", 34.9671, 135.7727),
    ("Akihabara", "anime_games", "Tóquio", 35.6984, 139.7731),
    ("Dotonbori", "gastronomia", "Osaka", 34.6687, 135.5013),
]


@registrar("lugares", "exemplo")
class ProvedorExemplo:
    def buscar(self, pais: str) -> list[LugarImportado]:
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
                fonte=fonte,
                conteudo_bruto={"nome": nome, "cidade": cidade},
            )
            for indice, (nome, categoria, cidade, latitude, longitude) in enumerate(_LUGARES, start=1)
        ]

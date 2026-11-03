"""Tipos de lugar e temas de interesse.

**Tipo** é a classe fina do lugar (aquário, templo, castelo). Os tipos
*substituíveis* são aqueles em que um costuma bastar na viagem: em vez de
mostrar cada aquário como card, o deck pergunta "Quer visitar um aquário?" e,
se a resposta for sim, o HERMES mostra o ranking dos melhores da região.
Lugar de tipo não substituível (bairro) ou famoso o bastante para ser
imperdível (Senso-ji, Monte Fuji) continua como card próprio.

**Tema** é um interesse de nicho que as classes do Wikidata não cobrem
(cultura otaku, games). Os lugares de cada tema são pesquisados à parte
(`hermes.temas`).
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Tipo:
    nome: str            # "Aquário"
    pergunta: str        # "Quer visitar um aquário?"
    substituivel: bool


TIPOS = {
    "parque_tematico": Tipo("Parque temático", "Quer ir a um parque temático ou de diversões?", True),
    "zoologico": Tipo("Zoológico", "Quer visitar um zoológico?", True),
    "aquario": Tipo("Aquário", "Quer visitar um aquário?", True),
    "santuario": Tipo("Santuário", "Quer visitar um santuário?", True),
    "templo": Tipo("Templo", "Quer visitar um templo?", True),
    "castelo": Tipo("Castelo", "Quer visitar um castelo?", True),
    "museu": Tipo("Museu", "Quer visitar um museu?", True),
    "sitio_arqueologico": Tipo("Sítio arqueológico", "Quer visitar um sítio arqueológico?", True),
    "montanha": Tipo("Montanha", "Quer subir ou ver de perto uma montanha?", True),
    "parque_nacional": Tipo("Parque nacional", "Quer conhecer um parque nacional?", True),
    "jardim": Tipo("Jardim", "Quer visitar um jardim?", True),
    "parque": Tipo("Parque", "Quer passear num parque?", True),
    "cachoeira": Tipo("Cachoeira", "Quer ver uma cachoeira?", True),
    "lago": Tipo("Lago", "Quer conhecer um lago?", True),
    "onsen": Tipo("Fonte termal", "Quer ir a uma fonte termal (onsen)?", True),
    "praia": Tipo("Praia", "Quer ir a uma praia?", True),
    "mercado": Tipo("Mercado", "Quer visitar um mercado?", True),
    "centro_comercial": Tipo("Centro comercial", "Quer visitar um centro comercial?", True),
    "torre": Tipo("Torre", "Quer subir numa torre?", True),
    "arranha_ceu": Tipo("Arranha-céu", "Quer ver um arranha-céu famoso?", True),
    "ponte": Tipo("Ponte", "Quer ver uma ponte famosa?", True),
    "bairro": Tipo("Bairro", "", False),
    "cultura_pop": Tipo("Cultura pop", "", False),
}

TEMAS = {
    "otaku": "Cultura otaku: lojas, bairros e cafés temáticos",
    "anime_manga": "Anime e mangá: museus, estúdios e lugares de obras famosas",
    "games": "Games: lojas, museus e lugares de jogos e fliperamas",
    "cosplay": "Cosplay: lugares e encontros de cosplay",
}

RESPOSTAS_TIPO = ("sim", "nao", "talvez")


def substituivel(tipo: str | None) -> bool:
    return bool(tipo) and tipo in TIPOS and TIPOS[tipo].substituivel

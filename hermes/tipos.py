"""Tipos de lugar e temas de interesse.

**Tipo** é a classe fina do lugar (aquário, templo, castelo). Os tipos
*substituíveis* são aqueles em que um costuma bastar na viagem: em vez de
mostrar cada aquário como card, o deck pergunta "Quer visitar um aquário?" e,
se a resposta for sim, o HERMES mostra o ranking dos melhores da região.
Tipos em que a experiência é a mesma (templo e santuário: nos dois dá para
tirar o omikuji) dividem uma pergunta só (`GRUPOS`). O texto da pergunta pode
mudar por país (`perguntas` em `config/paises.json`).

Bairro não vira card: ele só diz onde as coisas ficam ("fica em Akihabara"),
a menos que seja de um tema de interesse. Evento é sempre card próprio.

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
    grupo: str | None = None   # pergunta compartilhada com outros tipos (`GRUPOS`)


TIPOS = {
    "parque_tematico": Tipo("Parque temático", "Quer ir a um parque temático ou de diversões?", True),
    "zoologico": Tipo("Zoológico", "Quer visitar um zoológico?", True),
    "aquario": Tipo("Aquário", "Quer visitar um aquário?", True),
    "santuario": Tipo("Santuário", "Quer visitar um santuário?", True, "templo_santuario"),
    "templo": Tipo("Templo", "Quer visitar um templo?", True, "templo_santuario"),
    "igreja": Tipo("Igreja", "Quer visitar uma igreja?", True),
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
    "evento": Tipo("Evento", "", False),
}

# Perguntas que juntam vários tipos.
GRUPOS = {
    "templo_santuario": Tipo("Templo ou santuário", "Quer visitar um templo ou santuário?", True),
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


def pergunta_do_tipo(tipo: str | None) -> str | None:
    """Chave da pergunta que cobre o tipo: o grupo dele ou o próprio tipo."""
    if not substituivel(tipo):
        return None
    return TIPOS[tipo].grupo or tipo


def perguntas() -> dict[str, Tipo]:
    """Todas as perguntas: os grupos e os tipos substituíveis sem grupo."""
    soltas = {chave: tipo for chave, tipo in TIPOS.items() if tipo.substituivel and not tipo.grupo}
    return {**GRUPOS, **soltas}


def tipos_da_pergunta(pergunta: str) -> set[str]:
    return {tipo for tipo in TIPOS if pergunta_do_tipo(tipo) == pergunta}


def texto_da_pergunta(pergunta: str, config_pais: dict | None) -> str:
    """Texto do país (`perguntas` em `config/paises.json`) ou o genérico."""
    return ((config_pais or {}).get("perguntas", {}).get(pergunta)
            or perguntas()[pergunta].pergunta)

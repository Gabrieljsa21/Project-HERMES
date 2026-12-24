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
    "museu_comida": Tipo("Museu de comida", "Quer visitar um museu de comida ou bebida?", True),
    "rua_de_comida": Tipo("Ruela de comida", "Quer comer numa ruela de bares e restaurantes?", True),
    "rua_comercial": Tipo("Rua comercial", "Quer passear por uma rua comercial?", True),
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

@dataclass(frozen=True)
class InfoTema:
    grupo: str           # chave de GRUPOS_TEMA (só para a tela agrupar)
    categoria: str       # categoria de quem não cabe em nenhuma classe do Wikidata


# Grupos da tela de interesses, na ordem em que aparecem.
GRUPOS_TEMA = {
    "cultura_pop": "Cultura pop",
    "comida_noite": "Comida e noite",
    "cultura": "Cultura, arte e história",
    "passeios": "Cidade e passeios",
    "aventura": "Esporte e aventura",
}

TEMAS = {
    "otaku": "Cultura otaku: lojas, bairros e cafés temáticos",
    "anime_manga": "Anime e mangá: museus, estúdios e lugares de obras famosas",
    "games": "Games: lojas, museus e lugares de jogos e fliperamas",
    "cosplay": "Cosplay: lugares e encontros de cosplay",
    "musica": "Música e idols: casas de show, lojas e lugares da música pop",
    "carros": "Carros e cultura JDM: encontros de carros customizados, drift, museus e lojas de peças",
    "gastronomia": "Gastronomia: comida típica, comida de rua, mercados e restaurantes famosos",
    "cafes_tematicos": "Cafés temáticos: cafés de animais, maid cafés e restaurantes temáticos",
    "vida_noturna": "Vida noturna: bares, karaokê e ruas noturnas famosas",
    "tradicional": "Cultura tradicional: cerimônia do chá, quimono, artesanato e teatro",
    "historia": "Samurais e história: castelos, museus e vilas históricas",
    "arte": "Arte e design: museus de arte, arte digital e arquitetura moderna",
    "tecnologia": "Tecnologia e robôs: museus de ciência, showrooms e lojas de eletrônicos",
    "compras": "Moda e compras: ruas de moda, lojas de departamento e outlets",
    "mirantes": "Mirantes e fotografia: vistas da cidade e paisagens famosas",
    "esportes": "Esportes: sumô, beisebol, artes marciais e estádios",
    "curiosos": "Lugares curiosos: lugares incomuns, com página no Atlas Obscura",
    "trilhas": "Trilhas e natureza: caminhadas, florestas e montanhas acessíveis",
    "mergulho": "Mergulho: escolas com curso de certificação e pontos de mergulho",
}

DETALHES_TEMA = {
    "otaku": InfoTema("cultura_pop", "cultura_pop"),
    "anime_manga": InfoTema("cultura_pop", "cultura_pop"),
    "games": InfoTema("cultura_pop", "cultura_pop"),
    "cosplay": InfoTema("cultura_pop", "cultura_pop"),
    "musica": InfoTema("cultura_pop", "cultura_pop"),
    "carros": InfoTema("cultura_pop", "cultura_pop"),
    "gastronomia": InfoTema("comida_noite", "gastronomia"),
    "cafes_tematicos": InfoTema("comida_noite", "gastronomia"),
    "vida_noturna": InfoTema("comida_noite", "bairros"),
    "tradicional": InfoTema("cultura", "cultura"),
    "historia": InfoTema("cultura", "cultura"),
    "arte": InfoTema("cultura", "cultura"),
    "tecnologia": InfoTema("passeios", "compras"),
    "compras": InfoTema("passeios", "compras"),
    "mirantes": InfoTema("passeios", "arquitetura"),
    "esportes": InfoTema("aventura", "cultura"),
    "curiosos": InfoTema("passeios", "cultura"),
    "trilhas": InfoTema("aventura", "natureza"),
    "mergulho": InfoTema("aventura", "natureza"),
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

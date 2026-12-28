-- Esquema do HERMES. Bancos criados por este arquivo já nascem na versão
-- atual (`VERSAO_ESQUEMA`); bancos antigos sobem pelas `MIGRACOES`.
--
-- Três camadas:
--   1. importacao_bruta: o que cada provedor devolveu, sem tratamento.
--   2. catálogo (pais, regiao, cidade, atracao, evento, imagem): derivado da
--      camada bruta; pode ser reconstruído a qualquer reimportação.
--   3. dados do usuário (reacao, perfil_viagem, viagem): nunca apagados por
--      uma reimportação. Apontam para o catálogo pela `chave` persistente
--      ("wikidata:Q123" ou "osm:node/456"), não pelo id interno.

CREATE TABLE IF NOT EXISTS versao_esquema (
    versao INTEGER NOT NULL
);

-- Origem de um registro. Todo registro do catálogo aponta para uma fonte.
CREATE TABLE IF NOT EXISTS fonte (
    id INTEGER PRIMARY KEY,
    provedor TEXT NOT NULL,
    url TEXT,
    licenca TEXT,
    autor TEXT,
    trecho TEXT,                          -- texto que comprova o dado extraído
    tipo TEXT NOT NULL CHECK (tipo IN ('oficial', 'aberta', 'estimativa', 'extraido_llm', 'exemplo')),
    confianca TEXT NOT NULL CHECK (confianca IN ('alta', 'media', 'baixa')),
    verificado_em TEXT NOT NULL           -- data ISO
);

-- Proveniência campo a campo, só para dados que viram decisão: preço, data
-- de evento, horário de funcionamento e clima.
CREATE TABLE IF NOT EXISTS proveniencia_campo (
    entidade TEXT NOT NULL,               -- 'atracao', 'evento', ...
    chave TEXT NOT NULL,                  -- chave persistente do registro
    campo TEXT NOT NULL,
    fonte_id INTEGER NOT NULL REFERENCES fonte(id),
    PRIMARY KEY (entidade, chave, campo)
);

CREATE TABLE IF NOT EXISTS importacao_bruta (
    id INTEGER PRIMARY KEY,
    provedor TEXT NOT NULL,
    chave_externa TEXT NOT NULL,
    conteudo TEXT NOT NULL,               -- JSON devolvido pelo provedor
    importado_em TEXT NOT NULL,
    UNIQUE (provedor, chave_externa)
);

CREATE TABLE IF NOT EXISTS pais (
    codigo TEXT PRIMARY KEY,              -- ISO 3166-1 alfa-2
    nome TEXT NOT NULL,
    moeda TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS regiao (
    chave TEXT PRIMARY KEY,
    pais TEXT NOT NULL REFERENCES pais(codigo),
    nome TEXT NOT NULL,
    fonte_id INTEGER REFERENCES fonte(id)
);

CREATE TABLE IF NOT EXISTS cidade (
    chave TEXT PRIMARY KEY,
    pais TEXT NOT NULL REFERENCES pais(codigo),
    regiao TEXT REFERENCES regiao(chave),
    nome TEXT NOT NULL,
    latitude REAL,
    longitude REAL,
    populacao INTEGER,
    fonte_id INTEGER REFERENCES fonte(id)
);

CREATE TABLE IF NOT EXISTS atracao (
    chave TEXT PRIMARY KEY,
    pais TEXT NOT NULL REFERENCES pais(codigo),
    cidade TEXT REFERENCES cidade(chave),
    nome TEXT NOT NULL,
    descricao TEXT,
    categoria TEXT NOT NULL,
    tipo TEXT,                            -- chave de hermes.tipos.TIPOS
    latitude REAL,
    longitude REAL,
    popularidade REAL NOT NULL DEFAULT 0,
    fonte_id INTEGER REFERENCES fonte(id),
    atualizado_em TEXT NOT NULL,
    meses TEXT,                           -- evento: meses em que costuma acontecer, "8,12"
    regiao TEXT REFERENCES regiao(chave), -- pela cadeia P131; vale mesmo sem cidade
    oculto TEXT                           -- 'fechado' ou 'complexo': fica fora dos cards
);

CREATE TABLE IF NOT EXISTS evento (
    chave TEXT PRIMARY KEY,
    pais TEXT NOT NULL REFERENCES pais(codigo),
    cidade TEXT REFERENCES cidade(chave),
    nome TEXT NOT NULL,
    descricao TEXT,
    categoria TEXT NOT NULL,
    data_inicio TEXT,
    data_fim TEXT,
    estado_edicao TEXT NOT NULL CHECK (estado_edicao IN ('confirmada', 'nao_anunciada', 'encerrada')),
    tipo_data TEXT NOT NULL CHECK (tipo_data IN ('oficial', 'estimada', 'sem_data')),
    recorrencia TEXT NOT NULL CHECK (recorrencia IN ('anual', 'sazonal', 'irregular', 'unica')),
    fonte_id INTEGER REFERENCES fonte(id),
    atualizado_em TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS imagem (
    id INTEGER PRIMARY KEY,
    entidade TEXT NOT NULL,
    chave TEXT NOT NULL,
    url TEXT NOT NULL,
    autor TEXT,
    licenca TEXT,
    fonte_id INTEGER REFERENCES fonte(id)
);

-- Lugares sem foto já procurados na Commons (`hermes/fotos.py`): voltam à fila depois de 60 dias.
CREATE TABLE IF NOT EXISTS busca_foto (
    chave TEXT PRIMARY KEY,               -- atracao.chave
    buscado_em TEXT NOT NULL              -- data ISO
);

CREATE TABLE IF NOT EXISTS viagem (
    id INTEGER PRIMARY KEY,
    pais TEXT NOT NULL REFERENCES pais(codigo),
    nome TEXT NOT NULL,
    dias INTEGER,
    viajantes INTEGER NOT NULL DEFAULT 1,
    cidade_base TEXT REFERENCES cidade(chave),  -- sem cidade base, o deck usa o país todo
    raio_km INTEGER,                            -- distância máxima da cidade base
    criado_em TEXT NOT NULL,
    ano INTEGER,                                -- ano da viagem (datas dos eventos); NULL: o ano que vem
    mes INTEGER,                                -- mês escolhido em "Quando ir"; NULL: o primeiro recomendado
    inicio TEXT,                                -- data de chegada (AAAA-MM-DD), da etapa de hospedagem
    origem TEXT,                                -- cidade de onde sai o voo
    hospedagem TEXT,                            -- JSON do hotel escolhido
    voo TEXT,                                   -- JSON da passagem escolhida
    noturno INTEGER NOT NULL DEFAULT 0,         -- "Sou da noite": o roteiro ganha um bloco da noite por dia
    alerta_preco INTEGER NOT NULL DEFAULT 1,    -- avisa quando a passagem das datas escolhidas cair
    osm_em TEXT                                 -- data da importação do OpenStreetMap em volta das bases
);

-- Outras bases da viagem, depois da cidade base (`viagem.cidade_base`, a primeira): a viagem
-- passa `dias` em cada uma, na ordem. Os dias da primeira são o total menos os destas.
CREATE TABLE IF NOT EXISTS viagem_base (
    viagem_id INTEGER NOT NULL REFERENCES viagem(id),
    ordem INTEGER NOT NULL,               -- 1, 2, 3...
    cidade TEXT NOT NULL REFERENCES cidade(chave),
    raio_km INTEGER NOT NULL,
    dias INTEGER NOT NULL,
    hospedagem TEXT,                      -- JSON do hotel escolhido nesta base
    PRIMARY KEY (viagem_id, ordem)
);

-- Última reação vale; o histórico completo fica em reacao_historico.
CREATE TABLE IF NOT EXISTS reacao (
    viagem_id INTEGER NOT NULL REFERENCES viagem(id),
    entidade TEXT NOT NULL CHECK (entidade IN ('atracao', 'evento')),
    chave TEXT NOT NULL,
    tipo TEXT NOT NULL CHECK (tipo IN ('curtir', 'descartar', 'talvez', 'ja_conheco')),
    criado_em TEXT NOT NULL,
    PRIMARY KEY (viagem_id, entidade, chave)
);

CREATE TABLE IF NOT EXISTS reacao_historico (
    id INTEGER PRIMARY KEY,
    viagem_id INTEGER NOT NULL REFERENCES viagem(id),
    entidade TEXT NOT NULL,
    chave TEXT NOT NULL,
    tipo TEXT NOT NULL,
    criado_em TEXT NOT NULL
);

-- Peso de cada categoria no perfil de viagem. O perfil é do usuário, não da
-- viagem: o que se aprende no Japão vale para o próximo país.
CREATE TABLE IF NOT EXISTS perfil_viagem (
    categoria TEXT PRIMARY KEY,
    peso REAL NOT NULL DEFAULT 1.0,
    atualizado_em TEXT NOT NULL
);

-- Tradução de um campo do catálogo (hoje, a descrição para português). O
-- original continua no catálogo; `hash_original` diz de qual versão do texto
-- esta tradução saiu, para a tela nunca mostrar tradução de um texto velho.
CREATE TABLE IF NOT EXISTS traducao (
    entidade TEXT NOT NULL,
    chave TEXT NOT NULL,
    campo TEXT NOT NULL,
    idioma TEXT NOT NULL,
    hash_original TEXT NOT NULL,
    texto TEXT NOT NULL,
    modelo TEXT NOT NULL,
    criado_em TEXT NOT NULL,
    PRIMARY KEY (entidade, chave, campo, idioma)
);

-- Texto que o LLM não conseguiu traduzir ou resumir: depois de `MAXIMO_FALHAS` para a
-- mesma versão do original, sai da fila e o card mostra o original.
CREATE TABLE IF NOT EXISTS traducao_falha (
    chave TEXT NOT NULL,
    hash_original TEXT NOT NULL,
    tentativas INTEGER NOT NULL,
    PRIMARY KEY (chave, hash_original)
);

-- Temas de interesse escolhidos pelo usuário (cultura otaku, games...). São do
-- usuário, como o perfil de viagem.
CREATE TABLE IF NOT EXISTS interesse_tema (
    tema TEXT PRIMARY KEY,
    atualizado_em TEXT NOT NULL
);

-- Lugares encontrados pela pesquisa de um tema. O lugar em si fica em
-- `atracao`; a fonte aponta a sugestão do LLM confirmada no Wikidata.
CREATE TABLE IF NOT EXISTS atracao_tema (
    chave TEXT NOT NULL,
    tema TEXT NOT NULL,
    fonte_id INTEGER REFERENCES fonte(id),
    PRIMARY KEY (chave, tema)
);

-- Andamento da pesquisa de cada tema por país.
CREATE TABLE IF NOT EXISTS pesquisa_tema (
    pais TEXT NOT NULL,
    tema TEXT NOT NULL,
    pesquisado_em TEXT NOT NULL,
    encontrados INTEGER NOT NULL,
    PRIMARY KEY (pais, tema)
);

-- Resposta à pergunta de um tipo ("Quer visitar um aquário?") por viagem.
CREATE TABLE IF NOT EXISTS reacao_tipo (
    viagem_id INTEGER NOT NULL REFERENCES viagem(id),
    tipo TEXT NOT NULL,
    resposta TEXT NOT NULL CHECK (resposta IN ('sim', 'nao', 'talvez')),
    escolha TEXT,                         -- lugar curtido automaticamente ao responder "sim"
    criado_em TEXT NOT NULL,
    PRIMARY KEY (viagem_id, tipo)
);

-- Clima de cada mês num ponto (média de dez anos do Open-Meteo), cache da Fase 2.
CREATE TABLE IF NOT EXISTS clima_mensal (
    latitude REAL NOT NULL,               -- arredondada em 2 casas
    longitude REAL NOT NULL,
    mes INTEGER NOT NULL CHECK (mes BETWEEN 1 AND 12),
    tmax REAL,                            -- máxima média do mês, °C
    tmin REAL,
    chuva_mm REAL,                        -- chuva média do mês
    dias_chuva REAL,                      -- dias com 1 mm ou mais
    neve_cm REAL,                         -- neve do mês, cm (NULL: cache de antes da 0.10.0, refeito)
    periodo TEXT NOT NULL,                -- "2015-2024"
    atualizado_em TEXT NOT NULL,
    PRIMARY KEY (latitude, longitude, mes)
);

-- Próxima edição de um evento (datas e local confirmados na web, com a fonte).
CREATE TABLE IF NOT EXISTS evento_edicao (
    chave TEXT NOT NULL,                  -- atracao.chave do evento
    ano INTEGER NOT NULL,                 -- edição de qual ano
    inicio TEXT,                          -- AAAA-MM-DD; NULL: pesquisado e sem fonte (ou nome genérico)
    fim TEXT,
    local TEXT,
    cidade TEXT,
    latitude REAL,
    longitude REAL,
    situacao TEXT CHECK (situacao IN ('confirmada', 'estimada')),
    fonte_url TEXT,
    outras TEXT,                          -- JSON: outras edições no mesmo ano [{"inicio", "fim"}] (Comiket)
    verificado_em TEXT NOT NULL,
    PRIMARY KEY (chave, ano)
);

-- Eventos que o usuário marcou como imperdíveis na viagem: pesam mais no "Quando ir".
CREATE TABLE IF NOT EXISTS evento_imperdivel (
    viagem_id INTEGER NOT NULL REFERENCES viagem(id),
    chave TEXT NOT NULL,
    PRIMARY KEY (viagem_id, chave)
);

-- Ajustes do roteiro: item travado num dia (dia > 0) ou tirado do roteiro (dia = 0).
CREATE TABLE IF NOT EXISTS roteiro_ajuste (
    viagem_id INTEGER NOT NULL REFERENCES viagem(id),
    chave TEXT NOT NULL,
    dia INTEGER NOT NULL,
    PRIMARY KEY (viagem_id, chave)
);

-- O que saber para visitar um lugar (pesquisa na web por IA, com a fonte): dias em que fecha,
-- dias em que vale ir, horário e se precisa de reserva ou ingresso antecipado.
CREATE TABLE IF NOT EXISTS pratico (
    chave TEXT PRIMARY KEY,               -- atracao.chave
    fecha TEXT,                           -- JSON: dias da semana em que fecha (0 = segunda ... 6 = domingo)
    melhor TEXT,                          -- JSON: dias da semana em que funciona ou vale ir, se forem só alguns
    horario TEXT,                         -- "10:00-17:00"
    reserva INTEGER NOT NULL DEFAULT 0,   -- precisa reservar ou comprar ingresso antes
    antecedencia_dias INTEGER,            -- com quantos dias de antecedência a venda abre ou convém comprar
    como TEXT,                            -- uma frase sobre como reservar
    fonte_url TEXT,
    verificado_em TEXT NOT NULL
);

-- Itens da lista "Antes de ir" que o usuário já resolveu.
CREATE TABLE IF NOT EXISTS antes_feito (
    viagem_id INTEGER NOT NULL REFERENCES viagem(id),
    chave TEXT NOT NULL,
    PRIMARY KEY (viagem_id, chave)
);

-- Menor preço da passagem das datas da viagem, um por dia (alerta de queda).
CREATE TABLE IF NOT EXISTS preco_voo (
    viagem_id INTEGER NOT NULL REFERENCES viagem(id),
    dia TEXT NOT NULL,                    -- AAAA-MM-DD da consulta
    consulta TEXT NOT NULL,               -- origem, destino e datas: preço de outra data não se compara
    preco INTEGER NOT NULL,
    link TEXT,
    PRIMARY KEY (viagem_id, dia)
);

-- Avisos para o usuário (passagem caiu, prazo de reserva chegou). Um por (viagem, tipo, chave).
-- Destinos vigiados sem data marcada (Japão, São Paulo, Curitiba): a passagem mais barata
-- saindo de uma das origens, com partida entre `dias_de` e `dias_ate` dias a partir de hoje.
CREATE TABLE IF NOT EXISTS alvo_preco (
    id INTEGER PRIMARY KEY,
    nome TEXT NOT NULL,
    destino TEXT NOT NULL,                -- IATA ou nome que a Kiwi entende (TYO, SAO, CWB)
    origens TEXT NOT NULL,                -- IATA separados por vírgula (CNF,GRU)
    noites_min INTEGER NOT NULL,
    noites_max INTEGER NOT NULL,
    dias_de INTEGER NOT NULL DEFAULT 30,
    dias_ate INTEGER NOT NULL DEFAULT 180,
    ativo INTEGER NOT NULL DEFAULT 1
);

-- Pedido do usuário (2026-11-14): Japão, SP e Curitiba, de 1 a 6 meses; em
-- 2026-12-27, Florianópolis entrou no lugar de Curitiba. As origens de cada um
-- se trocam no banco; estas são só o ponto de partida de um banco novo.
INSERT OR IGNORE INTO alvo_preco (id, nome, destino, origens, noites_min, noites_max) VALUES
    (1, 'Japão', 'TYO', 'CNF,GRU', 6, 12),
    (2, 'São Paulo', 'SAO', 'CNF', 2, 5),
    (3, 'Florianópolis', 'FLN', 'CNF,GRU', 2, 5);

-- Menor preço do dia de cada destino vigiado (o recorde é o menor de todos os dias).
CREATE TABLE IF NOT EXISTS preco_alvo (
    alvo_id INTEGER NOT NULL REFERENCES alvo_preco(id),
    dia TEXT NOT NULL,
    preco INTEGER NOT NULL,               -- passagem
    terra INTEGER NOT NULL DEFAULT 0,     -- ônibus de ida e volta até o aeroporto (data/origens.json)
    total INTEGER,                        -- passagem + terra: é o que conta para o recorde
    link TEXT,
    origem TEXT,                          -- aeroporto de saída da opção de menor total
    ida TEXT,
    volta TEXT,
    ida_sai TEXT,                         -- saída do voo de ida e chegada do de volta (ISO, hora local)
    volta_chega TEXT,
    PRIMARY KEY (alvo_id, dia)
);

CREATE TABLE IF NOT EXISTS aviso (
    id INTEGER PRIMARY KEY,
    viagem_id INTEGER REFERENCES viagem(id),     -- nulo nos avisos de destino vigiado
    alvo_id INTEGER REFERENCES alvo_preco(id),   -- destino vigiado, se o aviso for de um
    tipo TEXT NOT NULL,                   -- 'preco' ou 'prazo'
    chave TEXT NOT NULL,
    texto TEXT NOT NULL,
    link TEXT,
    criado_em TEXT NOT NULL,
    lido INTEGER NOT NULL DEFAULT 0,
    discord_em TEXT,                      -- quando a GAIA mandou para o Discord (só avisos de preço)
    fala TEXT,                            -- frase curta que a Gala fala (sem código de aeroporto nem data)
    UNIQUE (viagem_id, tipo, chave)
);

-- Cache das cotações (Trivago, Kiwi, câmbio): a mesma consulta não repete por algumas horas.
CREATE TABLE IF NOT EXISTS cotacao (
    chave TEXT PRIMARY KEY,               -- fonte + parâmetros da consulta
    resposta TEXT NOT NULL,               -- JSON
    consultado_em TEXT NOT NULL
);

-- Um registro por dia em que a vigia rodou: reiniciar o servidor não repete a passada do dia.
CREATE TABLE IF NOT EXISTS vigia_rodada (
    dia TEXT PRIMARY KEY,                 -- AAAA-MM-DD
    fim TEXT NOT NULL                     -- quando a passada terminou
);

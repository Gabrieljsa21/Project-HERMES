# Changelog

Este arquivo registra as mudanças importantes do projeto. O formato segue o [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/) e as versões seguem o [Versionamento Semântico](https://semver.org/lang/pt-BR/).

## [Unreleased]

## [0.2.1] - 2026-11-03

### Corrigido

- **Cards só com a foto, sem texto (2026-11-03)** - relato do usuário ("tem locais q aparecem sem descrição, so a imagem"). Eram 11 lugares do Japão cujo item no Wikidata não tem artigo na Wikipedia em português nem em inglês, só em japonês, chinês e mais uma ou duas línguas europeias. O resumo agora segue a ordem português, inglês, espanhol, italiano, francês e alemão (cada língua só busca os lugares que ainda ficaram sem texto) e, sem nenhum artigo, usa a descrição curta do próprio Wikidata ("Park in Yokohama, Japan."). Na reimportação, 10 dos 11 ganharam texto; o que sobrou (Aquacity Odaiba) não tem texto em nenhuma fonte aberta, e o card passa a dizer isso em vez de ficar vazio. Os créditos do card nomeiam a língua do texto ("Wikipedia (espanhol)"). Reações e viagens continuaram intactas na reimportação.

## [0.2.0] - 2026-11-03

### Adicionado

- **Fase 1: Descoberta (2026-11-03)** - pedido do usuário ("Sim, Fase 1").
  - **Catálogo real do Japão** pelo Wikidata, com resumo da Wikipedia (português, ou inglês quando não há artigo em português) e foto do Wikimedia Commons com autor e licença. Primeira importação: 644 atrações (638 com foto), 159 cidades e as 47 prefeituras, em cerca de 2 minutos. A busca é feita em três consultas rápidas (lugares populares do país, subclasses das classes de interesse, detalhes em lotes), porque consultar classe por classe estourava o tempo do serviço SPARQL (templos levaram 3 minutos). Cidades inteiras e bolsas de valores ficam de fora mesmo cabendo numa classe. Cada atração recebe a cidade importada mais próxima (até 80 km).
  - **Importação em segundo plano**, com andamento na tela (`POST /api/paises/{codigo}/importar`, `GET .../importacao`). A gravação acontece de uma vez, numa transação, e não toca nas reações.
  - **Perfil de viagem**: peso por categoria, ajustado por cada reação (curtir +0,25, talvez e já conheço +0,10, descartar -0,15; abrir os detalhes +0,05 uma vez por card). Trocar de reação desfaz o ajuste anterior. Pergunta inicial de interesses (as categorias escolhidas começam em 1,6).
  - **Deck**: ordem por peso da categoria × popularidade, penalidade para categoria repetida em sequência e um card de exploração a cada cinco ("Algo diferente": o lugar mais famoso da categoria de menor peso). Filtros por categoria e busca sem acento.
  - **Telas**: início (países, catálogo, viagens), interesses, deck (arrastar para os quatro lados, botões, setas do teclado e "Z" para desfazer) e seleção por reação (trocar a reação ou devolver ao deck). Atribuição de foto, texto e dados ao abrir "Ver mais".
  - **Esquema 2** do banco (`cidade.populacao`) com migração automática de bancos da versão 1.
  - **Abertura pela GAIA**: sob `pythonw` (sem console) a saída vai para `logs/hermes.log`. A GAIA 0.20.0 ganhou o botão "✈️ Viagens", que abre esta página.
  - 19 testes (`tests/`), incluindo reações, limites de peso, deck, filtros, classificação do Wikidata e migração.

### Alterado

- `httpx` passou a ser dependência principal (provedores).
- Categorias de atração definidas em `hermes/categorias.py`: cultura, natureza, parques, bairros, gastronomia, compras e arquitetura.

## [0.1.0] - 2026-11-03

### Adicionado

- **Fase 0: fundação do projeto (2026-11-03)** - pedido do usuário (planejador de viagens no estilo do Roameo: escolher o país, reagir a atrações em cards e receber período ideal, custos, hospedagem e roteiro ajustável). A especificação saiu da comparação entre a pesquisa de projetos no GitHub, o plano inicial e duas revisões externas, e está registrada em `docs/ARQUITETURA.md` e `docs/FONTES_DE_DADOS.md`.
  - Backend FastAPI (`hermes/`, `uv run hermes`, porta `8790`) que também entrega o frontend compilado, para o mesmo app servir o navegador, o celular na rede local e, depois, a GAIA via WebEngine.
  - SQLite em três camadas: importação bruta, catálogo tratado e dados do usuário. Reações e perfil apontam para a chave persistente da atração (`wikidata:Q...`, `osm:...`), então reimportar o catálogo não apaga nada do usuário.
  - Proveniência: tabela `fonte` ligada a cada registro e `proveniencia_campo` para preço, data de evento, horário e clima.
  - Evento com três campos separados: estado da edição, tipo de data e recorrência.
  - Quatro reações (`curtir`, `descartar`, `talvez`, `ja_conheco`), com histórico.
  - Camada de provedores plugáveis (`hermes/provedores/`), habilitados por país em `config/paises.json`, e um provedor de exemplo sem rede.
  - Frontend React + TypeScript + Vite com a paleta da GAIA e uma tela de verificação (países, importação, lista de atrações com fonte).
  - 7 testes (`tests/test_fundacao.py`), incluindo reimportação preservando reações.

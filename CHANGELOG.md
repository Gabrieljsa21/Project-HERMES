# Changelog

Este arquivo registra as mudanças importantes do projeto. O formato segue o [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/) e as versões seguem o [Versionamento Semântico](https://semver.org/lang/pt-BR/).

## [Unreleased]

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

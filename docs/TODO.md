# TODO - Project HERMES

Roadmap por fases. Não adicionar funcionalidades novas ao MVP (Fases 0 e 1) além do que está aqui.

## Prioridade alta

- **Fase 1: Descoberta (MVP)** - primeiro destino: Japão. Complexidade: alta. Status: não iniciado.
  - Provedores reais de lugares: OSM (importação por região), Wikidata, Wikivoyage; cidades e regiões.
  - Fotos do Wikimedia Commons com autor e licença.
  - Classificação de categoria pelo LLM quando a fonte não trouxer.
  - Deck de cards (swipe no celular, teclas e botões no PC) com as quatro reações e histórico.
  - Pergunta inicial de interesses para ordenar os primeiros cards.
  - Perfil de viagem: pesos por categoria atualizados pelas reações; abrir os detalhes conta como sinal fraco.
  - Exploração: de vez em quando, um card fora do padrão para manter variedade.
  - Botão "pronto para o roteiro" para encerrar o deck a qualquer momento.
  - Filtros por categoria e busca.
  - Atribuição do Wikivoyage/Wikimedia nos cards.
  - Abrir o HERMES dentro da GAIA via WebEngine (no fim da fase).

  Critérios para considerar o MVP concluído:
  - [ ] Selecionar o Japão como destino.
  - [ ] Carregar cidades, regiões e atrações.
  - [ ] Apresentar cards com imagens e fontes.
  - [ ] Registrar as quatro reações e o histórico.
  - [ ] Aprender preferências por categoria.
  - [ ] Manter variedade na exploração.
  - [ ] Filtrar e pesquisar atrações.
  - [ ] Persistir os dados entre sessões.
  - [ ] Funcionar no navegador, no celular e na GAIA.
  - [ ] Adicionar um provedor novo sem alterar o motor de descoberta.

- **Ícone/emblema do HERMES** - seguir a identidade visual do ecossistema (paleta da GAIA). Complexidade: baixa. Status: não iniciado.

## Prioridade média

- **Fase 2: Inteligência de viagem** - clima histórico (Open-Meteo), alta e baixa temporada, eventos com estado (ICS, RSS, extração validada pelo LLM, Ticketmaster), períodos recomendados com justificativa. Complexidade: alta. Status: não iniciado.
- **Fase 3: Distribuição e roteiro** - total de dias, noites por cidade conforme o peso das curtidas, ordem por proximidade (vizinho mais próximo + 2-opt, OSRM), horários de funcionamento, eventos com data fixa, transporte entre cidades, travar itens, mudar a duração sem perder ajustes. Complexidade: alta. Status: não iniciado.
- **Fase 4: Hospedagem e orçamento** - faixas por cidade (Wikivoyage) com fonte e data, links de busca preenchidos, comparação de faixas e localização, alimentação e transporte, câmbio (PTAX + Frankfurter, spread e IOF configuráveis), total por pessoa em faixa mínima e máxima. Complexidade: média. Status: não iniciado.

## Prioridade baixa

- **Fase 5: Ecossistema** - comando de voz da Gala ("planeja uma viagem pro Japão"), resumo pelo ERIS no Discord, exportação PDF e ICS. Complexidade: média. Status: não iniciado.
- **Importar links do Instagram e TikTok** - sem API aberta para isso; avaliar viabilidade antes. Complexidade: alta. Status: não iniciado.
- **Avaliar LetsFG para hotéis** - ver [FONTES_DE_DADOS.md](FONTES_DE_DADOS.md). Complexidade: baixa. Status: não iniciado.
- **Planejamento em grupo** - fora do MVP; exige sessões compartilhadas e resolução de preferências conflitantes. Complexidade: alta. Status: não iniciado.

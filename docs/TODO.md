# TODO - Project HERMES

Roadmap por fases. A Fase 1 (Descoberta) saiu na 0.2.0; o que ficou dela está logo abaixo.

## Prioridade alta

- **Gastronomia quase vazia** - o Wikidata só trouxe 3 lugares (mercados) para o Japão. Caminhos: seções "Comer" do Wikivoyage por cidade, OSM (`amenity=marketplace`, ruas de comida famosas) ou classes como "rua comercial" e "distrito de entretenimento". Complexidade: média. Status: não iniciado.
- **Cidade de cada atração mais precisa** - hoje é a cidade importada com centro mais próximo (até 80 km), então Fushimi (bairro de Quioto) aparece como Uji. Usar a cadeia `P131` do Wikidata (localizado em) e só cair na distância quando ela não existir. Complexidade: média. Status: não iniciado.
- **Atrações sem cidade** - 28 lugares longe das cidades importadas (parques nacionais, montanhas) ficam sem cidade nem prefeitura. Com o `P131`, a prefeitura sai direto. Complexidade: baixa. Status: não iniciado.
- **Ícone/emblema do HERMES** - seguir a identidade visual do ecossistema (paleta da GAIA); o botão da GAIA já procura `assets/icone_hermes.png` e usa o emoji ✈️ enquanto ele não existir. Complexidade: baixa. Status: não iniciado.

Critérios do MVP ainda não confirmados:
- [ ] Funcionar no celular de verdade (testado só com a tela simulada em 375 px).
- [ ] Adicionar um provedor real novo (ex.: OSM) sem alterar o motor de descoberta.

- **Nomes de lugares em inglês** - quando o Wikidata não tem rótulo em português, o nome vem em inglês ("Mount Tokachi", "Lake Okutama", "World's Smallest Park"). Traduzir só a parte genérica (Mount, Lake, Park) com o mesmo cache de `traducao` (campo `nome`), mantendo o nome próprio. Complexidade: baixa. Status: não iniciado.
- **16 descrições sem tradução** - pararam no limite diário do Groq em 2026-11-03; saem na próxima importação ou com `uv run python -m hermes.traducao JP`. Status: aguardando a cota liberar.
- **Conta do Groq só do HERMES** - com `HERMES_GROQ_API_KEY`, a tradução deixa de usar as contas extras da GAIA, que também são a reserva da Gala. Depende do usuário criar a conta. Status: aguardando o usuário.

## Prioridade média

- **Fase 2: Inteligência de viagem** - clima histórico (Open-Meteo), alta e baixa temporada, eventos com estado (ICS, RSS, extração validada pelo LLM, Ticketmaster), períodos recomendados com justificativa. Complexidade: alta. Status: não iniciado.
- **Fase 3: Distribuição e roteiro** - total de dias, noites por cidade conforme o peso das curtidas, ordem por proximidade (vizinho mais próximo + 2-opt, OSRM), horários de funcionamento, eventos com data fixa, transporte entre cidades, travar itens, mudar a duração sem perder ajustes. Complexidade: alta. Status: não iniciado.
- **Fase 4: Hospedagem e orçamento** - faixas por cidade (Wikivoyage) com fonte e data, links de busca preenchidos, comparação de faixas e localização, alimentação e transporte, câmbio (PTAX + Frankfurter, spread e IOF configuráveis), total por pessoa em faixa mínima e máxima. Complexidade: média. Status: não iniciado.
- **OSM como segundo provedor de lugares** - para lugares menos famosos que não têm 6 artigos na Wikipedia; importar por região, nunca durante o swipe. Complexidade: média. Status: não iniciado.

## Prioridade baixa

- **Fase 5: Ecossistema** - comando de voz da Gala ("planeja uma viagem pro Japão"), resumo pelo ERIS no Discord, exportação PDF e ICS. Complexidade: média. Status: não iniciado.
- **Reações rápidas durante a animação** - teclas apertadas nos 0,2 s em que o card sai são ignoradas. Se incomodar, enfileirar em vez de ignorar. Complexidade: baixa. Status: não iniciado.
- **Importar links do Instagram e TikTok** - sem API aberta para isso; avaliar viabilidade antes. Complexidade: alta. Status: não iniciado.
- **Avaliar LetsFG para hotéis** - ver [FONTES_DE_DADOS.md](FONTES_DE_DADOS.md). Complexidade: baixa. Status: não iniciado.
- **Planejamento em grupo** - fora do MVP; exige sessões compartilhadas e resolução de preferências conflitantes. Complexidade: alta. Status: não iniciado.

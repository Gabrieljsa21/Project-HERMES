# TODO - Project HERMES

Roadmap por fases. A Fase 1 (Descoberta) saiu na 0.2.0; o que ficou dela está logo abaixo.

## Prioridade alta

- **Ícone/emblema do HERMES** - seguir a identidade visual do ecossistema (paleta da GAIA), em dois arquivos: `assets/logo_hermes.png` (arte detalhada, cerca de 512 px) e `assets/icone_hermes.png` com `.ico` (versão simples, legível de 16 a 48 px). O botão da GAIA já procura o ícone e usa o emoji ✈️ enquanto ele não existir. O usuário vai gerar as artes. Complexidade: baixa. Status: aguardando o usuário.

Critério do MVP ainda não confirmado:
- [ ] Funcionar no celular de verdade (testado só com a tela simulada em 375 px).

## Prioridade média

- **JR Pass no orçamento** - o passe só entra no custo quando a soma dos trechos longos de trem (entre bases e bate-voltas, pela tabela `trens`) passa o preço dele; hoje `entre_bases` cobra por km. Complexidade: média. Status: não iniciado.
- **Avisos falados pela Gala** - passagem e prazo já chegam à Caixa de Avisos da GAIA (GAIA 0.154.0); falta a Gala falar os importantes. Complexidade: média. Status: não iniciado.
- **OSM como segundo provedor de lugares** - a pesquisa por tema já acha no Nominatim o que o Wikidata não tem (26 lugares hoje). Falta importar por região os lugares menos famosos, sem os 6 artigos na Wikipedia, nunca durante o swipe. Complexidade: média. Status: parcial.

## Prioridade baixa

- **Fase 5: Ecossistema** - comando de voz da Gala ("planeja uma viagem pro Japão"), resumo pelo ERIS no Discord, exportação em PDF pronto (hoje a página HTML imprime em PDF). Complexidade: média. Status: não iniciado.
- **Importar links do Instagram e TikTok** - sem API aberta para isso; avaliar viabilidade antes. Complexidade: alta. Status: não iniciado.
- **Atlas Obscura como fonte de lugares curiosos** - raspador `atlas-obscura-api` (npm), busca por coordenada; entraria como mais um provedor de lugares ou um tema "lugares curiosos". Complexidade: média. Status: não iniciado.
- **Planejamento em grupo** - fora do MVP; exige sessões compartilhadas e resolução de preferências conflitantes. Complexidade: alta. Status: não iniciado.

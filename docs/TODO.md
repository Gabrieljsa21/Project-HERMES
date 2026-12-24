# TODO - Project HERMES

Roadmap por fases. A Fase 1 (Descoberta) saiu na 0.2.0; o que ficou dela está logo abaixo.

## Prioridade alta

- **Ícone/emblema do HERMES** - seguir a identidade visual do ecossistema (paleta da GAIA), em dois arquivos: `assets/logo_hermes.png` (arte detalhada, cerca de 512 px) e `assets/icone_hermes.png` com `.ico` (versão simples, legível de 16 a 48 px). O botão da GAIA já procura o ícone e usa o emoji ✈️ enquanto ele não existir. O usuário vai gerar as artes. Complexidade: baixa. Status: aguardando o usuário.

Critério do MVP ainda não confirmado:
- [ ] Funcionar no celular de verdade (testado só com a tela simulada em 375 px).

## Prioridade baixa

- **Fase 5: Ecossistema** - comando de voz da Gala ("planeja uma viagem pro Japão") e resumo pelo ERIS no Discord. Complexidade: média. Status: não iniciado.
- **Importar links do Instagram e TikTok** - sem API aberta para isso; avaliar viabilidade antes. Complexidade: alta. Status: não iniciado.
- **Atlas Obscura como fonte de lugares curiosos** - o site recusa acesso automático (403 da Cloudflare, conferido em 2026-12-24), então o raspador `atlas-obscura-api` (npm) está fora. Caminho viável: o Wikidata guarda o identificador do Atlas Obscura (`P7772`) em 476 lugares do Japão e 122 do Brasil. Entraria como tema "lugares curiosos", marcando os lugares que têm o identificador e com o link para a página de lá; o texto do Atlas fica de fora. Complexidade: média. Status: não iniciado.
- **Planejamento em grupo** - fora do MVP; exige sessões compartilhadas e resolução de preferências conflitantes. Complexidade: alta. Status: não iniciado.

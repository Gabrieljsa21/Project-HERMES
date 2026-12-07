# TODO - Project HERMES

Roadmap por fases. A Fase 1 (Descoberta) saiu na 0.2.0; o que ficou dela está logo abaixo.

## Prioridade alta

- **Preferir templos e santuários com omikuji clássico no ranking** - hoje o ranking de "templo ou santuário" é só fama e proximidade, e o Santuário Yasukuni vem antes do Senso-ji. Falta uma fonte para "tem omikuji com sorte e azar" (ou uma lista curada por país). Complexidade: média. Status: não iniciado.
- **Ícone/emblema do HERMES** - seguir a identidade visual do ecossistema (paleta da GAIA), em dois arquivos: `assets/logo_hermes.png` (arte detalhada, cerca de 512 px) e `assets/icone_hermes.png` com `.ico` (versão simples, legível de 16 a 48 px). O botão da GAIA já procura o ícone e usa o emoji ✈️ enquanto ele não existir. O usuário vai gerar as artes. Complexidade: baixa. Status: aguardando o usuário.

Critério do MVP ainda não confirmado:
- [ ] Funcionar no celular de verdade (testado só com a tela simulada em 375 px).

- **Conta do Groq só do HERMES** - com `HERMES_GROQ_API_KEY`, a tradução deixa de usar as contas extras da GAIA, que também são a reserva da Gala. Depende do usuário criar a conta. Status: aguardando o usuário.

## Prioridade média

- **Fase 2: o que falta** - a 0.13.0 já busca a data e o local da edição do ano de cada evento curtido (pesquisa na web com fonte). Falta: usar o dia exato (não só o mês) para cruzar com feriados de poucos dias (Golden Week, Obon, ano-novo), períodos recomendados com justificativa. Somar o preço: tendência mensal de hotel da Trivago (`destination-price-trends`; Tóquio 3 estrelas em 2027 vai de R$ 693 em janeiro a R$ 1.134 em abril) e calendário de passagem do Skiplagged, para dizer também qual mês sai mais barato. Complexidade: alta. Status: não iniciado.
- **Fase 3: o que falta** - a 0.18.0 já tem várias bases por viagem, eventos no dia exato, dias de fechamento e exportação; a 0.27.0 compara a volta pela última base e avisa o clima de cada base. Falta: noites por base sugeridas pelo peso das curtidas; ordem das bases sugerida pelas datas dos eventos (hoje só avisa); horário do dia (abrir e fechar) na ordem dos lugares, não só o dia da semana; regras de mergulho no roteiro: nada de voo nas 18 a 24 horas depois do último mergulho, nem subir montanha alta (Fuji, Hakone) logo depois; o curso de certificação ocupa 3 a 4 dias (dá para adiantar a teoria online antes da viagem); ordem por 2-opt e tempo real de trem (OSRM). Complexidade: alta. Status: parcial.
  - **Bases e bate-voltas** (decidido em 2026-11-03, a partir da pergunta do usuário sobre o trem-bala): o roteiro agrupa as curtidas em *bases* (cidades onde dormir) e *bate-voltas*. Regra: destino a até ~1h30 de trem por trecho vira bate-volta a partir da base; acima de ~2 h por trecho, vale uma base nova. Usar tempo de trem (não distância em linha reta), com uma tabela de tempos entre as principais estações por país; o Shinkansen deixa Tóquio–Quioto (~2h15) longe demais para bate-volta, mas Quioto–Nara/Osaka (30-50 min) perto. Noites por base proporcionais às curtidas em volta dela, sem base com menos de 2 noites. Ao trocar de base, sugerir o envio de bagagem entre hotéis (*takkyubin* no Japão). O JR Pass só entra no orçamento se a soma dos trechos longos passar o preço do passe.
- **Avisos falados pela Gala** - passagem e prazo já chegam à Caixa de Avisos da GAIA (GAIA 0.154.0); falta a Gala falar os importantes. Complexidade: média. Status: não iniciado.
- **Fase 4: o que falta** - hotel por base (Trivago), passagem (Kiwi, com a volta pela última base desde a 0.27.0), comida, transporte, ingressos e câmbio do dia já entram no custo em faixa. Falta: Skiplagged como reserva da Kiwi, faixas do Wikivoyage quando não houver datas, spread e IOF configuráveis no câmbio. Complexidade: média. Status: parcial.
- **OSM como segundo provedor de lugares** - a pesquisa por tema já acha no Nominatim o que o Wikidata não tem (26 lugares hoje). Falta importar por região os lugares menos famosos, sem os 6 artigos na Wikipedia, nunca durante o swipe. Complexidade: média. Status: parcial.

## Prioridade baixa

- **Fase 5: Ecossistema** - comando de voz da Gala ("planeja uma viagem pro Japão"), resumo pelo ERIS no Discord, exportação em PDF pronto (hoje a página HTML imprime em PDF). Complexidade: média. Status: não iniciado.
- **Reações rápidas durante a animação** - teclas apertadas nos 0,2 s em que o card sai são ignoradas. Se incomodar, enfileirar em vez de ignorar. Complexidade: baixa. Status: não iniciado.
- **Importar links do Instagram e TikTok** - sem API aberta para isso; avaliar viabilidade antes. Complexidade: alta. Status: não iniciado.
- **Atlas Obscura como fonte de lugares curiosos** - raspador `atlas-obscura-api` (npm), busca por coordenada; entraria como mais um provedor de lugares ou um tema "lugares curiosos". Complexidade: média. Status: não iniciado.
- **Destino mais barato a partir de São Paulo** - `sk_destinations_anywhere` do Skiplagged responde "para onde é mais barato voar" quando o país ainda não está decidido. Complexidade: baixa. Status: não iniciado.
- **Planejamento em grupo** - fora do MVP; exige sessões compartilhadas e resolução de preferências conflitantes. Complexidade: alta. Status: não iniciado.

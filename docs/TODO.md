# TODO - Project HERMES

Roadmap por fases. A Fase 1 (Descoberta) saiu na 0.2.0; o que ficou dela está logo abaixo.

## Prioridade alta

- **Gastronomia quase vazia** - o Wikidata só trouxe 3 lugares (mercados) para o Japão. Caminhos: seções "Comer" do Wikivoyage por cidade, OSM (`amenity=marketplace`, ruas de comida famosas) ou classes como "rua comercial" e "distrito de entretenimento". Complexidade: média. Status: não iniciado.
- **Preferir templos e santuários com omikuji clássico no ranking** - hoje o ranking de "templo ou santuário" é só fama e proximidade, e o Santuário Yasukuni vem antes do Senso-ji. Falta uma fonte para "tem omikuji com sorte e azar" (ou uma lista curada por país). Complexidade: média. Status: não iniciado.
- **Resumo de viajante também para quem não tem Wikivoyage** - 619 dos 666 lugares ainda usam a Wikipedia, que às vezes fala de população e área. Complexidade: média. Status: não iniciado.
- **Cidade de cada atração mais precisa** - hoje é a cidade importada com centro mais próximo (até 80 km), então Fushimi (bairro de Quioto) aparece como Uji. Usar a cadeia `P131` do Wikidata (localizado em) e só cair na distância quando ela não existir. Complexidade: média. Status: não iniciado.
- **Atrações sem cidade** - 28 lugares longe das cidades importadas (parques nacionais, montanhas) ficam sem cidade nem prefeitura. Com o `P131`, a prefeitura sai direto. Complexidade: baixa. Status: não iniciado.
- **Ícone/emblema do HERMES** - seguir a identidade visual do ecossistema (paleta da GAIA); o botão da GAIA já procura `assets/icone_hermes.png` e usa o emoji ✈️ enquanto ele não existir. Complexidade: baixa. Status: não iniciado.

Critérios do MVP ainda não confirmados:
- [ ] Funcionar no celular de verdade (testado só com a tela simulada em 375 px).
- [ ] Adicionar um provedor real novo (ex.: OSM) sem alterar o motor de descoberta.

- **16 descrições sem tradução** - pararam no limite diário do Groq em 2026-11-03; saem na próxima importação ou com `uv run python -m hermes.traducao JP`. Status: aguardando a cota liberar.
- **Conta do Groq só do HERMES** - com `HERMES_GROQ_API_KEY`, a tradução deixa de usar as contas extras da GAIA, que também são a reserva da Gala. Depende do usuário criar a conta. Status: aguardando o usuário.

- **Lugar fechado vindo do OpenStreetMap** - o J-World Tokyo (fechado em 2019) entrou pelo tema anime porque o ponto continua no mapa. Conferir `disused:`/`was:` nas tags do OSM ou pedir ao LLM para marcar lugares fechados. Complexidade: baixa. Status: não iniciado.
- **Complexos duplicados no ranking** - "Tokyo Disney Resort" aparece ao lado da Disneyland e da DisneySea, de que ele é composto. Excluir do tipo quem é `P527` (tem como parte) de outros lugares do mesmo tipo. Complexidade: baixa. Status: não iniciado.

## Prioridade média

- **Fase 2: o que falta** - a 0.13.0 já busca a data e o local da edição do ano de cada evento curtido (pesquisa na web com fonte). Falta: usar o dia exato (não só o mês) para cruzar com feriados de poucos dias (Golden Week, Obon, ano-novo), períodos recomendados com justificativa. Somar o preço: tendência mensal de hotel da Trivago (`destination-price-trends`; Tóquio 3 estrelas em 2027 vai de R$ 693 em janeiro a R$ 1.134 em abril) e calendário de passagem do Skiplagged, para dizer também qual mês sai mais barato. Complexidade: alta. Status: não iniciado.
- **Fase 3: o que falta** - a 0.18.0 já tem várias bases por viagem, eventos no dia exato, dias de fechamento e exportação. Falta: o "Quando ir" combinar o clima de cada base (hoje usa o da primeira); voo de volta saindo da última base (hoje a ida e a volta são pela primeira, e o custo estima a volta até ela); noites por base sugeridas pelo peso das curtidas; ordem das bases sugerida pelas datas dos eventos (hoje só avisa); horário do dia (abrir e fechar) na ordem dos lugares, não só o dia da semana; regras de mergulho no roteiro: nada de voo nas 18 a 24 horas depois do último mergulho, nem subir montanha alta (Fuji, Hakone) logo depois; o curso de certificação ocupa 3 a 4 dias (dá para adiantar a teoria online antes da viagem); ordem por 2-opt e tempo real de trem (OSRM). Complexidade: alta. Status: parcial.
- **Hotel escolhido que saiu da lista** - quando as datas ou o ponto da hospedagem mudam, o hotel escolhido antes continua no custo, mas pode não aparecer mais entre as opções, com o total das datas antigas. Mostrar o escolhido à parte e avisar que as datas mudaram. Complexidade: baixa. Status: não iniciado.
- **Avisos pela GAIA** - os avisos (passagem caiu, prazo chegou) aparecem no HERMES e, com webhook, no Discord. Falta a Gala falar ou o Painel mostrar; depende de uma rota de notificação na GAIA. Complexidade: média. Status: não iniciado.
  - **Bases e bate-voltas** (decidido em 2026-11-03, a partir da pergunta do usuário sobre o trem-bala): o roteiro agrupa as curtidas em *bases* (cidades onde dormir) e *bate-voltas*. Regra: destino a até ~1h30 de trem por trecho vira bate-volta a partir da base; acima de ~2 h por trecho, vale uma base nova. Usar tempo de trem (não distância em linha reta), com uma tabela de tempos entre as principais estações por país; o Shinkansen deixa Tóquio–Quioto (~2h15) longe demais para bate-volta, mas Quioto–Nara/Osaka (30-50 min) perto. Noites por base proporcionais às curtidas em volta dela, sem base com menos de 2 noites. Ao trocar de base, sugerir o envio de bagagem entre hotéis (*takkyubin* no Japão) e, quando a última base for longe do aeroporto de chegada, sugerir voo de volta saindo dela (ex.: chegar em Tóquio e voltar por Osaka/Kansai). O JR Pass só entra no orçamento da Fase 4 se a soma dos trechos longos passar o preço do passe.
- **Fase 4: o que falta** - a 0.15.0 já mostra hotel (Trivago), passagem (Kiwi) e o custo em faixa. Falta: hospedagem com preço real pela Trivago (busca por coordenada em volta de cada base, com datas; 2 a 3 opções por base para escolher, com nota, distância e anunciante), passagem pela Kiwi (com o Skiplagged de reserva) comparando as cidades de chegada e saída possíveis (ex.: chegar por Tóquio e voltar por Osaka), faixas do Wikivoyage quando não houver datas, alimentação e transporte, câmbio (PTAX + Frankfurter, spread e IOF configuráveis), total por pessoa em faixa mínima e máxima. Servidores MCP via HTTP (`mcp` em Python), testados em 2026-11-03 (ver FONTES_DE_DADOS.md). Complexidade: média. Status: não iniciado.
- **OSM como segundo provedor de lugares** - para lugares menos famosos que não têm 6 artigos na Wikipedia; importar por região, nunca durante o swipe. Complexidade: média. Status: não iniciado.

## Prioridade baixa

- **Fase 5: Ecossistema** - comando de voz da Gala ("planeja uma viagem pro Japão"), resumo pelo ERIS no Discord, exportação em PDF pronto (hoje a página HTML imprime em PDF). Complexidade: média. Status: não iniciado.
- **Reações rápidas durante a animação** - teclas apertadas nos 0,2 s em que o card sai são ignoradas. Se incomodar, enfileirar em vez de ignorar. Complexidade: baixa. Status: não iniciado.
- **Importar links do Instagram e TikTok** - sem API aberta para isso; avaliar viabilidade antes. Complexidade: alta. Status: não iniciado.
- **Atlas Obscura como fonte de lugares curiosos** - raspador `atlas-obscura-api` (npm), busca por coordenada; entraria como mais um provedor de lugares ou um tema "lugares curiosos". Complexidade: média. Status: não iniciado.
- **Destino mais barato a partir de São Paulo** - `sk_destinations_anywhere` do Skiplagged responde "para onde é mais barato voar" quando o país ainda não está decidido. Complexidade: baixa. Status: não iniciado.
- **Planejamento em grupo** - fora do MVP; exige sessões compartilhadas e resolução de preferências conflitantes. Complexidade: alta. Status: não iniciado.

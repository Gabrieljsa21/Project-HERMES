# Fontes de dados - Project HERMES

Situação verificada em 2026-11-03. Antes de implementar um provedor, reconferir termos de uso, limites e custo.

## Fontes adotadas

| Categoria | Principal | Complementar | Fase |
|---|---|---|---|
| Atrações | Wikidata (**em uso** desde a 0.2.0) | OpenStreetMap / Overpass por região (**em uso** desde a 0.34.0); OpenTripMap (a fazer) | 1 |
| Cidades e regiões | Wikidata (**em uso**) | - | 1 |
| Resumos | Wikivoyage en e pt, resumido por IA (**em uso desde a 0.7.0**); Wikipedia pt, en, es, it, fr, de, nessa ordem (**em uso**) | Descrição curta do Wikidata (**em uso**) | 1 |
| Fotos | Wikimedia Commons: a do Wikidata e, sem ela, a busca de `hermes/fotos.py` (**em uso desde a 0.44.0**) | Mapa do OpenStreetMap no card sem foto (**em uso desde a 0.44.0**) | 1 |
| Clima histórico | Open-Meteo Historical Weather API | - | 2 |
| Eventos | Recorrentes: sugeridos pelo LLM e confirmados no Wikidata, com mês sugerido pelo LLM (**em uso desde a 0.7.0**); datas oficiais: páginas oficiais (ICS, RSS, extração com LLM) | Ticketmaster Discovery, Wikipedia/Wikivoyage | 1 e 2 |
| Rotas | OSRM | OpenStreetMap | 3 |
| Horários, dias de fechamento e reservas | Pesquisa na web pelo LLM (`browser_search` do `gpt-oss-120b`), com a URL da fonte por lugar (**em uso desde a 0.18.0**) | `opening_hours` do OpenStreetMap (a fazer) | 3 |
| Hospedagem | Trivago MCP (preço real por datas, inclui anúncios do Airbnb) | Sem datas: diária média prevista da Trivago (`destination-price-trends`, **em uso desde a 0.29.0**) | 4 |
| Passagens aéreas | Kiwi MCP (também a reserva do calendário do mês, 0.32.0) | Skiplagged MCP: reserva da Kiwi, calendário para a estimativa sem datas e destino mais barato (**em uso desde a 0.29.0**) | 4 |
| Preço de hotel por mês (época mais barata) | Trivago MCP (`destination-price-trends`) | - | 2 |
| Aeroportos (coordenadas) | `data/airport-coordinates.json` do travel-hacking-toolkit (MIT) | - | 3 |
| Lugares curiosos | Identificador do Atlas Obscura no Wikidata (`P7772`, CC0), com link para a página (**em uso desde a 0.40.0**); o site recusa acesso automático, e o texto dele fica de fora | - | 1 |
| Câmbio | Frankfurter (em uso), com spread e IOF de `config/cambio.json` | PTAX (Banco Central) | 4 |
| Tradução das descrições | Groq `gpt-oss-120b` (**em uso**, contas extras da GAIA, nunca a principal) | - | 1 |
| Lugares por tema (otaku, games...) e principais pontos | Sugestão do LLM conferida no Wikidata (**em uso**) | OpenStreetMap / Nominatim (**em uso**) | 1 |

## Observações por fonte

- **Trivago e Kiwi (MCP), em uso desde a 0.15.0:** hotéis e passagens com preço real na etapa "Hospedagem e custo". **Frankfurter** (câmbio do BCE, sem chave) converte as estimativas diárias para reais.

- **Brasil:** mesmas fontes do Japão. Cidades: municípios com 100 mil habitantes ou mais e, por `cidades_extras`, Fernando de Noronha. Lugares com 3 artigos ou mais na Wikipedia (no Japão, 6), porque os brasileiros têm menos artigos em outras línguas. Temporadas curadas a partir do calendário de feriados e férias, do clima e do ICMBio (Noronha).

- **Open-Meteo (arquivo histórico):** em uso desde a 0.9.0 para o clima de cada mês (máxima e mínima médias, chuva do mês) na cidade base, média de 2015 a 2024. CC BY 4.0, sem chave, uma consulta por ponto, guardada em `clima_mensal`.
- **Temporadas do Japão:** curadas à mão em `config/paises.json` a partir da JNTO (japan.travel): florada das cerejeiras, Golden Week, estação das chuvas, tufões, Obon, folhas de outono, ano-novo.

- **OpenStreetMap / Overpass:** importa por região, uma consulta por base da viagem (`hermes/osm.py`), guardada no catálogo e refeita a cada 60 dias. Nunca consultar o Overpass durante o swipe: os servidores públicos têm política de uso e não garantem disponibilidade. A consulta usa caixa (`bbox`) e um filtro por chave; com `around` e um filtro por etiqueta, Tóquio passava do tempo do servidor (120 s). Quando o servidor desiste, ele responde 200 com o erro em `remark`: isso conta como falha.
- **Wikidata:** fonte da chave persistente (`wikidata:Q...`) sempre que o lugar tiver QID. Licença CC0. O serviço SPARQL corta consultas longas (cerca de 60 s) e devolve 429 para consultas seguidas; ver a estratégia de três passos em [ARQUITETURA.md](ARQUITETURA.md#provedor-de-lugares-do-wikidata). A cobertura de gastronomia é fraca (3 lugares no Japão).
- **OpenStreetMap / Nominatim:** confirma e localiza lugares que o Wikidata não tem (lojas, fliperamas, cafés). Licença ODbL; política de uso pede User-Agent identificável e no máximo 1 consulta por segundo. Não traz foto nem descrição; o card usa a frase do LLM marcada como gerada por IA. Não diz se o lugar continua aberto (o J-World Tokyo, fechado, ainda aparece).
- **Wikipedia:** resumo de 3 frases (`prop=extracts`), CC BY-SA 4.0, com o link do artigo nos créditos do card. No Japão (2026-11-03): 227 resumos em português, 406 em inglês, 8 em espanhol, francês, italiano ou alemão, 2 pela descrição curta do Wikidata e 1 lugar sem texto em fonte aberta nenhuma.
- **Wikimedia Commons:** guardar autor e licença de cada imagem em `imagem`/`fonte`. Algumas licenças exigem atribuição e compartilhamento pela mesma licença. A busca responde 200 com `cirrussearch-too-busy-error` no corpo quando está ocupada (metade das consultas por frase em 2026-12-28; `intitle:` quase nunca), e `intitle:"A" OR intitle:"B"` devolve zero sem avisar. Uma consulta por vez, com pausa de 1 s.
- **OpenStreetMap / quadros do mapa (`tile.openstreetmap.org`):** só os que cobrem o card aberto, sem baixar em lote, com "© OpenStreetMap" sempre à vista, como pede a política de uso.
- **Wikivoyage:** licença CC BY-SA 4.0. A atribuição aparece nos cards desde a Fase 1. Desde a 0.7.0 é a primeira fonte de texto: o artigo em inglês (bem mais completo que o em português) dá a introdução e as seções See, Do, Climb, Buy e de temporada, e o LLM resume. Cobre 47 dos 666 lugares do Japão, quase todos destinos (bairros, montanhas, parques, lagos). As seções de hospedagem por cidade já trazem faixas econômica, média e confortável.
- **Open-Meteo:** usar a **Historical Weather API** (reanálise desde 1940) para médias por mês. A Climate API é outra coisa (projeções de longo prazo).
- **Ticketmaster Discovery:** chave gratuita, cota padrão de 5.000 chamadas por dia. Cobre shows, esportes e grandes eventos, mas não festivais tradicionais locais. Fica como complementar.
- **Google Places (opcional, pago):** os termos só permitem guardar o `place_id` por tempo indeterminado; referências de foto não são URLs permanentes. Por isso não é base do cache.
- **Foursquare Places (opcional):** conferir o plano gratuito atual antes de adotar.
- **PTAX:** taxa de referência oficial. Não é o valor que o turista paga; o orçamento soma spread e IOF configuráveis.
- **Frankfurter:** conversão estimada, atualização diária. Não é cotação em tempo real.
- **LetsFG** ([LetsFG/LetsFG](https://github.com/LetsFG/LetsFG)): afirma buscar voos e hotéis via MCP. Ficou em segundo plano depois que Kiwi, Skiplagged e Trivago funcionaram.
- **Servidores MCP de viagem** (achados no [travel-hacking-toolkit](https://github.com/borski/travel-hacking-toolkit), testados em 2026-11-03 com o cliente `mcp` em Python, transporte HTTP, sem chave):
  - **Kiwi** (`https://mcp.kiwi.com`, ferramenta `search-flight`): São Paulo → Tóquio, 12 a 20/04/2027, devolveu 15 itinerários em 8 s, o mais barato a R$ 10.957 (ITA via Roma), com trechos, bagagem e link de reserva. Aceita cidade ou aeroporto, datas flexíveis, moeda BRL e `locale` pt.
  - **Skiplagged** (`https://mcp.skiplagged.com/mcp`): `sk_flex_return_calendar` devolveu o preço por data de volta (R$ 10.752 a R$ 11.511); também tem `sk_destinations_anywhere` (destinos mais baratos a partir de uma cidade), `sk_flex_departure_calendar`, hotéis e aluguel de carro.
  - **Trivago** (`https://mcp.trivago.com/mcp`): `trivago-accommodation-radius-search` por coordenada devolveu 25 hospedagens em volta de Shinjuku para 13 a 20/04/2027, com nota, estrelas, foto, distância e ofertas por anunciante (ex.: Shinjuku Washington R$ 650/noite pela Expedia); inclui anúncios do Airbnb. `trivago-destination-price-trends` dá a média, mínima e máxima por noite em cada mês e por estrelas (Tóquio, 3 estrelas, 2027: janeiro R$ 693, abril R$ 1.134, outubro R$ 1.209). `language` usa o formato `PT_BR`.
  - As respostas trazem um campo `system_message` com instruções de formatação para assistentes de IA; o HERMES usa só os dados e ignora essas instruções.
- **Licenças:** o HERMES é de uso pessoal, então licença de código, dados ou conteúdo não bloqueia uma fonte (decisão do usuário em 2026-11-03). A atribuição continua aparecendo nos cards quando custa pouco.

## Fontes descartadas

| Fonte | Motivo |
|---|---|
| Hotellook / Travelpayouts (hotéis) | Programa encerrado em 20/10/2025; a API passou a devolver erro. [FAQ da Travelpayouts](https://support.travelpayouts.com/hc/en-us/articles/29534131568530-FAQ-on-the-closure-of-Hotellook) |
| Amadeus Self-Service | Portal desligado em 17/07/2026; só resta o Enterprise, com aprovação comercial. [PhocusWire](https://www.phocuswire.com/amadeus-shut-down-self-service-apis-portal-developers) |
| Booking.com Demand API | Exige contrato de Managed Affiliate Partner e gerente de conta. [Pré-requisitos](https://developers.booking.com/demand/docs/getting-started/prerequisites) |
| Expedia Rapid | Mesmo modelo de parceiro aprovado (não verificado em detalhe). |
| Eventbrite (busca pública) | Busca pública de eventos descontinuada em dezembro de 2019. |
| Meetup | API atual exige assinatura Pro (não verificado em detalhe). |
| Kiwi Tequila | Sem cadastro aberto para novos desenvolvedores; substituído pelo servidor MCP da Kiwi. |
| Booking via RapidAPI | Raspadores não oficiais que quebram sem aviso; a Trivago já cobre o Booking. |
| OpenWeatherMap (climatologia) | Médias mensais são pagas; o Open-Meteo cobre de graça. |

## Hospedagem e passagens: o que o HERMES mostra

Com datas definidas, preço real de hotel (Trivago, em volta de cada base) e de passagem (Kiwi), com o anunciante, a data da consulta e o link para reservar; o HERMES não reserva nada. Sem datas, ou se os servidores falharem, faixas por noite (econômica, média, confortável) marcadas como **estimativa**, com fonte e data, e links de busca preenchidos.

O orçamento total aparece como faixa (mínimo e máximo), nunca como número único: preço de hotel e de passagem muda até a reserva.

# Fontes de dados - Project HERMES

Situação verificada em 2026-11-03. Antes de implementar um provedor, reconferir termos de uso, limites e custo.

## Fontes adotadas

| Categoria | Principal | Complementar | Fase |
|---|---|---|---|
| Atrações | Wikidata (**em uso** desde a 0.2.0) | OpenStreetMap, OpenTripMap (a fazer) | 1 |
| Cidades e regiões | Wikidata (**em uso**) | - | 1 |
| Resumos | Wikipedia pt, en, es, it, fr, de, nessa ordem (**em uso**) | Descrição curta do Wikidata (**em uso**), Wikivoyage | 1 |
| Fotos | Wikimedia Commons (**em uso**) | - | 1 |
| Clima histórico | Open-Meteo Historical Weather API | - | 2 |
| Eventos | Páginas oficiais (ICS, RSS, extração com LLM) | Ticketmaster Discovery, Wikipedia/Wikivoyage | 2 |
| Rotas | OSRM | OpenStreetMap | 3 |
| Hospedagem | Faixas do Wikivoyage (estimativa) + links de busca | - | 4 |
| Câmbio | PTAX (Banco Central) | Frankfurter | 4 |
| Tradução das descrições | Groq `gpt-oss-120b` (**em uso**, contas extras da GAIA, nunca a principal) | - | 1 |
| Lugares por tema (otaku, games...) e principais pontos | Sugestão do LLM conferida no Wikidata (**em uso**) | OpenStreetMap / Nominatim (**em uso**) | 1 |

## Observações por fonte

- **OpenStreetMap / Overpass:** importar e guardar em cache por região. Nunca consultar o Overpass durante o swipe: os servidores públicos têm política de uso e não garantem disponibilidade.
- **Wikidata:** fonte da chave persistente (`wikidata:Q...`) sempre que o lugar tiver QID. Licença CC0. O serviço SPARQL corta consultas longas (cerca de 60 s) e devolve 429 para consultas seguidas; ver a estratégia de três passos em [ARQUITETURA.md](ARQUITETURA.md#provedor-de-lugares-do-wikidata). A cobertura de gastronomia é fraca (3 lugares no Japão).
- **OpenStreetMap / Nominatim:** confirma e localiza lugares que o Wikidata não tem (lojas, fliperamas, cafés). Licença ODbL; política de uso pede User-Agent identificável e no máximo 1 consulta por segundo. Não traz foto nem descrição; o card usa a frase do LLM marcada como gerada por IA. Não diz se o lugar continua aberto (o J-World Tokyo, fechado, ainda aparece).
- **Wikipedia:** resumo de 3 frases (`prop=extracts`), CC BY-SA 4.0, com o link do artigo nos créditos do card. No Japão (2026-11-03): 227 resumos em português, 406 em inglês, 8 em espanhol, francês, italiano ou alemão, 2 pela descrição curta do Wikidata e 1 lugar sem texto em fonte aberta nenhuma.
- **Wikimedia Commons:** guardar autor e licença de cada imagem em `imagem`/`fonte`. Algumas licenças exigem atribuição e compartilhamento pela mesma licença.
- **Wikivoyage:** licença CC BY-SA 4.0. A atribuição aparece nos cards desde a Fase 1. As seções de hospedagem por cidade já trazem faixas econômica, média e confortável.
- **Open-Meteo:** usar a **Historical Weather API** (reanálise desde 1940) para médias por mês. A Climate API é outra coisa (projeções de longo prazo).
- **Ticketmaster Discovery:** chave gratuita, cota padrão de 5.000 chamadas por dia. Cobre shows, esportes e grandes eventos, mas não festivais tradicionais locais. Fica como complementar.
- **Google Places (opcional, pago):** os termos só permitem guardar o `place_id` por tempo indeterminado; referências de foto não são URLs permanentes. Por isso não é base do cache.
- **Foursquare Places (opcional):** conferir o plano gratuito atual antes de adotar.
- **PTAX:** taxa de referência oficial. Não é o valor que o turista paga; o orçamento soma spread e IOF configuráveis.
- **Frankfurter:** conversão estimada, atualização diária. Não é cotação em tempo real.
- **LetsFG** ([LetsFG/LetsFG](https://github.com/LetsFG/LetsFG)): afirma buscar voos e hotéis via MCP. A avaliar antes de qualquer uso.

## Fontes descartadas

| Fonte | Motivo |
|---|---|
| Hotellook / Travelpayouts (hotéis) | Programa encerrado em 20/10/2025; a API passou a devolver erro. [FAQ da Travelpayouts](https://support.travelpayouts.com/hc/en-us/articles/29534131568530-FAQ-on-the-closure-of-Hotellook) |
| Amadeus Self-Service | Portal desligado em 17/07/2026; só resta o Enterprise, com aprovação comercial. [PhocusWire](https://www.phocuswire.com/amadeus-shut-down-self-service-apis-portal-developers) |
| Booking.com Demand API | Exige contrato de Managed Affiliate Partner e gerente de conta. [Pré-requisitos](https://developers.booking.com/demand/docs/getting-started/prerequisites) |
| Expedia Rapid | Mesmo modelo de parceiro aprovado (não verificado em detalhe). |
| Eventbrite (busca pública) | Busca pública de eventos descontinuada em dezembro de 2019. |
| Meetup | API atual exige assinatura Pro (não verificado em detalhe). |
| Kiwi Tequila | Sem cadastro aberto para novos desenvolvedores (a confirmar se voos entrarem no escopo). |
| Booking via RapidAPI | Em geral raspadores não oficiais: risco de violar termos e quebrar sem aviso. |
| OpenWeatherMap (climatologia) | Médias mensais são pagas; o Open-Meteo cobre de graça. |

## Hospedagem: o que o HERMES mostra

O HERMES não exibe preço reservável. Para cada cidade:

- faixas de preço por noite (econômica, média, confortável), marcadas como **estimativa**, com fonte e data;
- links de busca já preenchidos (cidade, datas, pessoas) para Booking, Airbnb e Google Hotels, onde o preço real é conferido.

O orçamento total aparece como faixa (mínimo e máximo), nunca como número único.

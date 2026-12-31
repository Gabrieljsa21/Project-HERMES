# Arquitetura - Project HERMES

## Princípio central

**A IA explica; os motores decidem.** O LLM classifica atrações, extrai dados de páginas e escreve justificativas. Ele nunca é a fonte de preço, data de evento, horário de funcionamento, distância, tempo de deslocamento ou disponibilidade. Esses dados vêm de fontes identificáveis ou de cálculos reproduzíveis.

| Responsabilidade | Como |
|---|---|
| Identificar locais e eventos | Provedores de dados estruturados |
| Classificar atrações | Metadados das fontes + LLM |
| Aprender preferências | Motor de recomendação próprio (pesos por categoria) |
| Recomendar períodos | Algoritmo de sazonalidade (clima histórico, temporadas, eventos) |
| Rotas e ordem dos dias | Algoritmos geográficos (vizinho mais próximo + 2-opt, OSRM) |
| Orçamento | Cálculo determinístico sobre faixas com fonte |
| Explicar recomendações | LLM (Groq, `gpt-oss-120b`) |

## Visão geral

Monólito modular: um único processo FastAPI, sem microserviços.

```
frontend/ (React + TypeScript + Vite, mobile-first)
   │  compilado em frontend/dist, entregue pelo FastAPI
   ▼
hermes/api (FastAPI, porta 8790)
   ├── catalogo           importação: provedores -> bruto -> catálogo
   ├── importacao         importação em segundo plano, com andamento
   ├── recomendacao       perfil de viagem, reações e ordem do deck
   ├── categorias         categorias genéricas de atração
   ├── sazonalidade       períodos recomendados (Fase 2)
   ├── roteiro            distribuição de noites e dias (Fase 3)
   ├── hospedagem         faixas estimadas por cidade (Fase 4)
   ├── orcamento          custos e câmbio (Fase 4)
   ├── provedores/        cidades, lugares (e depois eventos, clima, câmbio)
   └── banco/             SQLite (data/hermes.db)
```

Os módulos de fases futuras só são criados quando a fase começa.

O mesmo frontend roda na janela própria do HERMES (0.19.0+) e no celular pelo Tailscale (`hermes/celular.py`, 0.44.1: segunda escuta só no IP dele; antes era `0.0.0.0`, aberto à rede inteira). Página de outro site é recusada pela trava `guarda_local` (componente da GAIA). A janela (`hermes/janela.py`, `python -m hermes.janela`) segue o padrão de janelas do ecossistema: WebView2 via `pywebview` (`gui="edgechromium"`, `storage_path` em `data/janela`, fundo `#0d0d0f`, tela "Abrindo o HERMES..." até `/api/saude` responder, `AppUserModelID` `Nordware.Hermes`). É um processo à parte do servidor: se `hermes.main` não estiver de pé, a janela o sobe sem console (`CREATE_NO_WINDOW`), e fechar a janela não o para, porque a vigia diária roda nele. Uma janela só, achada pelo título (`FindWindowW`). Com um destino (`python -m hermes.janela viagem/3` ou `inicio`, 0.41.0), o pedido vai para `data/janela_destino.txt`; a janela, nova ou já aberta, lê o arquivo, chama `window.irPara` na página (`App.tsx`) e o apaga quando a página aceita, o mesmo jeito do ARTEMIS. `ALLOW_DOWNLOADS` deixa baixar as exportações; `OPEN_EXTERNAL_LINKS_IN_BROWSER` manda os links com `target="_blank"` (Kiwi, Trivago, mapas, fontes) para o navegador. O ícone sai de `assets/icone_hermes.png` quando o emblema existir. O botão "✈️ Viagens" da GAIA só abre esta janela; ele não monta mais um `QWebEngineView`. O log segue o padrão do ecossistema: `hermes/registro.py` (componente `log` v2 da GAIA; mudança só na fonte, `Project-GAIA/componentes/registro.py`) grava em `%LOCALAPPDATA%\Ecossistema\HERMES\Logs\AAAA-MM-DD.log`, 30 dias guardados; o servidor e a janela chamam `registro.configurar("HERMES")` no ponto de entrada, os módulos usam `logging.getLogger(__name__)`, e `print`, stderr e exceções não tratadas também vão para o log. O servidor guarda `data/rodando.txt` (pid e hora) enquanto roda e o apaga ao sair, com a linha "HERMES encerrado"; se o arquivo sobrou, o processo foi morto, e a próxima execução registra um WARNING. Para reiniciar sem esse aviso, `POST /api/encerrar` (só de 127.0.0.1, porque o celular também alcança o servidor) pede ao uvicorn para sair (`Server.should_exit`).

## Banco (SQLite)

Arquivo: `data/hermes.db` (fora do git). Esquema em `hermes/banco/esquema.sql`, versão em `versao_esquema` (hoje 22). `ALTER TABLE ... ADD COLUMN` de uma migração é pulado quando a coluna já existe (tabela que nasceu nova pelo esquema num banco antigo). Banco novo nasce na versão atual; banco antigo sobe pelos passos de `MIGRACOES` em `hermes/banco/__init__.py`. Toda leitura e escrita passa pela `banco.trava` (a API atende em várias threads e a importação roda em outra).

Três camadas, para que atualizar uma fonte nunca destrua o que é do usuário:

1. **Importação bruta** (`importacao_bruta`): o JSON devolvido por cada provedor, por `(provedor, chave_externa)`.
2. **Catálogo tratado** (`pais`, `regiao`, `cidade`, `atracao`, `evento`, `imagem`, `traducao`): derivado da camada bruta, pode ser reconstruído.
3. **Dados do usuário** (`viagem`, `reacao`, `reacao_historico`, `perfil_viagem`, `interesse_tema`, `reacao_tipo`): nunca apagados por reimportação. `atracao_tema` e `pesquisa_tema` guardam o resultado da pesquisa por tema.

### Chave persistente

Cada atração, evento, cidade e região tem uma `chave` textual estável: o QID do Wikidata quando existir (`wikidata:Q...`), senão o ID do OSM (`osm:node/...`, `osm:way/...`). Reações apontam para essa chave, não para um id interno. Reimportar atualiza nome, coordenadas e descrição sem perder reações nem roteiros.

### Proveniência

- **Por registro:** todo registro do catálogo aponta para uma linha de `fonte` (provedor, URL, licença, autor, trecho que comprova, tipo, confiança, data da verificação).
- **Por campo:** só para dados que viram decisão (preço, data de evento, horário de funcionamento, clima), em `proveniencia_campo`.

Proveniência campo a campo em tudo deixaria o banco pesado sem ganho prático, por isso a divisão.

Tipos de fonte: `oficial`, `aberta`, `estimativa`, `extraido_llm`, `exemplo`. Confiança: `alta`, `media`, `baixa`.

### Eventos

Três campos separados, porque um evento pode ser recorrente e ter a edição atual confirmada ao mesmo tempo:

| Campo | Valores |
|---|---|
| `estado_edicao` | `confirmada`, `nao_anunciada`, `encerrada` |
| `tipo_data` | `oficial`, `estimada`, `sem_data` |
| `recorrencia` | `anual`, `sazonal`, `irregular`, `unica` |

A interface mostra quatro estados derivados deles: confirmado, recorrente (sem calendário oficial ainda), estimado e encerrado. O HERMES não deve recomendar uma viagem baseada em um festival cuja edição do ano ainda não foi anunciada sem deixar isso claro.

**Hoje (0.7.0)** só existe a parte recorrente: `hermes/eventos.py` grava cada evento como `atracao` de tipo `evento` e categoria `eventos`, com `atracao.meses` ("8,12"). O LLM sugere os eventos de cada tema com os meses; o Wikidata confirma (país por `P17` ou pelo local `P276`, pelo menos 3 artigos) e dá a coordenada (`P625` do evento ou do local); sem coordenada, vale a da cidade sugerida, se estiver no catálogo. Os meses ficam com proveniência `llm-meses` (`extraido_llm`), e o card avisa para conferir. A tabela de edições com estado acima continua para a Fase 2.

### Reações e perfil

- Reações: `curtir`, `descartar`, `talvez`, `ja_conheco`. "Já conheço" não conta como desinteresse.
- `reacao` guarda a última reação por item e viagem; `reacao_historico` guarda todas.
- `perfil_viagem` é do usuário, não da viagem: o que se aprende no Japão vale para o próximo país.
- **Região da viagem:** `viagem.cidade_base` (chave de `cidade`) e `viagem.raio_km`. Sem cidade base, vale o país todo. `recomendacao.listar_cards` calcula `distancia_km` (haversine, `catalogo.distancia_km`) de cada card até a cidade base; o deck (sem filtro de reação) só inclui os que estão no raio, e a lista de uma reação mostra tudo.

## Quando ir (`hermes/quando.py`, `hermes/clima.py`)

Fase 2, determinística, sem LLM. `quando.avaliar` pega os eventos curtidos e marcados como talvez (mesmo fora do raio), as `temporadas` e `restricoes` do país (`config/paises.json`) e as normais de clima da cidade base, e devolve os 12 meses com nota, clima, eventos, avisos (`origem` temporada ou clima, `efeito` +1/0/-1, `rotulo` curto, `parcial` para temporada de poucos dias), os 3 recomendados e os conflitos (`tipo`: `eventos`, `evento_mes_ruim`, `lugar`).

- **Temporadas:** `meses` (efeito cheio), `meses_parciais` (efeito 0, "pode pegar"), `tema` (só vale com o interesse marcado), `cidades` (só vale com um desses destinos; no Brasil, o inverno de Curitiba não entra numa viagem a Noronha) e `cobre: "chuva"` (a estação das chuvas e os tufões já explicam a chuva; o clima não desconta de novo).
- **Clima:** `clima.normais_mensais` busca uma vez o arquivo diário do Open-Meteo de 2015 a 2024 no ponto (coordenada arredondada em 2 casas) de cada base e guarda as médias em `clima_mensal` (inclusive `neve_cm`, desde o esquema 9; cache sem neve é refeito). A resposta traz `temporadas` (as que valem para a viagem), que o calendário desenha como faixas. A chuva usa milímetros do mês (180 mm ou mais), não dias de chuva: a reanálise conta garoa como dia de chuva e quase todo mês de Tóquio passava de 12 dias. Cada problema (calor, frio, chuva) vira um aviso só, com a base onde ele é pior, nomeada quando há mais de uma; o `clima` que a tela mostra no mês é o da primeira base. Falha de rede não derruba a avaliação: volta `erro_clima` e o resto continua.

### Datas das edições (`hermes/edicoes.py`)

Para cada evento curtido ou talvez da viagem, o LLM pesquisa na web a edição do ano da viagem (`llm.chamar_json(..., busca_web=True)`: ferramenta `browser_search` do gpt-oss no Groq; o modo JSON não vale com ferramentas, então `extrair_json` tira o JSON do texto). `validar` só aceita data no ano pedido, duração de até 60 dias e URL de fonte; `outras` guarda as demais edições do ano (Comiket); `{"generico": true}` (nome que é tipo de evento) e resposta sem fonte gravam a tentativa sem data, para não pesquisar de novo a cada abertura. A coordenada vem da cidade do catálogo ou do Nominatim (local + cidade, depois só a cidade). Fica em `evento_edicao (chave, ano)`, refeita depois de 14 dias. Roda em segundo plano (`POST /api/viagens/{id}/edicoes`, chave `viagem/<id>/edicoes`). No `quando.avaliar`, os meses da edição substituem os da IA; imperdível (`evento_imperdivel`) vale 8; edição fora do raio vale como talvez (1) e vira conflito `fora_da_regiao`.

### Planos por evento (`quando.planos`)

Para cada evento curtido ou imperdível e cada janela dele (edição com datas ou mês tradicional), junta os outros eventos com alguma janela que cabe junto (`_juntos`: com datas dos dois, inícios a menos de `dias` de distância; sem, mesmo mês). Planos repetidos (mesmo mês e mesmo conjunto) viram um; plano contido em outro maior do mesmo mês sai. Ordem: com imperdível, mais eventos, nota do mês. Cada plano traz `chegada` (véspera do primeiro início conhecido), `boas`, `ruins` e `parciais` do mês.

**Dia exato (0.31.0).** Temporada curta tem `datas` na config (`{"inicio": "04-29", "fim": "05-05"}`, que pode virar o ano como o ano-novo, ou `"carnaval"`, do sábado à quarta de cinzas pela Páscoa em `pascoa`). `periodos_da_temporada` dá os períodos no ano e no anterior; `temporadas_na_viagem` diz quais a janela da viagem pega e quais ela evita no mesmo mês. Plano com chegada passa por `_pelo_dia_exato`: tira o rótulo das listas do mês, desfaz o efeito que o mês inteiro carregava e põe de volta só se a viagem pega os dias, com a `justificativa` ("Pega:"/"Evita:"). O roteiro avisa do feriado ruim que cai nas datas dele. Os conflitos do mês continuam pelo mês.

**Preço por mês (0.31.0).** `cotacoes.precos_por_mes` (`GET /api/viagens/{id}/precos-mes?meses=9,7,3`): a diária média prevista da Trivago na cidade base para os meses do ano da viagem que ainda não passaram (uma consulta) e, para até 4 meses pedidos, a ida mais barata do mês pelo calendário do Skiplagged em volta do dia 15; se ele falha ou vem vazio, `ida_mais_barata_no_mes` busca na Kiwi com a janela do mês inteiro (`departureDate` a `departureDateTo`, cache `kiwi-mes:`). A tela pede os recomendados e o escolhido, depois de carregar o resto.

## Roteiro (`hermes/roteiro.py`)

Fase 3, determinística. `montar` junta os curtidos com coordenada (eventos só se a edição, ou o mês da IA, cair em `viagem.mes`; sem mês, o primeiro recomendado de `quando.avaliar`, sem clima), com duração por tipo (`DURACAO_H`), distância da base e importância (imperdível 100, evento 10, mais log dos sitelinks). Ordem: itens travados em `roteiro_ajuste` (dia > 0; dia 0 tira do roteiro); bate-voltas (> `LIMITE_BATE_VOLTA_KM`, agrupados até `RAIO_GRUPO_KM`, ida e volta a `VELOCIDADE_TREM_KMH`) nos dias do meio, até `FRACAO_BATE_VOLTA` dos dias; dias de cidade por vizinho mais perto a partir do mais importante, até `HORAS_DIA` (`HORAS_DIA_CURTO` na chegada e na partida), deslocamento a `VELOCIDADE_CIDADE_KMH`. Cada dia leva um link de rota do Google Maps com as coordenadas. Com `viagem.noturno`, os itens de `eh_noturno` (tema `vida_noturna`, `TIPOS_NOITE`, `PALAVRAS_NOITE` como palavra no nome, `lugares_noturnos` do país) saem do dia e vão para `noite` (até `HORAS_NOITE`, a partir do último item do dia); a partida não tem noite. O dia começa pelo item mais importante que cabe na capacidade dele.

**Ordem e hora de cada parada (0.33.0).** Depois de escolher os lugares do dia, `ordenar_dia` acha a ordem de visita: testa todas as ordens até `MAXIMO_PERMUTAR` lugares e usa 2-opt acima disso. O custo de uma ordem (`_agenda`) soma o deslocamento, a espera pela abertura (`horario` de `pratico`, lido por `_janela`, que aceita fechar de madrugada) e `PESO_FORA_DO_HORARIO` por lugar que chega depois de dar tempo de visitar. O dia sai do hotel às `HORA_INICIO_DIA` (mais tarde na chegada e no dia da troca, pelas horas que faltam na capacidade; no bate-volta, depois do trem) e a noite começa às `HORA_INICIO_NOITE`. Cada item sai com `hora`, e quem não cabe no horário vira aviso.

**Trens (0.33.0).** `trens` do país (pares de cidades com os minutos por trecho no trem mais rápido usual, com `fonte_trens`) substitui as velocidades médias quando tem o par: a ida do bate-volta (`_ida_bate_volta`, pela cidade do card ou pela cidade da tabela que aparece no nome, porque a cidade do card às vezes é a província) e o dia da troca de base. Bate-volta com mais de `MINUTOS_BASE_NOVA` por trecho vira aviso para dormir lá. Com mais de uma base, o aviso `dica_troca_base` do país (takkyūbin no Japão). OSRM ficou de fora: o servidor público só calcula carro e a pé, sem trem.

**Mergulho (0.33.0).** Item com o tema `mergulho` não entra nos últimos `1 + ceil(HORAS_SEM_VOO_DEPOIS_MERGULHO / 24)` dias (nada de voo nas 24 h seguintes). Lugar de altitude (`TIPOS_ALTITUDE` ou `PALAVRAS_ALTITUDE` no nome: Fuji, Hakone) no dia seguinte a um mergulho vira aviso, e uma escola de mergulho curtida traz o aviso do curso de certificação (3 a 4 dias, teoria online antes).

**Datas, bases e dias da semana (0.18.0).** Cada dia tem data: `viagem.inicio` ou `inicio_sugerido` (véspera do primeiro evento datado do mês, ou dia 10). `recomendacao.regiao_da_viagem` devolve `bases` (a cidade base e as de `viagem_base`, com dias); `base_mais_perto` diz qual base atende um ponto. O roteiro dá a cada dia uma base, na ordem, e roda a distribuição por base; o primeiro dia de uma base seguinte tem a capacidade reduzida pelo deslocamento (`VELOCIDADE_ENTRE_BASES_KMH`, `HORAS_EMBARQUE`). Evento com `evento_edicao` datada entra no dia do período (fim de semana primeiro, depois o menos cheio); fora das datas, sai, e a até `FOLGA_AVISO_DIAS` vira aviso. `dias_ok` de cada item tira os dias da semana em que o lugar fecha e, se ele só funciona em alguns (`pratico.melhor` ou `melhores_dias` do país), deixa só esses.

**Sugestão de bases (0.30.0).** `sugerir_bases` recebe as bases, os itens já montados e as datas. Dias: as horas dos itens de cada base (imperdível conta em dobro) divididas por maiores restos em `_dias_por_peso`, com `MINIMO_DIAS_BASE` (2) por base, ou 1 se a viagem não comporta. Ordem: testa todas as permutações (até `MAXIMO_BASES_ORDEM`, 6) e fica com a que põe mais eventos datados no intervalo da base deles; empate vai para a menos diferente da atual. Igual à atual, devolve `None`. A tela aplica pelo `PATCH /api/viagens/{id}` (a primeira base vira `cidade_base`); o hotel escolhido de cada base extra segue a cidade, como já fazia `gravar_bases`.

## Horários e reservas (`hermes/pratico.py`)

O LLM pesquisa na web, em lotes de `LOTE` lugares curtidos, e devolve por lugar: `fecha` e `melhor` (dias da semana, 0 = segunda), `horario`, `reserva`, `antecedencia_dias`, `como` e a URL. `validar` descarta formato ruim. Fica em `pratico`, por lugar, por `VALIDADE_DIAS`. Tipos de lugar aberto (`TIPOS_SEM_PESQUISA`) não são pesquisados. Roda em segundo plano (`Importacoes.conferir_praticos`), disparado pelas telas do roteiro e de "Antes de ir".

## Antes de ir (`hermes/antes.py`) e vigia (`hermes/vigia.py`)

`antes.montar` junta os itens do roteiro com `reserva` (data: visita menos antecedência) e os itens gerais do país (`antes_de_ir`, data: chegada menos `dias_antes`), com a situação (`feito`, `agora`, `depois`). A vigia é uma thread do servidor (`main.py`), uma passada por dia: para cada viagem futura, `conferir_preco` (Kiwi, `preco_voo`, aviso quando o menor do dia fica abaixo de todos os dias anteriores da mesma consulta) e `conferir_prazos`. Avisos em `aviso`, únicos por (viagem, tipo, chave). `rodar_se_preciso` guarda o dia de cada passada em `vigia_rodada` (esquema 22; antes ficava na memória, e cada reinício repetia as consultas à Kiwi) sob uma trava, e a thread e a rota `POST /api/vigia` passam por ela. A GAIA chama essa rota uma vez por dia (o que também sobe o HERMES), manda para a Caixa de Avisos os avisos com `discord_em` nulo (`pendentes_discord`) e marca cada um em `POST /api/avisos/{id}/discord`. Cada aviso leva também `fala` (esquema 21): a frase curta que a Gala fala, com o valor em "4.200 reais" (o "R$" a voz lê letra por letra), sem código de aeroporto e com a data por extenso; aviso antigo sem a frase devolve o texto. Quais tipos a Gala fala é escolha do card "Viagens" em Notificações, na GAIA.

Na tela, `frontend/src/avisos.ts` junta as quedas da mesma passagem num aviso só e dispensa todas de uma vez; o banco e a GAIA continuam com um aviso por queda. `vigia.avisos` deixa de fora o destino com a vigia desligada.

## Destinos vigiados (`hermes/destinos.py`)

`alvo_preco` guarda cada destino sem data (origens IATA separadas por vírgula, destino, faixa de noites, janela `dias_de` a `dias_ate`); os três padrão nascem no esquema com `INSERT OR IGNORE`. `buscar_menor` faz uma chamada `search-flight` por origem (a Kiwi aceita várias origens numa chamada, mas devolve só as 15 mais baratas, e o trajeto até o aeroporto muda a ordem), com a janela inteira (`departureDate`..`departureDateTo`, `returnDate`..`returnDateTo`, `nights_in_dst_from/to`), em cache por 12 horas como as outras cotações. Soma `ida_volta` de `data/origens.json` (custo de casa até o aeroporto, `terra`; fora do git desde a 0.25.0 para não expor a cidade do usuário; sem ele, `config/origens.exemplo.json`) e fica com o menor `total`, entre todos os itinerários devolvidos (0.24.0). `terra` é sempre o ônibus nos dois sentidos (0.42.2): da 0.24.0 à 0.42.1 o trem entrava no total, e a vigia escolhia voo que obriga a passar a noite no aeroporto. O trem ficou entre as opções de `trajetos` em `/api/destinos`, fora do total (`opcoes_trajeto`, 0.43.0), calculadas na leitura com os horários do voo do dia (`ida_sai` e `volta_chega`, esquema 23). Cada opção traz os dois trechos com valor, viagem e espera; a viagem e a espera do trem saem de `trem.ida_horario` e `trem.volta_horario` e, sem eles, a tela não mostra número. O trem troca meia `ida_volta` por `trem.por_trecho` em cada sentido cujo horário cai na janela: `ida_voo_entre` contra a saída do voo de ida, `volta_chega_entre` contra a chegada do voo de volta, com janela que pode virar a meia-noite. As janelas saem dos horários fixos do trem (chega a BH às 20h45, sai às 7h), com folga para o deslocamento até o aeroporto. `conferir` guarda o do dia em `preco_alvo` (esquema 17: `terra`, `total`) e devolve o aviso só quando o total fica abaixo de todos os dias anteriores. Para o recorde comparar contas iguais, `refazer_historico` roda ao subir o servidor: nos dias com o custo da conta antiga, escolhe o voo de novo entre as respostas da Kiwi que `cotacao` guarda (uma por dia e origem) ou, sem elas, mantém o voo e troca o trem pelo ônibus. Repetir não muda nada. `vigia.rodar` chama `destinos.rodar` no fim da passada, e o aviso entra em `aviso` com `alvo_id` e `viagem_id` nulo (esquema 16 refez a tabela para isso; `avisar` confere repetição com `IS`, porque o `UNIQUE` não pega nulos).

## Exportar (`hermes/exportar.py`)

`ics` (um VEVENT de dia inteiro por dia, linhas dobradas em 75 octetos), `kml` (uma pasta por dia) e `html` (página sem scripts, com "Antes de ir"), a partir do dicionário do roteiro, com a hora prevista (`hora`) de cada lugar.

`pdf` (0.39.0) imprime essa mesma página com o Edge em modo `--headless=new --print-to-pdf`, sem console e num perfil temporário; a página e o PDF ficam numa pasta temporária apagada no fim. O Edge entrou no lugar de uma biblioteca de PDF porque já vem no Windows, aproveita o CSS da página (`@media print` e `@page`, com o número das páginas) e tem as fontes para nomes em japonês. Uma trava deixa um PDF por vez; sem Edge, ou passados 60 segundos, a rota responde 503 com o texto que a tela mostra. A tela busca o arquivo por `fetch` e o entrega como `blob`, para mostrar "Gerando..." e o erro; na janela própria, o `blob` passa pela mesma caixa de salvar dos outros downloads.

## Hospedagem e custo (`hermes/cotacoes.py`)

Fase 4. `chamar_mcp` abre uma sessão MCP (`mcp`, transporte HTTP) e chama a ferramenta; a resposta da Trivago vem como texto com um JSON (`output`, a lista de hotéis, e `system_message`, instruções de formatação para IA que o HERMES ignora). `hoteis` usa `trivago-accommodation-radius-search` (coordenada, datas, adultos, `country=BR`, `language=PT_BR`, `currency=BRL`) e fica com a oferta mais barata de cada hotel; `voos` usa `search-flight` da Kiwi (`currency=BRL`, `locale=pt`, `sort=price`). A Kiwi não busca ida e volta por cidades diferentes: quando a última base tem outro aeroporto (`consulta_do_voo` devolve `destino_volta`), `voos_volta_pela_ultima` faz duas buscas só de ida (`so_ida`) e soma as 3 mais baratas de cada trecho, com `link_volta` e `volta_por`. O alerta de preço continua só com a ida e volta. Com um voo `volta_por` escolhido, o trem deixa de somar a perna de volta à primeira base. O ponto do hotel é o centro dos itens dos dias "cidade" do roteiro. `custos_locais` e `entre_bases` multiplicam `custos` do país (comida e transporte por dia, ingresso por tipo, custo por km) pela taxa efetiva (`taxa_efetiva`). `orcamento` soma as faixas. Com o roteiro em mãos (`montar`), `passe_de_trem` soma os trens longos (trocas de base, volta à primeira e cada bate-volta, ida e volta da base ao lugar) pelo custo por km e compara com `passe_trem` do país (JR Pass de 7, 14 ou 21 dias, o menor que cobre do primeiro ao último dia com trem longo): só quando o passe sai abaixo do mínimo avulso ele entra, como a parte `passe_trem`, com o nome e o valor avulso para o ⓘ; senão entra a parte `trens`. A estimativa sem datas, sem roteiro, continua com `entre_bases`. Toda consulta passa por `cotacao` (12 horas). Falha de uma fonte vira `erros[...]` e o resto continua. `chamar_mcp` tenta de novo até 3 vezes, com 2 s de pausa: o Skiplagged devolve erro interno na mesma busca que funciona segundos depois.

**Skiplagged** (`https://mcp.skiplagged.com/mcp`, resposta em Markdown, lida por `tabela_markdown`): `voos_skiplagged` (`sk_flights_search`, sem `includeHiddenCity`) é a reserva quando a Kiwi falha ou volta vazia, no mesmo formato, com `fonte`; `calendario_ida` (`sk_flex_departure_calendar`) dá o menor preço só de ida por dia nas semanas em volta de uma data; `destinos_baratos` (`sk_destinations_anywhere`, só voos "Standard") alimenta `GET /api/mais-barato` (origem padrão São Paulo, ida daqui a 60 dias, 14 dias).

**Sem datas** (`estimar_sem_datas`, quando a viagem tem destino mas não chegada): para a chegada sugerida pelo roteiro, a hospedagem é a diária média prevista pela Trivago no mês (`tendencia_hotel`, `trivago-destination-price-trends`, consultada pelo nome da cidade: por coordenada ela escolhe um bairro sem preço) vezes as noites de cada base; a passagem soma a ida e a volta do calendário, da mais barata à mediana dos dias a até `JANELA_CALENDARIO_DIAS` (7) da data. O orçamento volta com `estimativa: true`. A previsão da Trivago substituiu as faixas do Wikivoyage que o plano previa: dá número por mês e por cidade, sem ler texto livre.

## Motor de recomendação (`hermes/recomendacao.py`)

Determinístico, sem LLM.

- **Tipos** (`hermes/tipos.py`): cada atração tem um tipo derivado da classe do Wikidata (`CLASSES` em `provedores/lugares/wikidata.py`). Tipos substituíveis (aquário, templo, castelo, onsen, torre, igreja...) viram pergunta; bairro, cultura pop e evento, não. Tipos com a mesma experiência dividem uma pergunta (`GRUPOS`: `templo_santuario`); `pergunta_do_tipo` dá a chave da pergunta e o texto pode mudar por país (`perguntas` em `config/paises.json`). `responder_tipo` e `desfazer_tipo` aceitam o tipo antigo ("templo") e caem no grupo.
- **Card próprio** (`individuais`): lugar de tema de interesse, qualquer que seja o tipo; fora isso, tipo não substituível que não seja bairro. Lugar de tipo substituível entra só pelo ranking da pergunta, mesmo famoso.
- **Bairro** (`_marcar_bairros`): cada card ganha `bairro`, o bairro mais perto a até `RAIO_BAIRRO_KM` (1 km).
- **Pergunta por tipo**: só para perguntas com algum lugar que não virou card próprio; todas vêm antes dos lugares, ordenadas por peso da categoria × fama do melhor; prévia com as 3 melhores. Respostas em `reacao_tipo`; "sim" sem nenhum lugar do tipo já curtido curte o primeiro do ranking e guarda a `escolha`, que "desfazer" apaga. A resposta mexe no peso da categoria como a reação equivalente (sim = curtir, talvez = talvez, não = descartar).
- **Ranking do tipo**: cada item traz `fama_estrelas` (1 a 5, interpolado em log entre o menos e o mais famoso do tipo na região; 3 quando são todos iguais). Ordem: 70% fama (log dos sitelinks, normalizado no tipo) + 30% proximidade da cidade base (1 − distância/raio), mais 0,2 para quem está em `omikuji_classico` do país (lista curada com `fonte`; o card traz `omikuji`). Na Fase 3 a proximidade passa a ser da rota do dia.
- **Temas de interesse no deck**: fama mínima de 0,8 e bônus de ×1,3, porque lugar achado só no OpenStreetMap tem popularidade 0.

- **Peso por categoria**, 1,0 de partida; a pergunta inicial põe 1,6 nas escolhidas. Ajustes por reação: curtir +0,25, talvez +0,10, já conheço +0,10, descartar -0,15, abrir detalhes +0,05 (uma vez por card e viagem). Limites 0,2 a 3,0. Trocar de reação aplica a diferença; desfazer aplica o inverso.
- **Nota do card:** peso da categoria × (0,35 + 0,65 × popularidade normalizada em log), com desconto para card sem foto (×0,85) ou sem resumo (×0,9). Popularidade = número de artigos da Wikipedia sobre o lugar (sitelinks).
- **Vazios por último (0.44.0):** `vazio` marca o card sem foto e sem descrição que ajude (a curta do Wikidata que só repete tipo e cidade conta como nenhuma). Eles vêm depois de todos os outros no deck, no ranking do tipo e entre as perguntas.
- **Variedade:** cada card da mesma categoria já escolhido no lote (ou nas 4 últimas reações) multiplica a nota por 0,8; repetir a categoria do card anterior, por 0,7.
- **Exploração:** a cada 5 cards, o lugar mais famoso da categoria de menor peso, marcado como `exploracao`. Com filtro de categoria ou busca, não há exploração nem penalidade de sequência.

## Provedores

`hermes/provedores/base.py` define o contrato. Um provedor só busca e devolve dados com a `Fonte` de cada um; quem grava é `hermes/catalogo.py`.

Para adicionar uma fonte:

1. Criar a classe em `hermes/provedores/<tipo>/<nome>.py` com `@registrar("<tipo>", "<nome>")`.
2. Importar o módulo no `__init__.py` do tipo.
3. Habilitar o nome no país em `config/paises.json`.

Os motores (descoberta, recomendação, roteiro) não conhecem provedores nem países. Um país pode usar fontes diferentes de outro sem regra específica no motor.

Tipos: `cidades`, `lugares`, `eventos`, `imagens`, `clima`, `cambio`. A assinatura é `buscar(pais, config_pais, progresso)`; `progresso` recebe mensagens curtas de andamento para a tela.

Configuração por país em `config/paises.json`: QID do país no Wikidata (`wikidata`), classe da região de primeiro nível (`classe_regiao`, prefeitura no Japão), população mínima das cidades, `limite_por_classe`, `minimo_sitelinks` e `minimo_sitelinks_por_categoria` (hoje só gastronomia).

### Provedor de lugares do Wikidata

Consultar classe por classe com `wdt:P31/wdt:P279*` estourava o tempo do serviço SPARQL (templos levaram 3 minutos, com novas tentativas). A busca virou três passos:

1. todos os lugares do país com coordenada e pelo menos `minimo_sitelinks` artigos, com as classes de cada um (cerca de 50 s para o Japão);
2. todas as subclasses das classes de interesse e das excluídas (3 s); com elas, para cada categoria de `minimo_sitelinks_por_categoria`, a mesma busca do passo 1 só com as subclasses das classes daquela categoria e o mínimo dela (`populares_por_categoria`). Lugar achado nas duas buscas conta uma vez;
3. detalhes (nome, coordenada, foto, artigos pt/en) só dos escolhidos, em lotes de 150.

A classificação acontece em Python (`classificar`): vale a primeira classe da lista `CLASSES` que cobre algum tipo do lugar; lugares de classes `EXCLUIDAS` (cidade, município, bolsa, local de negociação) nunca viram card. Museu de comida (`Q5465500`) vem antes de museu, e mercado como lugar (`Q132510`) antes do mercado como conceito (`Q37654`), onde o Wikidata também põe parte dos mercados. Mercado e rua comercial vêm antes de bairro, porque shōtengai é subclasse de bairro no Wikidata. Depois vêm os resumos da Wikipedia na ordem de `IDIOMAS_RESUMO` (português, inglês, espanhol, italiano, francês, alemão; cada língua só busca os lugares ainda sem texto, em lotes de 20) e, sem nenhum artigo, a descrição curta do Wikidata em português ou inglês (`escolher_descricao`) e autor e licença das fotos no Commons (lotes de 50). As APIs da Wikimedia exigem User-Agent com contato (`hermes/provedores/http.py`, que também respeita `Retry-After` nos 429).

A cidade de cada atração sai da cadeia "localizado em" do Wikidata (`P131+`, consulta à parte em `administrativos`, em lotes de 150, para não multiplicar as linhas da consulta de detalhes): vale a cidade importada que aparece na cadeia (a mais próxima, quando a cadeia passa por mais de uma, como Tóquio e Hachioji). Sem nenhuma, vale a mais próxima até 80 km (`catalogo.cidade_do_lugar`). A mesma consulta dá a região (a divisão da cadeia que é `classe_regiao` do país), gravada em `atracao.regiao` (esquema 18); os cards usam ela antes da região da cidade, e assim atração sem cidade também mostra a prefeitura. Lugar do OpenStreetMap não tem cadeia e fica na mais próxima. Lugar do Wikidata que não veio na importação de agora (saiu do corte por classe, veio de um tema) passa pela mesma consulta em `atualizar_fora_da_importacao`, que só muda cidade e região.

Fechados e complexos (`catalogo.ocultar`, no fim da importação e depois da pesquisa por tema): uma consulta por lote de 200 QIDs traz `P3999` (data de fechamento), `P1435` (tombado) e `P527` (partes). Lugar do OpenStreetMap passa pelo `/lookup` do Nominatim (50 ids por chamada) para pegar a tag `wikidata` e as tags de fechado (`disused:`, `was:`, `abandoned:`, `demolished:`, `removed:`, `end_date`; `fechado_no_osm`, a mesma que a pesquisa por tema usa para descartar o achado). Vai para `atracao.oculto` 'fechado' quem fechou até hoje e não é tombado (a mina de Iwami Ginzan fechou em 1923 e é patrimônio mundial), e 'complexo' quem tem como parte outra atração visível do mesmo tipo. A atração continua no banco; `_CONSULTA_CARDS` filtra `oculto IS NULL`. A lista `ignorar` fica para o que o Wikidata não marca.

## LLM (`hermes/llm.py`) e tradução (`hermes/traducao.py`)

Groq, API compatível com OpenAI, resposta em JSON. Usos: traduzir descrições, resumir guias do Wikivoyage e sugerir lugares e eventos por tema.

- **Contas:** `HERMES_GROQ_API_KEY` (própria, opcional) e depois as contas extras da GAIA (`GROQ_API_KEY_LLM_EXTRAS`), lidas do ambiente, do `.env` do HERMES ou do `.env` da GAIA (`PROJETO_GAIA_DIR`; sem ela, `Project-GAIA` ao lado do HERMES, ou a pasta antiga `Project G.A.I.A/assistant` se só ela existir). A conta principal da GAIA (`GROQ_API_KEY_LLM`) nunca é usada: em 2026-11-03 a primeira tradução do catálogo esgotou o limite diário do `gpt-oss-120b` em todas as contas, inclusive a da Gala.
- **Rodízio (0.37.1):** componente `groq` da GAIA (`hermes/contas_groq.py`, cópia marcada; mudança só na fonte, `Project-GAIA/componentes/contas_groq.py`), só com a biblioteca padrão. Um rodízio por processo (`llm.contas()`), refeito se as chaves mudarem. 429 pausa a conta naquele modelo pelo `Retry-After` (ou pelo tempo da mensagem); quando todas estão em pausa, espera até 30 s e tenta de novo, até 3 voltas; pausa maior que isso falha na hora. 401/403 tira a chave da roda; 5xx e erro de rede passam para a próxima. Limite diário em todas as contas levanta `LimiteDiario` e a tradução para na hora. Cada rodada traduz no máximo `HERMES_TRADUCOES_POR_RODADA` textos (120).
- **Tradução:** lotes de 8 com `gpt-oss-120b` (`HERMES_MODELO_TRADUCAO`). Resposta com quantidade errada descarta o lote; texto vazio ou com tamanho fora de 50% a 200% do original é descartado. O original fica em `atracao.descricao`; a tradução fica em `traducao` com `hash_original` (SHA-256 do texto de origem) e o modelo. O card só usa a tradução se o hash bater com o texto atual.
- **Guia do Wikivoyage:** texto com fonte `wikivoyage-*` não é traduzido ao pé da letra: `INSTRUCOES_GUIA` pede 2 a 4 frases só com o que o texto diz (o que é, o que fazer, época), um texto por pedido (em lote o modelo às vezes pulava um). Resumo com menos de 60 ou mais de 900 caracteres é descartado. Fica na mesma tabela `traducao`. Sem resumo, o card mostra o original cortado em 600 caracteres.
- **Texto de enciclopédia:** descrição da Wikipedia (em qualquer língua, inclusive português) com sinais de enciclopédia (`ENCICLOPEDICO`: população, habitantes, km² ou km2, surface area, square kilometres, censo, subprefeitura, decreto, hectare, "27-acre" e "300 acres"; "Acre" sozinho é o estado e não conta) também vira resumo, com `INSTRUCOES_ENCICLOPEDIA`. O hash guardado é o de `viajante:` + texto (`hash_alvo`): assim a tradução literal feita antes fica pendente, mas o card continua mostrando ela até o resumo chegar.
- **Quando roda:** no fim de cada importação e avulso com `uv run python -m hermes.traducao JP`. Bairro fora de tema não entra (não vira card), nem atração oculta. Antes do modelo, `sem_medidas` tira da entrada as frases de área ou população (o texto inteiro fica quando o resto seria curto demais). Do resumo saem as frases com km² ou km2, hectare, acres, square kilometres, habitantes ou população (`PROIBIDO_NO_RESUMO`, em `limpar_resumo`); se o que sobra fica curto demais, o resumo é descartado e pedido de novo na hora. Resumo guardado com esses termos volta para a fila. Cada falha conta em `traducao_falha` (esquema 19), por versão do original; com `MAXIMO_FALHAS` (3), o texto sai da fila. Entram descrições cuja fonte não é em português (`proveniencia_campo` com provedor que não termina em `-pt`), os guias do Wikivoyage e os textos de enciclopédia.

## Pesquisa por tema (`hermes/temas.py`)

Interesses de nicho (19 em `TEMAS`, de `hermes/tipos.py`, cada um com grupo e categoria padrão em `DETALHES_TEMA`; pedido ao LLM em `PEDIDOS` de `temas.py` e, para 8 deles, de eventos em `eventos.PEDIDOS`) e os "principais pontos turísticos" não saem das classes do Wikidata. Por tema e país:

1. O LLM (`gpt-oss-120b`, contas extras do Groq) sugere até 20 a 60 lugares, com nome em inglês, nome local, cidade e uma frase do que é. Os comentários entre parênteses que ele às vezes põe no nome são retirados (`limpar_nome`).
2. Cada nome é buscado no Wikidata (`wbsearchentities`, inglês e língua local); vale o resultado que está no país, tem coordenada, não é uma das cidades importadas, tem pelo menos 3 artigos e é o mais citado (a busca às vezes devolve antes um item duplicado e vazio).
3. O que não estiver no Wikidata é buscado no Nominatim (OpenStreetMap), filtrado pelo país, no máximo 1 consulta por segundo. Achado, entra com chave `osm:<tipo>/<id>`, sem foto e com a frase do LLM marcada como fonte `llm-pt` (confiança baixa, sem tradução).
4. Os lugares do Wikidata passam pela mesma montagem da importação (`detalhar`: resumo, foto, autoria) e todos são gravados por `catalogo.gravar_lugares` e ligados ao tema em `atracao_tema`. A tradução roda no fim.

Cada destino de viagem do país ganha a pesquisa `destino:<chave da cidade>`: o mesmo fluxo com o pedido "principais pontos turísticos de <destino> e arredores" (até 30), e os achados ficam ligados ao tema "principais". Cada tema também tem a pesquisa de eventos (`eventos:<tema>`, ver "Eventos"), feita depois dos lugares; os eventos ficam ligados ao mesmo tema em `atracao_tema`.

**Lugares curiosos (0.40.0).** O tema `curiosos` não passa pelo LLM: `curiosos` (`hermes/provedores/lugares/wikidata.py`) lista os itens do país com `P7772`, o identificador do Atlas Obscura, sem os extintos (`P576`) que não são tombados, e fica com um item por página. `pesquisar_curiosos` liga ao tema, sem regravar, o que o catálogo já tem (mesmo QID, etiqueta `wikidata` do OSM ou, pelo `osm.mesmo_lugar`, mesmo nome a menos de 300 m) e passa só o resto por `detalhar`, sem cidades nem eventos recorrentes. A fonte de cada ligação em `atracao_tema` guarda a URL da página, que o card devolve em `curioso_url`. O site nunca é acessado: ele responde 403 a acesso automático. O tema vai por último na fila; falha de rede ali vira `aviso` no resultado da tarefa e deixa o tema pendente. No motor, ele fica em `TEMAS_SEM_FAMA_MINIMA`: tem o bônus de interesse, sem a fama mínima dos outros temas, porque são centenas de lugares. Medida em 2026-12-24, num raio de 25 km: Quioto 32 no Wikidata, 20 deles fora do catálogo; Tóquio 101 e 93; Osaka 19 e 15; São Paulo 28 e 20; Rio 15 e 10; Curitiba 3 e 1.

Erros conhecidos: a confirmação descarta itens cuja classe desce de desastre, crime, acidente ou incêndio (`ACONTECIMENTOS_EXCLUIDOS`, consulta com `hint:gearing "forward"` para o `P279*` não varrer a árvore toda). O que o Wikidata não marca vai em `ignorar` de `config/paises.json` (chave e motivo), filtrado em `listar_cards`.

`pesquisa_tema` marca o que já foi pesquisado por país; `pesquisar_pendentes` faz só o que falta. Roda como tarefa em segundo plano (`Importacoes.pesquisar_temas`, chave `<país>/temas`), disparada ao abrir o deck e ao salvar interesses. Para quando todas as contas batem o limite diário do Groq.

## Lugares do OpenStreetMap por região (`hermes/osm.py`)

O corte de `minimo_sitelinks` (6 artigos no Japão) deixa de fora o museu pequeno, o mirante e o onsen do bairro. Com `osm_regiao` no país, a viagem com bases ganha a tarefa `viagem/<id>/osm` ao ser criada ou quando a lista de bases muda (`osm_em` volta a nulo), e a vigia refaz a de cada viagem futura depois de `VALIDADE_DIAS` (60).

- Uma consulta ao Overpass por base: caixa de `RAIO_KM` (25 km), um filtro por chave com os valores de `ETIQUETAS`. Atração genérica, sítio arqueológico, ruína, pico e templo só com a tag `wikipedia` (`SO_COM_WIKIPEDIA`): Tóquio tem 2.700 templos com Wikidata. Galeria ficou de fora (são lojas de arte).
- Tudo o que está dentro de um parque temático com Wikidata sai na própria consulta (`map_to_area` e diferença de conjuntos), e o parque fica: sem isso, cada brinquedo da Disney virava um card.
- Sai o que fechou (`fechado_no_osm`) e o que o catálogo já tem: o mesmo `wikidata:Q` da tag ou um nome contido no outro a menos de 300 m (`novos`).
- Quem tem a tag `wikidata` (167 de 168 em Tóquio) passa pela mesma montagem do catálogo (`detalhar`): nome em português ou inglês, resumo da Wikipedia, foto do Commons com autoria, cidade e região. A chave, a categoria, o tipo, a popularidade e o ponto continuam os do OSM (`completar_pelo_wikidata`). Depois de gravar, roda uma rodada da tradução. Reimportar a região atualiza os mesmos lugares (`novos` não descarta o próprio lugar já gravado).
- Popularidade 1 com artigo e 0,3 sem (os do Wikidata têm a contagem de artigos), por isso entram no fim do deck. Até `MAXIMO_POR_BASE` (200), os com artigo primeiro e, em cada faixa, um de cada etiqueta por vez.
- Grava por `catalogo.gravar_lugares` com fonte `openstreetmap` (ODbL) e marca `viagem.osm_em` (esquema 20). Resposta com erro em `remark` levanta `ErroOverpass` e não marca a data.

## Fotos da Commons (`hermes/fotos.py`)

Lugar sem `P18` no Wikidata chegava sem foto: 74 dos 128 a até 150 km de Florianópolis. `fotos.completar` procura a de cada um, do caminho mais certo para o menos certo: o que o lugar aponta (etiquetas `image` e `wikimedia_commons`, `P18`, `P373` e imagem do artigo da Wikipedia); a categoria da Commons com o nome dele; arquivos com o nome no título (`intitle:`; nome com 50 arquivos ou mais usa a posição e a cidade).

- **O que recusa (`avaliar`):** arquivo sem o nome no título; a mais de 3 km; sem posição e sem citar a cidade; mapa, logotipo, placa, gente e evento; "Rua do...", "Restaurante ao lado do..."; sem licença; e o que a Commons põe na categoria de outro lugar do catálogo por perto (uma foto do Mercado Público de Florianópolis se chama "Casa da Alfândega"). Em arquivo da categoria do lugar basta uma palavra própria do nome no título: a do parque também tem o pombo fotografado lá. Nome só de palavras comuns ("mirante leste", "Ecomuseu") não é procurado. A imagem do artigo da Wikipedia precisa citar o lugar no título, na descrição ou nas categorias: o artigo de um parque nacional abria com um gato-do-mato, e o de vários bairros, com o mapa do bairro.
- **Medida em 2026-12-28:** 22 dos 74 ganharam foto, todas conferidas a olho. Os outros são quase todos mirantes e museus pequenos sem arquivo na Commons.
- **Gravação:** `imagem` com fonte `commons-busca`, confiança média e a evidência em `fonte.trecho`. `_gravar_lugar` só apaga essa foto quando o provedor traz uma. `busca_foto` (esquema 24) guarda quem já foi procurado, por 60 dias; sem resposta da Commons, o lugar volta à fila uma hora depois.
- **Quando roda:** tarefa `<país>/fotos`, depois da importação do país ou da região, e no laço da vigia (`vigia.completar_fotos`), fora de `POST /api/vigia`, que a GAIA espera responder. Uma rodada por vez no processo.
- **Mapa no card sem foto (`MapaLocal.tsx`):** quadros do OpenStreetMap montados à mão, sem biblioteca: é uma imagem parada com alfinete, e o Leaflet só se paga quando houver mapa de arrastar.

## Fluxo de extração de eventos (Fase 2)

O LLM é extrator, nunca fonte de verdade:

1. Encontrar a página oficial do evento.
2. Baixar o conteúdo respeitando as condições de acesso do site.
3. Pedir ao LLM uma extração estruturada (JSON).
4. Guardar a URL e o trecho que comprova cada dado em `fonte`.
5. Validar datas (coerência temporal) e local (dentro do país).
6. Registrar a data da verificação.
7. Apresentar o evento conforme o estado.

ICS e RSS são lidos diretamente quando existirem. Scrapers dedicados por site só para fontes que se provarem muito valiosas.

## Câmbio (Fase 4)

Frankfurter (Banco Central Europeu) como taxa de referência. O orçamento usa o **custo efetivo**: referência × (1 + spread) × (1 + IOF), com os dois de `data/cambio.json` (do usuário, fora do git) ou, sem ele, de `config/cambio.json` (4% e 3,5%). Real não paga nem um nem outro. A tela mostra a referência, o spread, o IOF e a taxa efetiva.

## API

| Rota | Função |
|---|---|
| `GET /api/saude` | Estado, versão do app e do esquema |
| `POST /api/encerrar` | Desliga o servidor do jeito limpo; só da própria máquina |
| `GET /api/categorias` | Categorias de atração |
| `GET /api/paises` | Países configurados, com o total de atrações |
| `GET /api/provedores` | Provedores registrados e habilitados por país |
| `POST /api/paises/{codigo}/importar` | Começa a importação em segundo plano |
| `GET /api/paises/{codigo}/importacao` | Andamento: `parada`, `importando`, `concluida` ou `erro` |
| `GET /api/perfil` | Pesos por categoria, temas de interesse e se a pergunta inicial já foi respondida |
| `PUT /api/perfil/interesses` | Categorias (opcional: sem elas, os pesos não mudam) e temas |
| `GET /api/temas` | Temas de interesse disponíveis |
| `GET /api/paises/{codigo}/temas` | Andamento da pesquisa por tema e quantos lugares cada tema achou |
| `POST /api/paises/{codigo}/temas/pesquisar` | Pesquisa os temas que faltam, em segundo plano |
| `POST`/`GET /api/viagens/{id}/edicoes` | Começa e acompanha a busca das datas oficiais dos eventos |
| `PUT`/`DELETE /api/viagens/{id}/imperdiveis/{chave}` | Marca e desmarca evento imperdível |
| `PUT /api/viagens/{id}/mes` | Mês escolhido da viagem (`{"mes": 1-12}` ou nulo) |
| `PUT /api/viagens/{id}/noturno` | Liga ou desliga o bloco da noite (`{"noturno": bool}`); ligar marca o interesse "vida noturna" |
| `GET /api/viagens/{id}/roteiro` | Fase 3: dias, itens, não coube, removidos, avisos |
| `PUT /api/viagens/{id}/roteiro/{chave}` | `{"dia": n}` trava no dia, `0` tira, nulo volta ao automático |
| `PUT /api/viagens/{id}/datas` | Data de chegada (define também o mês e o ano) e cidade de saída |
| `POST`/`GET /api/viagens/{id}/praticos` | Começa e acompanha a pesquisa de dias de fechamento, horários e reservas |
| `POST`/`GET /api/viagens/{id}/osm` | Refaz e acompanha a importação do OpenStreetMap em volta das bases (começa sozinha ao criar a viagem ou trocar as bases) |
| `GET /api/viagens/{id}/antes`, `PUT /api/viagens/{id}/antes/{chave}` | Lista "Antes de ir"; marca um item (`{"feito": bool}`) |
| `GET /api/viagens/{id}/exportar/{formato}` | O roteiro em `ics`, `kml`, `html` ou `pdf` (503 sem o Edge) |
| `PUT /api/viagens/{id}/alerta` | Liga ou desliga o alerta de preço (`{"ativo": bool}`) |
| `GET /api/avisos`, `POST /api/avisos/{id}/lido` | Avisos não lidos (`viagem` opcional); dispensa um aviso |
| `GET /api/mais-barato?origem=&ida=&dias=` | Destinos com a passagem mais barata (Skiplagged), sem país escolhido |
| `GET /api/destinos`, `PUT /api/destinos/{id}` | Destinos vigiados sem data, com o preço do último dia, o recorde, a foto e o `pais` e a `cidade` do catálogo; liga ou desliga um (`{"ativo": bool}`) |
| `POST /api/vigia`, `POST /api/avisos/{id}/discord` | Roda a vigia do dia, se ainda não rodou, e devolve os avisos (com `texto`, `fala` e `link`) ainda não enviados à GAIA; marca um como enviado (usadas pela GAIA) |
| `GET /api/endereco` | Endereço do HERMES pelo Tailscale, ou null |
| `GET /api/viagens/{id}/hospedagem` | Fase 4: hotéis, passagens, custos locais e orçamento em faixa |
| `PUT /api/viagens/{id}/escolha` | `{"tipo": "hotel"|"voo", "item": {...}|null, "base": 0}` (`base`: de qual base é o hotel) |
| `GET /api/viagens/{id}/quando` | Fase 2: os 12 meses avaliados, os 3 recomendados, os conflitos e as fontes |
| `GET /api/viagens/{id}/precos-mes?meses=` | Diária média prevista por mês (`hotel`, por "AAAA-MM") e a ida mais barata nos meses pedidos (`ida`) |
| `GET /api/viagens/{id}/tipos` | Perguntas de tipo da região (`templo_santuario` junta os dois) com resposta e ranking |
| `POST /api/viagens/{id}/tipos`, `DELETE /api/viagens/{id}/tipos/{tipo}` | Responde ou apaga a resposta de uma pergunta por tipo |
| `GET /api/paises/{codigo}/cidades` | Cidades do país, das mais populosas para as menos |
| `POST /api/viagens`, `GET /api/viagens` | Cria (com `dias`, `cidade_base`, `raio_km` opcionais) e lista viagens |
| `POST /api/planejar` | Pedido da Gala: `{destino, dias?, mes?, ano?, nova?}` devolve `situacao` (`existente`, `criada`, `varias`, `outra_cidade`, `sem_catalogo` ou `sem_destino`) e a viagem ou as viagens |
| `GET /api/viagens/{id}` | Viagem com contagem por reação, nome da cidade base e lugares na região |
| `PATCH /api/viagens/{id}` | Troca dias, cidade base, raio e, com `bases`, as outras bases (`[{"cidade", "raio_km", "dias"}]`) |
| `DELETE /api/viagens/{id}` | Apaga a viagem com `reacao`, `reacao_historico` e `reacao_tipo` dela; o perfil e os interesses ficam |
| `GET /api/viagens/{id}/deck` | Próximos cards (`quantidade`, `categoria`, `busca`, `excluir`) |
| `GET /api/viagens/{id}/cards` | Cards com a reação atual (`reacao`, `categoria`, `busca`) |
| `POST /api/viagens/{id}/reacoes` | Grava ou troca uma reação |
| `DELETE /api/viagens/{id}/reacoes/{chave}` | Desfaz a reação (o card volta ao deck) |
| `POST /api/viagens/{id}/detalhes/{chave}` | Sinal de interesse ao abrir os detalhes |

## Tudo cabe na largura (0.41.1)

A janela vai de 380 px à maximizada sem rolagem horizontal. O `body` quebra palavra comprida (`overflow-wrap: anywhere`), botões e números curtos só quebram o que não cabe sozinho (`break-word`), e colunas de texto em `grid` usam `minmax(0, 1fr)`. O calendário decide entre uma tabela de 12 meses e duas de 6 com `matchMedia` (640 px), em `CalendarioClima.tsx`.

## Decisões e referências

- **Monólito modular, não microserviços:** uso pessoal, um usuário; microserviços só somariam complexidade.
- **Um layout, dois menus (0.42.0):** a partir de 760 px, menu lateral (`componentes/Lateral.tsx`) e conteúdo de até 1.240 px; abaixo disso, abas embaixo. A troca é só de CSS, sem detectar aparelho. O que é ocasional (nova viagem, avisos, ajustes, detalhes de um destino) abre em `componentes/Folha.tsx`, um `<dialog>` central no PC e preso embaixo no celular.
- **Fotos do próprio catálogo (0.42.0):** viagem e destino vigiado usam a foto do lugar mais popular (`recomendacao.foto_destaque`), com o crédito do Commons, sem fonte nova nem arquivo no repositório. Arranha-céu fica de fora, porque a foto mostra um prédio qualquer. O destino acha o catálogo pelo nome (`destinos.no_catalogo`); sem correspondência, a tela mostra um ícone.
- **Números formatados só na exibição (0.40.1):** a API devolve o número cru e a tela o escreve com `frontend/src/formato.ts`; o texto que já sai pronto do servidor (avisos, vigia, exportações) usa `hermes/formato.py`, cópia marcada do componente `formato`.
- **Quem decide se a viagem existe é o HERMES (0.41.0):** a Gala manda só o destino e o que o usuário disse. `hermes/planejar.py` procura, nesta ordem, viagem com esse nome, viagem com a cidade entre as bases e viagem no país. A rota faz a busca e a criação dentro da `banco.trava`, para um pedido repetido não criar duas viagens, e `nova` nunca duplica um destino que já tem viagem.
- **Porta 8790:** a faixa 8765-8780 já é usada pela GAIA e pelos satélites (a 8780 é o controle de música do ERIS).
- **SQLite:** suficiente para um usuário local. PostgreSQL/PostGIS só se houver múltiplos usuários, hospedagem remota ou consultas geográficas pesadas.
- **React + Vite:** o mapa e o roteiro com arrastar e soltar ficam bem mais simples com react-leaflet e dnd-kit. O custo é ter Node no build.
- **Código e documentação em português**, como nos outros satélites.
- **Modo individual:** a colaboração em grupo (como no Roameo) fica fora do MVP.
- **Referências no GitHub:** [liketrek/TREK](https://github.com/liketrek/TREK), [itskovacs/trip](https://github.com/itskovacs/trip), [Furo/TravelSwipe](https://github.com/DEBANJAN-KAKATI/Furo---TravelSwipe) e [travel-hacking-toolkit](https://github.com/borski/travel-hacking-toolkit) (servidores MCP de voo e hotel, coordenadas de aeroportos). Como o HERMES é de uso pessoal, dá para reaproveitar código e dados deles (decisão do usuário em 2026-11-03); a atribuição fica no código.

## Segurança (0.44.1)

Escutar em `127.0.0.1` não basta: uma página qualquer aberta no navegador do PC também alcança a porta. O componente `guarda-local` (`hermes/guarda_local.py`, fonte na GAIA) confere cada pedido antes da rota: `Host` tem de ser `127.0.0.1`, `localhost` ou `[::1]`, ou o endereço da Tailscale; `Origin`, quando vem, tem de ser a própria página; e `Sec-Fetch-Site` de outra origem é recusado. Programa local não manda esses dois últimos e passa. Resposta da recusa: 403 com JSON.

# Changelog

Este arquivo registra as mudanças importantes do projeto. O formato segue o [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/) e as versões seguem o [Versionamento Semântico](https://semver.org/lang/pt-BR/).

## [Unreleased]

## [0.44.2] - 2026-12-31

### Segurança
- Ferramentas que compilam a tela (vite, cross-spawn, js-yaml e outras) atualizadas para versões sem falha conhecida. Nada muda no programa instalado.

## [0.44.1] - 2026-12-31

### Segurança
- **Só a janela do programa usa o servidor local:** um pedido vindo de outra página aberta no navegador, ou com outro endereço no cabeçalho, agora é recusado (403).
- **Celular só pela Tailscale:** o HERMES escuta no próprio PC e no endereço da Tailscale. Antes atendia qualquer rede em que o PC estivesse. O botão do celular mostra o endereço certo, ou avisa que a Tailscale está desligada.

### Interno
- Componente `guarda-local` v1 da GAIA (`hermes/guarda_local.py`), com teste.

## [0.44.0] - 2026-12-28

### Adicionado

- **Mais fotos nos lugares:** quem chega sem foto é procurado na Wikimedia Commons, em segundo plano, com autor, licença e página da foto. Vale também para os lugares já gravados. Só entra foto do próprio lugar; na dúvida, ele continua sem.
- **Mapa no cartão sem foto:** o espaço vazio mostra onde o lugar fica, no OpenStreetMap.

### Alterado

- **Cartões sem foto e sem descrição por último**, no deck e nas opções de cada pergunta. Nada some, e o que você já curtiu continua igual.

### Corrigido

- **"Editar" partido em duas linhas** no resumo da viagem, em tela de celular.

## [0.43.0] - 2026-12-28

### Adicionado

- **Opções até o aeroporto:** na ficha do destino, "Ida e volta ao aeroporto" expande e lista as formas de ir que servem para o horário do voo (ônibus, trem na ida, na volta ou nos dois), com valor, tempo de viagem e espera de cada trecho. A que entra no total fica marcada.

### Alterado

- **O trem** saiu da linha própria da ficha e virou uma dessas opções. O total continua com ônibus na ida e na volta.

## [0.42.2] - 2026-12-28

### Corrigido

- **Custo até o aeroporto nas passagens vigiadas:** o total, a escolha do voo e o menor já visto contam ônibus na ida e na volta. Antes, o trem entrava na conta sem avisar que exigia uma noite no aeroporto.
- **Trem como opção à parte:** a ficha do destino mostra o valor com o trem, fora do total, só quando o horário do voo combina.
- **"Ida e volta ao aeroporto"** no lugar de "Até o aeroporto", com o valor de cada trecho.
- **Histórico na mesma conta:** os dias gravados com o trem são refeitos com as buscas guardadas (esquema 23).

## [0.42.1] - 2026-12-27

### Corrigido

- **Tela antiga depois de atualizar:** a janela guardava a página e podia mostrar a versão anterior por horas. Agora ela confere se há versão nova a cada abertura.

## [0.42.0] - 2026-12-27

### Adicionado

- **Menu lateral no PC:** Início, Mais baratos, as viagens, Nova viagem, Avisos e Ajustes, à vista em todas as telas.
- **Abas no celular:** Viagens, Passagens e Explorar embaixo, com os avisos no sino e os ajustes na engrenagem.
- **Próxima viagem em destaque**, com foto, datas, o que já foi escolhido e quantos dias faltam. "Continuar" volta para a etapa em que você parou.
- **Detalhes da passagem vigiada:** clicar no destino mostra a passagem, o trajeto até o aeroporto, o total e o link do voo. "Planejar" começa a viagem já preenchida.

### Alterado

- **A janela abre em 1280x800** e as telas usam a largura do PC: card com a foto ao lado do texto, Revisar e planos em duas colunas.
- **Passagens** em tabela, com foto, preço de hoje e menor preço lado a lado, e interruptor para vigiar.
- **Avisos** saíram da tela inicial para uma janela própria. Quedas seguidas da mesma passagem viram um aviso só, e "Limpar tudo" dispensa todos.
- **Nova viagem e Catálogo** abrem só quando pedidos; o catálogo fica em Ajustes.
- **Revisar:** "Mover para" no lugar de quatro botões por lugar.
- **Textos longos** do Roteiro, da Hospedagem, de Antes de ir e dos Interesses foram para o ⓘ.

### Corrigido

- Destino com a vigia desligada continuava aparecendo nos avisos.

## [0.41.2] - 2026-12-27

### Corrigido

- **A janela não abria:** o Windows guardava miniaturas de janelas do HERMES já fechadas, com o mesmo título, e a janela nova se achava repetida e saía sem mostrar nada. Agora as miniaturas não contam.

### Alterado

- **Passagens vigiadas:** Florianópolis entra no lugar de Curitiba entre os destinos padrão de um banco novo.

## [0.41.1] - 2026-12-26

### Corrigido

- **Nada rola para o lado nem fica cortado**, da janela na menor largura até a maximizada. Nome comprido de lugar, evento, cidade ou viagem quebra linha, e o botão ao lado continua inteiro.
- **Calendário do ano:** em janela estreita os 12 meses viram duas tabelas de seis, em vez de uma tabela que rolava para o lado.
- **Revisar:** as abas e os tipos de lugar passam para a linha de baixo; antes eram faixas que rolavam para o lado.
- **Etapas:** "Hospedagem e custo" aparece inteiro em janela estreita.

## [0.41.0] - 2026-12-26

### Adicionado

- **Planejar pela Gala** - "planeja uma viagem pro Japão", por voz ou texto na GAIA (0.278.0 ou mais nova), começa a viagem e abre a janela do HERMES nela. Vale país, cidade ("10 dias em Quioto em maio") ou o nome de uma viagem.
- Viagem que já existe para o destino é aberta sem mudança. O que não foi dito fica em branco, e outra cidade de um país que já tem viagem só ganha viagem nova depois de confirmada.
- Rota `POST /api/planejar` e janela com destino (`python -m hermes.janela viagem/3`), que vale também para a janela já aberta.

## [0.40.1] - 2026-12-26

### Corrigido

- **Números no formato brasileiro em todas as telas** - ponto a cada 3 casas e vírgula no decimal: avaliações dos hotéis ("1.234 avaliações"), temperaturas e chuva de "Quando ir", preços do calendário, horas do roteiro e distâncias dos avisos.

### Alterado

- As cópias da função de dinheiro viraram uma só na tela (`frontend/src/formato.ts`) e uma no servidor (`hermes/formato.py`, componente `formato` do ecossistema).

## [0.40.0] - 2026-12-24

### Adicionado

- **Interesse "Lugares curiosos"** - lugares incomuns com página no Atlas Obscura, listados pelo identificador que o Wikidata guarda (`P7772`). Numa região de 25 km, Quioto ganhou 21 lugares (o Mimizuka, o Otagi Nenbutsu-ji) e ficou com 33 curiosos; Tóquio ganhou 87 e ficou com 99. "Ver mais" mostra a origem e o link da página de lá; o HERMES não acessa o site.
- O que o catálogo já tem, do Wikidata ou do OpenStreetMap, só ganha a marca de curioso, sem card repetido. Ficam de fora festivais, cidades e lugares demolidos que não são tombados.

### Alterado

- Wikidata fora do ar ou lento não segura a pesquisa: os curiosos vão por último, e uma falha avisa no deck e fica para a próxima abertura. Eles funcionam também sem chave do Groq.
- Os curiosos sobem no deck pela própria fama, sem passar na frente dos lugares mais famosos.

## [0.39.0] - 2026-12-24

### Adicionado

- **Roteiro em PDF pronto** - "Levar no celular" ganha o botão PDF: os dias, os links das rotas e a lista "Antes de ir" em A4, com fundo claro e páginas numeradas. O Edge do Windows gera o arquivo sem abrir janela, em cerca de 3 segundos.
- **Hora de cada lugar nos arquivos** - o PDF, a página, o calendário e o mapa levam a hora prevista de chegada, que antes só aparecia na tela.

### Alterado

- **"Levar no celular" com textos curtos** - PDF, Página, Calendário e Mapa, cada um com o ⓘ dele, no lugar dos parágrafos. O botão mostra "Gerando..." enquanto o arquivo não fica pronto, e uma falha aparece na própria seção.

### Corrigido

- Dia vazio saía na página como "0 h de passeioDia livre."; agora diz só "Dia livre".
- A identificação enviada à Wikimedia e às outras fontes estava parada na versão 0.31.0; agora sai do pacote.
- O README mandava instalar com `uv sync --extra dev`, que não existe mais; o comando é `uv sync`.

## [0.38.0] - 2026-12-24

### Alterado

- **Dicas no balão do ecossistema** (componente `dica-web` da GAIA, `frontend/src/dica.js`): fundo próprio com seta e título em dourado em todas, no lugar do balão preto do navegador. Abre também pelo teclado.
- **Textos das dicas revistos um a um:** todas têm título e até 180 letras corridas. O preço do destino separa passagem e trajeto em lista, e os eventos do mês saem um por linha.

### Adicionado

- `tests/test_dicas.py`: acusa dica sem título ou com texto longo demais nas telas.

## [0.37.1] - 2026-12-08

### Alterado

- **Contas do Groq pelo componente `groq` v2 da GAIA** (`hermes/contas_groq.py`): o rodízio do `llm.py` passa para o componente, que o CALLIOPE e o THOTH também usam. Novidades para o HERMES: a pausa de cada conta fica guardada entre pedidos (antes toda chamada recomeçava pela primeira conta, mesmo esgotada), separada por modelo; chave recusada (401/403) sai da roda; erro de rede passa para a próxima conta; o tempo de espera sai da mensagem quando falta o `Retry-After`. O `llm.py` fica com as chaves, os modelos e a busca web. Conferido de verdade (modo JSON e busca web).
- `hermes/registro.py` passa para o componente `log` v2: cada linha de `print` e do stderr ganha o nível pela cara dela (❌ e `Traceback` em ERROR; ⚠ e "falha" em WARNING).

## [0.37.0] - 2026-12-07

### Adicionado

- **JR Pass no orçamento** - o custo de trem passa a somar também os bate-voltas (ida e volta), além das trocas de cidade. Quando o JR Pass do tamanho certo (7, 14 ou 21 dias, cobrindo do primeiro ao último trem longo) sai mais barato que esses trens avulsos, ele entra no lugar, com o nome na linha e o valor avulso no ⓘ. Preços oficiais em `passe_trem` (`config/paises.json`).

## [0.36.0] - 2026-12-07

### Adicionado

- **Cards do OpenStreetMap completos** - os lugares que o OSM traz com a etiqueta `wikidata` (quase todos) ganham nome em português ou inglês, resumo, foto com autoria, cidade e região, pela mesma montagem do catálogo, e passam pela tradução. Em Tóquio, os lugares só com nome em japonês caíram de 62 para 15, e 132 dos 193 ganharam resumo.
- **Desligar limpo** - `POST /api/encerrar` (só da própria máquina) desliga o servidor sem deixar o aviso de processo morto no log; o reinício passa a usar essa rota.

### Corrigido

- **Vigia repetida a cada reinício** - o dia da passada ficava só na memória, e todo reinício refazia as consultas à Kiwi; agora fica no banco (`vigia_rodada`, esquema 22).

## [0.35.0] - 2026-12-07

### Adicionado

- **Frase falada nos avisos** - cada aviso de passagem, de destino vigiado e de prazo leva `fala`, uma frase curta para a Gala falar ("A passagem da viagem Japão chegou ao menor preço já visto: 4.200 reais."), sem "R$", código de aeroporto nem data em número. A GAIA 0.202.0 fala o tipo que estiver com Falar ligado no card "Viagens" de Notificações. Esquema 21 (`aviso.fala`).

### Corrigido

- **Versão em `/api/saude`** - `hermes/__init__.py` guardava a versão à mão e parou na 0.31.0; agora ela sai do pacote instalado, que lê o `pyproject.toml`.

## [0.34.0] - 2026-12-07

### Adicionado

- **Lugares do OpenStreetMap por região** - ao escolher ou trocar as bases da viagem, o HERMES busca em segundo plano no Overpass, numa caixa de 25 km em volta de cada base, o que o Wikidata deixou de fora: museus pequenos, mirantes, jardins, castelos, onsen, zoológicos e aquários, e templos, santuários e ruínas com artigo na Wikipedia. Entram no deck depois dos famosos, até 200 por base, um tipo de cada vez; o que fica dentro de um parque temático conhecido (os brinquedos da Disney) e o que o catálogo já tem saem. A vigia diária refaz a região de cada viagem futura a cada 60 dias. Em Tóquio, 168 lugares novos. Ligado por país em `osm_regiao` (`config/paises.json`); rotas `POST` e `GET /api/viagens/{id}/osm`.

## [0.33.0] - 2026-12-07

### Adicionado

- **Ordem e hora de cada parada** - dentro de cada dia, os lugares saem na ordem que anda menos e respeita o horário de visita de cada um (todas as ordens até 7 lugares, 2-opt acima disso). Cada lugar mostra a hora prevista de chegada; o dia sai às 9h (mais tarde na chegada, na troca de cidade e depois do trem do bate-volta) e a noite começa às 20h. Lugar que não cabe no horário vira aviso.
- **Tabela de trens do Japão** - `trens` no `config/paises.json` (Tóquio a Quioto, 2h15; Quioto a Nara, 45 min; e outros 22 pares) dá o tempo do bate-volta e do dia da troca de base. Bate-volta a mais de 2 horas por trecho vira aviso para dormir lá. A cidade da tabela também vale quando aparece no nome do lugar (a cidade do card às vezes é a província).
- **Takkyūbin** - com mais de uma base, o roteiro lembra de mandar a mala de hotel em hotel (`dica_troca_base` do país).
- **Regras de mergulho** - lugar com o tema mergulho não entra nos dois últimos dias (24 horas sem voo depois); montanha no dia seguinte a um mergulho vira aviso; escola de mergulho curtida traz o aviso do curso de certificação (3 a 4 dias, teoria online antes).

### Removido do plano

- OSRM para o tempo de deslocamento: o servidor público só calcula carro e a pé, sem trem. A tabela de trens ocupa o lugar.

## [0.32.0] - 2026-12-07

### Adicionado

- **Passagem do mês pela Kiwi** - a linha "Passagem (ida)" de "Quando ir" deixa de sumir quando o Skiplagged recusa a consulta ou não tem preço: a ida mais barata do mês sai da Kiwi, numa busca com a janela do mês inteiro (cache `kiwi-mes:`).
- **Vigia no log** - cada passada diária grava uma linha INFO com o número de viagens futuras e de avisos novos, para saber pelo log se ela rodou.

### Corrigido

- **Python mínimo** - o `pyproject.toml` aceitava Python 3.11, mas `hermes/exportar.py` usa f-string que só existe no 3.12; agora exige 3.12, a versão do projeto.
- Importação sem uso de `distancia_km` em `hermes/quando.py`.

### Documentação

- O `CLAUDE.md` explica como religar o HERMES de dentro de uma sessão sem cair na cópia privada do `%LOCALAPPDATA%` do app Claude.

## [0.31.0] - 2026-12-07

### Adicionado

- **Feriados curtos pelo dia exato** - Golden Week, Obon, ano-novo e Carnaval (calculado pela Páscoa) ganham as datas na config. O plano com chegada conta esses feriados pelos dias da viagem, não pelo mês: diz "Evita: Golden Week (29/04 a 05/05)." ou "Pega: Obon (13/08 a 16/08).", e a nota acompanha. O roteiro avisa do feriado que cai nas datas dele.
- **Preço por mês em "Quando ir"** - o calendário do ano ganha a linha "Hotel/noite", com a diária média prevista pela Trivago e o mês mais barato em dourado, e a linha "Passagem (ida)" para os meses recomendados e o escolhido (calendário do Skiplagged). Os meses recomendados mostram os dois valores. Os preços chegam depois do resto da tela.
- **Tecla durante a animação do card** - a reação apertada enquanto o card ainda sai vale para o próximo, em vez de se perder. Só uma fica guardada, para segurar a tecla não varrer o deck.

## [0.30.0] - 2026-12-07

### Adicionado

- **Sugestão de dias e ordem das bases** - no roteiro, embaixo dos dias de cada base, o HERMES sugere outra divisão quando ela serve melhor: os dias acompanham as horas dos lugares curtidos em cada cidade (o imperdível conta em dobro, no mínimo 2 dias por base) e a ordem põe os eventos com data na cidade em que a viagem está naqueles dias. O ⓘ dá o motivo e "Aplicar" troca as bases. Antes, o roteiro só avisava do evento na base errada.

## [0.29.0] - 2026-12-07

### Adicionado

- **Skiplagged como reserva da Kiwi** - com a Kiwi fora do ar ou sem opção, as passagens vêm do Skiplagged, no mesmo formato e com o link "Ver na Skiplagged". Voos de "cidade escondida" (descer na escala) ficam de fora.
- **Estimativa sem datas** - antes de marcar a chegada, a etapa de custo já mostra uma faixa para a data sugerida: diária média prevista pela Trivago para o mês em cada base e passagem pelo calendário do Skiplagged (ida e volta só de ida, da mais barata à mediana da semana em volta). A previsão da Trivago ficou no lugar das faixas do Wikivoyage que o plano previa: dá número por mês e por cidade.
- **Spread e IOF no câmbio** - comida, transporte, ingressos e trechos entre bases em moeda estrangeira passam a usar a taxa efetiva (referência mais spread de 4% e IOF de 3,5%), de `config/cambio.json` ou do `data/cambio.json` de quem quiser outros valores. A linha "Câmbio" embaixo do total mostra a conta.
- **Mais barato** - na tela inicial, "Ver destinos" lista os 12 destinos com a passagem mais barata saindo de São Paulo, daqui a dois meses e por duas semanas, para quando o país ainda não está decidido.

### Corrigido

- `uv run pytest` não achava o pytest: ele passa a ser do grupo `dev` (`[dependency-groups]`), que o uv instala sozinho.
- Chamada a servidor MCP que falha tenta de novo até 3 vezes: o Skiplagged devolve erro interno na mesma busca que funciona segundos depois.

## [0.28.4] - 2026-12-07

### Corrigido

- **Estado do Acre confundido com medida** - a 0.28.3 tratava "acre" como unidade de área, e todo texto ou resumo que citava o Acre era recusado ou virava enciclopédia. Agora só contam "27-acre" e "300 acres".
- **Resumo que repetia a área** - as frases com área ou população saem do texto antes de ir ao modelo, que assim não tem o que repetir. Fica o texto inteiro quando o resto seria curto demais.

## [0.28.3] - 2026-12-07

### Corrigido

- **Área por extenso escapava do detector de enciclopédia** - textos em inglês que escrevem "11-hectare", "27-acre" ou "square kilometres" não ganhavam o resumo para viajante e chegavam ao card com a medida. O resumo também passa a ser recusado quando cita acres ou quilômetros quadrados.

## [0.28.2] - 2026-12-07

### Corrigido

- **Detector de texto enciclopédico quebrado desde a 0.27.0** - a expressão que reconhece verbete (população, km², censo) foi gravada com os acentos e o símbolo corrompidos, e quase nenhum texto ganhava o resumo para viajante. Agora reconhece também "km2" e "surface area", comuns nos textos em inglês. Os resumos dos textos que passam a ser reconhecidos são refeitos na próxima rodada da fila.

## [0.28.1] - 2026-12-07

### Corrigido

- **Resumos do Brasil recusados por causa de uma frase** - o modelo insiste em citar a área ("abrange cerca de 12.400 hectares") mesmo instruído a deixar de fora, e a 0.28.0 recusava o resumo inteiro: no Brasil, 21 de 27 falharam na primeira rodada. Agora sai só a frase com área ou população, e o resumo vale se o resto tiver tamanho de resumo.

## [0.28.0] - 2026-12-07

### Adicionado

- **Templos com omikuji clássico primeiro** - no ranking de "templo ou santuário", os lugares de `omikuji_classico` (lista curada no `config/paises.json`, com a fonte) ganham um bônus e o selo "Omikuji". O Senso-ji passa a vir antes do Santuário Yasukuni, mais famoso na Wikipedia. O Santuário Meiji fica de fora da lista: o omikuji dele traz poemas, sem sorte nem azar.
- **Lugares de importações antigas atualizados** - lugar do Wikidata que saiu do corte por classe, ou veio de um tema, continua no banco e agora também ganha cidade e prefeitura pela cadeia P131 a cada importação. No Japão eram 8 (Castelo Hirado, Monte Zaō, Museu de Arte Chichu e outros). Nada é apagado.

### Corrigido

- **Resumo que ainda falava de área ou população** - resumo com km², hectares, habitantes ou população é descartado e pedido de novo na hora; os 19 guardados assim entram de novo na fila.
- **Texto que sempre falhava gastava cota** - depois de 3 falhas para a mesma versão do original (esquema 19, `traducao_falha`), o texto sai da fila e o card mostra o original. Bairro fora de tema também sai da fila: ele não vira card.
- O Quando ir mostrava "mínima média de -0 °C".

## [0.27.1] - 2026-12-06

### Corrigido

- **Mercado Nishiki e Ameyoko sumiam** - no Wikidata, rua comercial (shōtengai) é subclasse de bairro, e bairro vinha antes de mercado na lista de classes: os dois viravam bairro, que não é card. Mercado, ruela de comida e rua comercial passam a vir antes de bairro.

## [0.27.0] - 2026-12-06

### Adicionado

- **Mais lugares de comida** - o catálogo passa a pegar mercado de comida, de peixe e da manhã (a classe de mercado como lugar, `Q132510`, além da do conceito), museu de comida e bebida (cerveja, lámen instantâneo, saquê), ruela de bares (yokochō) e rua comercial (shōtengai). Comida tem mínimo próprio de artigos na Wikipedia (`minimo_sitelinks_por_categoria`, 3 no Japão e 2 no Brasil), numa consulta à parte só com as classes dela: mercado e museu de comida raramente têm artigo em muitas línguas. No Japão, a gastronomia do Wikidata vai de 3 para 19 lugares (Nishiki, Kuromon, mercado da manhã de Hakodate, museus da Cup Noodles e da cerveja Sapporo). A Bolsa de Arroz de Dojima saiu: bolsa não é mercado de comida (`Q179076` em `EXCLUIDAS`).
- **Resumo para viajante no lugar do texto de enciclopédia** - descrição da Wikipedia que fala de população, área, decreto ou subprefeitura (79 hoje, a maioria no Brasil) vira um resumo de 2 a 4 frases sobre o que é o lugar e o que dá para fazer, como já acontecia com o Wikivoyage, inclusive quando o texto já está em português. A tradução literal de antes continua no card até o resumo chegar.
- **Volta pela última base** - com mais de uma base em cidades de aeroportos diferentes, as passagens comparam também a ida até a primeira e a volta saindo da última, somando duas passagens só de ida (a Kiwi não busca ida e volta por cidades diferentes). Essas opções aparecem com o selo "Volta por Osaka" e dois links. Escolhida uma delas, o trem de volta até a primeira base sai do custo.
- **Clima de cada base no Quando ir** - calor forte, frio e mês chuvoso valem em qualquer base da viagem, e o aviso diz onde ("Frio em Sapporo: mínima média de -4 °C."). Antes, só a primeira base contava.
- **Processo morto no log** - o servidor guarda `data/rodando.txt` enquanto roda e escreve "HERMES encerrado" ao sair. Se o processo foi morto, sem chance de escrever nada, a próxima execução registra o aviso.

### Corrigido

- O log segue o componente `log` v1 da GAIA, com a marca na primeira linha.
- A tela de passagens dizia que o aviso de preço ia para o Discord; ele vai para a GAIA, que decide onde mostrar.

## [0.26.0] - 2026-12-06

### Adicionado

- **Cidade e prefeitura pelo Wikidata** - a cidade de cada atração passa a sair da cadeia "localizado em" (`P131`) do Wikidata, e só cai na cidade importada mais próxima quando a cadeia não passa por nenhuma. Na importação do Japão, 55 atrações mudam de cidade (o Parque Kasai Rinkai e o Museu Metropolitano de Tóquio estavam em Urayasu, a Yumemai Bridge em Amagasaki). Atração longe das cidades importadas (parque nacional, montanha) ganha a prefeitura direto da cadeia. Esquema 18: `atracao.regiao`.
- **Lugar fechado e complexo fora dos cards** - na importação e depois da pesquisa por tema, o HERMES confere no Wikidata a data de fechamento (`P3999`) e as partes (`P527`) de cada atração, e as tags do OpenStreetMap (`disused:`, `was:`, `end_date`). Sai dos cards quem fechou (J-World Tokyo, Expoland, Yokohama Dreamland) e o complexo cujas partes do mesmo tipo já aparecem (Tokyo Disney Resort, ao lado da Disneyland e da DisneySea). Lugar tombado (`P1435`) não conta como fechado: a mina de Iwami Ginzan fechou em 1923 e é patrimônio mundial. Nada é apagado: a atração fica no banco com `atracao.oculto`. O J-World saiu da lista manual `ignorar`.
- **Prazos na Caixa de Avisos da GAIA** - `POST /api/vigia` passa a devolver também os avisos de prazo da lista "Antes de ir", com o `tipo` de cada aviso, para a GAIA (0.154.0) dar o título certo.

### Corrigido

- **Hotel escolhido que saiu da lista** - quando as datas mudam, o hotel escolhido usa o preço das datas novas se ainda estiver entre as opções; se não estiver, aparece no topo do bloco com o aviso "Preço de 01/03 a 05/03; as datas mudaram." O hotel guardado passa a levar as datas.
- O log deixa de ter uma linha por chamada à Kiwi e ao Trivago (`httpx2`, cliente do pacote `mcp`).
- O teste do trem nas origens dependia do `data/origens.json` local, que fica fora do git, e falhava numa worktree nova.
- Lint do frontend sem avisos (`Etapas.tsx` exportava constantes junto do componente).

## [0.25.0] - 2026-12-05

### Alterado

- **Origens das passagens fora do git** - o custo de casa até cada aeroporto (`origens.json`) sai do repositório e passa a ficar em `data/origens.json`, junto do banco, para o repositório poder ser aberto sem dizer onde o usuário mora. Sem esse arquivo, vale `config/origens.exemplo.json` (Confins e Guarulhos, valores de exemplo). Os destinos que nascem num banco novo saem de Confins e Guarulhos; num banco que já existe, as origens de cada destino continuam as mesmas.
- Textos da tela, comentários, testes e entradas antigas deste arquivo deixam de citar a cidade do usuário.

## [0.24.0] - 2026-11-27

### Adicionado

- **Trem até BH nas passagens** - o trajeto de casa até Confins e a Pampulha passa a considerar o trem, além do ônibus. Como ele sai uma vez por dia em cada sentido, só vale para voo de ida de madrugada e voo de volta que chega à noite ou de madrugada; o trecho que combina com o trem usa o preço dele, e o outro segue de ônibus. A busca agora compara todos os voos que a Kiwi devolve pelo custo total, não só o mais barato, porque um voo de madrugada um pouco mais caro pode sair mais barato com o trem. O aviso diz qual trajeto entrou na conta ("trem até BH e ônibus até Confins na ida, ônibus na outra").

## [0.23.1] - 2026-11-14

### Corrigido

- Um `print` com vários valores chegava ao log em pedaços e virava várias linhas; agora sai numa linha só. Cópia da versão atual do modelo `registro.py` da CLIO (0.20.1), com o teste.

## [0.23.0] - 2026-11-14

### Alterado

- **Log no padrão do ecossistema** - o log sai do repositório (`logs/hermes.log`) e passa a ficar em `%LOCALAPPDATA%\Ecossistema\HERMES\Logs\AAAA-MM-DD.log`, um arquivo por dia, 30 dias guardados, com limpeza ao iniciar. Linha no formato `AAAA-MM-DD hh:mm:ss,mmm NÍVEL módulo: mensagem`. O novo `hermes/registro.py` é a cópia do modelo da CLIO: o servidor (`hermes.main`) e a janela (`hermes.janela`) chamam `registro.configurar("HERMES")`, e `print`, stderr e exceções não tratadas (inclusive de threads) vão para o log. Substitui o duplicador de saída do `main.py`. O uvicorn usa o mesmo log (`log_config=None`), sem uma linha por requisição.
- A vigia e os destinos registram as falhas que antes eram engolidas em silêncio (Kiwi fora do ar numa origem, viagem não conferida) e uma linha por passada diária com o número de avisos novos.
- Quando o servidor não responde, a janela mostra onde fica o log.
- `logs/` saiu do `.gitignore`: a pasta não existe mais no repositório.

## [0.22.1] - 2026-11-14

### Alterado

- **Aeroporto perto de casa sem custo de trajeto** - pedido do usuário: o aeroporto da cidade dele passa a ter R$ 0 no arquivo de origens. Os nomes das origens dizem a cidade ("BH (Confins)", "SP (Guarulhos)"). A Pampulha, o outro aeroporto de BH, não entrou nas origens: a Kiwi não achou nenhum voo saindo de lá para São Paulo, Curitiba ou Tóquio (2026-11-14), porque quase todos os voos comerciais de BH saem de Confins.

## [0.22.0] - 2026-11-14

### Alterado

- **Destinos vigiados pelo custo total, com o ônibus até o aeroporto** - pedido do usuário (ir de ônibus até Confins e Guarulhos). A vigia passa a buscar cada origem separada e soma à passagem a ida e volta de casa até o aeroporto, do arquivo de origens (estimativas: ônibus até Confins R$ 320, cerca de 5h30 por trecho; ônibus até Guarulhos R$ 620, cerca de 15h; fontes no próprio arquivo). Vale o menor total, que também é o que conta para o recorde e para o aviso; o aviso mostra a conta ("passagem R$ 739 + ônibus até BH e ônibus até Confins R$ 320"). Com os preços reais de hoje: Japão sai por Guarulhos (R$ 7.739 + R$ 620), São Paulo por Confins (R$ 341 + R$ 320) e Curitiba por Confins (R$ 739 + R$ 320 = R$ 1.059), que antes aparecia por Guarulhos (R$ 451 de passagem, R$ 1.071 com o ônibus). Esquema 17: `preco_alvo` ganha `terra` e `total`. A tela inicial mostra o total, o aeroporto de saída e a conta no hover.

## [0.21.0] - 2026-11-14

### Adicionado

- **Passagens vigiadas sem data** (`hermes/destinos.py`, tabelas `alvo_preco` e `preco_alvo`, esquema 16) - pedido do usuário ("pode checar preço das viagens p japao, sp e curitiba, e me informar sempre q tiver um menor preço menor q o menor preço registrado" e "vai acompanhando de 1 a 6 meses p frente"), saindo dos aeroportos de BH, de SP e do mais perto de casa. Três destinos nascem prontos: Japão (TYO, 6 a 12 noites), São Paulo (SAO, 2 a 5 noites) e Curitiba (CWB, 2 a 5 noites). Uma vez por dia, a vigia faz uma busca só por destino na Kiwi, com todas as origens e a janela inteira de partida (30 a 180 dias à frente, `departureDateTo` e `nights_in_dst_from/to`), guarda o menor preço do dia e avisa quando ele fica abaixo de todos os dias anteriores. O aviso diz de onde sai, as datas, se é direto e o preço anterior, e vai para o Discord pela GAIA como o das viagens com data. A tela inicial ganhou a seção "Passagens", com o menor preço do dia (link para a Kiwi), as datas, o menor já visto e um interruptor por destino. Primeira busca real: Japão R$ 7.739 (Guarulhos, 19/01 a 29/01), São Paulo R$ 341 (Confins, 14/01 a 16/01), Curitiba R$ 451 (Guarulhos, 18/02 a 23/02).

### Alterado

- `aviso.viagem_id` passa a aceitar nulo, e `aviso` ganha `alvo_id` (a migração refaz a tabela, mantendo os avisos). As rotas `GET /api/avisos` e `POST /api/vigia` trazem também os avisos de destino vigiado, com o nome do destino no lugar da viagem.

## [0.20.1] - 2026-11-14

### Corrigido

- **Chaves do Groq depois da mudança de pasta da GAIA** - a GAIA saiu de `Project G.A.I.A/assistant` para `Project-GAIA` (2026-11-14), e o HERMES procurava o `.env` dela só no caminho antigo: no próximo reinício ficaria sem as contas extras do Groq (tradução, pesquisa por tema, datas dos eventos, horários). Agora o padrão é `Project-GAIA` ao lado do HERMES, com a pasta antiga como reserva se só ela existir (`llm.pasta_gaia`); `PROJETO_GAIA_DIR` continua mandando.

## [0.20.0] - 2026-11-14

### Alterado

- **Passagem no menor preço já visto, também no Discord** - pedido do usuário ("Essas info de passagem com preço baixo q hermes manda, é interessante mandar no discord tbm, mas so qnd o preço é o menor ja registrado pelo nosso app a partir da data atual"). O aviso de passagem sai quando o menor preço do dia fica abaixo de todos os dias anteriores registrados pelo HERMES para as mesmas datas (antes: 5% abaixo do menor). A GAIA chama `POST /api/vigia` uma vez por dia (roda a passada do dia, se ainda não rodou, e devolve os avisos de preço ainda não enviados), manda cada um para o Discord e marca com `POST /api/avisos/{id}/discord` (coluna `aviso.discord_em`, esquema 15). Os prazos de "Antes de ir" continuam só na tela. O webhook próprio (`HERMES_DISCORD_WEBHOOK`) saiu: o Discord passa só pela GAIA.

## [0.19.0] - 2026-11-14

### Adicionado

- **Janela própria do HERMES** (`python -m hermes.janela`, `uv run hermes-janela`), pelo padrão de janelas do ecossistema (2026-11-14: página de satélite abre em janela própria do Windows, nunca no navegador nem dentro da GAIA). WebView2 via `pywebview`, igual ao CLIO e à ARTEMIS: tela "Abrindo o HERMES..." até a API responder, fundo `#0d0d0f`, dados da janela em `data/janela`, `AppUserModelID` próprio e uma janela só (abrir de novo traz a aberta para a frente). Se o servidor não estiver de pé, a janela o sobe sem console. Fechar a janela não para o servidor, porque a vigia diária de preço e prazos continua trabalhando. Links para outros sites (Kiwi, Trivago, Google Maps, fontes) abrem no navegador. A GAIA passa a abrir esta janela em "✈️ Viagens", no lugar do `QWebEngineView` dela. O `iniciar_hermes.bat` também abre a janela.

### Alterado

- A página do roteiro em "Levar no celular" passa a ser baixada, como o calendário e o mapa, em vez de abrir numa aba.

## [0.18.0] - 2026-11-09

Pedido do usuário, depois de seis sugestões de melhoria: "todos os 6 sao validos, aplique todos".

### Adicionado

- **Mais de uma base na mesma viagem** - em "Destino", "+ Outra cidade na mesma viagem" inclui outra base, com o raio e os dias dela (tabela `viagem_base`; "Dias" vira o total e a primeira base fica com o resto). O deck passa a mostrar os lugares de todas as bases, cada lugar pertence à base que o atende, e o roteiro divide os dias entre elas, na ordem; o primeiro dia de cada base seguinte é o do deslocamento ("Tóquio → Osaka"), com menos horas. A hospedagem busca um hotel por base, com as datas de cada uma, e o custo ganha "Entre as cidades" (estimativa por quilômetro, `custos.entre_bases_km`). O "Quando ir" considera todas as bases para dizer se um evento fica fora da região e para as temporadas regionais.
- **Eventos no dia exato** - cada dia do roteiro tem data e dia da semana. Evento com data oficial entra no dia em que acontece (📌), de preferência no fim de semana quando dura vários dias; evento fora das datas da viagem sai do roteiro e, se passa a até 10 dias delas, vira aviso. Sem chegada definida, o roteiro usa uma chegada sugerida (a véspera do primeiro evento do mês, ou o dia 10) e a chegada pode ser marcada no próprio roteiro. A data de chegada passa a mandar no mês e no ano da viagem; trocar o mês desmarca uma chegada de outro mês.
- **Horários de funcionamento** (`hermes/pratico.py`, tabela `pratico`) - pesquisa na web por IA, em lotes de 5 lugares curtidos, com a fonte: dias da semana em que fecha, dias em que funciona (quando são só alguns), horário e se precisa de reserva. O roteiro não coloca um lugar no dia em que ele fecha, só coloca nos dias certos o que funciona em alguns (os encontros do Daikoku, de sexta e sábado, em `melhores_dias`) e não põe no bloco da noite o que fecha antes das 21h. Com os dados reais: o Zoológico de Ueno saiu da segunda, o Castelo Edo (fecha às segundas e sextas) ficou no domingo e o Tokyo Game Show foi para o sábado.
- **Etapa 6, "Antes de ir"** (`hermes/antes.py`) - lista do que resolver antes da viagem, com a data de cada item e uma caixa para marcar como resolvido: as reservas e ingressos dos lugares do roteiro (a partir de quando reservar: o dia da visita menos a antecedência pesquisada) e os itens do país (`antes_de_ir` em `config/paises.json`: passaporte, passagem, hospedagem, seguro, internet, cartão de transporte).
- **Alerta de preço da passagem** (`hermes/vigia.py`) - uma vez por dia, o HERMES consulta a passagem das datas de cada viagem futura, guarda o menor preço do dia (`preco_voo`) e cria um aviso quando ele fica pelo menos 5% abaixo do menor já visto. A mesma passada avisa quando a data de um item de "Antes de ir" chega. Os avisos aparecem na tela inicial e nas etapas 5 e 6, com "Ok" para dispensar; com `HERMES_DISCORD_WEBHOOK` no `.env`, vão também para o Discord. O interruptor "Avisar quando o preço cair" fica na etapa 5, ligado por padrão.
- **Roteiro para o celular** (`hermes/exportar.py`) - no fim do roteiro, "Levar no celular": a página do roteiro (HTML sem scripts, para salvar ou imprimir em PDF), o calendário (.ics, um compromisso por dia) e o mapa (.kml, um ponto por lugar, em pastas por dia, para o Google My Maps). A tela mostra o endereço do HERMES na rede local para baixar pelo celular.

### Alterado

- Esquema 14: `viagem.alerta_preco` e as tabelas `viagem_base`, `pratico`, `antes_feito`, `preco_voo` e `aviso`.

## [0.17.0] - 2026-11-07

### Adicionado

- **Modo "Sou da noite" no roteiro (2026-11-07)** - pedido do usuário ("eu sou da noite, posso dormir pouco. Gostaria de aproveitar a noite em tokyo. E não vi o distrito da luz vermelha no roteiro"). Um interruptor no topo do roteiro dá a cada dia, menos o da partida, um bloco de 4 horas à noite com os lugares da noite, puxados a partir de onde o dia termina. Lugar da noite: tema de vida noturna, torre ou arranha-céu (a vista à noite), nome de bar, izakaya, karaokê, yokocho ou club, ou um dos lugares da noite do país (`lugares_noturnos`: no Japão, Kabukichō, Golden Gai, Omoide Yokocho, Roppongi, Yoshiwara, Shibuya, Daikoku e outros). Ligar o modo marca o interesse "vida noturna" e começa a pesquisa de bares e ruas da noite que faltam. O roteiro também lista os lugares da noite que foram descartados na região, com "Trazer de volta". Com os dados reais: Kabukichō (o distrito da luz vermelha de Shinjuku, que já estava de dia no dia 4) foi para a noite do dia 1; o Golden Gai e o Omoide Yokocho, descartados, aparecem para trazer de volta. Coluna `viagem.noturno` (esquema 13), rota `PUT /api/viagens/{id}/noturno`.
- **Interesse "Carros e cultura JDM" (2026-11-07)** - pedido do usuário ("eu tbm gostaria de ir nos eventos p ver carros customizados, como desafio em tokyo"). No grupo Cultura pop: pontos de encontro de carros customizados (como o Daikoku PA, que entra na noite), pistas de drift, museus e showrooms, lojas de peças e estradas de montanha famosas; eventos como o Tokyo Auto Salon, o Japan Mobility Show e os de drift.

### Corrigido

- **Lugar do dia inteiro no dia da chegada** - o dia começava pelo lugar mais importante que sobrou mesmo que ele não coubesse: o Tokyo Disney Resort (9 horas) caía no dia da chegada (4 horas). Agora o dia começa pelo mais importante que cabe nele.

## [0.16.0] - 2026-11-07

### Adicionado

- **Planos por evento no "Quando ir" (2026-11-07)** - pedido do usuário ("em vez de ter q escolher qual evento prefiro, acho q devia ter uma opcao no 'Melhores meses a partir de Tóquio', p propor varios planos, pegano cd um dos eventos q escolhemos"). O topo de "Quando ir" ganhou o alternador **Planos por evento | Melhores meses**, começando nos planos. Cada plano é uma viagem com os dias da viagem montada em volta de um evento curtido (e de cada edição dele: o Comiket rende um plano em agosto e outro em dezembro), com os outros eventos curtidos que cabem na mesma janela (com datas, os que começam a menos dias que a viagem um do outro; sem datas, os do mesmo mês), a chegada sugerida (a véspera do primeiro evento), a nota do mês e as etiquetas do que ajuda, atrapalha ou pega parte do mês. Plano contido em outro maior no mesmo mês some. "Escolher este plano" grava o mês e a data de chegada; o roteiro e a hospedagem passam a usar os dois. Com os dados reais: julho (Fuji Rock + Hanabi Taikai, +6), dezembro com o Comiket (+5), dezembro com o Chichibu (+5, separado: quase 4 semanas depois), novembro (World Cosplay Summit, +4), março (AnimeJapan, +2), setembro (Tokyo Game Show, +2) e agosto (Comiket de verão, +1).

### Alterado

- **Tipos como subcategorias na revisão (2026-11-07)** - pedido do usuário ("ter os tipos abaixo um do outro ta horrivel. Deveria ser uma subcategoria, p ficar facil de pular entre tipos"). A aba Tipos mostra uma fileira de subcategorias (com ✓, ? ou ✕ conforme a resposta) e só o tipo escolhido embaixo.
- `PUT /api/viagens/{id}/datas` só altera os campos enviados: escolher um plano manda só a chegada e não apaga a cidade de saída.

## [0.15.0] - 2026-11-04

### Adicionado

- **Etapa 5: hospedagem, passagem e custo (2026-11-04)** - pedido do usuário ("ja lança as proximas etapas tbm de uma vez"). A última etapa deixou de ser "em breve":
  - **Quando e de onde:** data de chegada (sugestão: a véspera do primeiro evento do roteiro, ou o dia 10 do mês da viagem) e cidade de saída (padrão: São Paulo). As noites saem dos dias da viagem.
  - **Hotéis (Trivago):** até 8 opções perto do centro dos lugares dos dias na cidade, com foto, estrelas, nota e número de avaliações, distância, preço por noite e total da oferta mais barata, anunciante, cancelamento grátis e café incluso, link da oferta e "Escolher". Nota alta com muitas avaliações vem antes; o preço desempata.
  - **Passagens (Kiwi):** as 5 mais baratas de ida e volta (no Japão, saindo um dia antes da chegada), com companhias, duração, escalas, rota e link de reserva, e "Escolher".
  - **Custo da viagem por pessoa:** faixa total e por parte (passagem, hospedagem, comida, transporte local, ingressos do roteiro). Com hotel e passagem escolhidos, usa o preço deles; sem escolha, vai da opção mais barata à mais cara. Comida, transporte e ingressos são estimativas do país (`custos` em `config/paises.json`, na moeda local), convertidas para reais pelo câmbio do Banco Central Europeu (Frankfurter).
  - Com os dados reais (20 a 26/07/2027, saindo de São Paulo): passagens de R$ 12.050 a R$ 12.471, hotéis de R$ 417 a R$ 1.151 por noite perto de Akihabara e Kanda, total de R$ 15.900 a R$ 19.200 por pessoa.
  - Cache das cotações por 12 horas (tabela `cotacao`); colunas `viagem.inicio`, `origem`, `hospedagem` e `voo` (esquema 12). Rotas `GET /api/viagens/{id}/hospedagem`, `PUT /api/viagens/{id}/datas` e `PUT /api/viagens/{id}/escolha`. Dependência nova: `mcp` (cliente dos servidores MCP).

## [0.14.0] - 2026-11-04

### Adicionado

- **Etapa 4: roteiro dia a dia (2026-11-04)** - pedido do usuário ("ja lança as proximas etapas tbm de uma vez"). A etapa "Roteiro" deixou de ser "em breve": divide os dias da viagem entre os lugares curtidos (com o escolhido de cada tipo) e os eventos curtidos que caem no mês da viagem, com as datas da edição.
  - Cada lugar tem uma duração pelo tipo (parque temático, o dia inteiro; museu, 2h30; loja ou café, 1h) e o dia tem 9 horas (4 no dia da chegada e no da partida), com o deslocamento entre os lugares descontado.
  - Lugares a mais de 50 km da base viram **bate-volta**, agrupados com os vizinhos; no máximo um terço dos dias, pelos mais importantes (imperdíveis e eventos primeiro).
  - Os outros dias puxam os lugares mais perto uns dos outros a partir do mais importante que sobrou; o que não cabe vai para "Não coube", do mais ao menos importante.
  - Cada dia mostra as horas usadas, uma barra de ocupação e um link "Ver a rota do dia no mapa" (Google Maps). "Mover para" trava um lugar num dia (🔒) ou tira do roteiro; "Deixar o HERMES decidir" desfaz.
  - Avisos de lugar com restrição no mês (a subida do Monte Fuji fora de julho a setembro).
  - Com os dados reais (7 dias em julho, 41 curtidos): bate-voltas para o Fuji Rock e o Monte Fuji, um dia de Akihabara com Mandarake e maid cafés, um de Shinjuku e Kabukichō; 17 lugares não couberam.
- **Escolher o mês** - cada mês de "Quando ir" ganhou "Escolher este mês"; o roteiro usa o mês escolhido (sem escolha, o primeiro recomendado). Rotas novas `PUT /api/viagens/{id}/mes`, `GET /api/viagens/{id}/roteiro` e `PUT /api/viagens/{id}/roteiro/{chave}`; tabela `roteiro_ajuste` e coluna `viagem.mes` (esquema 11).

## [0.13.0] - 2026-11-04

### Corrigido

- **Datas reais dos eventos, pesquisadas na web (2026-11-04)** - pedido do usuário depois de comparar com uma análise do GPT ("faça a correção"). O mês de cada evento vinha da memória da IA e errava: o World Cosplay Summit aparecia em abril (era no verão e, a partir de 2027, passou para novembro) e a AnimeJapan 2027 saiu de Tóquio para Osaka. Agora, ao abrir "Quando ir", o HERMES pesquisa na web (ferramenta de busca do gpt-oss no Groq) a edição do ano da viagem de cada evento curtido ou marcado como talvez: início, fim, local, cidade, se a organização já confirmou e a URL da fonte. Só entra resposta com data válida naquele ano e com URL; eventos com duas edições no ano (Comiket, agosto e dezembro) guardam as duas; nome que é um tipo de evento ("Hanabi Taikai", festival de fogos) fica com o mês tradicional. Com os dados reais, para 2027: AnimeJapan 27 e 28/03 em Osaka, Fuji Rock 23 a 25/07, Comiket 14 e 15/08 e fim de dezembro, Tokyo Game Show 16 a 20/09, World Cosplay Summit 12 a 14/11 em Nagoya. Tabela nova `evento_edicao` (esquema 10), refeita a cada 14 dias.
- **Tufões de julho a outubro** - a temporada no Japão passou a marcar julho e outubro como "parte do mês" (pela Agência Meteorológica do Japão), além de agosto e setembro.

### Adicionado

- **Ano da viagem** - campo "Ano" ao criar e ao editar o destino (padrão: o ano que vem). Define de qual edição o HERMES busca as datas; aparece na barra do destino.
- **Seus eventos e imperdíveis** - "Quando ir" ganhou a lista dos eventos curtidos com as datas da edição, o local e o link da fonte ("data confirmada" ou "data estimada"), e uma estrela para marcar o evento como **imperdível**: ele passa a valer 8 pontos no mês (curtido vale 3). Imperdíveis em meses diferentes viram o primeiro conflito da lista.
- **Evento fora do raio** - edição longe do destino vira conflito ("AnimeJapan (27/03 a 28/03) é em INTEX Osaka, a 396 km de Tóquio: fora do raio de 300 km da viagem") e pesa como "talvez", a menos que seja imperdível.
- **Mais eventos otaku** - a pesquisa de eventos pede também feiras de figures e garage kits (Wonder Festival), eventos de editoras e franquias (Jump Festa), comic cons e festivais de cosplay de rua (Ikebukuro Halloween), com limite maior; as pesquisas de eventos são refeitas uma vez.

## [0.12.0] - 2026-11-04

### Alterado

- **Viagem em etapas, como num checkout (2026-11-04)** - pedido do usuário ("Eu nem tinha reparado que tinha Tipos e Quando ir no final do Pronto... deveria ter as etapas igual qnd vc ta fazendo uma compra"). Uma barra de etapas no topo de cada tela da viagem: **1 Descobrir** (o deck), **2 Revisar** (a seleção), **3 Quando ir**, **4 Roteiro** e **5 Hospedagem e custo** (as duas últimas apagadas, com "em breve"). A etapa atual fica dourada, as feitas ganham ✓ e a linha entre elas fica dourada; clicar numa etapa pronta leva até ela. "Quando ir" deixou de ser aba da seleção e virou tela própria. O botão "Pronto" do deck virou "Revisar →", e Revisar e Quando ir têm uma barra fixa embaixo com "← etapa anterior" e "Próximo: etapa seguinte →". "Voltar" virou "Início".
- **Abas da revisão com contagem (2026-11-04)** - pedido do usuário ("poderia informar o numero em cd aba, da qnt de coisa nela. E se n tiver nd, nem listar"). Cada aba mostra quantos itens tem (Curtidas 35, Tipos 19), as vazias somem e a revisão abre na primeira que tem algo. A contagem acompanha quando um lugar troca de reação ou volta ao deck.
- **Ranking de cada tipo com foto, fama e resumo (2026-11-04)** - pedido do usuário ("esses locais do tipo não tem info nenhuma, tipo estrelas, p saber qual melhor"). Cada opção do ranking ganhou miniatura, as estrelas de **fama** (1 a 5, do menos ao mais conhecido do tipo na região, pelos artigos da Wikipedia em escala log; passar o mouse explica que não é nota de visitante) e duas linhas do resumo. A API devolve `fama_estrelas` em cada item do ranking.

## [0.11.0] - 2026-11-04

### Adicionado

- **Viagens pelo Brasil (2026-11-04)** - pedido do usuário ("adiciona opção de viagens pelo brasil. Por enquanto tenho intenção de ir para SP, Curitiba e Noronha"). O Brasil entrou em `config/paises.json`: 302 cidades (municípios com 100 mil habitantes ou mais, por estado) e, numa importação de teste, 829 lugares. Como os lugares brasileiros têm menos artigos na Wikipedia que os japoneses, o mínimo é de 3 artigos (no Japão, 6) e o limite é de 80 por classe. A partir de cada destino, num raio de 80 km: São Paulo com 125 lugares, Curitiba com 21.
- **Destino fora da lista de cidades** - `cidades_extras` no país inclui como destino um lugar que não é município grande, pelo QID do Wikidata. Fernando de Noronha (arquipélago, sem população no Wikidata) entra assim.
- **Pesquisa dos principais de cada destino** - a pesquisa por IA dos principais pontos era só do país inteiro e deixava de fora destinos pequenos: Noronha tinha 2 lugares. Agora cada destino de viagem ganha a própria pesquisa ("destino:<cidade>" em `pesquisa_tema`), que roda em segundo plano ao abrir o deck. Em Noronha ela achou 12, entre eles a Praia do Sancho, a Praia do Leão, a Baía do Sueste, a Praia da Conceição e o Mirante do Boldró.
- **Temporadas do Brasil e temporadas regionais** - Carnaval, alta temporada de verão e férias de julho (mais caros e cheios), verão chuvoso em São Paulo e Curitiba, inverno de Curitiba e mar calmo em Noronha (agosto a janeiro), além da água boa para mergulho em Noronha para quem marcou o interesse. Temporada com `cidades` só vale para viagem com um desses destinos: o inverno de Curitiba não aparece numa viagem a Noronha.

## [0.10.0] - 2026-11-04

### Adicionado

- **Calendário do ano na aba "Quando ir" (2026-11-04)** - pedido do usuário ("podia ter um calendario a respeito de clima, meses q chove, neva, tem os tufoes"). Uma tabela de 12 meses logo abaixo dos melhores meses: temperatura mínima e máxima (cor do frio ao muito quente), chuva em mm (mais azul quanto mais chove), neve em cm (só aparece se nevar em algum mês), uma faixa por temporada (dourada quando ajuda, avermelhada quando atrapalha, clara quando pega só parte do mês) e a contagem dos seus eventos curtidos. Os meses recomendados ficam com o cabeçalho dourado; passar o mouse mostra os detalhes. No celular, a tabela rola de lado com a primeira coluna fixa. O clima agora traz a neve do mês (`snowfall_sum` do Open-Meteo, coluna `neve_cm`, esquema 9); o cache sem neve é refeito na primeira consulta. Em Tóquio: cerca de 6 cm em janeiro, 7 em fevereiro e 3 em março.
- **Interesse de mergulho (2026-11-04)** - pedido do usuário ("tava querendo tirar licença de mergulho, igual pessoal do anime gran blue"). Novo grupo "Esporte e aventura" (esportes, trilhas e natureza, mergulho). A pesquisa procura escolas com curso de certificação para turistas (PADI, SSI), de preferência com instrutor que fala inglês, e os pontos de mergulho conhecidos. Temporadas agora podem valer só para um interesse (`tema` em `temporadas`): no Japão, "água boa para mergulho" (península de Izu, de julho a outubro) soma 1 ponto nesses meses só para quem marcou mergulho.

## [0.9.0] - 2026-11-04

### Adicionado

- **Fase 2: quando ir, com os conflitos (2026-11-04)** - pedido do usuário ("tem q ser a fase 2, indicar os conflitos"). A seleção ganhou a aba "Quando ir", que avalia os 12 meses para a viagem e mostra os três melhores. Cada mês soma os eventos curtidos (+3) e marcados como talvez (+1) que acontecem nele, as temporadas do país (+1 ou -1) e o clima da cidade base (calor forte, frio ou mês chuvoso tiram 1 ponto). Os conflitos aparecem em destaque:
  - eventos curtidos em meses diferentes, com quantos cabem numa viagem só;
  - evento num mês ruim ("Comiket em agosto pega tufões e calor forte, e pode pegar Obon. Em dezembro também tem.");
  - lugar curtido que só funciona em certos meses (a subida do Monte Fuji, de julho ao começo de setembro).

  Clima: média de 2015 a 2024 do arquivo histórico do Open-Meteo (CC BY 4.0, sem chave), guardada na tabela nova `clima_mensal` (esquema 8). Temporadas do Japão em `config/paises.json` (`temporadas`, com fonte na JNTO): florada das cerejeiras, Golden Week, estação das chuvas, tufões, Obon, folhas de outono e ano-novo; as que pegam só parte do mês aparecem como "pode pegar" e não mudam a nota. Restrições de lugar em `restricoes`. Rota nova `GET /api/viagens/{id}/quando`. Com os dados reais da viagem, os recomendados saíram julho (Hanabi Taikai e Fuji Rock), dezembro (Comiket e Chichibu) e março (AnimeJapan).

### Corrigido

- O `frontend/dist/index.html` de uma compilação saiu cheio de bytes nulos e a página abria em branco; recompilado. Se a janela "Viagens" da GAIA continuar em branco, é o cache dela: fechar e abrir de novo.

## [0.8.0] - 2026-11-04

### Adicionado

- **12 interesses novos, em grupos (2026-11-04)** - pedido do usuário ("tem muito pouca categoria de interesse tbm"). Eram 4 (cultura otaku, anime e mangá, games, cosplay); agora são 16, em quatro grupos na tela de interesses:
  - **Cultura pop:** os quatro de antes e música e idols;
  - **Comida e noite:** gastronomia, cafés temáticos, vida noturna;
  - **Cultura, arte e história:** cultura tradicional, samurais e história, arte e design;
  - **Cidade e passeios:** tecnologia e robôs, moda e compras, mirantes e fotografia, esportes, trilhas e natureza.

  Cada interesse tem o próprio pedido de lugares ao LLM e uma categoria para o que só é achado no OpenStreetMap (antes tudo caía em "Anime, games e cultura pop"). Oito deles também pesquisam eventos anuais (festivais de música, de comida, tradicionais, históricos, de arte, feiras de tecnologia, torneios de sumô). Marcar a categoria "Anime, games e cultura pop" na pergunta inicial marca só os interesses do grupo Cultura pop. `GET /api/temas` devolve o grupo de cada tema.

## [0.7.4] - 2026-11-03

### Alterado

- **Cabeçalho do deck redesenhado (2026-11-03)** - pedido do usuário ("eu ainda achei bem feio esses botões. Voce não tem nada de estilo e posição p deixar profissional?"). O destino virou uma barra própria logo abaixo do título, no formato das barras de busca de apps de viagem: ícone de local, cidade em destaque, raio, dias e lugares em cinza e "Editar" à direita; a barra inteira abre o painel de destino e fica com borda dourada enquanto ele está aberto. "Interesses" saiu do cabeçalho e foi para a linha dos filtros, como botão secundário com ícone, ao lado da categoria e da busca. No celular, o número de lugares some do resumo e o botão de interesses fica só com o ícone.

## [0.7.3] - 2026-11-03

### Corrigido

- **Erros da pesquisa por tema fora do deck (2026-11-03)** - pedido do usuário ("Sim, filtrar"). A pesquisa de cosplay trouxe o incêndio de 2001 num prédio de Kabukichō como lugar; a confirmação no Wikidata agora descarta itens que são desastre, crime, acidente ou incêndio. Filtros mais largos foram testados e descartados: "acontecimento" tiraria os mercados e "data de fim" tiraria o Castelo de Osaka. Para o que o Wikidata não marca, `config/paises.json` ganhou `ignorar` (chave e motivo), aplicado em todos os cards: J-World Tokyo (fechou em 2019), Tokyo International Anime Fair (virou a AnimeJapan) e o incêndio.

### Alterado

- **Destino e Interesses viraram botões (2026-11-03)** - pedido do usuário ("eu não ia achar q esses textos fossem clicaveis"). No cabeçalho do deck, a linha do destino e o "Interesses" ganharam borda dourada arredondada e um lápis, em vez de texto solto.

## [0.7.2] - 2026-11-03

### Corrigido

- **Marcar a categoria "Anime, games e cultura pop" marca os interesses específicos** - o usuário marcou a categoria em todas as viagens, mas não os interesses do bloco de baixo (cultura otaku, anime e mangá, games, cosplay), e o HERMES nunca pesquisou lugares nem eventos desses temas ("todos os decks q fiz ja foram com todas as categorias selecionado. Msm trocando, n tem nd agr"). Agora, na pergunta inicial, marcar essa categoria já marca os quatro; dá para desmarcar um por um.

## [0.7.1] - 2026-11-03

### Alterado

- **Pergunta de templo e santuário mais curta** - pedido do usuário ("n acho q a pergunta dos santuarios devesse ter a parte dos papeis, polui demais"). Volta a ser "Quer visitar um templo ou santuário?"; o texto do omikuji saiu de `config/paises.json`. O mecanismo de texto por país (`perguntas`) continua disponível.

## [0.7.0] - 2026-11-03

### Adicionado

- **Eventos anuais no deck (2026-11-03)** - pedido do usuário ("eu nao vi os eventos tbm, so locais"). Para os principais pontos e para cada interesse, o LLM sugere festivais, feiras e convenções que se repetem todo ano, com os meses; cada um só entra se existir no Wikidata no país, com coordenada do evento, do local dele ou da cidade sugerida. Viram cards de categoria "Eventos e festivais" com a linha "Quando: maio (mês sugerido por IA, confira)". Na cópia do banco real entraram 13 eventos gerais, como o Kanda Matsuri e o Fuji Rock Festival. A pesquisa usa a chave `eventos:<tema>` em `pesquisa_tema` e roda junto com a pesquisa por tema.
- **Resumo de viajante pelo Wikivoyage (2026-11-03)** - pedido do usuário ("Essas descrições com, tem x pessoas, é indiferente p mim"). Quando o lugar tem artigo no Wikivoyage (47 dos 666 do Japão: montanhas, parques, lagos, bairros), o texto vem dele, com a introdução e as seções "o que ver", "o que fazer" e de temporada, e o LLM escreve um resumo de 2 a 4 frases só com o que o guia diz. O Monte Fuji agora diz que a escalada vai do começo de julho ao começo de setembro. Os créditos mostram "resumido por IA a partir do guia". Um resumo por pedido: em lote, o modelo às vezes pulava um texto e o lote inteiro se perdia.
- **Igreja como tipo próprio** - o Wikidata classifica igreja como templo, então catedrais apareciam no ranking de templos e santuários; agora têm a pergunta "Quer visitar uma igreja?".

### Alterado

- **Templo e santuário numa pergunta só (2026-11-03)** - pedido do usuário ("nem sei a diferença entre eles na real. Eu so queria entrar em um p pegar aquelas previsão de futuro"). No Japão a pergunta é "Quer visitar um templo ou santuário e tirar o omikuji, o papel da sorte dos animes?", com o ranking dos dois tipos juntos. O texto fica em `perguntas` de `config/paises.json`. A migração 7 junta as respostas antigas de templo e santuário, ficando com o "sim" e a escolha.
- **Perguntas por tipo antes dos lugares (2026-11-03)** - pedido do usuário ("essas perguntas tem de vir antes de começar a listar os daquela categorias"). O deck mostra primeiro todas as perguntas da região; lugares de tipo substituível, mesmo famosos (Senso-ji, Monte Fuji, Tokyo Skytree), não viram mais card próprio e entram só pelo ranking da pergunta. Acabou o limite de 20 imperdíveis por região. Lugar de tema de interesse continua com card próprio.
- **Bairro deixa de ser card (2026-11-03)** - pedido do usuário ("n é q eu quero visitar um bairro, iria nele se tivesse algo p fazer la"). O bairro aparece como "Em Akihabara" nos cards dos lugares a até 1 km dele; só vira card se for de um tema de interesse.

## [0.6.0] - 2026-11-03

### Adicionado

- **Excluir viagem (2026-11-03)** - pedido do usuário ("Tem q ser possivel excluir as viagens criadas"). Cada viagem da lista "Suas viagens" ganhou o botão "Excluir"; o primeiro clique troca o botão por "Excluir de vez" e "Cancelar", porque a exclusão não tem volta. Apaga a viagem e as reações, o histórico e as respostas por tipo dela (`DELETE /api/viagens/{id}`). O perfil de viagem (pesos por categoria) e os interesses continuam: são do usuário, não da viagem.

## [0.5.1] - 2026-11-03

### Alterado

- **Campo "Onde" virou "Destino" (2026-11-03)** - pergunta do usuário ("Pq o onde ainda tem a opção o pais todo?") e pedido seguinte ("Troca Onde por Destino"). "Onde" e "O país todo" pareciam a pergunta sobre para onde ir, quando o campo é a cidade de onde a viagem parte e o raio sai dela. Agora o campo se chama "Destino", a opção sem cidade virou "Não definido" (pedido: "e Ainda não sei por Não definido"), para quando o destino depende do preço da passagem e o deck usa o país todo, e a linha do deck diz "Destino: Tóquio, até 150 km" ou "Destino não definido". O ajuste tinha sido proposto antes e ficou de fora da 0.5.0.
- Documentação: servidores MCP de voo e hotel (Kiwi, Skiplagged, Trivago) testados em 2026-11-03 e registrados nos planos das Fases 2 e 4, Atlas Obscura e "destino mais barato" como pendências, e a decisão de que licença não bloqueia fonte num projeto de uso pessoal (`docs/FONTES_DE_DADOS.md`, `docs/TODO.md`, `docs/ARQUITETURA.md`).

## [0.5.0] - 2026-11-03

### Adicionado

- **Descoberta por interesses, imperdíveis e tipos (2026-11-03)** - pedido do usuário ("O ideal seria mostrar os locais por categoria, tipo, quer ir em aquario? Ai ele rankeia os melhores da regiao q estao na rota. Ele vai fazendo primeiro uma pesquisa doq tenho interesse, cultura otaku, cosplay, anime, jogo, os pontos turisticos principais do pais"). O deck deixou de mostrar centenas de lugares soltos:
  - **Tipo de cada lugar** (aquário, templo, castelo, onsen, torre...; `hermes/tipos.py`, esquema 5). Tipos *substituíveis* viram uma pergunta ("Quer visitar um aquário?") a cada três cards, com as três melhores opções da região. "Sim" curte o primeiro do ranking (fama 70% + proximidade da cidade base 30%); "Não" tira o tipo do deck. Bairros continuam como cards próprios.
  - **Imperdíveis**: viram card próprio os 20 lugares mais famosos da região e os da pesquisa "principais pontos turísticos". No Japão, a pesquisa trouxe o que a importação não alcançava (Palácio Imperial, cruzamento de Shibuya, Odaiba, Ginza, Castelo Edo), porque distritos oficiais entram no Wikidata como município.
  - **Temas de interesse**: cultura otaku, anime e mangá, games e cosplay, escolhidos na pergunta inicial ou no link "Interesses" do deck. O LLM sugere candidatos, cada um é conferido no Wikidata (país, coordenada, fica o resultado mais citado e com pelo menos 3 artigos) e, se não estiver lá, no OpenStreetMap (Nominatim, no máximo 1 consulta por segundo). Lugar achado só no OpenStreetMap entra sem foto e com a frase do LLM marcada como "gerada por IA, sem fonte aberta". Lugares dos seus temas sempre viram card e sobem no deck. Na cópia do banco real: 57 principais, 26 otaku, 13 anime, 20 games (Nintendo Museum, Pokémon Centers, Club SEGA, Super Potato) e 15 cosplay.
  - A pesquisa roda em segundo plano ao abrir o deck (só o que falta) e ao salvar os interesses, com aviso na tela; ao terminar, o deck recarrega.
  - **Aba "Tipos" na seleção**: a resposta de cada pergunta (dá para trocar) e o ranking dos lugares do tipo, com "Escolher" para trocar ou somar opções.
  - Esquema 6: tabelas `interesse_tema`, `atracao_tema`, `pesquisa_tema` e `reacao_tipo`; `atracao.tipo`.
  - API: `GET /api/temas`, `GET /api/paises/{codigo}/temas`, `POST /api/paises/{codigo}/temas/pesquisar`, `GET/POST /api/viagens/{id}/tipos`, `DELETE /api/viagens/{id}/tipos/{tipo}`; `PUT /api/perfil/interesses` aceita `temas` e, sem `categorias`, não mexe nos pesos já aprendidos.

### Alterado

- Categoria nova "Anime, games e cultura pop".
- Plano da Fase 3 (`docs/TODO.md`) ganhou a regra de bases e bate-voltas: até ~1h30 de trem por trecho é bate-volta, acima de ~2 h vale trocar de base (decidido a partir da pergunta sobre o trem-bala).
- Na reedição dos interesses, as categorias não aparecem mais: o peso delas vem das reações, e marcar de novo apagaria o que o HERMES aprendeu.

### Corrigido

- O log do HERMES aberto pela GAIA (`pythonw`) não era gravado: o processo tinha um console escondido e a saída não ia para o arquivo. Agora tudo vai sempre para `logs/hermes.log`, além do console quando há um.

## [0.4.0] - 2026-11-03

### Adicionado

- **Região da viagem: cidade base, raio e dias (2026-11-03)** - pedido do usuário ("eu acho q mais de 600 locais é muita coisa, eu so passaria 1 semana la, provavelmente proximo de tokyo"). A viagem ganhou cidade base, raio e quantidade de dias (esquema 4, `viagem.cidade_base` e `viagem.raio_km`; `dias` já existia). Com cidade base, o deck só mostra os lugares dentro do raio e cada card diz a distância ("44 km de Tóquio"); a seleção continua mostrando tudo o que já recebeu reação, mesmo fora do raio. Raios com nome do tipo de passeio: só a cidade (30 km), arredores (80 km), bate-voltas (150 km, o padrão) e fins de semana fora (300 km). No Japão, a partir de Tóquio: 155 lugares a até 30 km, 238 a até 150 km (Kamakura, Hakone, Fuji, Nikko), contra 644 no país todo.
  - Na criação da viagem: campos "Dias", "Onde" (o país todo ou uma das 60 cidades mais populosas) e "Até onde".
  - No deck: a linha abaixo do nome da viagem mostra a região, os dias e quantos lugares entram; clicar nela abre o painel para ajustar, e salvar recomeça o deck com a região nova.
  - API: `GET /api/paises/{codigo}/cidades`, `PATCH /api/viagens/{id}`, e `POST /api/viagens` aceita `dias`, `cidade_base` e `raio_km`. `GET /api/viagens/{id}` devolve `cidade_base_nome` e, em `atracoes`, quantos lugares a região inclui.

### Corrigido

- Migração de esquema que adiciona coluna não falha mais quando a tabela nasce nova num banco antigo (o `ADD COLUMN` é pulado se a coluna já existe).

## [0.3.1] - 2026-11-03

### Corrigido

- **Foto em pé escondia a descrição do card (2026-11-03)** - relato do usuário, com print da janela da GAIA ("acho q o problema é q a imagem n desce, ai n da p ver a descrição"). A foto do card tinha 52% da altura, mas o flexbox não deixava a área da foto encolher abaixo da altura natural da imagem: fotos em pé (como a do 109) ocupavam o card quase inteiro e empurravam nome e descrição para fora. Agora a área da foto tem `min-height: 0` e 48% da altura, e a imagem preenche essa área por cima (`position: absolute`), cortada pelo `object-fit: cover`. Medido na janela de 470x900: foto com 320 px num card de 669 px, descrição visível. No teste anterior, com tela de celular e foto deitada, o problema não aparecia.

### Alterado

- Os nomes dos lugares ficam como estão nas fontes; só a descrição é traduzida (pedido do usuário: "Nem precisava traduzir nome de local, so a descrição"). Pendência removida do `docs/TODO.md`.

## [0.3.0] - 2026-11-03

### Adicionado

- **Descrições traduzidas para português (2026-11-03)** - pedido do usuário ("Sim, traduzir"): 406 dos 644 lugares do Japão tinham o resumo em inglês. O LLM (Groq, `openai/gpt-oss-120b`) traduz em lotes de 8, com regras para usar os nomes consagrados em português (Quioto, Monte Fuji), traduzir glosas e termos como Mount/Lake/Temple e não acrescentar nem tirar informação. O original continua no catálogo; a tradução fica na tabela nova `traducao` (esquema 3) com o hash do texto de origem, então uma reimportação que mude o texto volta a mostrar o original até a próxima tradução. Respostas vazias ou de tamanho muito diferente do original são descartadas. A importação traduz no fim; `uv run python -m hermes.traducao JP` traduz o que falta. O card mostra "traduzido por IA (gpt-oss-120b)" nos créditos, ao lado do link do artigo original. Resultado: 400 descrições traduzidas; 16 ficaram para a próxima rodada (ver abaixo).
- Comparação de modelos no mesmo lote: o `gpt-oss-20b` invertia nomes ("Okayama Castelo", "Kasai Rinkai Parque") e errava concordância; o `gpt-oss-120b` acertou. Modelo configurável em `HERMES_MODELO_TRADUCAO`.

### Corrigido

- **A tradução esgotou a cota diária do Groq da GAIA (2026-11-03)** - a primeira rodada usava também a conta principal da GAIA e foi até o fim: as 9 contas bateram o limite diário de tokens do `gpt-oss-120b`, o mesmo modelo que a Gala usa, que ficou limitada até a janela de 24 h liberar espaço. Agora: a conta principal (`GROQ_API_KEY_LLM`) nunca é usada pelo HERMES (só `HERMES_GROQ_API_KEY` e as contas extras); quando todas as contas respondem limite diário, a tradução para na hora em vez de insistir; e cada rodada traduz no máximo 120 textos (`HERMES_TRADUCOES_POR_RODADA`). No limite por minuto, a chamada espera o tempo pedido pelo Groq (até 30 s) e tenta de novo.
- O modelo às vezes trocava o hífen comum pelo hífen inseparável (U+2011); a tradução gravada usa o hífen comum.

## [0.2.1] - 2026-11-03

### Corrigido

- **Cards só com a foto, sem texto (2026-11-03)** - relato do usuário ("tem locais q aparecem sem descrição, so a imagem"). Eram 11 lugares do Japão cujo item no Wikidata não tem artigo na Wikipedia em português nem em inglês, só em japonês, chinês e mais uma ou duas línguas europeias. O resumo agora segue a ordem português, inglês, espanhol, italiano, francês e alemão (cada língua só busca os lugares que ainda ficaram sem texto) e, sem nenhum artigo, usa a descrição curta do próprio Wikidata ("Park in Yokohama, Japan."). Na reimportação, 10 dos 11 ganharam texto; o que sobrou (Aquacity Odaiba) não tem texto em nenhuma fonte aberta, e o card passa a dizer isso em vez de ficar vazio. Os créditos do card nomeiam a língua do texto ("Wikipedia (espanhol)"). Reações e viagens continuaram intactas na reimportação.

## [0.2.0] - 2026-11-03

### Adicionado

- **Fase 1: Descoberta (2026-11-03)** - pedido do usuário ("Sim, Fase 1").
  - **Catálogo real do Japão** pelo Wikidata, com resumo da Wikipedia (português, ou inglês quando não há artigo em português) e foto do Wikimedia Commons com autor e licença. Primeira importação: 644 atrações (638 com foto), 159 cidades e as 47 prefeituras, em cerca de 2 minutos. A busca é feita em três consultas rápidas (lugares populares do país, subclasses das classes de interesse, detalhes em lotes), porque consultar classe por classe estourava o tempo do serviço SPARQL (templos levaram 3 minutos). Cidades inteiras e bolsas de valores ficam de fora mesmo cabendo numa classe. Cada atração recebe a cidade importada mais próxima (até 80 km).
  - **Importação em segundo plano**, com andamento na tela (`POST /api/paises/{codigo}/importar`, `GET .../importacao`). A gravação acontece de uma vez, numa transação, e não toca nas reações.
  - **Perfil de viagem**: peso por categoria, ajustado por cada reação (curtir +0,25, talvez e já conheço +0,10, descartar -0,15; abrir os detalhes +0,05 uma vez por card). Trocar de reação desfaz o ajuste anterior. Pergunta inicial de interesses (as categorias escolhidas começam em 1,6).
  - **Deck**: ordem por peso da categoria × popularidade, penalidade para categoria repetida em sequência e um card de exploração a cada cinco ("Algo diferente": o lugar mais famoso da categoria de menor peso). Filtros por categoria e busca sem acento.
  - **Telas**: início (países, catálogo, viagens), interesses, deck (arrastar para os quatro lados, botões, setas do teclado e "Z" para desfazer) e seleção por reação (trocar a reação ou devolver ao deck). Atribuição de foto, texto e dados ao abrir "Ver mais".
  - **Esquema 2** do banco (`cidade.populacao`) com migração automática de bancos da versão 1.
  - **Abertura pela GAIA**: sob `pythonw` (sem console) a saída vai para `logs/hermes.log`. A GAIA 0.20.0 ganhou o botão "✈️ Viagens", que abre esta página.
  - 19 testes (`tests/`), incluindo reações, limites de peso, deck, filtros, classificação do Wikidata e migração.

### Alterado

- `httpx` passou a ser dependência principal (provedores).
- Categorias de atração definidas em `hermes/categorias.py`: cultura, natureza, parques, bairros, gastronomia, compras e arquitetura.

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

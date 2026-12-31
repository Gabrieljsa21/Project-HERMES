# Funcionalidades - Project HERMES

Estado atual do que o HERMES faz. Para o que ainda vai ser feito, ver [TODO.md](TODO.md).

## Fases 1 a 4: da descoberta ao custo da viagem

Abre numa janela própria do Windows: pela GAIA (Painel → "✈️ Viagens") ou pelo `iniciar_hermes.bat`. Abrir de novo traz a janela que já está aberta. Fechar a janela não desliga o HERMES, que continua conferindo o preço da passagem e os prazos. No celular, na mesma rede, use o IP do PC na porta 8790. Links para outros sites (Kiwi, Trivago, Google Maps) abrem no navegador.

### Início

No PC (janela a partir de 760 px), o menu lateral fica à vista em todas as telas: Início, Mais baratos, as viagens, Nova viagem, Avisos e Ajustes. No celular e em janela estreita, o menu vira três abas embaixo (**Viagens**, **Passagens** e **Explorar**), com os avisos no sino e os ajustes na engrenagem.

- **Próxima viagem:** a foto do lugar mais conhecido entre os que você curtiu, as datas, o que já foi escolhido e quantos dias faltam. "Continuar" volta para a etapa em que você parou. As outras viagens ficam no menu (no celular, embaixo da foto).
- **Nova viagem:** no menu (no celular, embaixo da foto). Escolha o país, dê um nome à viagem (opcional) e, se quiser, a região: "Dias", "Destino" (a cidade onde a viagem começa, entre as 60 mais populosas, ou "Não definido", que usa o país todo) e "Até onde" (só a cidade, 30 km; arredores, 80 km; bate-voltas, 150 km; fins de semana fora, 300 km). Com destino definido, "+ Outra cidade na mesma viagem" inclui outra base, com o raio e os dias dela ("Dias" vira o total da viagem e a primeira base fica com o resto). Clique em "Começar". O botão só libera depois que o catálogo do país foi importado.
- **Excluir viagem:** no "⋯" da viagem. Apaga a viagem, as reações e o roteiro dela depois de um segundo clique em "Excluir de vez" ("Cancelar" desiste). O perfil de viagem e os interesses continuam. O "⋯" também mostra o crédito da foto.
- **Pela Gala (0.41.0):** peça à GAIA, por voz ou texto, "planeja uma viagem pro Japão" ou "10 dias em Quioto em maio". O HERMES abre a viagem que já existe para o destino, sem mudar nada nela, ou começa uma, e a janela vai direto para ela. Só entra o que você disse: dias, mês e ano que faltarem ficam em branco. Se já houver viagem no país, mas para outra cidade, ela pergunta se abre a que existe ou cria outra. Só valem os países da lista e as cidades deles.
- **Ajustes:** o catálogo de cada país e a versão do HERMES. "Importar" (ou "Atualizar") busca as atrações do país no Wikidata, Wikipedia e Commons, em segundo plano, com o andamento na tela, e no fim traduz até 120 descrições que ainda estejam em outra língua. Leva cerca de 2 minutos para o Japão, mais a tradução. Atualizar não apaga reações nem viagens.

Ao escolher as bases da viagem, o HERMES também traz do OpenStreetMap, em segundo plano, os lugares menos famosos em volta de cada uma (museus pequenos, mirantes, jardins, onsen, castelos, templos com artigo na Wikipedia). Eles aparecem no fim do deck, depois dos famosos, com nome, resumo e foto do Wikidata quando o lugar tem um. Para quem chega sem foto, o HERMES procura uma na Wikimedia Commons, também em segundo plano; leva alguns minutos e vale para os lugares já gravados.

### Pergunta inicial e interesses

Na primeira viagem, o HERMES pergunta quais categorias mais atraem (cultura e história, natureza, parques temáticos/zoológicos/aquários, bairros e vida urbana, gastronomia e mercados, compras, torres/pontes/arquitetura, anime/games/cultura pop) e os **interesses específicos**, em quatro grupos: **Cultura pop** (cultura otaku, anime e mangá, games, cosplay, música e idols, carros e cultura JDM), **Comida e noite** (gastronomia, cafés temáticos, vida noturna), **Cultura, arte e história** (cultura tradicional, samurais e história, arte e design) e **Cidade e passeios** (tecnologia e robôs, moda e compras, mirantes e fotografia, lugares curiosos) e **Esporte e aventura** (esportes, trilhas e natureza, mergulho, que procura escolas com curso de certificação). Marcar a categoria "Anime, games e cultura pop" já marca os interesses do grupo Cultura pop (dá para desmarcar). "Pular" começa com tudo igual.

**Lugares curiosos** são os lugares incomuns com página no Atlas Obscura, segundo o Wikidata: "Ver mais" traz o link da página de lá. Se o Wikidata não responder, um aviso aparece no deck e a pesquisa volta na próxima abertura.

Para cada um dos outros interesses, sempre para os "principais pontos turísticos" do país e para o destino de cada viagem (assim os destinos pequenos, como Fernando de Noronha, não ficam de fora), o HERMES pesquisa lugares e eventos anuais em segundo plano: o modelo de linguagem sugere, e cada sugestão só entra se for achada no Wikidata (com país e coordenada) ou, para lojas e fliperamas que não estão lá, no OpenStreetMap. A pesquisa começa ao abrir o deck (só o que ainda falta) e ao salvar os interesses; um aviso acima do deck mostra o andamento e o deck recarrega ao terminar. O botão "Interesses", na linha dos filtros (ao lado da categoria e da busca), edita os temas depois (as categorias não aparecem de novo, para não apagar o que o HERMES aprendeu).

### Deck

- **Primeiro as perguntas por tipo:** "Quer visitar um aquário?", com as três melhores opções da região e a distância. Templo e santuário são uma pergunta só ("Quer visitar um templo ou santuário?"), porque o que importa é a experiência, não o lugar exato. Lugares de tipos como aquário, templo, castelo, onsen, montanha, torre ou igreja não viram card, mesmo os famosos: entram só pelo ranking da pergunta.
- **Depois os cards de lugar e de evento:** lugares sem tipo substituível (como o Cruzamento de Shibuya), os lugares dos seus interesses (sempre aparecem, e antes) e os **eventos anuais** (festivais, feiras, convenções), com a linha "Quando: maio (mês sugerido por IA, confira)".
- **Bairro não é card:** ele aparece como "Em Akihabara" nos cards dos lugares a até 1 km dele. Só vira card se for de um dos seus interesses.
- Card de lugar: foto, categoria, nome, bairro, cidade e prefeitura (pelo que o Wikidata diz que contém o lugar; lugar fora das cidades mostra só a prefeitura), e o começo do texto. Lugar que fechou e complexo que repete atrações já listadas (o Tokyo Disney Resort, ao lado da Disneyland e da DisneySea) não viram card. Quando o lugar tem artigo no **Wikivoyage** (guia de viagem), o texto é um resumo de 2 a 4 frases do que dá para fazer lá e quando ir (ex.: a temporada de escalada do Monte Fuji), escrito por IA só com o que o guia diz. Senão, o resumo vem da Wikipedia em português quando existe; senão em inglês, espanhol, italiano, francês ou alemão, nessa ordem; senão a descrição curta do Wikidata. Se nenhuma fonte aberta descreve o lugar, o card avisa em vez de ficar só com a foto. Texto em outra língua aparece traduzido para português por IA, com o aviso "traduzido por IA" e o link do artigo original nos créditos ("Ver mais").
- **Sem foto:** o card mostra o mapa do lugar no espaço da foto. Quem não tem foto nem descrição (ou só tem uma frase como "Museu em Florianópolis") aparece depois de todos os outros.
- **Reações:** arraste o card para a direita (curtir), esquerda (descartar), baixo (talvez) ou cima (já conheço). Os quatro botões embaixo fazem o mesmo. No PC: setas do teclado → ← ↓ ↑; a tecla apertada enquanto o card ainda sai vale para o próximo. Na pergunta por tipo, os botões viram Sim, Não e Talvez ("já conheço" fica desligado); "Sim" já coloca na seleção o primeiro do ranking (fama e proximidade da cidade base), e "Não" tira o tipo do deck.
- **Desfazer:** botão "Desfazer" ou tecla "Z" devolve o último card.
- **Ver mais:** mostra o resumo completo e os créditos (autor e licença da foto, fonte do texto e dos dados, com links). Abrir os detalhes conta como um leve interesse na categoria.
- **Ordem:** o HERMES prioriza as categorias de que você mais gosta e os lugares mais famosos, evita repetir a mesma categoria em sequência e, a cada cinco cards, mostra um "Algo diferente" da categoria que você menos curtiu, para não fechar o perfil cedo demais.
- **Filtros:** categoria e busca por nome, cidade ou prefeitura (sem diferenciar acento nem maiúsculas). Com filtro, a ordem é só por popularidade.
- **Região:** com cidade base, o deck só mostra os lugares dentro do raio e cada card diz a distância ("44 km de Tóquio"). A barra abaixo do nome da viagem resume o destino ("Tóquio · até 150 km · 7 dias · 238 lugares", ou "Destino não definido"); clique nela (ou em "Editar") para mudar, e o deck recomeça com a região nova. Exemplo do Japão a partir de Tóquio: 155 lugares a até 30 km, 238 a até 150 km, 644 no país todo.
- **Pronto:** abre a seleção a qualquer momento. A seleção mostra tudo o que já recebeu reação, mesmo fora do raio atual.

### Etapas da viagem

Toda tela da viagem tem, no topo, a barra de etapas, como num checkout: **1 Descobrir** (o deck), **2 Revisar**, **3 Quando ir**, **4 Roteiro**, **5 Hospedagem e custo** e **6 Antes de ir**. A etapa atual fica dourada e as já passadas ganham ✓; clicar numa etapa pronta vai direto para ela. No deck, "Revisar →" avança; em Revisar e Quando ir, a barra fixa embaixo tem "← etapa anterior" e "Próximo: etapa seguinte →". No celular, "Início" volta para a lista de viagens; no PC, o menu lateral faz isso.

### Seleção (etapa Revisar)

Abas Curtidas, Talvez, Já conheço, Descartadas e **Tipos**, cada uma com a quantidade de itens; aba vazia não aparece, e a tela abre na primeira que tem algo. No ranking de cada tipo, cada opção mostra foto, a **fama** em estrelas (1 a 5, do menos ao mais conhecido daquele tipo na região, pelos artigos na Wikipedia; não é nota de visitante) e duas linhas do resumo. Em templo ou santuário, os de omikuji tradicional (da grande sorte ao azar) vêm antes e levam o selo "Omikuji". Nas quatro primeiras, em cada lugar: "Mover para" troca a reação ou devolve o lugar ao Descobrir. Em Tipos, uma fileira de subcategorias (uma por tipo, com ✓, ? ou ✕ conforme a resposta) mostra um tipo por vez: a resposta da pergunta (Sim, Talvez, Não; clicar na resposta marcada apaga) e, para Sim e Talvez, o ranking dos lugares do tipo na região, com "Escolher" para trocar ou somar opções. O roteiro com dias e cidades chega na Fase 3.

### Quando ir (Fase 2)

Etapa 3 da viagem. Logo no topo, **Seus eventos**: cada evento curtido com as datas da edição do ano da viagem (pesquisadas na web, com o link da fonte e "data confirmada" ou "data estimada"), o local e um aviso quando a edição fica fora do raio da viagem. A estrela ☆ marca o evento como **imperdível**, e ele passa a mandar na escolha do mês. Ao abrir a etapa, o HERMES pesquisa sozinho as datas que faltam (um aviso mostra o andamento). O ano da viagem fica no painel do destino (campo "Ano"; padrão, o ano que vem).

No topo, o alternador **Planos por evento | Melhores meses**. Em **Planos por evento** (o padrão), cada evento curtido vira um plano: a viagem com os dias definidos montada em volta dele (um plano por edição: o Comiket tem um em agosto e outro em dezembro), com os outros eventos curtidos que cabem junto, a chegada sugerida (véspera do primeiro evento), a nota do mês e o que ajuda, atrapalha ou pega só parte do mês. "Escolher este plano" grava o mês e a chegada, usados pelo roteiro e pela hospedagem. Assim não é preciso decidir de antemão qual evento importa mais: os planos ficam lado a lado. Com a chegada do plano, os feriados curtos contam pelo dia exato: "Evita: Golden Week (29/04 a 05/05)." ou "Pega: Obon (13/08 a 16/08).", e a nota do plano acompanha (uma viagem de 10 a 16 de maio não perde ponto pela Golden Week).

Em **Melhores meses**, os meses recomendados mostram também a diária média prevista do hotel e a ida mais barata. O calendário do ano ganha a linha "Hotel/noite" (diária média prevista pela Trivago, com o mês mais barato em dourado) e, para os meses recomendados e o escolhido, "Passagem (ida)" (calendário do Skiplagged, ou a Kiwi quando ele falha). Os preços chegam depois do resto da tela. Ainda em **Melhores meses**, os a partir da cidade base, com os eventos curtidos de cada um, e logo abaixo os **conflitos**:

- **Eventos em meses diferentes:** quais eventos curtidos não cabem na mesma viagem e quantos dá para pegar juntos, no máximo.
- **Evento num mês ruim:** por exemplo, "Comiket em agosto pega tufões e calor forte, e pode pegar Obon. Em dezembro também tem." "Pode pegar" é para temporadas de poucos dias do mês (Golden Week, Obon, ano-novo).
- **Lugar que só funciona em certos meses:** a subida do Monte Fuji (julho ao começo de setembro), se você curtiu o Fuji.

Logo abaixo dos melhores meses, o **calendário do ano** na cidade base: temperatura (mínima e máxima, com cor do frio ao muito quente), chuva em mm, neve em cm (quando neva), uma faixa por temporada (dourada ajuda, avermelhada atrapalha, clara pega só parte do mês) e quantos eventos curtidos caem em cada mês. Temporada ligada a um interesse, como a água boa para mergulho em Izu (julho a outubro), só aparece para quem marcou o interesse.

Depois, os 12 meses em cards: nota (dourada quando soma, avermelhada quando tira), faixa de temperatura, chuva do mês, eventos curtidos e etiquetas das temporadas (passe o mouse para ver o texto). Os três recomendados ficam com borda dourada.

A nota de cada mês: evento curtido +3, talvez +1, temporada boa +1 (florada, folhas de outono), temporada ruim -1 (Golden Week, estação das chuvas, tufões, ano-novo), calor forte (máxima média de 30 °C ou mais), frio (mínima média de 3 °C ou menos) e mês chuvoso (180 mm ou mais, quando nenhuma temporada já explica a chuva) -1 cada. O clima é a média de 2015 a 2024 do Open-Meteo em cada base: o problema de qualquer uma delas conta, e com mais de uma base o aviso diz em qual; sem destino definido, a aba avalia só eventos e temporadas. Os meses dos eventos vêm da pesquisa por IA: confira as datas oficiais.

### Roteiro (Fase 3)

Etapa 4. Divide os dias da viagem (sem dias definidos, 7) entre os lugares curtidos e os eventos curtidos que acontecem nas datas da viagem.

- **Datas:** cada dia tem data e dia da semana. O campo "Chegada" marca a data; sem ela, o HERMES usa uma chegada sugerida (a véspera do primeiro evento curtido do mês escolhido ou recomendado em "Quando ir", ou o dia 10) e avisa que é sugestão. Escolher um plano em "Quando ir" já marca a chegada. Feriado curto que cai nos dias da viagem (Golden Week, Obon, ano-novo, Carnaval) vira aviso.
- **Evento no dia certo:** evento com data oficial entra no dia em que acontece (📌); se dura vários dias, de preferência no fim de semana. Evento que passa a até 10 dias das datas da viagem vira aviso ("mude a chegada para pegar").
- **Várias bases:** os dias se dividem entre as bases, na ordem. Cada lugar entra só nos dias da base que o atende, e o primeiro dia de cada base seguinte é o do deslocamento ("Tóquio → Osaka"), com menos horas. Evento que cai num dia em que a viagem está em outra base vira aviso.
- **Sugestão de bases:** embaixo dos dias de cada base, o HERMES sugere outra divisão quando ela serve melhor: os dias acompanham as horas dos lugares curtidos em cada cidade (no mínimo 2 por base) e a ordem põe os eventos com data na cidade certa. O ⓘ diz o motivo e "Aplicar" troca as bases (a primeira vira a cidade base).
- **Horários e dias de fechamento:** o HERMES pesquisa na web, com a fonte, os dias em que cada lugar curtido fecha, o horário e se precisa de reserva (o andamento aparece no topo). Nenhum lugar cai no dia da semana em que fecha; o que só funciona em alguns dias (os encontros de carros do Daikoku, de sexta e sábado) só entra neles; e o que fecha antes das 21h não vai para o bloco da noite. Cada item mostra "abre 10:00 às 18:00 · fecha às terças · reserva antecipada".
- **Levar no celular:** no fim da tela, baixa o roteiro em PDF (A4, pronto para guardar ou imprimir), em página para o navegador, em calendário (.ics, para o Google Agenda) e em mapa (.kml, para o Google My Maps). Todos levam a hora prevista de cada lugar e funcionam sem o HERMES ligado. O PDF leva alguns segundos e precisa do Edge instalado no PC. Com o Tailscale ligado, a tela mostra o endereço para abrir o HERMES no celular, de qualquer rede.

- **Duração:** cada lugar tem uma duração pelo tipo (parque temático, o dia inteiro; montanha e parque nacional, 7h; evento, 6h; museu e castelo, 2h30; bairro, 2h; templo, santuário, jardim e torre, 1h30; loja, café e fliperama, 1h). O dia tem 9 horas; o da chegada e o da partida, 4. O deslocamento entre um lugar e o próximo entra na conta.
- **Bate-volta:** lugar a mais de 50 km da cidade base vira um dia de bate-volta, junto com os vizinhos dele, com a ida e a volta de trem descontadas. No máximo um terço dos dias vira bate-volta, pelos mais importantes.
- **Dias na cidade:** cada dia começa pelo lugar mais importante que sobrou (imperdível, evento, depois o mais famoso) e puxa o vizinho mais perto enquanto couber.
- **Ordem e hora:** dentro de cada dia, o HERMES põe os lugares na ordem que anda menos e respeita o horário de cada um (o mercado da manhã primeiro, o bar quando abre) e mostra a hora prevista de chegada em dourado. O dia sai do hotel às 9h (na chegada e no dia da troca de cidade, mais tarde) e a noite começa às 20h. Lugar que não cabe no horário vira aviso.
- **Trem:** no Japão, o tempo do bate-volta e do dia da troca de cidade sai de uma tabela de trens entre as principais cidades (Tóquio a Quioto, 2h15). Bate-volta a mais de 2 horas por trecho vira aviso para dormir lá; ao trocar de cidade, a dica do takkyūbin (mandar a mala de hotel em hotel).
- **Mergulho:** mergulho não entra nos dois últimos dias (nada de voo nas 24 horas seguintes). Fuji, Hakone ou outra montanha no dia seguinte a um mergulho vira aviso, e uma escola de mergulho curtida lembra que o curso de certificação ocupa 3 a 4 dias (a teoria dá para fazer online antes).
- **Sou da noite:** o interruptor no topo dá a cada dia (menos o da partida) um bloco de 4 horas à noite com os lugares da noite (vida noturna, bares, karaokê, yokocho, o Kabukichō e outras ruas da noite, torres e mirantes pela vista, encontros de carros no Daikoku), a partir de onde o dia termina. Ligar marca o interesse "vida noturna" (o HERMES pesquisa bares e ruas da noite) e mostra os lugares da noite que você descartou, com "Trazer de volta".
- **Não coube:** o que sobrou, do mais ao menos importante. Aumentar os dias da viagem ou mover um item resolve.
- **Ajustes:** "Mover para" coloca um lugar num dia e trava ali (🔒), ou tira do roteiro; "Deixar o HERMES decidir" desfaz. O roteiro é refeito na hora, respeitando o que foi travado.
- Cada dia mostra o título (Chegada, Partida, o bairro ou a cidade onde passa mais tempo, ou "Bate-volta: <cidade>"), as horas usadas de quantas cabem, uma barra de ocupação e o link "Ver a rota do dia no mapa". Avisos de restrição aparecem no topo (a subida do Monte Fuji fora da temporada).

### Hospedagem e custo (Fase 4)

Etapa 5. Pede a **data de chegada** (com uma sugestão: a véspera do primeiro evento do roteiro ou o dia 10 do mês da viagem) e a **cidade de saída** (padrão: São Paulo), e mostra:

- **Hotel escolhido:** se as datas mudam, o escolhido passa a valer o preço das datas novas. Se ele saiu da lista, aparece no topo do bloco com o aviso de que o preço é das datas antigas.
- **Custo da viagem por pessoa:** o total em faixa e cada parte (passagem, hospedagem, trens entre as cidades e dos bate-voltas, ou o JR Pass quando ele sai mais barato que esses trens avulsos, comida, transporte local, ingressos do roteiro). Com hotel e passagem escolhidos, entra o preço deles; sem escolha, da opção mais barata à mais cara. Comida, transporte e ingressos são estimativas convertidas pelo câmbio do dia, já com spread e IOF (linha "Câmbio" embaixo do total).
- **Sem datas:** antes de marcar a chegada, a etapa já mostra uma estimativa para a data sugerida: a diária média prevista pela Trivago para o mês e a passagem pelo calendário do Skiplagged, ao lado da comida, do transporte e dos ingressos.
- **Passagens (Kiwi):** as 5 mais baratas de ida e volta, com companhias, duração, escalas, rota, link "Ver na Kiwi" e "Escolher". Com a Kiwi fora do ar ou sem opção, as passagens vêm do Skiplagged ("Ver na Skiplagged"), sem voo de "cidade escondida". Para o Japão, a ida sai um dia antes da chegada. A ida é pela primeira base. Com mais de uma base, em cidades de aeroportos diferentes, entram também até 3 opções de voltar pela última (selo "Volta por...", com um link para a ida e outro para a volta); escolhida uma delas, o trem de volta até a primeira base sai do custo.
- **Avisar queda:** ligado por padrão. Uma vez por dia o HERMES consulta a passagem das datas da viagem, mostra o menor preço de hoje e o menor já visto, e cria um aviso quando o preço do dia é o menor já registrado para essas datas (abaixo de todos os dias anteriores). Esse aviso também chega à Caixa de Avisos da GAIA, uma vez por dia.
- **Hotéis (Trivago):** até 8 opções perto de onde a viagem passa mais tempo (o centro dos lugares dos dias na cidade), com foto, estrelas, nota e avaliações, distância, preço por noite e total, anunciante, cancelamento grátis e café incluso, link "Ver oferta" e "Escolher". Com mais de uma base, há uma lista por base, com as datas e as noites de cada uma.

O HERMES não reserva nada: o link leva ao site da oferta. As consultas ficam guardadas por 12 horas; preço muda até a reserva.

### Antes de ir

Etapa 6. A lista do que resolver antes da viagem, com a data de cada item, em três grupos: "Para resolver agora" (a data chegou ou chega em até 7 dias), "Mais para a frente" e "Resolvido". No topo, quantos itens já foram resolvidos.

- **Reservas do roteiro:** lugares e eventos que pedem reserva ou ingresso antecipado, com "Reservar a partir de" (o dia da visita menos a antecedência achada na pesquisa; sem ela, 30 dias), como reservar e o link do site.
- **Itens do país:** passaporte e regras de entrada, passagem, hospedagem, seguro, internet no celular e cartão de transporte (Japão); passagem, hospedagem e a taxa de Noronha (Brasil), cada um com o prazo.
- A caixa de cada item marca como resolvido.

### Mais baratos

"Ver destinos" lista os 12 destinos com a passagem de ida e volta mais barata saindo de São Paulo, daqui a dois meses e por duas semanas (Skiplagged), cada um com a região, o aeroporto e o link da oferta. Serve para quando o país ainda não está decidido.

### Passagens vigiadas

A seção "Passagens" acompanha a passagem mais barata para destinos sem data marcada: Japão (6 a 12 noites), São Paulo (2 a 5 noites) e Florianópolis (2 a 5 noites), cada um saindo dos aeroportos escolhidos, com ida de 1 a 6 meses à frente.

- Uma vez por dia, o HERMES busca na Kiwi o voo de ida e volta mais barato de cada destino saindo de cada aeroporto, com todas as datas da janela.
- **Custo total:** à passagem soma o ônibus de ida e volta até o aeroporto (`data/origens.json`, fora do git; sem ele, o exemplo `config/origens.exemplo.json`: ônibus até BH (Confins) R$ 320, ônibus até SP (Guarulhos) R$ 620). Vale o aeroporto de menor total: uma passagem mais barata por Guarulhos perde para Confins se o ônibus até São Paulo come a diferença.
- **Opções até o aeroporto:** "Ida e volta ao aeroporto", na ficha, expande e lista as formas de ir que servem para o voo do dia, com o valor, o tempo de viagem e a espera de cada trecho. O ônibus nos dois sentidos aparece sempre e é o que entra no total. O trem, para os aeroportos com `trem` no arquivo de origens, aparece no trecho em que o horário do voo combina (ida de madrugada, volta chegando à noite ou de madrugada); como exige uma noite no aeroporto, fica fora do total, da escolha do voo e do menor já visto.
- Cada linha mostra as datas, o aeroporto de saída, o total do dia e o menor já visto; o interruptor liga e desliga o destino. Clicar na linha abre os detalhes: a conta (passagem + ida e volta ao aeroporto), "Ver voo" (link para a Kiwi) e "Planejar", que começa uma viagem já preenchida, ou "Abrir viagem", se ela já existe.
- Quando o total do dia fica abaixo do menor já registrado para aquele destino, sai um aviso com a conta, que também vai para a Caixa de Avisos da GAIA. O primeiro dia só registra o ponto de partida; empatar ou subir não avisa.

### Avisos

"Avisos" (menu ou sino) e as etapas 5 e 6 mostram os avisos novos: a passagem caiu, a data de um item de "Antes de ir" chegou. Quedas seguidas da mesma passagem viram um aviso só, com o menor preço já visto, e destino que você parou de vigiar não aparece. "Ok" dispensa o aviso; "Limpar tudo", todos. Os dois tipos (passagem e prazo) também vão para a Caixa de Avisos da GAIA ("✈️ Passagens (HERMES)" no agendador diário dela), que decide se saem em toast ou no Discord.

### Perfil de viagem

É do usuário, não da viagem: o que se aprende no Japão vale para o próximo país. Cada reação muda o peso da categoria do card (curtir +0,25, talvez e já conheço +0,10, descartar -0,15), entre 0,2 e 3,0.

### Catálogo do Japão (importação de 2026-11-03)

Depois da 0.7.0, numa cópia do banco: 666 atrações (as igrejas entraram como tipo próprio), 47 com texto do Wikivoyage e 13 eventos gerais. Os números abaixo são da importação da 0.6.0.

644 atrações, 638 com foto e 643 com texto: 227 escritos em português e 400 traduzidos (16 aguardam a próxima rodada de tradução); 159 cidades e 47 prefeituras. Os **nomes** dos lugares ficam como estão nas fontes (às vezes em inglês, como "Mount Tokachi"); só a descrição é traduzida. Distribuição: natureza 243, cultura 183, arquitetura 99, parques 60, bairros 40, compras 16, gastronomia 3 (lacuna conhecida, ver TODO).

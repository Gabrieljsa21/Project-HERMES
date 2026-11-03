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
   ├── descoberta         deck de cards (Fase 1)
   ├── recomendacao       perfil de viagem e ordem do deck (Fase 1)
   ├── sazonalidade       períodos recomendados (Fase 2)
   ├── roteiro            distribuição de noites e dias (Fase 3)
   ├── hospedagem         faixas estimadas por cidade (Fase 4)
   ├── orcamento          custos e câmbio (Fase 4)
   ├── provedores/        lugares, eventos, imagens, clima, câmbio
   └── banco/             SQLite (data/hermes.db)
```

Os módulos de fases futuras só são criados quando a fase começa.

O mesmo frontend roda no navegador do PC, no celular pela rede local (`HERMES_HOST=0.0.0.0`) e, a partir do fim da Fase 1, dentro da GAIA via WebEngine. Se a GAIA precisar conversar com a página, a ponte é o `QWebChannel`, sem criar uma segunda interface.

## Banco (SQLite)

Arquivo: `data/hermes.db` (fora do git). Esquema em `hermes/banco/esquema.sql`, versão em `versao_esquema`.

Três camadas, para que atualizar uma fonte nunca destrua o que é do usuário:

1. **Importação bruta** (`importacao_bruta`): o JSON devolvido por cada provedor, por `(provedor, chave_externa)`.
2. **Catálogo tratado** (`pais`, `regiao`, `cidade`, `atracao`, `evento`, `imagem`): derivado da camada bruta, pode ser reconstruído.
3. **Dados do usuário** (`viagem`, `reacao`, `reacao_historico`, `perfil_viagem`): nunca apagados por reimportação.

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

### Reações e perfil

- Reações: `curtir`, `descartar`, `talvez`, `ja_conheco`. "Já conheço" não conta como desinteresse.
- `reacao` guarda a última reação por item e viagem; `reacao_historico` guarda todas.
- `perfil_viagem` é do usuário, não da viagem: o que se aprende no Japão vale para o próximo país.

## Provedores

`hermes/provedores/base.py` define o contrato. Um provedor só busca e devolve dados com a `Fonte` de cada um; quem grava é `hermes/catalogo.py`.

Para adicionar uma fonte:

1. Criar a classe em `hermes/provedores/<tipo>/<nome>.py` com `@registrar("<tipo>", "<nome>")`.
2. Importar o módulo no `__init__.py` do tipo.
3. Habilitar o nome no país em `config/paises.json`.

Os motores (descoberta, recomendação, roteiro) não conhecem provedores nem países. Um país pode usar fontes diferentes de outro sem regra específica no motor.

Tipos: `lugares`, `eventos`, `imagens`, `clima`, `cambio`.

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

PTAX do Banco Central como referência, Frankfurter como alternativa. O orçamento separa **taxa de referência** de **custo efetivo** (spread e IOF configuráveis, sem valor fixo no código).

## API (Fase 0)

| Rota | Função |
|---|---|
| `GET /api/saude` | Estado, versão do app e do esquema |
| `GET /api/paises` | Países configurados |
| `GET /api/provedores` | Provedores registrados e habilitados por país |
| `POST /api/paises/{codigo}/importar` | Importa as atrações pelos provedores do país |
| `GET /api/paises/{codigo}/atracoes` | Atrações do catálogo com a fonte |

## Decisões e referências

- **Monólito modular, não microserviços:** uso pessoal, um usuário; microserviços só somariam complexidade.
- **Porta 8790:** a faixa 8765-8780 já é usada pela GAIA e pelos satélites (a 8780 é o controle de música do ERIS).
- **SQLite:** suficiente para um usuário local. PostgreSQL/PostGIS só se houver múltiplos usuários, hospedagem remota ou consultas geográficas pesadas.
- **React + Vite:** o mapa e o roteiro com arrastar e soltar ficam bem mais simples com react-leaflet e dnd-kit. O custo é ter Node no build.
- **Código e documentação em português**, como nos outros satélites.
- **Modo individual:** a colaboração em grupo (como no Roameo) fica fora do MVP.
- **Referências no GitHub:** [liketrek/TREK](https://github.com/liketrek/TREK) (AGPL-3.0: só referência de funcionamento, sem copiar código), [itskovacs/trip](https://github.com/itskovacs/trip) (MIT) e [Furo/TravelSwipe](https://github.com/DEBANJAN-KAKATI/Furo---TravelSwipe) (sem licença: só inspiração de UX).

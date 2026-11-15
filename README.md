# Project HERMES

Planejador de viagens pessoal. Você escolhe o país, o HERMES apresenta atrações, eventos e locais famosos em cards, aprende com suas reações e transforma as escolhas em uma viagem concreta: quando ir, quanto custa, onde ficar e o que fazer em cada dia.

> Estado atual: **Fase 1 (Descoberta)**. Catálogo real do Japão (Wikidata, Wikipedia e Commons), deck com as quatro reações, perfil de viagem e seleção. Também abre pela GAIA (Painel → "✈️ Viagens"). Período ideal, roteiro e orçamento chegam nas próximas fases. Ver [docs/FUNCIONALIDADES.md](docs/FUNCIONALIDADES.md) e [docs/TODO.md](docs/TODO.md).

## Como funciona (visão do produto)

1. **Destino:** escolha o país.
2. **Descoberta:** cards de atrações e eventos, um por vez. Cada card aceita quatro reações: curtir, descartar, talvez e já conheço.
3. **Perfil de viagem:** as reações ajustam o peso de cada categoria (cultura, natureza, anime e games, gastronomia...), sem perder a variedade do deck.
4. **Quando ir:** períodos recomendados com justificativa (clima histórico, temporadas, eventos curtidos).
5. **Roteiro:** você define quantos dias vai ficar; o HERMES distribui as noites por cidade e organiza os dias por proximidade. Dá para travar itens e mudar a duração sem perder os ajustes.
6. **Hospedagem e orçamento:** faixas de preço estimadas por cidade, com fonte e data, e links de busca para conferir o preço real.

O HERMES não vende reservas nem garante preços. Todo valor estimado aparece como estimativa, com a fonte de onde veio.

## Requisitos

- Python 3.11+ com [uv](https://docs.astral.sh/uv/).
- Node.js 20+ (só para compilar o frontend).

## Uso

```powershell
iniciar_hermes.bat
```

O script compila o frontend na primeira vez e abre a janela do HERMES, que sobe o servidor em `http://localhost:8790`. Pelo celular, na mesma rede, use o IP do PC na porta `8790`.

Desenvolvimento:

```powershell
uv sync --extra dev
uv run pytest
uv run hermes                 # backend na porta 8790
uv run hermes-janela          # janela própria (sobe o backend se precisar)
cd frontend; npm run dev      # frontend com recarga automática, repassa /api ao backend
```

## Log

`%LOCALAPPDATA%\Ecossistema\HERMES\Logs\AAAA-MM-DD.log`, um arquivo por dia, guardado por 30 dias. Servidor, vigia diária e janela gravam no mesmo arquivo.

Variáveis opcionais (no ambiente ou num `.env` na raiz):

- `HERMES_PORTA` (padrão `8790`), `HERMES_HOST` (padrão `0.0.0.0`) e `HERMES_DADOS` (pasta do banco, padrão `data/`).
- `HERMES_GROQ_API_KEY`: conta do Groq só do HERMES, para traduzir sem tocar nas contas da GAIA. Sem ela, usa as contas extras da GAIA (`GROQ_API_KEY_LLM_EXTRAS`, lidas do `.env` da GAIA em `PROJETO_GAIA_DIR`); nunca a conta principal.
- `HERMES_MODELO_TRADUCAO` (padrão `openai/gpt-oss-120b`) e `HERMES_TRADUCOES_POR_RODADA` (padrão `120`).

## Documentação

- [docs/ARQUITETURA.md](docs/ARQUITETURA.md): módulos, banco, proveniência e decisões técnicas.
- [docs/FONTES_DE_DADOS.md](docs/FONTES_DE_DADOS.md): fontes avaliadas, as que entram e as descartadas.
- [docs/FUNCIONALIDADES.md](docs/FUNCIONALIDADES.md): o que o HERMES faz hoje.
- [docs/TODO.md](docs/TODO.md): fases e pendências.
- [CHANGELOG.md](CHANGELOG.md): histórico de versões.

## Origem do nome

HERMES vem de Hermes (Ἑρμῆς), o deus grego dos viajantes, das estradas e das fronteiras, mensageiro que conhecia todos os caminhos. Combina com o papel do projeto: apresentar o mundo e guiar o caminho até a viagem pronta.

# Project HERMES

Planejador de viagens pessoal: servidor FastAPI na porta 8790 (`hermes/`), frontend React com TypeScript e Vite (`frontend/`, compilado em `frontend/dist` e entregue pelo próprio FastAPI) e uma janela própria do Windows (`hermes/janela.py`). A GAIA abre a janela pelo botão "Viagens" e chama `POST /api/vigia` uma vez por dia.

## Ao mudar o código

- Contrato HTTP com a GAIA (`/api/planejar`, `/api/vigia`, `/api/avisos`, `/api/avisos/{id}/discord`, `/api/saude`) mudou: a PR da GAIA que acompanha sobe junto (`integrations/hermes_app.py` lá), e os dois processos são reiniciados juntos.
- Repositório público: nunca escrever cidade, endereço, conta ou qualquer dado do usuário em código, testes, docs ou CHANGELOG. O custo de casa até cada aeroporto fica em `data/origens.json` (fora do git); o exemplo com valores fictícios é `config/origens.exemplo.json`. Teste e texto de tela usam esse exemplo.
- `data/` (banco `hermes.db`, `origens.json`, `janela/`) fica fora do git. O esquema do banco está em `hermes/banco/esquema.sql`; mudança de esquema ganha passo em `MIGRACOES` (`hermes/banco/__init__.py`) e sobe a `versao_esquema`. Leitura e escrita passam pela `banco.trava`.
- Países e provedores saem de `config/paises.json`: país novo ou fonte nova é editar esse arquivo e registrar o provedor, sem mexer nos motores.
- A IA explica e os motores decidem: o LLM nunca é fonte de preço, data de evento, distância ou horário. Ver `docs/ARQUITETURA.md`.
- Preço e hospedagem vêm de servidores MCP públicos (Kiwi, Skiplagged e Trivago, em `hermes/cotacoes.py`) e o câmbio do Frankfurter, com spread e IOF de `config/cambio.json` (ou `data/cambio.json`). Cada resposta fica em cache por `VALIDADE_HORAS`; não consultar de novo a cada clique.
- Tradução e resumos usam o Groq (`hermes/llm.py`): `HERMES_GROQ_API_KEY` ou as contas extras da GAIA. A conta principal da GAIA nunca é usada.
- Log em `%LOCALAPPDATA%\Ecossistema\HERMES\Logs\AAAA-MM-DD.log` (`hermes/registro.py`, padrão do ecossistema). Módulo novo usa `logging.getLogger(__name__)`; só os pontos de entrada (`hermes/main.py` e `hermes/janela.py`) chamam `registro.configurar`. Antes de perguntar ao usuário o que aconteceu, ler o log.
- Dicas (`title`) no balão do componente `dica-web` (`frontend/src/dica.js`, cópia marcada; mudança só na fonte, em `Project-GAIA/componentes/`): primeira linha é o título, texto de até 180 letras e escolhas em linhas `- Nome: explicação`. O balão tira o `title` do elemento no hover: dica que pode sumir usa `''` no lugar de `undefined`, e CSS não seleciona por `[title]`. O `tests/test_dicas.py` confere os textos.
- Testes do backend: `uv run pytest`. Frontend: `cd frontend; npm run build` (confere tipos com `tsc -b`) e `npm run lint`. Mudança de tela só vale depois de compilar e abrir a janela.

## Ao subir para o git

Cada PR leva, no mesmo commit:

- versão nova em `pyproject.toml` e `frontend/package.json`, e entrada no `CHANGELOG.md` sob `## [X.Y.Z] - AAAA-MM-DD`; tag `vX.Y.Z` no commit mesclado;
- `docs/ARQUITETURA.md` quando a decisão técnica mudar;
- `docs/FUNCIONALIDADES.md` quando mudar o que o usuário vê ou usa;
- `docs/TODO.md` só com pendências: item feito sai do arquivo.

O padrão de texto, versão e git está em `../Project-GAIA/docs/PADRAO_PROJETOS.md`.

## Reiniciar depois de mesclar

Python não recarrega código. Encerrar o servidor com `POST http://127.0.0.1:8790/api/encerrar` (desliga limpo, sem o aviso de processo morto no log; matar o processo `hermes.main` só se ele não responder) e fechar a janela, e abrir de novo por `iniciar_hermes.bat` ou pelo botão da GAIA. O `iniciar_hermes.bat` só recompila o frontend quando `frontend/dist` não existe: depois de mudar o frontend, rodar `npm run build` antes. Conferir com `GET /api/saude`.

Religado por uma sessão do Claude, o processo herda a cópia privada de `%LOCALAPPDATA%` do app (pacote MSIX) e grava o log só nela. Subir por fora do pacote: `Invoke-CimMethod Win32_Process -MethodName Create -Arguments @{CommandLine='"<repo>\.venv\Scripts\pythonw.exe" -m hermes.main'; CurrentDirectory='<repo>'; ProcessStartupInformation=(New-CimInstance -ClassName Win32_ProcessStartup -Property @{ShowWindow=[uint16]0} -ClientOnly)}`. Sem o `ShowWindow=0`, abre um terminal visível na tela.

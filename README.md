# HERMES

Planejador de viagens pessoal: você escolhe o país, o HERMES apresenta atrações, eventos e locais famosos em cards, aprende com suas reações e transforma as escolhas em uma viagem concreta, com época, roteiro, hospedagem e custo.

## Recursos principais

1. **Destino:** escolha o país, a cidade base e até onde aceita ir a partir dela.
2. **Descoberta:** cards de atrações e eventos, um por vez. Cada card aceita quatro reações: curtir, descartar, talvez e já conheço.
3. **Perfil de viagem:** as reações ajustam o peso de cada categoria (cultura, natureza, anime e games, gastronomia...), sem perder a variedade do deck.
4. **Quando ir:** planos por evento e melhores meses, com clima histórico, temporadas e conflitos explicados.
5. **Roteiro:** você define quantos dias vai ficar; o HERMES distribui as noites por cidade e organiza os dias por proximidade. Dá para travar itens e mudar a duração sem perder os ajustes.
6. **Hospedagem e custo:** hotéis e passagens com preço real, câmbio e uma faixa de custo da viagem, com a fonte de cada valor.
7. **Antes de ir:** lista de pendências com prazos e uma vigia diária que avisa quando a passagem baixa.

O HERMES não vende reservas nem garante preços. Todo valor estimado aparece como estimativa, com a fonte de onde veio.

## Origem do nome

HERMES vem de Hermes (Ἑρμῆς), o deus grego dos viajantes, das estradas e das fronteiras, mensageiro que conhecia todos os caminhos. O nome combina com o papel do projeto: apresentar o mundo e guiar o caminho até a viagem pronta. Ainda sem logo própria.

## Requisitos

- Python 3.11 ou mais novo, com [uv](https://docs.astral.sh/uv/).
- Node.js 20 ou mais novo, só para compilar o frontend.
- Windows com o WebView2 do Edge, para a janela própria.

## Instalação

```powershell
uv sync
cd frontend; npm install; npm run build
```

O `iniciar_hermes.bat` faz a compilação do frontend sozinho na primeira vez.

Variáveis opcionais (no ambiente ou num `.env` na raiz):

- `HERMES_PORTA` (padrão `8790`), `HERMES_HOST` (padrão `127.0.0.1`) e `HERMES_DADOS` (pasta do banco, padrão `data/`).
- `HERMES_GROQ_API_KEY`: conta do Groq só do HERMES, para traduzir sem tocar nas contas da GAIA. Sem ela, usa as contas extras da GAIA (`GROQ_API_KEY_LLM_EXTRAS`, lidas do `.env` da GAIA em `PROJETO_GAIA_DIR`); nunca a conta principal.
- `HERMES_MODELO_TRADUCAO` (padrão `openai/gpt-oss-120b`) e `HERMES_TRADUCOES_POR_RODADA` (padrão `120`).

Dados do usuário ficam em `data/`, fora do git. O custo de casa até cada aeroporto, usado na comparação de passagens, fica em `data/origens.json`; sem ele, vale o exemplo `config/origens.exemplo.json`.

## Como usar

```powershell
iniciar_hermes.bat
```

O script abre a janela do HERMES, que sobe o servidor em `http://localhost:8790`. Pelo celular, com o Tailscale ligado nos dois, use o endereço que aparece no fim do Roteiro.

Desenvolvimento:

```powershell
uv run pytest
uv run hermes                 # backend na porta 8790
uv run hermes-janela          # janela própria (sobe o backend se precisar)
cd frontend; npm run dev      # frontend com recarga automática, repassa /api ao backend
```

## Integrações

- **GAIA:** o botão "Viagens" do Painel abre a janela do HERMES, "planeja uma viagem pro Japão" pela Gala começa ou abre a viagem, e a GAIA chama a vigia uma vez por dia e leva os avisos de preço para o Discord. Sem a GAIA, o HERMES funciona normalmente: abre pelo `iniciar_hermes.bat` e mostra os avisos na própria tela. As contas extras do Groq da GAIA servem de reserva para a tradução.
- **Fontes abertas:** Wikidata, Wikipedia, Wikivoyage, Wikimedia Commons, OpenStreetMap e Open-Meteo alimentam o catálogo, os resumos e o clima. Sem rede, o que já foi importado continua disponível.
- **Preços:** servidores MCP públicos da Kiwi (passagens) e da Trivago (hotéis), mais o câmbio do Frankfurter. Sem eles, o custo da viagem fica só com as estimativas diárias.
- **Groq:** traduz descrições e escreve resumos curtos. Sem chave, o deck mostra o texto na língua original.

## Logs

`%LOCALAPPDATA%\Ecossistema\HERMES\Logs\AAAA-MM-DD.log`, um arquivo por dia, guardado por 30 dias. Servidor, vigia diária e janela gravam no mesmo arquivo.

## Documentação

- [docs/FUNCIONALIDADES.md](docs/FUNCIONALIDADES.md): o que o HERMES faz hoje.
- [docs/ARQUITETURA.md](docs/ARQUITETURA.md): módulos, banco, proveniência e decisões técnicas.
- [docs/FONTES_DE_DADOS.md](docs/FONTES_DE_DADOS.md): fontes avaliadas, as que entram e as descartadas.
- [docs/TODO.md](docs/TODO.md): fases e pendências.
- [CHANGELOG.md](CHANGELOG.md): histórico de versões.
- [Padrão dos projetos](../Project-GAIA/docs/PADRAO_PROJETOS.md): estrutura, versão, logs e git do ecossistema.

## Situação atual

Versão 0.25.0, em uso pessoal. Cobre da descoberta ao custo da viagem, com a vigia de preço. O que falta está em [docs/TODO.md](docs/TODO.md).

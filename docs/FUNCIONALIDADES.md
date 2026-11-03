# Funcionalidades - Project HERMES

Estado atual do que o HERMES faz. Para o que ainda vai ser feito, ver [TODO.md](TODO.md).

## Versão 0.1.0 (Fase 0: Fundação)

### Tela de verificação

Abre em `http://localhost:8790` (ou pelo IP do PC, no celular).

- **Cabeçalho:** mostra a versão do app e do esquema do banco, ou o erro se o backend não responder.
- **Países:** um botão por país configurado em `config/paises.json` (hoje só o Japão).
- **Importar catálogo:** roda os provedores de lugares habilitados para o país e grava o resultado. Hoje o único provedor é o de exemplo, com três lugares fixos (Fushimi Inari-taisha, Akihabara e Dotonbori).
- **Lista de atrações:** categoria, nome, descrição e a fonte de cada uma (provedor, tipo e licença).

Ainda não há deck de cards, reações pela interface, perfil de viagem nem roteiro.

### Backend

- API local na porta `8790` (rotas em [ARQUITETURA.md](ARQUITETURA.md#api-fase-0)).
- Banco SQLite em `data/hermes.db`, criado na primeira execução.
- Reimportar o catálogo atualiza as atrações sem apagar reações.

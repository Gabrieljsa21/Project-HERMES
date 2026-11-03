export type Saude = { status: string; versao: string; esquema: number }

export type Pais = { codigo: string; nome: string; moeda: string; atracoes: number }

export type Categoria = { codigo: string; nome: string }

export type TipoReacao = 'curtir' | 'descartar' | 'talvez' | 'ja_conheco'

export type Importacao = {
  situacao: 'parada' | 'importando' | 'concluida' | 'erro'
  mensagem?: string
  resultado?: { cidades: number; atracoes: number }
}

export type Perfil = { definido: boolean; pesos: Record<string, number> }

export type Regiao = {
  dias: number | null
  cidade_base: string | null
  raio_km: number | null
}

export type Cidade = { chave: string; nome: string; regiao: string | null; populacao: number | null }

export type Viagem = Regiao & {
  id: number
  pais: string
  nome: string
  criado_em: string
  cidade_base_nome?: string | null
  curtidas?: number
  reacoes?: number | Record<TipoReacao, number>
  atracoes?: number
}

type Origem = { provedor: string | null; url: string | null; licenca: string | null }

export type Card = {
  chave: string
  nome: string
  descricao: string | null
  categoria: string
  categoria_nome: string
  cidade: string | null
  regiao: string | null
  reacao: TipoReacao | null
  exploracao?: boolean
  distancia_km: number | null
  fonte: Origem
  fonte_descricao: Origem | null
  traducao: { modelo: string } | null
  imagem: { url: string; autor: string | null; licenca: string | null; pagina: string | null } | null
}

async function pedir<T>(caminho: string, metodo = 'GET', corpo?: unknown): Promise<T> {
  const resposta = await fetch(caminho, {
    method: metodo,
    headers: corpo === undefined ? undefined : { 'Content-Type': 'application/json' },
    body: corpo === undefined ? undefined : JSON.stringify(corpo),
  })
  if (!resposta.ok) {
    let detalhe = ''
    try {
      detalhe = (await resposta.json()).detail ?? ''
    } catch {
      // resposta sem JSON
    }
    throw new Error(detalhe || `${metodo} ${caminho}: ${resposta.status}`)
  }
  return resposta.json() as Promise<T>
}

function consulta(parametros: Record<string, string | number | undefined>): string {
  const busca = new URLSearchParams()
  for (const [nome, valor] of Object.entries(parametros)) {
    if (valor !== undefined && valor !== '') busca.set(nome, String(valor))
  }
  const texto = busca.toString()
  return texto ? `?${texto}` : ''
}

const codificar = encodeURIComponent

export const api = {
  saude: () => pedir<Saude>('/api/saude'),
  paises: () => pedir<Pais[]>('/api/paises'),
  categorias: () => pedir<Categoria[]>('/api/categorias'),
  importar: (pais: string) => pedir<Importacao>(`/api/paises/${pais}/importar`, 'POST'),
  importacao: (pais: string) => pedir<Importacao>(`/api/paises/${pais}/importacao`),
  perfil: () => pedir<Perfil>('/api/perfil'),
  definirInteresses: (categorias: string[]) => pedir<Perfil>('/api/perfil/interesses', 'PUT', { categorias }),
  viagens: () => pedir<Viagem[]>('/api/viagens'),
  viagem: (id: number) => pedir<Viagem & { reacoes: Record<TipoReacao, number> }>(`/api/viagens/${id}`),
  criarViagem: (pais: string, nome: string, regiao: Regiao) =>
    pedir<Viagem>('/api/viagens', 'POST', { pais, nome, ...regiao }),
  ajustarViagem: (id: number, regiao: Regiao) =>
    pedir<Viagem & { reacoes: Record<TipoReacao, number> }>(`/api/viagens/${id}`, 'PATCH', regiao),
  cidades: (pais: string) => pedir<Cidade[]>(`/api/paises/${pais}/cidades`),
  deck: (id: number, filtros: { categoria?: string; busca?: string; excluir?: string[] }) =>
    pedir<Card[]>(`/api/viagens/${id}/deck${consulta({
      quantidade: 8, categoria: filtros.categoria, busca: filtros.busca, excluir: filtros.excluir?.join(','),
    })}`),
  cards: (id: number, reacao: TipoReacao) => pedir<Card[]>(`/api/viagens/${id}/cards${consulta({ reacao })}`),
  reagir: (id: number, chave: string, tipo: TipoReacao) =>
    pedir<{ ok: boolean }>(`/api/viagens/${id}/reacoes`, 'POST', { chave, tipo }),
  desfazer: (id: number, chave: string) =>
    pedir<{ ok: boolean }>(`/api/viagens/${id}/reacoes/${codificar(chave)}`, 'DELETE'),
  detalhes: (id: number, chave: string) =>
    pedir<{ contou: boolean }>(`/api/viagens/${id}/detalhes/${codificar(chave)}`, 'POST'),
}

export const ROTULOS_REACAO: Record<TipoReacao, string> = {
  curtir: 'Curtir',
  descartar: 'Descartar',
  talvez: 'Talvez',
  ja_conheco: 'Já conheço',
}

export type Saude = { status: string; versao: string; esquema: number }

export type Pais = { codigo: string; nome: string; moeda: string }

export type Atracao = {
  chave: string
  nome: string
  descricao: string | null
  categoria: string
  latitude: number | null
  longitude: number | null
  fonte: string | null
  fonte_tipo: string | null
  licenca: string | null
  fonte_url: string | null
}

async function pedir<T>(caminho: string, metodo = 'GET'): Promise<T> {
  const resposta = await fetch(caminho, { method: metodo })
  if (!resposta.ok) {
    throw new Error(`${metodo} ${caminho}: ${resposta.status}`)
  }
  return resposta.json() as Promise<T>
}

export const api = {
  saude: () => pedir<Saude>('/api/saude'),
  paises: () => pedir<Pais[]>('/api/paises'),
  atracoes: (pais: string) => pedir<Atracao[]>(`/api/paises/${pais}/atracoes`),
  importar: (pais: string) => pedir<{ importadas: number }>(`/api/paises/${pais}/importar`, 'POST'),
}

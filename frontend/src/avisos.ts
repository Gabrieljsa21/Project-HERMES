import { api, type Aviso } from './api'

export type GrupoAvisos = { chave: string; ultimo: Aviso; ids: number[] }

// Um grupo por assunto: a passagem que caiu três dias seguidos é um aviso só, o mais novo.
// Prazo é sempre um assunto próprio. A API manda do mais novo ao mais antigo.
export function agrupar(avisos: Aviso[]): GrupoAvisos[] {
  const grupos = new Map<string, GrupoAvisos>()
  for (const aviso of avisos) {
    const chave = aviso.tipo === 'preco' ? `preco-${aviso.alvo_id ?? 'v'}-${aviso.viagem_id ?? ''}` : `aviso-${aviso.id}`
    const grupo = grupos.get(chave)
    if (grupo) grupo.ids.push(aviso.id)
    else grupos.set(chave, { chave, ultimo: aviso, ids: [aviso.id] })
  }
  return [...grupos.values()]
}

export function marcarLidos(grupos: GrupoAvisos[]): Promise<unknown> {
  return Promise.all(grupos.flatMap((g) => g.ids).map((id) => api.avisoLido(id)))
}

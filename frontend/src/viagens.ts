import type { Viagem } from './api'
import type { Etapa } from './componentes/Etapas'

const MESES = ['jan.', 'fev.', 'mar.', 'abr.', 'maio', 'jun.', 'jul.', 'ago.', 'set.', 'out.', 'nov.', 'dez.']
const UM_DIA = 86_400_000

function dia(iso: string): number {
  return Date.UTC(Number(iso.slice(0, 4)), Number(iso.slice(5, 7)) - 1, Number(iso.slice(8, 10)))
}

function hoje(): number {
  const agora = new Date()
  return Date.UTC(agora.getFullYear(), agora.getMonth(), agora.getDate())
}

export function mesDaViagem(v: Viagem): string {
  if (v.inicio) return `${MESES[Number(v.inicio.slice(5, 7)) - 1]} ${v.inicio.slice(0, 4)}`
  return [v.mes ? MESES[v.mes - 1] : null, v.ano].filter(Boolean).join(' ') || 'Sem data'
}

// "15 a 21/09/2027", ou "29/09 a 05/10/2027" quando muda o mês.
export function periodo(v: Viagem): string {
  if (!v.inicio) return [mesDaViagem(v), v.dias ? `${v.dias} dias` : null].filter(Boolean).join(' · ')
  const fim = new Date(dia(v.inicio) + ((v.dias ?? 1) - 1) * UM_DIA).toISOString()
  const [d1, m1] = [v.inicio.slice(8, 10), v.inicio.slice(5, 7)]
  const [d2, m2] = [fim.slice(8, 10), fim.slice(5, 7)]
  const ate = `${d2}/${m2}/${fim.slice(0, 4)}`
  if (d1 === d2 && m1 === m2) return ate
  return `${m1 === m2 ? d1 : `${d1}/${m1}`} a ${ate}`
}

export function contagem(v: Viagem): string | null {
  if (!v.inicio) return null
  const faltam = Math.round((dia(v.inicio) - hoje()) / UM_DIA)
  if (faltam > 1) return `Faltam ${faltam.toLocaleString('pt-BR')} dias`
  if (faltam === 1) return 'É amanhã'
  if (faltam === 0) return 'É hoje'
  return faltam > -(v.dias ?? 1) ? 'Em viagem' : 'Já foi'
}

export function resumo(v: Viagem): string {
  const lugares = v.curtidas ?? 0
  const escolhas = [v.voo && 'voo', v.hospedagem && 'hotel'].filter(Boolean)
  return [
    lugares === 1 ? '1 lugar' : `${lugares.toLocaleString('pt-BR')} lugares`,
    escolhas.length ? `${escolhas.join(' e ')} ${escolhas.length > 1 ? 'escolhidos' : 'escolhido'}` : null,
  ].filter(Boolean).join(' · ')
}

// A próxima a acontecer; sem data marcada, a mais nova (a API manda da mais nova à mais antiga).
export function emDestaque(viagens: Viagem[]): Viagem | null {
  const futuras = viagens.filter((v) => v.inicio && dia(v.inicio) + (v.dias ?? 1) * UM_DIA > hoje())
  futuras.sort((a, b) => dia(a.inicio ?? '') - dia(b.inicio ?? ''))
  return futuras[0] ?? viagens.find((v) => !v.inicio) ?? viagens[0] ?? null
}

// "Continuar" volta para a etapa em que o usuário parou nesta janela.
const chave = (id: number) => `hermes.etapa.${id}`

export function guardarEtapa(id: number, etapa: Etapa): void {
  localStorage.setItem(chave(id), etapa)
}

export function ultimaEtapa(id: number): Etapa {
  return (localStorage.getItem(chave(id)) as Etapa | null) ?? 'descobrir'
}

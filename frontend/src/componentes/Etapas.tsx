export type Etapa = 'descobrir' | 'revisar' | 'quando' | 'roteiro' | 'orcamento' | 'antes'

// Etapas da viagem, na ordem, como num checkout. As que ainda não existem
// aparecem apagadas, com "em breve", para o usuário saber o que vem depois.
export const ETAPAS: { codigo: Etapa; nome: string; pronta: boolean }[] = [
  { codigo: 'descobrir', nome: 'Descobrir', pronta: true },
  { codigo: 'revisar', nome: 'Revisar', pronta: true },
  { codigo: 'quando', nome: 'Quando ir', pronta: true },
  { codigo: 'roteiro', nome: 'Roteiro', pronta: true },
  { codigo: 'orcamento', nome: 'Hospedagem e custo', pronta: true },
  { codigo: 'antes', nome: 'Antes de ir', pronta: true },
]

export function proximaEtapa(atual: Etapa): (typeof ETAPAS)[number] | null {
  const posicao = ETAPAS.findIndex((e) => e.codigo === atual)
  return ETAPAS[posicao + 1] ?? null
}

export function etapaAnterior(atual: Etapa): (typeof ETAPAS)[number] | null {
  const posicao = ETAPAS.findIndex((e) => e.codigo === atual)
  return posicao > 0 ? ETAPAS[posicao - 1] : null
}

type Props = { atual: Etapa; aoIr: (etapa: Etapa) => void }

export default function Etapas({ atual, aoIr }: Props) {
  const posicaoAtual = ETAPAS.findIndex((e) => e.codigo === atual)
  return (
    <nav className="etapas" aria-label="Etapas da viagem">
      <ol>
        {ETAPAS.map((etapa, posicao) => {
          const estado = posicao === posicaoAtual ? 'atual' : posicao < posicaoAtual ? 'feita' : 'futura'
          return (
            <li key={etapa.codigo} className={`etapa ${estado}${etapa.pronta ? '' : ' em-breve'}`}>
              <button
                disabled={!etapa.pronta || posicao === posicaoAtual}
                onClick={() => aoIr(etapa.codigo)}
                aria-current={posicao === posicaoAtual ? 'step' : undefined}
              >
                <span className="marca">{estado === 'feita' ? '✓' : posicao + 1}</span>
                <span className="nome">{etapa.nome}</span>
                {!etapa.pronta && <span className="breve">em breve</span>}
              </button>
            </li>
          )
        })}
      </ol>
    </nav>
  )
}

// Barra fixa no fim da tela: voltar uma etapa e avançar (a ação principal).
export function RodapeEtapa({ atual, aoIr }: Props) {
  const anterior = etapaAnterior(atual)
  const proxima = proximaEtapa(atual)
  return (
    <div className="rodape-etapa">
      {anterior ? (
        <button className="secundario" onClick={() => aoIr(anterior.codigo)}>← {anterior.nome}</button>
      ) : <span />}
      {proxima && (
        <button disabled={!proxima.pronta} onClick={() => aoIr(proxima.codigo)}>
          {proxima.pronta ? `Próximo: ${proxima.nome} →` : `${proxima.nome} (em breve)`}
        </button>
      )}
    </div>
  )
}

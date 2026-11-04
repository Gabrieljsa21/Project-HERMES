import type { Viagem } from '../api'
import Etapas, { RodapeEtapa, type Etapa } from '../componentes/Etapas'
import QuandoIr from '../componentes/QuandoIr'

type Props = {
  viagem: Viagem
  aoInicio: () => void
  aoIrEtapa: (etapa: Etapa) => void
}

// Etapa 3: quando ir (melhores meses, calendário e conflitos).
export default function Quando({ viagem, aoInicio, aoIrEtapa }: Props) {
  return (
    <div className="tela-etapa">
      <header className="barra">
        <button className="secundario" onClick={aoInicio}>Início</button>
        <strong>{viagem.nome}</strong>
        <span className="espaco-barra" />
      </header>
      <Etapas atual="quando" aoIr={aoIrEtapa} />
      <QuandoIr viagem={viagem} />
      <RodapeEtapa atual="quando" aoIr={aoIrEtapa} />
    </div>
  )
}

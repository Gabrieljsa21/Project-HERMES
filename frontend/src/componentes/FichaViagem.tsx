import { useState } from 'react'
import { api, type Viagem } from '../api'
import Folha from './Folha'
import { CreditoFoto } from './Foto'

type Props = { viagem: Viagem; aoFechar: () => void; aoExcluir: (viagem: Viagem) => void }

// Excluir pede um segundo clique: as reações da viagem somem e não dá para desfazer.
export default function FichaViagem({ viagem, aoFechar, aoExcluir }: Props) {
  const [confirmando, setConfirmando] = useState(false)
  const [erro, setErro] = useState<string | null>(null)

  async function excluir() {
    try {
      await api.excluirViagem(viagem.id)
      aoExcluir(viagem)
    } catch (e) {
      setErro((e as Error).message)
    }
  }

  return (
    <Folha titulo={viagem.nome} aoFechar={aoFechar}>
      {erro && <p className="alerta-evento">{erro}</p>}
      {confirmando ? (
        <>
          <p>Apaga também as reações e o roteiro.</p>
          <div className="acoes-folha">
            <button className="secundario" onClick={() => setConfirmando(false)}>Cancelar</button>
            <button className="perigo" onClick={excluir}>Excluir de vez</button>
          </div>
        </>
      ) : (
        <button className="secundario" onClick={() => setConfirmando(true)}>Excluir viagem</button>
      )}
      <CreditoFoto foto={viagem.foto} />
    </Folha>
  )
}

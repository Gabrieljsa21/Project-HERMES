import { useEffect, useState } from 'react'
import { api, type Importacao } from '../api'

// Dispara (uma vez por tela) a pesquisa de dias de fechamento, horários e reservas dos lugares
// curtidos e acompanha o andamento. Devolve a mensagem para mostrar, ou null quando não há
// pesquisa rodando; ao terminar, chama `aoTerminar` para a tela recarregar.
export function usePraticos(viagemId: number, pendentes: number, aoTerminar: () => void): string | null {
  const [mensagem, setMensagem] = useState<string | null>(null)
  const [disparado, setDisparado] = useState(false)

  useEffect(() => {
    if (disparado || pendentes === 0) return
    setDisparado(true)
    let espera: ReturnType<typeof setTimeout>
    let vivo = true
    const acompanhar = (estado: Importacao) => {
      if (!vivo) return
      if (estado.situacao === 'importando') {
        setMensagem(estado.mensagem ?? 'Conferindo horários e reservas...')
        espera = setTimeout(() => api.estadoPraticos(viagemId).then(acompanhar).catch(() => setMensagem(null)), 4000)
      } else {
        setMensagem(null)
        if (estado.situacao === 'concluida') aoTerminar()
      }
    }
    api.conferirPraticos(viagemId).then(acompanhar).catch(() => setMensagem(null))
    return () => {
      vivo = false
      clearTimeout(espera)
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [viagemId, pendentes > 0])

  return mensagem
}

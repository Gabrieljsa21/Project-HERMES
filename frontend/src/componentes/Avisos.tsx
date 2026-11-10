import { useEffect, useState } from 'react'
import { api, type Aviso } from '../api'

type Props = { viagem?: number }

// Avisos não lidos do HERMES (a passagem caiu, o prazo de uma reserva chegou). Sem `viagem`,
// mostra os de todas as viagens, com o nome de cada uma no texto.
export default function Avisos({ viagem }: Props) {
  const [avisos, setAvisos] = useState<Aviso[]>([])

  useEffect(() => {
    api.avisos(viagem).then(setAvisos).catch(() => setAvisos([]))
  }, [viagem])

  function lido(aviso: Aviso) {
    setAvisos((lista) => lista.filter((a) => a.id !== aviso.id))    // some na hora
    api.avisoLido(aviso.id).catch(() => undefined)
  }

  if (!avisos.length) return null
  return (
    <ul className="avisos">
      {avisos.map((a) => (
        <li key={a.id} className={`aviso-item ${a.tipo}`}>
          <span>
            {a.texto}
            {a.link && <> <a href={a.link} target="_blank" rel="noreferrer">Abrir</a></>}
          </span>
          <button className="secundario pequeno" onClick={() => lido(a)}>Ok</button>
        </li>
      ))}
    </ul>
  )
}

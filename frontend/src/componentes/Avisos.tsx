import { useEffect, useState } from 'react'
import { api, type Aviso, type Destino } from '../api'
import { agrupar, marcarLidos, type GrupoAvisos } from '../avisos'
import { dataCurta, reais } from '../formato'

type ListaProps = { grupos: GrupoAvisos[]; destinos?: Destino[]; aoLer: (grupo: GrupoAvisos) => void }

export function ListaAvisos({ grupos, destinos = [], aoLer }: ListaProps) {
  return (
    <ul className="avisos">
      {grupos.map((grupo) => {
        const { ultimo } = grupo
        const recorde = destinos.find((d) => d.id === ultimo.alvo_id)?.recorde
        return (
          <li key={grupo.chave} className="aviso-item">
            <span>
              {recorde ? (
                <>
                  <strong>{ultimo.viagem}: {reais(recorde.total)}</strong><br />
                  <span className="estado">Menor preço já visto, em {dataCurta(recorde.dia)}</span>
                </>
              ) : ultimo.texto}
              {ultimo.link && <> <a href={ultimo.link} target="_blank" rel="noreferrer">Abrir</a></>}
            </span>
            <button className="secundario pequeno" onClick={() => aoLer(grupo)}>Ok</button>
          </li>
        )
      })}
    </ul>
  )
}

// Avisos não lidos de uma viagem, nas etapas Hospedagem e Antes de ir.
export default function Avisos({ viagem }: { viagem: number }) {
  const [avisos, setAvisos] = useState<Aviso[]>([])

  useEffect(() => {
    api.avisos(viagem).then(setAvisos).catch(() => setAvisos([]))
  }, [viagem])

  function ler(grupo: GrupoAvisos) {
    setAvisos((lista) => lista.filter((a) => !grupo.ids.includes(a.id)))    // some na hora
    marcarLidos([grupo]).catch(() => undefined)
  }

  return avisos.length ? <ListaAvisos grupos={agrupar(avisos)} aoLer={ler} /> : null
}

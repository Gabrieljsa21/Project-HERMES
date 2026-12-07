import { useState } from 'react'
import { api, type MaisBarato as Dados } from '../api'

const INFO = 'Os destinos com a passagem de ida e volta mais barata saindo de São Paulo, daqui a dois meses e por ' +
  'duas semanas, pelo Skiplagged. Serve para quando o país ainda não está decidido. Sem voo de "cidade escondida".'

function reais(valor: number): string {
  return valor.toLocaleString('pt-BR', { style: 'currency', currency: 'BRL', maximumFractionDigits: 0 })
}

function data(iso: string): string {
  return `${iso.slice(8, 10)}/${iso.slice(5, 7)}`
}

// Para onde é mais barato voar: busca só quando o usuário pede (a consulta leva uns segundos).
export default function MaisBarato() {
  const [dados, setDados] = useState<Dados | null>(null)
  const [buscando, setBuscando] = useState(false)
  const [erro, setErro] = useState<string | null>(null)

  async function buscar() {
    setBuscando(true)
    setErro(null)
    try {
      setDados(await api.maisBarato())
    } catch (e) {
      setErro((e as Error).message)
    } finally {
      setBuscando(false)
    }
  }

  return (
    <section className="bloco">
      <h2>Mais barato <span className="ajuda-titulo" title={INFO}>ⓘ</span></h2>
      {!dados && (
        <button className="secundario" onClick={buscar} disabled={buscando}>
          {buscando ? 'Buscando...' : 'Ver destinos'}
        </button>
      )}
      {erro && <p className="alerta-evento">{erro}</p>}
      {dados && (
        <>
          <p className="estado">{dados.origem} · {data(dados.ida)} a {data(dados.volta)}</p>
          <ul className="lista destinos">
            {dados.destinos.map((d) => (
              <li key={d.link} className="linha-destino">
                <span>
                  <strong>{d.destino}</strong>
                  <span className="estado"> {d.regiao}{d.aeroporto ? ` · ${d.aeroporto}` : ''}</span>
                </span>
                <span className="precos-destino">
                  <a href={d.link} target="_blank" rel="noreferrer">{reais(d.preco)}</a>
                </span>
              </li>
            ))}
          </ul>
        </>
      )}
    </section>
  )
}

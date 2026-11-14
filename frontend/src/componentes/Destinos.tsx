import { useEffect, useState } from 'react'
import { api, type Destino } from '../api'

const AEROPORTOS: Record<string, string> = {
  PLU: 'Cidade', CNF: 'Confins', PLU: 'Pampulha', GRU: 'Guarulhos', CGH: 'Congonhas', VCP: 'Viracopos',
}

const INFO = 'Uma vez por dia o HERMES busca a passagem mais barata para cada destino, saindo dos aeroportos ' +
  'listados, com ida de 1 a 6 meses à frente. Quando ela fica abaixo do menor preço já registrado, avisa aqui e no Discord.'

function reais(valor: number): string {
  return valor.toLocaleString('pt-BR', { style: 'currency', currency: 'BRL', maximumFractionDigits: 0 })
}

function data(iso: string | null): string {
  return iso ? `${iso.slice(8, 10)}/${iso.slice(5, 7)}` : '?'
}

// Passagens vigiadas sem data marcada (Japão, SP, Curitiba): o menor preço de hoje e o recorde.
export default function Destinos() {
  const [lista, setLista] = useState<Destino[] | null>(null)

  useEffect(() => {
    api.destinos().then(setLista).catch(() => setLista([]))
  }, [])

  function alternar(destino: Destino) {
    setLista((atual) => atual?.map((d) => (d.id === destino.id ? { ...d, ativo: !d.ativo } : d)) ?? null)
    api.ativarDestino(destino.id, !destino.ativo).catch(() => undefined)
  }

  if (!lista?.length) return null
  return (
    <section className="bloco">
      <h2>Passagens <span className="ajuda-titulo" title={INFO}>ⓘ</span></h2>
      <ul className="lista destinos">
        {lista.map((d) => (
          <li key={d.id} className={d.ativo ? 'linha-destino' : 'linha-destino desligado'}>
            <label className="interruptor-noite">
              <input type="checkbox" checked={d.ativo} onChange={() => alternar(d)} aria-label={`Vigiar ${d.nome}`} />
              <span>
                <strong>{d.nome}</strong>
                <span className="estado">
                  {d.origens.split(',').map((o) => AEROPORTOS[o] ?? o).join(', ')} · {d.noites_min} a {d.noites_max} noites
                </span>
              </span>
            </label>
            <span className="precos-destino">
              {d.ultimo ? (
                <>
                  {d.ultimo.link ? <a href={d.ultimo.link} target="_blank" rel="noreferrer">{reais(d.ultimo.preco)}</a>
                    : <strong>{reais(d.ultimo.preco)}</strong>}
                  <span className="estado">
                    {data(d.ultimo.ida)} a {data(d.ultimo.volta)}
                    {d.recorde && d.recorde.preco < d.ultimo.preco ? ` · menor já visto ${reais(d.recorde.preco)}`
                      : d.dias_acompanhados > 1 ? ' · menor já visto' : ''}
                  </span>
                </>
              ) : <span className="estado">Primeira busca hoje</span>}
            </span>
          </li>
        ))}
      </ul>
    </section>
  )
}

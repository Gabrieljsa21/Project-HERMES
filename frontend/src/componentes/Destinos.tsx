import { useEffect, useState } from 'react'
import { api, type Destino } from '../api'

const INFO = 'Uma vez por dia o HERMES busca a viagem mais barata para cada destino, com ida de 1 a 6 meses à ' +
  'frente. O preço é o total: passagem mais o ônibus ou app de Cidade até o aeroporto, ida e volta (estimativa). ' +
  'Quando o total fica abaixo do menor já registrado, avisa aqui e no Discord.'

function reais(valor: number): string {
  return valor.toLocaleString('pt-BR', { style: 'currency', currency: 'BRL', maximumFractionDigits: 0 })
}

function data(iso: string | null): string {
  return iso ? `${iso.slice(8, 10)}/${iso.slice(5, 7)}` : '?'
}

// Viagens vigiadas sem data marcada (Japão, SP, Curitiba): o menor custo total de hoje e o recorde.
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
        {lista.map((d) => {
          const hoje = d.ultimo
          return (
            <li key={d.id} className={d.ativo ? 'linha-destino' : 'linha-destino desligado'}>
              <label className="interruptor-noite">
                <input type="checkbox" checked={d.ativo} onChange={() => alternar(d)} aria-label={`Vigiar ${d.nome}`} />
                <span>
                  <strong>{d.nome}</strong>
                  <span className="estado">{d.origens_nomes.join(', ')} · {d.noites_min} a {d.noites_max} noites</span>
                </span>
              </label>
              <span className="precos-destino">
                {hoje ? (
                  <>
                    {hoje.link ? <a href={hoje.link} target="_blank" rel="noreferrer">{reais(hoje.total)}</a>
                      : <strong>{reais(hoje.total)}</strong>}
                    <span className="estado"
                      title={hoje.terra ? `Passagem ${reais(hoje.preco)} + trajeto até o aeroporto ${reais(hoje.terra)}` : undefined}>
                      {hoje.origem_nome} · {data(hoje.ida)} a {data(hoje.volta)}
                    </span>
                    {d.recorde && d.recorde.total < hoje.total && (
                      <span className="estado">menor já visto {reais(d.recorde.total)}</span>
                    )}
                  </>
                ) : <span className="estado">Primeira busca hoje</span>}
              </span>
            </li>
          )
        })}
      </ul>
    </section>
  )
}

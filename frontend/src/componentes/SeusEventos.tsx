import { api, nomesDosMeses, type EventoAvaliado, type Viagem } from '../api'

function data(iso: string): string {
  return `${iso.slice(8, 10)}/${iso.slice(5, 7)}/${iso.slice(0, 4)}`
}

function periodo(inicio: string, fim: string | null): string {
  return !fim || fim === inicio ? data(inicio) : `${data(inicio).slice(0, 5)} a ${data(fim)}`
}

type Props = {
  viagem: Viagem
  eventos: EventoAvaliado[]
  raio: number | null
  conferindo: string | null
  aoMudar: () => void
}

// Eventos curtidos: a próxima edição (data, local, fonte) e a estrela de imperdível,
// que faz o evento pesar bem mais na escolha do mês.
export default function SeusEventos({ viagem, eventos, raio, conferindo, aoMudar }: Props) {
  async function alternar(evento: EventoAvaliado) {
    await (evento.imperdivel ? api.desmarcarImperdivel(viagem.id, evento.chave) : api.marcarImperdivel(viagem.id, evento.chave))
    aoMudar()
  }

  if (eventos.length === 0) return null
  return (
    <section className="seus-eventos">
      <h3>Seus eventos</h3>
      <p className="estado">Marque com ★ os imperdíveis: eles pesam bem mais na escolha do mês.</p>
      {conferindo && <p className="aviso-pesquisa">{conferindo}</p>}
      <ul>
        {eventos.map((e) => {
          const fora = e.edicao?.distancia_km != null && raio != null && e.edicao.distancia_km > raio
          return (
            <li key={e.chave} className={e.imperdivel ? 'evento imperdivel' : 'evento'}>
              <button
                className="estrela"
                onClick={() => alternar(e)}
                aria-pressed={e.imperdivel}
                title={e.imperdivel ? 'Tirar dos imperdíveis' : 'Marcar como imperdível\nO evento pesa mais na escolha do mês e no roteiro.'}
              >
                {e.imperdivel ? '★' : '☆'}
              </button>
              <div className="info-evento">
                <strong>{e.nome}{e.reacao === 'talvez' ? ' (talvez)' : ''}</strong>
                {e.edicao ? (
                  <span className="estado">
                    {e.edicao.periodos.map((p) => periodo(p.inicio, p.fim)).join(' e ')}
                    {e.edicao.local || e.edicao.cidade ? ` · ${[e.edicao.local, e.edicao.cidade].filter(Boolean).join(', ')}` : ''}
                    {' · '}
                    <a href={e.edicao.fonte_url} target="_blank" rel="noreferrer">
                      {e.edicao.situacao === 'confirmada' ? 'data confirmada' : 'data estimada'}
                    </a>
                  </span>
                ) : (
                  <span className="estado">{nomesDosMeses(e.meses)}: mês tradicional, sem data oficial achada</span>
                )}
                {fora && (
                  <span className="alerta-evento">
                    A {e.edicao!.distancia_km} km do destino: fora do raio da viagem
                  </span>
                )}
              </div>
            </li>
          )
        })}
      </ul>
    </section>
  )
}

import type { QuandoIr } from '../api'

const SIGLAS = ['Jan', 'Fev', 'Mar', 'Abr', 'Mai', 'Jun', 'Jul', 'Ago', 'Set', 'Out', 'Nov', 'Dez']

// Cor da temperatura pela máxima média: frio, ameno, quente, muito quente.
function corTemperatura(tmax: number | null): string {
  if (tmax === null) return 'transparent'
  if (tmax < 12) return 'rgba(122, 167, 217, 0.35)'
  if (tmax < 22) return 'rgba(122, 167, 217, 0.12)'
  if (tmax < 28) return 'rgba(212, 175, 106, 0.22)'
  return 'rgba(217, 130, 111, 0.40)'
}

function intensidade(valor: number | null, maximo: number): number {
  return valor ? Math.min(valor / maximo, 1) : 0
}

function capitalizar(texto: string): string {
  return texto.charAt(0).toUpperCase() + texto.slice(1)
}

// Calendário do ano: clima da cidade base, temporadas do país e os eventos curtidos.
export default function CalendarioClima({ dados }: { dados: QuandoIr }) {
  const meses = dados.meses
  const temClima = meses.some((m) => m.clima)
  const temNeve = meses.some((m) => (m.clima?.neve_cm ?? 0) >= 0.5)

  return (
    <section className="calendario">
      <h3>Calendário do ano{dados.cidade ? ` em ${dados.cidade}` : ''}</h3>
      <div className="rolagem-calendario">
        <table>
          <thead>
            <tr>
              <th />
              {meses.map((m) => (
                <th key={m.mes} className={dados.recomendados.includes(m.mes) ? 'recomendado' : undefined}>
                  {SIGLAS[m.mes - 1]}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {temClima && (
              <>
                <tr>
                  <th>Temperatura</th>
                  {meses.map((m) => (
                    <td key={m.mes} style={{ background: corTemperatura(m.clima?.tmax ?? null) }}
                      title={m.clima ? `Mínima ${m.clima.tmin} °C, máxima ${m.clima.tmax} °C` : undefined}>
                      {m.clima ? `${Math.round(m.clima.tmin ?? 0)}–${Math.round(m.clima.tmax ?? 0)}°` : ''}
                    </td>
                  ))}
                </tr>
                <tr>
                  <th>Chuva</th>
                  {meses.map((m) => (
                    <td key={m.mes} title={m.clima ? `${m.clima.chuva_mm} mm no mês` : undefined}
                      style={{ background: `rgba(122, 167, 217, ${0.55 * intensidade(m.clima?.chuva_mm ?? null, 250)})` }}>
                      {m.clima?.chuva_mm ?? ''}
                    </td>
                  ))}
                </tr>
                {temNeve && (
                  <tr>
                    <th>Neve</th>
                    {meses.map((m) => {
                      const neve = m.clima?.neve_cm ?? 0
                      return (
                        <td key={m.mes} title={`${neve} cm no mês`}
                          style={{ background: `rgba(241, 239, 233, ${0.45 * intensidade(neve, 30)})` }}>
                          {neve >= 0.5 ? Math.round(neve) : ''}
                        </td>
                      )
                    })}
                  </tr>
                )}
              </>
            )}
            {dados.temporadas.map((t) => (
              <tr key={t.nome} title={t.texto}>
                <th>{capitalizar(t.nome)}</th>
                {meses.map((m) => {
                  const cheio = t.meses.includes(m.mes)
                  const parte = t.meses_parciais.includes(m.mes)
                  const classe = cheio || parte
                    ? `faixa ${t.efeito > 0 ? 'boa' : t.efeito < 0 ? 'ruim' : 'neutra'}${parte ? ' parcial' : ''}`
                    : undefined
                  return <td key={m.mes} className={classe} />
                })}
              </tr>
            ))}
            <tr>
              <th>Seus eventos</th>
              {meses.map((m) => {
                const curtidos = m.eventos.filter((e) => e.reacao === 'curtir')
                return (
                  <td key={m.mes} className={curtidos.length ? 'com-evento' : undefined}
                    title={m.eventos.map((e) => e.nome).join(', ') || undefined}>
                    {curtidos.length || ''}
                  </td>
                )
              })}
            </tr>
          </tbody>
        </table>
      </div>
      <p className="estado legenda">
        Temperatura em °C (mínima–máxima média) e chuva em mm por mês{temNeve ? ', neve em cm' : ''}. Faixa dourada
        ajuda, avermelhada atrapalha, clara pega só parte do mês. Passe o mouse para ver os detalhes. Mês com cabeçalho
        dourado: recomendado.
      </p>
    </section>
  )
}

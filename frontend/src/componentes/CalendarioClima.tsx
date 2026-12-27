import { useEffect, useState } from 'react'
import type { PrecosMes, QuandoIr } from '../api'
import { numero } from '../formato'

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

const INFO_HOTEL = 'Hotel por noite\nDiária média prevista pela Trivago na cidade base, na categoria mais barata. ' +
  'Serve para comparar os meses; o mais barato fica em dourado.'
const INFO_IDA = 'Passagem de ida\nA mais barata do mês, só de ida, nos meses recomendados e no escolhido.'

function milhar(valor: number): string {
  return valor >= 1000 ? `${numero(valor / 1000, 1)} mil` : String(valor)
}

// Linha de preço por mês, com o mais barato destacado.
function LinhaPreco({ rotulo, info, valores, ano, meses }: { rotulo: string; info: string; valores: Record<string, number>; ano: number; meses: QuandoIr['meses'] }) {
  const chave = (mes: number) => `${ano}-${String(mes).padStart(2, '0')}`
  const menor = Math.min(...Object.values(valores))
  return (
    <tr>
      <th>{rotulo} <span className="ajuda-titulo" title={info}>ⓘ</span></th>
      {meses.map((m) => {
        const valor = valores[chave(m.mes)]
        return (
          <td key={m.mes} className={valor === menor ? 'preco-menor' : undefined}
            title={valor ? `R$ ${numero(valor)}` : ''}>
            {valor ? milhar(valor) : ''}
          </td>
        )
      })}
    </tr>
  )
}

// Em janela estreita os 12 meses não cabem lado a lado: viram duas tabelas de seis.
function useEstreito(): boolean {
  const [estreito, setEstreito] = useState(() => window.matchMedia('(max-width: 640px)').matches)
  useEffect(() => {
    const consulta = window.matchMedia('(max-width: 640px)')
    const mudar = () => setEstreito(consulta.matches)
    consulta.addEventListener('change', mudar)
    return () => consulta.removeEventListener('change', mudar)
  }, [])
  return estreito
}

// Calendário do ano: clima da cidade base, temporadas do país, os eventos curtidos e o preço por mês.
export default function CalendarioClima({ dados, precos }: { dados: QuandoIr; precos: PrecosMes | null }) {
  const estreito = useEstreito()
  const metades = estreito ? [dados.meses.slice(0, 6), dados.meses.slice(6)] : [dados.meses]
  const temClima = dados.meses.some((m) => m.clima)
  const temNeve = dados.meses.some((m) => (m.clima?.neve_cm ?? 0) >= 0.5)

  return (
    <section className="calendario">
      <h3>Calendário do ano{dados.cidade ? ` em ${dados.cidade}` : ''}</h3>
      {metades.map((meses) => (
        <table key={meses[0]?.mes ?? 0}>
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
                      title={m.clima ? `Temperatura\nMínima ${numero(m.clima.tmin ?? 0, 1)} °C, máxima ${numero(m.clima.tmax ?? 0, 1)} °C` : ''}>
                      {m.clima ? `${Math.round(m.clima.tmin ?? 0)}–${Math.round(m.clima.tmax ?? 0)}°` : ''}
                    </td>
                  ))}
                </tr>
                <tr>
                  <th>Chuva</th>
                  {meses.map((m) => (
                    <td key={m.mes} title={m.clima ? `Chuva\n${numero(m.clima.chuva_mm ?? 0)} mm no mês` : ''}
                      style={{ background: `rgba(122, 167, 217, ${0.55 * intensidade(m.clima?.chuva_mm ?? null, 250)})` }}>
                      {m.clima?.chuva_mm != null ? numero(m.clima.chuva_mm) : ''}
                    </td>
                  ))}
                </tr>
                {temNeve && (
                  <tr>
                    <th>Neve</th>
                    {meses.map((m) => {
                      const neve = m.clima?.neve_cm ?? 0
                      return (
                        <td key={m.mes} title={`Neve\n${neve} cm no mês`}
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
              <tr key={t.nome} className="com-dica" title={`# ${capitalizar(t.nome)}\n${t.texto}`}>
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
                    title={m.eventos.length ? `Eventos do mês\n${m.eventos.map((e) => e.nome).join('\n')}` : ''}>
                    {curtidos.length || ''}
                  </td>
                )
              })}
            </tr>
            {precos && Object.keys(precos.hotel).length > 0 && (
              <LinhaPreco rotulo="Hotel/noite" info={INFO_HOTEL} valores={precos.hotel} ano={dados.ano} meses={meses} />
            )}
            {precos && Object.keys(precos.ida).length > 0 && (
              <LinhaPreco rotulo="Passagem (ida)" info={INFO_IDA} valores={precos.ida} ano={dados.ano} meses={meses} />
            )}
          </tbody>
        </table>
      ))}
      <p className="estado legenda">
        Temperatura em °C (mínima–máxima média) e chuva em mm por mês{temNeve ? ', neve em cm' : ''}. Faixa dourada
        ajuda, avermelhada atrapalha, clara pega só parte do mês. Passe o mouse para ver os detalhes. Mês com cabeçalho
        dourado: recomendado. Preços em reais.
      </p>
    </section>
  )
}

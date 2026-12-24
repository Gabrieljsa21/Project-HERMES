import { useCallback, useEffect, useState } from 'react'
import { api, type PrecosMes, type QuandoIr as Avaliacao, type Viagem } from '../api'
import CalendarioClima from './CalendarioClima'
import Planos from './Planos'
import SeusEventos from './SeusEventos'

function capitalizar(texto: string): string {
  return texto.charAt(0).toUpperCase() + texto.slice(1)
}

function reais(valor: number): string {
  return valor.toLocaleString('pt-BR', { style: 'currency', currency: 'BRL', maximumFractionDigits: 0 })
}

function chaveMes(ano: number, mes: number): string {
  return `${ano}-${String(mes).padStart(2, '0')}`
}

function rotuloNota(nota: number): string {
  return nota > 0 ? `+${nota}` : String(nota)
}

// Fase 2: os 12 meses para a viagem, os recomendados e o que não cabe junto.
export default function QuandoIr({ viagem }: { viagem: Viagem }) {
  const [dados, setDados] = useState<Avaliacao | null>(null)
  const [erro, setErro] = useState<string | null>(null)
  const [conferindo, setConferindo] = useState<string | null>(null)
  const [raio, setRaio] = useState<number | null>(null)
  const [visao, setVisao] = useState<'planos' | 'meses'>('planos')
  const [precos, setPrecos] = useState<PrecosMes | null>(null)

  const carregar = useCallback(() => {
    api.quando(viagem.id).then(setDados).catch((e: Error) => setErro(e.message))
  }, [viagem.id])

  useEffect(() => {
    carregar()
    api.viagem(viagem.id).then((v) => setRaio(v.raio_km)).catch(() => undefined)
  }, [carregar, viagem.id])

  // Preço por mês: consulta à parte, para a tela não esperar a Trivago e o Skiplagged.
  const mesesDoPreco = dados ? [...new Set([...dados.recomendados, ...(dados.mes_escolhido ? [dados.mes_escolhido] : [])])].join(',') : ''
  useEffect(() => {
    if (!mesesDoPreco) return
    api.precosMes(viagem.id, mesesDoPreco.split(',').map(Number)).then(setPrecos).catch(() => setPrecos(null))
  }, [mesesDoPreco, viagem.id])

  // Eventos sem data oficial: busca em segundo plano e recarrega ao terminar.
  const pendentes = dados?.edicoes_pendentes ?? 0
  useEffect(() => {
    if (!pendentes) return
    let ativo = true
    let espera: ReturnType<typeof setTimeout>
    const acompanhar = (estado: { situacao: string; mensagem?: string }) => {
      if (!ativo) return
      if (estado.situacao === 'importando') {
        setConferindo(`${estado.mensagem ?? 'Conferindo as datas oficiais'}...`)
        espera = setTimeout(() => api.estadoEdicoes(viagem.id).then(acompanhar).catch(() => setConferindo(null)), 3000)
      } else {
        setConferindo(null)
        if (estado.situacao === 'concluida') carregar()
      }
    }
    api.conferirEdicoes(viagem.id).then(acompanhar).catch(() => setConferindo(null))
    return () => {
      ativo = false
      clearTimeout(espera)
    }
  }, [pendentes, viagem.id, carregar])

  if (erro) return <div className="aviso erro">{erro}</div>
  if (!dados) return <p className="estado">Calculando o clima e as temporadas...</p>

  const recomendados = dados.recomendados.map((n) => dados.meses[n - 1])

  return (
    <div className="quando-ir">
      <section className="resumo-quando">
        <div className="cabeca-resumo">
          <span className="categoria">Quando ir{dados.cidade ? `, a partir de ${dados.cidade}` : ''}</span>
          <div className="alternador" role="tablist">
            <button role="tab" aria-selected={visao === 'planos'} className={visao === 'planos' ? 'ativo' : ''}
              onClick={() => setVisao('planos')}>Planos por evento</button>
            <button role="tab" aria-selected={visao === 'meses'} className={visao === 'meses' ? 'ativo' : ''}
              onClick={() => setVisao('meses')}>Melhores meses</button>
          </div>
        </div>
        {visao === 'planos' ? (
          <Planos viagem={viagem} planos={dados.planos} dias={dados.dias} mesEscolhido={dados.mes_escolhido}
            inicio={dados.inicio} aoEscolher={carregar} />
        ) : (
          <div className="meses-recomendados">
            {recomendados.map((m, posicao) => (
              <div key={m.mes} className={posicao === 0 ? 'mes-recomendado primeiro' : 'mes-recomendado'}>
                <strong>{capitalizar(m.nome)}</strong>
                <span>{m.eventos.length ? m.eventos.map((e) => e.nome).join(', ') : 'sem eventos curtidos'}</span>
                {precos && (
                  <span className="estado">
                    {[precos.hotel[chaveMes(dados.ano, m.mes)] && `hotel ${reais(precos.hotel[chaveMes(dados.ano, m.mes)])}/noite`,
                      precos.ida[chaveMes(dados.ano, m.mes)] && `ida ${reais(precos.ida[chaveMes(dados.ano, m.mes)])}`]
                      .filter(Boolean).join(' · ')}
                  </span>
                )}
              </div>
            ))}
          </div>
        )}
        {!dados.cidade && <p className="estado">Defina o destino da viagem para o HERMES usar o clima da cidade.</p>}
        {dados.erro_clima && <p className="estado">{dados.erro_clima}</p>}
      </section>

      <SeusEventos viagem={viagem} eventos={dados.eventos} raio={raio} conferindo={conferindo} aoMudar={carregar} />

      <CalendarioClima dados={dados} precos={precos} />

      {dados.conflitos.length > 0 && (
        <section className="conflitos">
          <h3>Conflitos</h3>
          <ul>
            {dados.conflitos.map((c) => (
              <li key={c.texto} className={`conflito conflito-${c.tipo}`}>{c.texto}</li>
            ))}
          </ul>
        </section>
      )}

      <section className="meses">
        {dados.meses.map((m) => (
          <article key={m.mes} className={`mes${dados.recomendados.includes(m.mes) ? ' recomendado' : ''}${dados.mes_escolhido === m.mes ? ' escolhido' : ''}`}>
            <header>
              <strong>{capitalizar(m.nome)}</strong>
              <span className={m.nota > 0 ? 'pontos boa' : m.nota < 0 ? 'pontos ruim' : 'pontos'}>{rotuloNota(m.nota)}</span>
            </header>
            {m.clima && (
              <span className="estado">
                {Math.round(m.clima.tmin ?? 0)} a {Math.round(m.clima.tmax ?? 0)} °C · {m.clima.chuva_mm} mm de chuva
              </span>
            )}
            {m.eventos.length > 0 && (
              <ul className="eventos-mes">
                {m.eventos.map((e) => (
                  <li key={e.chave}>{e.nome}{e.reacao === 'talvez' ? ' (talvez)' : ''}</li>
                ))}
              </ul>
            )}
            <button
              className={dados.mes_escolhido === m.mes ? 'pequeno' : 'secundario pequeno'}
              onClick={() => api.escolherMes(viagem.id, dados.mes_escolhido === m.mes ? null : m.mes).then(carregar)}
            >
              {dados.mes_escolhido === m.mes ? 'Mês escolhido ✓' : 'Escolher este mês'}
            </button>
            {m.avisos.length > 0 && (
              <ul className="avisos-mes">
                {m.avisos.map((a) => (
                  <li key={a.texto} className={a.efeito > 0 ? 'bom' : a.efeito < 0 ? 'ruim' : 'parcial'} title={`# ${capitalizar(a.rotulo)}\n${a.texto}`}>
                    {capitalizar(a.rotulo)}{a.parcial ? ' (parte do mês)' : ''}
                  </li>
                ))}
              </ul>
            )}
          </article>
        ))}
      </section>

      <p className="estado nota">
        {[dados.fontes.clima && `Clima: ${dados.fontes.clima}.`, dados.fontes.temporadas && `Temporadas: ${dados.fontes.temporadas}.`,
          dados.fontes.eventos].filter(Boolean).join(' ')}
      </p>
    </div>
  )
}

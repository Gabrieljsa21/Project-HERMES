import { useCallback, useEffect, useState } from 'react'
import { api, type Hospedagem as Dados, type Hotel, type Viagem, type Voo } from '../api'
import Etapas, { RodapeEtapa, type Etapa } from '../componentes/Etapas'

type Props = {
  viagem: Viagem
  aoInicio: () => void
  aoIrEtapa: (etapa: Etapa) => void
}

const ROTULOS: Record<string, string> = {
  passagem: 'Passagem (ida e volta)',
  hospedagem: 'Hospedagem',
  comida: 'Comida (estimativa)',
  transporte: 'Transporte local (estimativa)',
  ingressos: 'Ingressos do roteiro (estimativa)',
}

function reais(valor: number): string {
  return valor.toLocaleString('pt-BR', { style: 'currency', currency: 'BRL', maximumFractionDigits: 0 })
}

function faixa([minimo, maximo]: number[]): string {
  return minimo === maximo ? reais(minimo) : `${reais(minimo)} a ${reais(maximo)}`
}

function dataCurta(iso: string | null | undefined): string {
  return iso ? `${iso.slice(8, 10)}/${iso.slice(5, 7)}` : ''
}

function paradas(n: number | null | undefined): string {
  return !n ? 'direto' : n === 1 ? '1 escala' : `${n} escalas`
}

// Etapa 5: passagem, hotel e o custo total da viagem, com preço real.
export default function Hospedagem({ viagem, aoInicio, aoIrEtapa }: Props) {
  const [dados, setDados] = useState<Dados | null>(null)
  const [carregando, setCarregando] = useState(true)
  const [erro, setErro] = useState<string | null>(null)
  const [inicio, setInicio] = useState('')
  const [origem, setOrigem] = useState('')

  const carregar = useCallback(() => {
    setCarregando(true)
    api.hospedagem(viagem.id)
      .then((d) => {
        setDados(d)
        setInicio(d.inicio ?? d.sugestao_inicio ?? '')
        setOrigem(d.origem ?? '')
      })
      .catch((e: Error) => setErro(e.message))
      .finally(() => setCarregando(false))
  }, [viagem.id])

  useEffect(carregar, [carregar])

  async function buscar() {
    try {
      await api.definirDatas(viagem.id, inicio || null, origem || null)
      carregar()
    } catch (e) {
      setErro((e as Error).message)
    }
  }

  async function escolher(tipo: 'hotel' | 'voo', item: Hotel | Voo | null) {
    try {
      await api.escolher(viagem.id, tipo, item)
      carregar()
    } catch (e) {
      setErro((e as Error).message)
    }
  }

  const hotelEscolhido = dados?.escolhidos.hotel
  const vooEscolhido = dados?.escolhidos.voo

  return (
    <div className="tela-etapa">
      <header className="barra">
        <button className="secundario" onClick={aoInicio}>Início</button>
        <strong>{viagem.nome}</strong>
        <span className="espaco-barra" />
      </header>
      <Etapas atual="orcamento" aoIr={aoIrEtapa} />
      {erro && <div className="aviso erro" onClick={() => setErro(null)}>{erro}</div>}

      <section className="resumo-quando form-datas">
        <span className="categoria">Quando e de onde</span>
        <div className="campos-datas">
          <label>
            <span className="estado">Chegada</span>
            <input type="date" value={inicio} onChange={(e) => setInicio(e.target.value)} />
          </label>
          <label className="cresce">
            <span className="estado">Saindo de</span>
            <input value={origem} placeholder="São Paulo" onChange={(e) => setOrigem(e.target.value)} />
          </label>
          <button onClick={buscar} disabled={!inicio || carregando}>Buscar preços</button>
        </div>
        {dados && !dados.inicio && dados.sugestao_inicio && (
          <p className="estado">
            Sugestão: chegar em {dataCurta(dados.sugestao_inicio)} ({dados.mes_nome}), pelo mês e pelos eventos do roteiro.
          </p>
        )}
        {dados?.fim && (
          <p className="estado">
            {dados.dias} dias, {dados.noites} noites: {dataCurta(dados.inicio)} a {dataCurta(dados.fim)}. Hotel{' '}
            {dados.ponto?.descricao}.
          </p>
        )}
      </section>

      {carregando && <p className="aviso-pesquisa">Buscando preços na Trivago e na Kiwi... pode levar uns 20 segundos.</p>}

      {dados?.orcamento && (
        <section className="orcamento">
          <span className="categoria">Custo da viagem por pessoa</span>
          <strong className="total">{faixa(dados.orcamento.total)}</strong>
          <ul>
            {Object.entries(dados.orcamento.partes).map(([parte, valores]) => (
              <li key={parte}><span>{ROTULOS[parte] ?? parte}</span><span>{faixa(valores)}</span></li>
            ))}
          </ul>
          <p className="estado">
            {vooEscolhido || hotelEscolhido ? 'Com a passagem e o hotel escolhidos; ' : 'Sem escolha: da opção mais barata à mais cara; '}
            preço muda até a reserva. {dados.custos_locais?.fonte}
          </p>
        </section>
      )}

      {dados && dados.voos.length > 0 && (
        <section className="bloco-cotacao">
          <h3>Passagens</h3>
          <ul>
            {dados.voos.map((v) => {
              const escolhido = vooEscolhido?.link === v.link
              return (
                <li key={v.link} className={escolhido ? 'cotacao escolhida' : 'cotacao'}>
                  <div className="info-opcao">
                    <strong>{reais(v.preco)}</strong>
                    <span className="estado">
                      {v.companhias.join(', ') || 'várias companhias'} · {Math.round(v.horas)} h no total
                    </span>
                    <span className="estado">
                      Ida {dataCurta(v.ida.saida)}, {paradas(v.ida.paradas)} ({(v.ida.rota ?? []).join(' → ')}) · Volta{' '}
                      {dataCurta(v.volta.saida)}, {paradas(v.volta.paradas)}
                    </span>
                  </div>
                  <div className="acoes-cotacao">
                    <a href={v.link} target="_blank" rel="noreferrer">Ver na Kiwi</a>
                    <button className={escolhido ? 'pequeno' : 'secundario pequeno'}
                      onClick={() => escolher('voo', escolhido ? null : v)}>
                      {escolhido ? 'Escolhida ✓' : 'Escolher'}
                    </button>
                  </div>
                </li>
              )
            })}
          </ul>
        </section>
      )}

      {dados && dados.hoteis.length > 0 && (
        <section className="bloco-cotacao">
          <h3>Hotéis</h3>
          <ul>
            {dados.hoteis.map((h) => {
              const escolhido = hotelEscolhido?.id === h.id
              return (
                <li key={h.id} className={escolhido ? 'cotacao com-foto escolhida' : 'cotacao com-foto'}>
                  {h.imagem ? <img src={h.imagem} alt="" loading="lazy" /> : <div className="miniatura-vazia" />}
                  <div className="info-opcao">
                    <strong>{h.nome}</strong>
                    <span className="fama">{'★'.repeat(h.estrelas ?? 0)}
                      <span className="estado"> {h.nota ? `nota ${String(h.nota).replace('.', ',')} (${h.avaliacoes} avaliações)` : ''}</span>
                    </span>
                    <span className="estado">{h.local}</span>
                    <span>
                      <strong>{reais(h.por_noite)}</strong> por noite · {reais(h.total)} no total · {h.anunciante}
                      {h.cancelamento_gratis ? ' · cancelamento grátis' : ''}{h.cafe ? ' · café incluso' : ''}
                    </span>
                  </div>
                  <div className="acoes-cotacao">
                    <a href={h.link} target="_blank" rel="noreferrer">Ver oferta</a>
                    <button className={escolhido ? 'pequeno' : 'secundario pequeno'}
                      onClick={() => escolher('hotel', escolhido ? null : h)}>
                      {escolhido ? 'Escolhido ✓' : 'Escolher'}
                    </button>
                  </div>
                </li>
              )
            })}
          </ul>
        </section>
      )}

      {dados && Object.values(dados.erros).map((texto) => <p key={texto} className="alerta-evento">{texto}</p>)}
      {dados && (
        <p className="estado nota">
          Preços da Trivago (hotéis{dados.consultas.hoteis ? `, consultados em ${dados.consultas.hoteis.replace('T', ' ')}` : ''})
          e da Kiwi (passagens{dados.consultas.voos ? `, ${dados.consultas.voos.replace('T', ' ')}` : ''}). O HERMES não
          reserva nada: o link leva ao site da oferta.
        </p>
      )}
      <RodapeEtapa atual="orcamento" aoIr={aoIrEtapa} />
    </div>
  )
}

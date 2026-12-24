import { useCallback, useEffect, useState } from 'react'
import { api, type BaseHospedagem, type Hospedagem as Dados, type Hotel, type Viagem, type Voo } from '../api'
import Avisos from '../componentes/Avisos'
import Etapas, { RodapeEtapa, type Etapa } from '../componentes/Etapas'

type Props = {
  viagem: Viagem
  aoInicio: () => void
  aoIrEtapa: (etapa: Etapa) => void
}

const ROTULOS: Record<string, string> = {
  passagem: 'Passagem (ida e volta)',
  hospedagem: 'Hospedagem',
  entre_bases: 'Entre as cidades, ida e volta (estimativa)',
  trens: 'Trens entre cidades (estimativa)',
  comida: 'Comida (estimativa)',
  transporte: 'Transporte local (estimativa)',
  ingressos: 'Ingressos do roteiro (estimativa)',
}

function reais(valor: number): string {
  return valor.toLocaleString('pt-BR', { style: 'currency', currency: 'BRL', maximumFractionDigits: 0 })
}

function reais4(valor: number): string {
  return valor.toLocaleString('pt-BR', { style: 'currency', currency: 'BRL', maximumSignificantDigits: 3 })
}

function faixa([minimo, maximo]: number[]): string {
  return minimo === maximo ? reais(minimo) : `${reais(minimo)} a ${reais(maximo)}`
}

function dataCurta(iso: string | null | undefined): string {
  return iso ? `${iso.slice(8, 10)}/${iso.slice(5, 7)}` : ''
}

function porcento(fracao: number): string {
  return `${(fracao * 100).toLocaleString('pt-BR', { maximumFractionDigits: 1 })}%`
}

const INFO_ESTIMATIVA = 'Estimativa sem datas\nHotel pela diária média prevista para o mês. Passagem pela soma de ' +
  'duas só de ida, perto da chegada sugerida. Com as datas, entram ofertas reais.'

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

  async function escolher(tipo: 'hotel' | 'voo', item: Hotel | Voo | null, base = 0) {
    try {
      await api.escolher(viagem.id, tipo, item, base)
      carregar()
    } catch (e) {
      setErro((e as Error).message)
    }
  }

  async function alternarAlerta() {
    if (!dados) return
    const ativo = !dados.precos.alerta
    setDados({ ...dados, precos: { ...dados.precos, alerta: ativo } })   // resposta na hora
    try {
      await api.alertaPreco(viagem.id, ativo)
    } catch (e) {
      setErro((e as Error).message)
      carregar()
    }
  }

  // Um hotel da lista; com `aviso`, o escolhido que saiu dela (datas mudaram), mostrado no topo do bloco.
  const itemHotel = (h: Hotel, base: BaseHospedagem, aviso?: string) => {
    const escolhido = base.escolhido?.id === h.id
    return (
      <li key={aviso ? `escolhido-${h.id}` : h.id} className={escolhido ? 'cotacao com-foto escolhida' : 'cotacao com-foto'}>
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
          {aviso && <span className="alerta-evento">{aviso}</span>}
        </div>
        <div className="acoes-cotacao">
          <a href={h.link} target="_blank" rel="noreferrer">Ver oferta</a>
          <button className={escolhido ? 'pequeno' : 'secundario pequeno'}
            onClick={() => escolher('hotel', escolhido ? null : h, base.indice)}>
            {escolhido ? 'Escolhido ✓' : 'Escolher'}
          </button>
        </div>
      </li>
    )
  }

  const hotelEscolhido = dados?.bases.some((b) => b.escolhido)
  const vooEscolhido = dados?.escolhidos.voo
  const historico = dados?.precos.historico ?? []
  const menor = historico.length ? historico.reduce((a, b) => (b.preco < a.preco ? b : a)) : null
  const hoje = historico.length ? historico[historico.length - 1] : null

  return (
    <div className="tela-etapa">
      <header className="barra">
        <button className="secundario" onClick={aoInicio}>Início</button>
        <strong>{viagem.nome}</strong>
        <span className="espaco-barra" />
      </header>
      <Etapas atual="orcamento" aoIr={aoIrEtapa} />
      <Avisos viagem={viagem.id} />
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
            {dados.dias} dias, {dados.noites} noites: {dataCurta(dados.inicio)} a {dataCurta(dados.fim)}.
            {dados.bases.length > 1
              ? ` ${dados.bases.map((b) => `${b.nome}: ${b.noites} ${b.noites === 1 ? 'noite' : 'noites'}`).join(' · ')}.`
              : ` Hotel ${dados.ponto?.descricao ?? ''}.`}
          </p>
        )}
      </section>

      {carregando && <p className="aviso-pesquisa">Buscando preços... pode levar uns 20 segundos.</p>}

      {dados?.orcamento && (
        <section className="orcamento">
          <span className="categoria">
            {dados.orcamento.estimativa ? 'Estimativa sem datas, por pessoa ' : 'Custo da viagem por pessoa'}
            {dados.orcamento.estimativa && <span className="ajuda-titulo" title={INFO_ESTIMATIVA}>ⓘ</span>}
          </span>
          <strong className="total">{faixa(dados.orcamento.total)}</strong>
          <ul>
            {Object.entries(dados.orcamento.partes).map(([parte, valores]) => (
              <li key={parte}>
                <span>
                  {parte === 'passe_trem' ? (dados.orcamento?.passe?.nome ?? 'Passe de trem') : (ROTULOS[parte] ?? parte)}
                  {parte === 'passe_trem' && dados.orcamento?.trens_avulso && (
                    <span className="ajuda-titulo" title={`Passe de trem\nMais barato que comprar avulsos os trens longos do roteiro: ${faixa(dados.orcamento.trens_avulso)}.`}> ⓘ</span>
                  )}
                </span>
                <span>{faixa(valores)}</span>
              </li>
            ))}
          </ul>
          <p className="estado">
            {dados.orcamento.estimativa ? `Para chegar em ${dataCurta(dados.sugestao_inicio)}; marque a data para ver as ofertas. `
              : vooEscolhido || hotelEscolhido ? 'Com a passagem e o hotel escolhidos; ' : 'Sem escolha: da opção mais barata à mais cara; '}
            preço muda até a reserva. {dados.custos_locais?.fonte}
          </p>
          {dados.custos_locais?.cambio && (
            <p className="estado" title={dados.custos_locais.cambio.fonte ? `Fonte do câmbio\n${dados.custos_locais.cambio.fonte}` : ''}>
              Câmbio: 1 {dados.custos_locais.moeda} = {reais4(dados.custos_locais.cambio.referencia)}, mais spread de{' '}
              {porcento(dados.custos_locais.cambio.spread)} e IOF de {porcento(dados.custos_locais.cambio.iof)}
              {' '}({reais4(dados.custos_locais.cambio.efetiva)}).
            </p>
          )}
        </section>
      )}

      {dados && dados.voos.length > 0 && (
        <section className="bloco-cotacao">
          <h3>Passagens</h3>
          <div className="alerta-preco">
            <label className="interruptor-noite">
              <input type="checkbox" checked={dados.precos.alerta} onChange={alternarAlerta} />
              <span>
                <strong>Avisar quando o preço cair</strong>
                <span className="estado">
                  Uma vez por dia. Avisa aqui e pela GAIA quando a passagem chega ao menor preço já visto.
                </span>
              </span>
            </label>
            {hoje && menor && (
              <p className="estado">
                Menor preço hoje: <strong>{reais(hoje.preco)}</strong>
                {historico.length > 1
                  ? ` · menor em ${historico.length} dias de acompanhamento: ${reais(menor.preco)} (${dataCurta(menor.dia)})`
                  : ' · primeiro dia de acompanhamento'}
              </p>
            )}
          </div>
          <ul>
            {dados.voos.map((v) => {
              const chave = v.link + (v.link_volta ?? '')
              const escolhido = !!vooEscolhido && vooEscolhido.link + (vooEscolhido.link_volta ?? '') === chave
              return (
                <li key={chave} className={escolhido ? 'cotacao escolhida' : 'cotacao'}>
                  <div className="info-opcao">
                    <strong>{reais(v.preco)}</strong>
                    {v.volta_por && <span className="selo-opcao">Volta por {v.volta_por}</span>}
                    <span className="estado">
                      {v.companhias.join(', ') || 'várias companhias'} · {Math.round(v.horas)} h no total
                    </span>
                    <span className="estado">
                      Ida {dataCurta(v.ida.saida)}, {paradas(v.ida.paradas)} ({(v.ida.rota ?? []).join(' → ')}) · Volta{' '}
                      {dataCurta(v.volta.saida)}, {paradas(v.volta.paradas)}
                    </span>
                  </div>
                  <div className="acoes-cotacao">
                    <a href={v.link} target="_blank" rel="noreferrer">{v.link_volta ? 'Ver ida' : `Ver na ${v.fonte ?? 'Kiwi'}`}</a>
                    {v.link_volta && <a href={v.link_volta} target="_blank" rel="noreferrer">Ver volta</a>}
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

      {dados && dados.bases.filter((b) => b.hoteis.length > 0).map((base) => (
        <section key={base.indice} className="bloco-cotacao">
          <h3>
            {dados.bases.length > 1
              ? `Hotéis em ${base.nome} · ${dataCurta(base.chegada)} a ${dataCurta(base.saida)} (${base.noites} ${base.noites === 1 ? 'noite' : 'noites'})`
              : 'Hotéis'}
          </h3>
          <ul>
            {base.aviso_escolhido && base.escolhido && itemHotel(base.escolhido, base, base.aviso_escolhido)}
            {base.hoteis.map((h) => itemHotel(h, base))}
          </ul>
        </section>
      ))}

      {dados && Object.values(dados.erros).map((texto) => <p key={texto} className="alerta-evento">{texto}</p>)}
      {dados && (
        <p className="estado nota">
          Preços da Trivago (hotéis{dados.consultas.hoteis ? `, consultados em ${dados.consultas.hoteis.replace('T', ' ')}` : ''})
          e da {dados.voos[0]?.fonte ?? (dados.orcamento?.estimativa ? 'Skiplagged' : 'Kiwi')} (passagens{dados.consultas.voos ? `, ${dados.consultas.voos.replace('T', ' ')}` : ''}). O HERMES não
          reserva nada: o link leva ao site da oferta.
        </p>
      )}
      <RodapeEtapa atual="orcamento" aoIr={aoIrEtapa} />
    </div>
  )
}

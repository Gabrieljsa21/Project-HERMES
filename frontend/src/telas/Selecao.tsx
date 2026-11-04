import { useEffect, useState } from 'react'
import { api, ROTULOS_REACAO, type Card, type TipoReacao, type Viagem } from '../api'
import ListaTipos from '../componentes/ListaTipos'
import QuandoIr from '../componentes/QuandoIr'

const ABAS: { tipo: TipoReacao; nome: string }[] = [
  { tipo: 'curtir', nome: 'Curtidas' },
  { tipo: 'talvez', nome: 'Talvez' },
  { tipo: 'ja_conheco', nome: 'Já conheço' },
  { tipo: 'descartar', nome: 'Descartadas' },
]

type Props = {
  viagem: Viagem
  aoVoltarAoDeck: () => void
}

export default function Selecao({ viagem, aoVoltarAoDeck }: Props) {
  const [aba, setAba] = useState<TipoReacao | 'tipos' | 'quando'>('curtir')
  const [base, setBase] = useState<string | null>(null)
  const [cards, setCards] = useState<Card[] | null>(null)
  const [erro, setErro] = useState<string | null>(null)

  useEffect(() => {
    api.viagem(viagem.id).then((v) => setBase(v.cidade_base_nome ?? null)).catch(() => undefined)
  }, [viagem.id])

  useEffect(() => {
    if (aba === 'tipos' || aba === 'quando') return
    setCards(null)
    api.cards(viagem.id, aba).then(setCards).catch((e: Error) => setErro(e.message))
  }, [viagem.id, aba])

  async function trocar(card: Card, tipo: TipoReacao) {
    try {
      await api.reagir(viagem.id, card.chave, tipo)
      setCards((anterior) => (anterior ?? []).filter((c) => c.chave !== card.chave))
    } catch (e) {
      setErro((e as Error).message)
    }
  }

  async function devolver(card: Card) {
    try {
      await api.desfazer(viagem.id, card.chave)
      setCards((anterior) => (anterior ?? []).filter((c) => c.chave !== card.chave))
    } catch (e) {
      setErro((e as Error).message)
    }
  }

  return (
    <div className="tela-selecao">
      <header className="barra">
        <button className="secundario" onClick={aoVoltarAoDeck}>Voltar ao deck</button>
        <strong>{viagem.nome}</strong>
      </header>

      <nav className="abas">
        {ABAS.map((a) => (
          <button key={a.tipo} className={a.tipo === aba ? 'aba ativa' : 'aba'} onClick={() => setAba(a.tipo)}>
            {a.nome}
          </button>
        ))}
        <button className={aba === 'tipos' ? 'aba ativa' : 'aba'} onClick={() => setAba('tipos')}>Tipos</button>
        <button className={aba === 'quando' ? 'aba ativa' : 'aba'} onClick={() => setAba('quando')}>Quando ir</button>
      </nav>

      {erro && <div className="aviso erro" onClick={() => setErro(null)}>{erro}</div>}

      {aba === 'quando' ? (
        <QuandoIr viagem={viagem} />
      ) : aba === 'tipos' ? (
        <ListaTipos viagem={viagem} base={base} />
      ) : cards === null ? (
        <p className="estado">Carregando...</p>
      ) : cards.length === 0 ? (
        <p className="estado">Nada aqui ainda.</p>
      ) : (
        <ul className="lista-selecao">
          {cards.map((card) => (
            <li key={card.chave} className="item-selecao">
              {card.imagem ? <img src={card.imagem.url} alt="" /> : <div className="miniatura-vazia" />}
              <div className="info">
                <span className="categoria">{card.tipo_nome ?? card.categoria_nome}</span>
                <strong>{card.nome}</strong>
                <span className="estado">{[card.cidade, card.regiao].filter(Boolean).join(' · ')}</span>
                <div className="trocas">
                  {ABAS.filter((a) => a.tipo !== aba).map((a) => (
                    <button key={a.tipo} className="secundario pequeno" onClick={() => trocar(card, a.tipo)}>
                      {ROTULOS_REACAO[a.tipo]}
                    </button>
                  ))}
                  <button className="secundario pequeno" onClick={() => devolver(card)}>Devolver ao deck</button>
                </div>
              </div>
            </li>
          ))}
        </ul>
      )}
      <p className="estado nota">O roteiro com dias e cidades chega na Fase 3.</p>
    </div>
  )
}

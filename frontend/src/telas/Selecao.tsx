import { useEffect, useState } from 'react'
import { api, type Card, type TipoReacao, type Viagem } from '../api'
import ListaTipos from '../componentes/ListaTipos'
import Etapas, { RodapeEtapa, type Etapa } from '../componentes/Etapas'

const ABAS: { tipo: TipoReacao; nome: string }[] = [
  { tipo: 'curtir', nome: 'Curtidas' },
  { tipo: 'talvez', nome: 'Talvez' },
  { tipo: 'ja_conheco', nome: 'Já conheço' },
  { tipo: 'descartar', nome: 'Descartadas' },
]

type Props = {
  viagem: Viagem
  aoInicio: () => void
  aoIrEtapa: (etapa: Etapa) => void
}

// Etapa 2: revisar o que foi escolhido no deck, antes de ver quando ir.
export default function Selecao({ viagem, aoInicio, aoIrEtapa }: Props) {
  const [aba, setAba] = useState<TipoReacao | 'tipos' | null>(null)
  const [contagem, setContagem] = useState<Record<TipoReacao | 'tipos', number> | null>(null)
  const [base, setBase] = useState<string | null>(null)
  const [cards, setCards] = useState<Card[] | null>(null)
  const [erro, setErro] = useState<string | null>(null)

  // Contagem de cada aba: aba vazia não aparece, e a primeira com algo abre sozinha.
  useEffect(() => {
    Promise.all([api.viagem(viagem.id), api.tipos(viagem.id)])
      .then(([v, tipos]) => {
        setBase(v.cidade_base_nome ?? null)
        const numeros = { ...(v.reacoes as Record<TipoReacao, number>), tipos: tipos.filter((t) => t.resposta !== null).length }
        setContagem(numeros)
        const primeira = [...ABAS.map((a) => a.tipo), 'tipos' as const].find((a) => numeros[a] > 0)
        setAba((atual) => atual ?? primeira ?? 'curtir')
      })
      .catch((e: Error) => setErro(e.message))
  }, [viagem.id])

  function mover(de: TipoReacao, para: TipoReacao | null) {
    setContagem((anterior) => anterior && {
      ...anterior, [de]: anterior[de] - 1, ...(para ? { [para]: anterior[para] + 1 } : {}),
    })
  }

  useEffect(() => {
    if (aba === null || aba === 'tipos') return
    setCards(null)
    api.cards(viagem.id, aba).then(setCards).catch((e: Error) => setErro(e.message))
  }, [viagem.id, aba])

  async function trocar(card: Card, tipo: TipoReacao) {
    try {
      await api.reagir(viagem.id, card.chave, tipo)
      setCards((anterior) => (anterior ?? []).filter((c) => c.chave !== card.chave))
      if (aba && aba !== 'tipos') mover(aba, tipo)
    } catch (e) {
      setErro((e as Error).message)
    }
  }

  async function devolver(card: Card) {
    try {
      await api.desfazer(viagem.id, card.chave)
      setCards((anterior) => (anterior ?? []).filter((c) => c.chave !== card.chave))
      if (aba && aba !== 'tipos') mover(aba, null)
    } catch (e) {
      setErro((e as Error).message)
    }
  }

  return (
    <div className="tela-selecao tela-etapa">
      <header className="barra">
        <button className="secundario" onClick={aoInicio}>Início</button>
        <strong>{viagem.nome}</strong>
        <span className="espaco-barra" />
      </header>

      <Etapas atual="revisar" aoIr={aoIrEtapa} />

      <nav className="abas">
        {[...ABAS, { tipo: 'tipos' as const, nome: 'Tipos' }]
          .filter((a) => !contagem || contagem[a.tipo] > 0 || a.tipo === aba)
          .map((a) => (
            <button key={a.tipo} className={a.tipo === aba ? 'aba ativa' : 'aba'} onClick={() => setAba(a.tipo)}>
              {a.nome}
              {contagem && <span className="contagem-aba">{contagem[a.tipo]}</span>}
            </button>
          ))}
      </nav>

      {erro && <div className="aviso erro" onClick={() => setErro(null)}>{erro}</div>}

      {aba === null ? (
        <p className="estado">Carregando...</p>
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
              </div>
              <select className="mover-item" value="" aria-label={`Mover ${card.nome}`}
                onChange={(e) => (e.target.value === 'devolver' ? devolver(card) : trocar(card, e.target.value as TipoReacao))}>
                <option value="" disabled>Mover para</option>
                {ABAS.filter((a) => a.tipo !== aba).map((a) => <option key={a.tipo} value={a.tipo}>{a.nome}</option>)}
                <option value="devolver">Descobrir</option>
              </select>
            </li>
          ))}
        </ul>
      )}
      <RodapeEtapa atual="revisar" aoIr={aoIrEtapa} />
    </div>
  )
}

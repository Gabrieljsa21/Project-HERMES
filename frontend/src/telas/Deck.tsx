import { useCallback, useEffect, useRef, useState } from 'react'
import { api, ROTULOS_REACAO, type Card, type Categoria, type Regiao, type TipoReacao, type Viagem } from '../api'
import Cartao from '../componentes/Cartao'
import CamposRegiao from '../componentes/CamposRegiao'

const TECLAS: Record<string, TipoReacao> = {
  ArrowRight: 'curtir',
  ArrowLeft: 'descartar',
  ArrowDown: 'talvez',
  ArrowUp: 'ja_conheco',
}
const ORDEM_BOTOES: TipoReacao[] = ['descartar', 'talvez', 'ja_conheco', 'curtir']
const DURACAO_SAIDA = 220

type Props = {
  viagem: Viagem
  categorias: Categoria[]
  aoVoltar: () => void
  aoAbrirSelecao: () => void
}

export default function Deck({ viagem, categorias, aoVoltar, aoAbrirSelecao }: Props) {
  const [fila, setFila] = useState<Card[]>([])
  const [esgotado, setEsgotado] = useState(false)
  const [carregando, setCarregando] = useState(false)
  const [categoria, setCategoria] = useState('')
  const [busca, setBusca] = useState('')
  const [buscaAplicada, setBuscaAplicada] = useState('')
  const [contagem, setContagem] = useState<Record<TipoReacao, number>>({ curtir: 0, descartar: 0, talvez: 0, ja_conheco: 0 })
  const [saindo, setSaindo] = useState<TipoReacao | null>(null)
  const [historico, setHistorico] = useState<{ card: Card; tipo: TipoReacao }[]>([])
  const [erro, setErro] = useState<string | null>(null)
  const [dados, setDados] = useState<Viagem>(viagem)
  const [rascunho, setRascunho] = useState<Regiao | null>(null)
  const geracao = useRef(0)

  useEffect(() => {
    api.viagem(viagem.id)
      .then((v) => {
        setContagem(v.reacoes)
        setDados(v)
      })
      .catch((e: Error) => setErro(e.message))
  }, [viagem.id])

  async function salvarRegiao() {
    if (!rascunho) return
    try {
      const v = await api.ajustarViagem(viagem.id, rascunho)
      setDados(v)
      setRascunho(null)
      // Cidade base ou raio novos: o deck recomeça com os lugares da região.
      setFila([])
      setEsgotado(false)
      carregar([], true)
    } catch (e) {
      setErro((e as Error).message)
    }
  }

  const descricaoRegiao = [
    dados.cidade_base_nome ? `${dados.cidade_base_nome}, até ${dados.raio_km} km` : 'País todo',
    dados.dias ? `${dados.dias} dias` : null,
    typeof dados.atracoes === 'number' ? `${dados.atracoes} lugares` : null,
  ].filter(Boolean).join(' · ')

  // A busca só vale depois de uma pausa na digitação.
  useEffect(() => {
    const espera = setTimeout(() => setBuscaAplicada(busca.trim()), 350)
    return () => clearTimeout(espera)
  }, [busca])

  const carregar = useCallback(async (atual: Card[], reiniciar: boolean) => {
    const minha = reiniciar ? ++geracao.current : geracao.current
    setCarregando(true)
    try {
      const novos = await api.deck(viagem.id, {
        categoria, busca: buscaAplicada, excluir: atual.map((c) => c.chave),
      })
      if (minha !== geracao.current) return
      setEsgotado(novos.length === 0)
      setFila((anterior) => {
        const base = reiniciar ? [] : anterior
        const vistos = new Set(base.map((c) => c.chave))
        return [...base, ...novos.filter((c) => !vistos.has(c.chave))]
      })
    } catch (e) {
      setErro((e as Error).message)
    } finally {
      if (minha === geracao.current) setCarregando(false)
    }
  }, [viagem.id, categoria, buscaAplicada])

  useEffect(() => {
    setFila([])
    setEsgotado(false)
    carregar([], true)
  }, [carregar])

  useEffect(() => {
    if (fila.length <= 3 && !carregando && !esgotado) carregar(fila, false)
  }, [fila, carregando, esgotado, carregar])

  const reagir = useCallback((tipo: TipoReacao) => {
    const card = fila[0]
    if (!card || saindo) return
    setSaindo(tipo)
    setTimeout(() => {
      setSaindo(null)
      setFila((anterior) => anterior.filter((c) => c.chave !== card.chave))
      setHistorico((anterior) => [...anterior.slice(-19), { card, tipo }])
      setContagem((anterior) => ({ ...anterior, [tipo]: anterior[tipo] + 1 }))
    }, DURACAO_SAIDA)
    api.reagir(viagem.id, card.chave, tipo).catch((e: Error) => setErro(e.message))
  }, [fila, saindo, viagem.id])

  const desfazer = useCallback(async () => {
    const ultimo = historico[historico.length - 1]
    if (!ultimo) return
    try {
      await api.desfazer(viagem.id, ultimo.card.chave)
      setHistorico((anterior) => anterior.slice(0, -1))
      setContagem((anterior) => ({ ...anterior, [ultimo.tipo]: Math.max(0, anterior[ultimo.tipo] - 1) }))
      setFila((anterior) => [ultimo.card, ...anterior.filter((c) => c.chave !== ultimo.card.chave)])
    } catch (e) {
      setErro((e as Error).message)
    }
  }, [historico, viagem.id])

  useEffect(() => {
    function tecla(evento: KeyboardEvent) {
      const alvo = evento.target as HTMLElement
      if (alvo.closest('input, select, textarea')) return
      if (TECLAS[evento.key]) {
        evento.preventDefault()
        reagir(TECLAS[evento.key])
      } else if (evento.key === 'Backspace' || evento.key.toLowerCase() === 'z') {
        evento.preventDefault()
        desfazer()
      }
    }
    window.addEventListener('keydown', tecla)
    return () => window.removeEventListener('keydown', tecla)
  }, [reagir, desfazer])

  const atual = fila[0]
  const proximo = fila[1]

  return (
    <div className="tela-deck">
      <header className="barra">
        <button className="secundario" onClick={aoVoltar}>Voltar</button>
        <div className="titulo-viagem">
          <strong>{viagem.nome}</strong>
          <span className="estado">{contagem.curtir} curtidas · {contagem.talvez} talvez</span>
          <button className="link" onClick={() => setRascunho(rascunho ? null : {
            dias: dados.dias, cidade_base: dados.cidade_base, raio_km: dados.raio_km,
          })}>
            {descricaoRegiao}
          </button>
        </div>
        <button onClick={aoAbrirSelecao}>Pronto</button>
      </header>

      {rascunho && (
        <div className="painel-regiao">
          <CamposRegiao pais={viagem.pais} valor={rascunho} aoMudar={setRascunho} />
          <div className="acoes-painel">
            <button className="secundario" onClick={() => setRascunho(null)}>Cancelar</button>
            <button onClick={salvarRegiao}>Salvar</button>
          </div>
        </div>
      )}

      <div className="filtros">
        <select value={categoria} onChange={(e) => setCategoria(e.target.value)} aria-label="Categoria">
          <option value="">Todas as categorias</option>
          {categorias.map((c) => <option key={c.codigo} value={c.codigo}>{c.nome}</option>)}
        </select>
        <input
          type="search"
          placeholder="Buscar lugar ou cidade"
          value={busca}
          onChange={(e) => setBusca(e.target.value)}
        />
      </div>

      {erro && <div className="aviso erro" onClick={() => setErro(null)}>{erro}</div>}

      <div className="pilha">
        {proximo && (
          <div className="cartao-deck atras" aria-hidden="true">
            {proximo.imagem && <div className="foto"><img src={proximo.imagem.url} alt="" /></div>}
          </div>
        )}
        {atual ? (
          <Cartao
            key={atual.chave}
            card={atual}
            base={dados.cidade_base_nome ?? null}
            saindo={saindo}
            aoReagir={reagir}
            aoAbrirDetalhes={() => api.detalhes(viagem.id, atual.chave).catch(() => undefined)}
          />
        ) : (
          <div className="vazio">
            {carregando ? 'Carregando...' : (
              <>
                <p>{categoria || buscaAplicada ? 'Nada mais com esse filtro.' : 'Você já reagiu a todos os lugares deste país.'}</p>
                <button onClick={aoAbrirSelecao}>Ver minha seleção</button>
              </>
            )}
          </div>
        )}
      </div>

      <div className="botoes-reacao">
        {ORDEM_BOTOES.map((tipo) => (
          <button key={tipo} className={`reacao reacao-${tipo}`} onClick={() => reagir(tipo)} disabled={!atual}>
            {ROTULOS_REACAO[tipo]}
          </button>
        ))}
      </div>
      <div className="dica">
        <button className="link" onClick={desfazer} disabled={!historico.length} title="Desfazer (Z)">Desfazer</button>
        <span>Arraste o card ou use as setas: → curtir, ← descartar, ↓ talvez, ↑ já conheço.</span>
      </div>
    </div>
  )
}

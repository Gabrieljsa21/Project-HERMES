import { useCallback, useEffect, useRef, useState } from 'react'
import {
  api, RESPOSTA_DA_REACAO, ROTULOS_REACAO, ROTULOS_TIPO,
  type Card, type Categoria, type Importacao, type Regiao, type TipoReacao, type Viagem,
} from '../api'
import Cartao from '../componentes/Cartao'
import CamposRegiao from '../componentes/CamposRegiao'
import Etapas, { type Etapa } from '../componentes/Etapas'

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
  aoIrEtapa: (etapa: Etapa) => void
  aoEditarInteresses: () => void
}

export default function Deck({ viagem, categorias, aoVoltar, aoIrEtapa, aoEditarInteresses }: Props) {
  const aoAbrirSelecao = () => aoIrEtapa('revisar')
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
  const [pesquisa, setPesquisa] = useState<Importacao | null>(null)
  const geracao = useRef(0)
  // Tecla apertada enquanto o card sai (DURACAO_SAIDA): vale para o próximo card. Guarda só uma,
  // para segurar a tecla não varrer o deck.
  const proxima = useRef<TipoReacao | null>(null)

  useEffect(() => {
    api.viagem(viagem.id)
      .then((v) => {
        setContagem(v.reacoes)
        setDados(v)
      })
      .catch((e: Error) => setErro(e.message))
  }, [viagem.id])

  function atualizarContagem() {
    api.viagem(viagem.id).then((v) => setContagem(v.reacoes)).catch(() => undefined)
  }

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

  const detalhesRegiao = [
    dados.cidade_base_nome ? `até ${dados.raio_km} km` : null,
    dados.dias ? `${dados.dias} dias` : null,
    dados.ano ? String(dados.ano) : null,
    typeof dados.atracoes === 'number' ? `${dados.atracoes} lugares` : null,
  ].filter((item): item is string => Boolean(item))

  function alternarRegiao() {
    setRascunho(rascunho ? null : {
      dias: dados.dias, cidade_base: dados.cidade_base, raio_km: dados.raio_km, ano: dados.ano,
      bases: (dados.bases ?? []).map((b) => ({ cidade: b.cidade, raio_km: b.raio_km, dias: b.dias })),
    })
  }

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
    if (!card) return
    if (saindo) {
      proxima.current = tipo
      return
    }
    const resposta = card.especie === 'tipo' ? RESPOSTA_DA_REACAO[tipo] : null
    if (card.especie === 'tipo' && !resposta) return
    setSaindo(tipo)
    setTimeout(() => {
      setSaindo(null)
      setFila((anterior) => anterior.filter((c) => c.chave !== card.chave))
      setHistorico((anterior) => [...anterior.slice(-19), { card, tipo }])
      if (!resposta) setContagem((anterior) => ({ ...anterior, [tipo]: anterior[tipo] + 1 }))
    }, DURACAO_SAIDA)
    const pedido = resposta && card.tipo
      ? api.responderTipo(viagem.id, card.tipo, resposta).then(atualizarContagem)
      : api.reagir(viagem.id, card.chave, tipo)
    pedido.catch((e: Error) => setErro(e.message))
    // atualizarContagem não muda entre renders além de viagem.id
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [fila, saindo, viagem.id])

  useEffect(() => {
    if (saindo || !proxima.current || !fila.length) return
    const tipo = proxima.current
    proxima.current = null
    reagir(tipo)
  }, [saindo, fila, reagir])

  const desfazer = useCallback(async () => {
    const ultimo = historico[historico.length - 1]
    if (!ultimo) return
    try {
      if (ultimo.card.especie === 'tipo' && ultimo.card.tipo) {
        await api.desfazerTipo(viagem.id, ultimo.card.tipo)
        atualizarContagem()
      } else {
        await api.desfazer(viagem.id, ultimo.card.chave)
        setContagem((anterior) => ({ ...anterior, [ultimo.tipo]: Math.max(0, anterior[ultimo.tipo] - 1) }))
      }
      setHistorico((anterior) => anterior.slice(0, -1))
      setFila((anterior) => [ultimo.card, ...anterior.filter((c) => c.chave !== ultimo.card.chave)])
    } catch (e) {
      setErro((e as Error).message)
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [historico, viagem.id])

  // Pesquisa por tema (principais pontos e interesses) em segundo plano: começa
  // ao abrir o deck se faltar algo e, ao terminar, recarrega os cards.
  useEffect(() => {
    let ativo = true
    let intervalo: ReturnType<typeof setInterval> | undefined
    api.pesquisarTemas(viagem.pais)
      .then((estado) => {
        if (!ativo || estado.situacao !== 'importando') return
        setPesquisa(estado)
        intervalo = setInterval(async () => {
          const atual = (await api.estadoTemas(viagem.pais)).tarefa
          if (!ativo) return
          setPesquisa(atual)
          if (atual.situacao !== 'importando') {
            clearInterval(intervalo)
            setFila([])
            setEsgotado(false)
            carregar([], true)
            setTimeout(() => ativo && setPesquisa(null), 6000)
          }
        }, 3000)
      })
      .catch(() => undefined)
    return () => {
      ativo = false
      if (intervalo) clearInterval(intervalo)
    }
    // Só ao abrir o deck da viagem; `carregar` muda com os filtros.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [viagem.id, viagem.pais])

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
        <button className="secundario" onClick={aoVoltar}>Início</button>
        <div className="titulo-viagem">
          <strong title={`Viagem\n${viagem.nome}`}>{viagem.nome}</strong>
          <span className="estado">{contagem.curtir} curtidas · {contagem.talvez} talvez</span>
        </div>
        <button onClick={aoAbrirSelecao}>Revisar →</button>
      </header>

      <Etapas atual="descobrir" aoIr={aoIrEtapa} />

      {/* Resumo da viagem no formato de barra de busca (Airbnb, Booking): o todo é clicável. */}
      <button
        className={rascunho ? 'resumo-viagem aberto' : 'resumo-viagem'}
        onClick={alternarRegiao}
        aria-expanded={rascunho !== null}
      >
        <svg className="icone" viewBox="0 0 24 24" aria-hidden="true">
          <path d="M12 22s7-6.2 7-12a7 7 0 1 0-14 0c0 5.8 7 12 7 12z" />
          <circle cx="12" cy="10" r="2.5" />
        </svg>
        <span className="destino" title={`Destino\n${[dados.cidade_base_nome ?? 'Não definido', ...(dados.bases ?? []).map((b) => b.nome)].join(' + ')}`}>
          {dados.cidade_base_nome ? [dados.cidade_base_nome, ...(dados.bases ?? []).map((b) => b.nome)].join(' + ')
            : 'Destino não definido'}
        </span>
        {detalhesRegiao.map((item) => (
          <span key={item} className={item.endsWith('lugares') ? 'detalhe opcional' : 'detalhe'}>{item}</span>
        ))}
        <span className="acao">{rascunho ? 'Fechar' : 'Editar'}</span>
      </button>

      {rascunho && (
        <div className="painel-regiao">
          <CamposRegiao pais={viagem.pais} valor={rascunho} aoMudar={setRascunho} />
          <div className="acoes-painel">
            <button className="secundario" onClick={() => setRascunho(null)}>Cancelar</button>
            <button onClick={salvarRegiao}>Salvar</button>
          </div>
        </div>
      )}

      {pesquisa && (
        <div className="aviso-pesquisa">
          {pesquisa.situacao === 'importando' ? `${pesquisa.mensagem ?? 'Pesquisando'}...`
            : pesquisa.situacao === 'erro' ? `Pesquisa por tema falhou: ${pesquisa.mensagem}`
              : pesquisa.resultado?.aviso ?? 'Pesquisa por tema concluída; cards atualizados.'}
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
        <button className="secundario com-icone" onClick={aoEditarInteresses} title={'Seus interesses\nOtaku, games, gastronomia, trilhas e outros temas que mudam os lugares sugeridos.'}>
          <svg className="icone" viewBox="0 0 24 24" aria-hidden="true">
            <path d="M4 6h10M18 6h2M4 12h4M12 12h8M4 18h12M20 18h0" />
            <circle cx="16" cy="6" r="2" />
            <circle cx="10" cy="12" r="2" />
            <circle cx="18" cy="18" r="2" />
          </svg>
          Interesses
        </button>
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
                <button onClick={aoAbrirSelecao}>Próximo: Revisar →</button>
              </>
            )}
          </div>
        )}
      </div>

      <div className="botoes-reacao">
        {ORDEM_BOTOES.map((tipo) => {
          const ehTipo = atual?.especie === 'tipo'
          return (
            <button
              key={tipo}
              className={`reacao reacao-${tipo}`}
              onClick={() => reagir(tipo)}
              disabled={!atual || (ehTipo && !ROTULOS_TIPO[tipo])}
            >
              {ehTipo ? (ROTULOS_TIPO[tipo] ?? ROTULOS_REACAO[tipo]) : ROTULOS_REACAO[tipo]}
            </button>
          )
        })}
      </div>
      <div className="dica">
        <button className="link" onClick={desfazer} disabled={!historico.length} title={'Desfazer (Z)\nVolta a última reação.'}>Desfazer</button>
        <span>Arraste o card ou use as setas: → curtir, ← descartar, ↓ talvez, ↑ já conheço.</span>
      </div>
    </div>
  )
}

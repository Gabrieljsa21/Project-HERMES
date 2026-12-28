import { useRef, useState, type PointerEvent } from 'react'
import { nomesDosMeses, ROTULOS_REACAO, ROTULOS_TIPO, type Card, type TipoReacao } from '../api'
import Creditos from './Creditos'
import MapaLocal from './MapaLocal'

const LIMITE_HORIZONTAL = 110
const LIMITE_VERTICAL = 100

function direcao(dx: number, dy: number): TipoReacao | null {
  if (Math.abs(dx) >= Math.abs(dy)) {
    if (dx > LIMITE_HORIZONTAL) return 'curtir'
    if (dx < -LIMITE_HORIZONTAL) return 'descartar'
  } else {
    if (dy < -LIMITE_VERTICAL) return 'ja_conheco'
    if (dy > LIMITE_VERTICAL) return 'talvez'
  }
  return null
}

type Props = {
  card: Card
  base: string | null
  saindo: TipoReacao | null
  aoReagir: (tipo: TipoReacao) => void
  aoAbrirDetalhes: () => void
}

// Card do deck: arrastar para a direita curte, para a esquerda descarta,
// para cima marca "já conheço" e para baixo "talvez". No card de pergunta por
// tipo, direita é "sim", esquerda "não", baixo "talvez", e para cima não vale.
export default function Cartao({ card, base, saindo, aoReagir, aoAbrirDetalhes }: Props) {
  const ehTipo = card.especie === 'tipo'
  const valida = (tipo: TipoReacao | null) => (ehTipo && tipo === 'ja_conheco' ? null : tipo)
  const [arraste, setArraste] = useState({ dx: 0, dy: 0, ativo: false })
  const [aberto, setAberto] = useState(false)
  const inicio = useRef<{ x: number; y: number } | null>(null)
  // O soltar lê o último movimento daqui: o estado pode ainda não ter renderizado.
  const deslocamento = useRef({ dx: 0, dy: 0 })

  function comecar(evento: PointerEvent<HTMLElement>) {
    if ((evento.target as HTMLElement).closest('a, button')) return
    inicio.current = { x: evento.clientX, y: evento.clientY }
    deslocamento.current = { dx: 0, dy: 0 }
    try {
      evento.currentTarget.setPointerCapture(evento.pointerId)
    } catch {
      // sem captura, o arraste ainda funciona enquanto o ponteiro estiver sobre o card
    }
    setArraste({ dx: 0, dy: 0, ativo: true })
  }

  function mover(evento: PointerEvent<HTMLElement>) {
    if (!inicio.current) return
    deslocamento.current = { dx: evento.clientX - inicio.current.x, dy: evento.clientY - inicio.current.y }
    setArraste({ ...deslocamento.current, ativo: true })
  }

  function soltar() {
    if (!inicio.current) return
    inicio.current = null
    const tipo = valida(direcao(deslocamento.current.dx, deslocamento.current.dy))
    setArraste({ dx: 0, dy: 0, ativo: false })
    if (tipo) aoReagir(tipo)
  }

  function alternarDetalhes() {
    if (!aberto) aoAbrirDetalhes()
    setAberto(!aberto)
  }

  const indicada = saindo ?? valida(direcao(arraste.dx, arraste.dy))
  const destino: Record<TipoReacao, string> = {
    curtir: 'translate(150%, 0) rotate(20deg)',
    descartar: 'translate(-150%, 0) rotate(-20deg)',
    ja_conheco: 'translate(0, -150%)',
    talvez: 'translate(0, 150%)',
  }
  const transformacao = saindo
    ? destino[saindo]
    : `translate(${arraste.dx}px, ${arraste.dy}px) rotate(${arraste.dx / 20}deg)`

  return (
    <article
      className={`cartao-deck ${arraste.ativo ? 'arrastando' : ''}`}
      style={{ transform: transformacao }}
      onPointerDown={comecar}
      onPointerMove={mover}
      onPointerUp={soltar}
      onPointerCancel={soltar}
    >
      {indicada && (
        <div className={`selo selo-${indicada}`}>{ehTipo ? ROTULOS_TIPO[indicada] : ROTULOS_REACAO[indicada]}</div>
      )}
      <div className="foto">
        {card.imagem ? (
          <img src={card.imagem.url} alt={card.nome} draggable={false} />
        ) : (
          <div className="sem-foto">{card.categoria_nome}</div>
        )}
        {!card.imagem && card.latitude != null && card.longitude != null && (
          <MapaLocal latitude={card.latitude} longitude={card.longitude} nome={card.nome} />
        )}
        {card.exploracao && <span className="etiqueta-exploracao">Algo diferente</span>}
      </div>
      {ehTipo ? (
        <div className="corpo">
          <span className="categoria">Pergunta · {card.categoria_nome}</span>
          <h2>{card.pergunta}</h2>
          <p className="estado">
            {card.total === 1 ? '1 opção na região.' : `${card.total} opções na região. As melhores:`}
          </p>
          <ol className="opcoes-tipo">
            {card.opcoes?.map((o) => (
              <li key={o.chave}>
                <strong>{o.nome}</strong>
                <span className="estado">
                  {[o.cidade, base && o.distancia_km !== null ? `${o.distancia_km} km de ${base}` : null]
                    .filter(Boolean).join(' · ')}
                </span>
              </li>
            ))}
          </ol>
          <p className="estado">Se a resposta for sim, o primeiro já entra na sua seleção; dá para trocar depois.</p>
        </div>
      ) : (
      <div className="corpo">
        <span className="categoria">{card.categoria_nome}</span>
        <h2>{card.nome}</h2>
        {card.meses && card.meses.length > 0 && (
          <div className="quando">
            Quando: {nomesDosMeses(card.meses)} <span className="estado">(mês sugerido por IA, confira)</span>
          </div>
        )}
        {(card.cidade || card.regiao || card.distancia_km !== null || card.bairro) && (
          <div className="local">
            {[
              card.bairro ? `Em ${card.bairro}` : null,
              card.cidade,
              card.regiao,
              base && card.distancia_km !== null ? `${card.distancia_km} km de ${base}` : null,
            ].filter(Boolean).join(' · ')}
          </div>
        )}
        {card.descricao ? (
          <p className={aberto ? 'descricao aberta' : 'descricao'}>{card.descricao}</p>
        ) : (
          <p className="descricao vazia">Nenhuma fonte aberta descreve este lugar ainda. "Ver mais" leva ao registro dele.</p>
        )}
        <button className="link" onClick={alternarDetalhes}>
          {aberto ? 'Ver menos' : 'Ver mais'}
        </button>
        {aberto && <Creditos card={card} />}
      </div>
      )}
    </article>
  )
}

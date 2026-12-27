import type { Viagem } from '../api'
import { mesDaViagem } from '../viagens'
import Miniatura from './Foto'
import Icone from './Icone'

export type Aba = 'inicio' | 'passagens' | 'explorar'

type Props = {
  aba: Aba | null
  viagens: Viagem[]
  aberta: number | null
  avisos: number
  aoAba: (aba: Aba) => void
  aoViagem: (viagem: Viagem) => void
  aoOpcoes: (viagem: Viagem) => void
  aoNova: () => void
  aoAvisos: () => void
  aoAjustes: () => void
}

// Menu do PC: fica à vista em todas as telas. No celular dão lugar a ele as abas embaixo.
export default function Lateral(p: Props) {
  return (
    <nav className="lateral" aria-label="Menu">
      <h1>HERMES</h1>
      <button className="item-menu" aria-current={p.aba === 'inicio' || p.aba === 'passagens' ? 'page' : undefined}
        onClick={() => p.aoAba('inicio')}><Icone nome="casa" />Início</button>
      <button className="item-menu" aria-current={p.aba === 'explorar' ? 'page' : undefined}
        onClick={() => p.aoAba('explorar')}><Icone nome="bussola" />Mais baratos</button>
      <span className="grupo-menu">Viagens</span>
      <div className="viagens-menu">
        {p.viagens.map((v) => (
          <div key={v.id} className="viagem-menu">
            <button className="item-menu" aria-current={v.id === p.aberta ? 'page' : undefined} onClick={() => p.aoViagem(v)}>
              <Miniatura foto={v.foto} />
              <span><strong title={v.nome}>{v.nome}</strong><span className="estado">{mesDaViagem(v)}</span></span>
            </button>
            <button className="so-icone" onClick={() => p.aoOpcoes(v)} aria-label={`Opções de ${v.nome}`}><Icone nome="opcoes" /></button>
          </div>
        ))}
      </div>
      <button className="item-menu" onClick={p.aoNova}><Icone nome="mais" />Nova viagem</button>
      <span className="espaco-menu" />
      <button className="item-menu" onClick={p.aoAvisos}>
        <Icone nome="avisos" />Avisos{p.avisos > 0 && <em>{p.avisos}</em>}
      </button>
      <button className="item-menu" onClick={p.aoAjustes}><Icone nome="ajustes" />Ajustes</button>
    </nav>
  )
}

const ABAS: { aba: Aba; nome: string; icone: string }[] = [
  { aba: 'inicio', nome: 'Viagens', icone: 'mapa' },
  { aba: 'passagens', nome: 'Passagens', icone: 'aviao' },
  { aba: 'explorar', nome: 'Explorar', icone: 'bussola' },
]

export function AbasCelular({ aba, aoAba }: { aba: Aba; aoAba: (aba: Aba) => void }) {
  return (
    <nav className="abas-celular" aria-label="Menu">
      {ABAS.map((a) => (
        <button key={a.aba} aria-current={a.aba === aba ? 'page' : undefined} onClick={() => aoAba(a.aba)}>
          <Icone nome={a.icone} />{a.nome}
        </button>
      ))}
    </nav>
  )
}

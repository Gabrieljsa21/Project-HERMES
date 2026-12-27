import type { Destino, Viagem } from '../api'
import Miniatura from '../componentes/Foto'
import Icone from '../componentes/Icone'
import Passagens from '../componentes/Passagens'
import { naLargura } from '../formato'
import { contagem, emDestaque, mesDaViagem, periodo, resumo } from '../viagens'

type Props = {
  aba: 'inicio' | 'passagens'
  viagens: Viagem[]
  destinos: Destino[]
  aoContinuar: (viagem: Viagem) => void
  aoOpcoes: (viagem: Viagem) => void
  aoNova: () => void
  aoDestino: (destino: Destino) => void
  aoAlternar: (destino: Destino) => void
}

// No PC as duas partes aparecem juntas; no celular, uma por aba.
export default function Inicio({ aba, viagens, destinos, aoContinuar, aoOpcoes, aoNova, aoDestino, aoAlternar }: Props) {
  const viagem = emDestaque(viagens)
  const outras = viagens.filter((v) => v !== viagem)
  return (
    <div className={`tela-inicio aba-${aba}`}>
      <section className="viagens-inicio">
        {viagem ? (
          <article className="destaque">
            {viagem.foto && <img src={naLargura(viagem.foto.url, 1280)} alt="" />}
            <button className="so-icone" onClick={() => aoOpcoes(viagem)} aria-label={`Opções de ${viagem.nome}`}>
              <Icone nome="opcoes" />
            </button>
            <div className="texto-destaque">
              <div>
                <h2 title={viagem.nome}>{viagem.nome}</h2>
                <p>{periodo(viagem)}</p>
                <p>{[resumo(viagem), contagem(viagem)].filter(Boolean).join(' · ')}</p>
              </div>
              <button onClick={() => aoContinuar(viagem)}>Continuar</button>
            </div>
          </article>
        ) : (
          <div className="destaque sem-viagem">
            <h2>Para onde vamos?</h2>
            <button onClick={aoNova}>Nova viagem</button>
          </div>
        )}
        <div className="so-celular">
          {outras.map((v) => (
            <div key={v.id} className="viagem-menu">
              <button className="item-menu" onClick={() => aoContinuar(v)}>
                <Miniatura foto={v.foto} />
                <span><strong title={v.nome}>{v.nome}</strong><span className="estado">{mesDaViagem(v)}</span></span>
              </button>
              <button className="so-icone" onClick={() => aoOpcoes(v)} aria-label={`Opções de ${v.nome}`}><Icone nome="opcoes" /></button>
            </div>
          ))}
          {viagem && <button className="secundario nova-viagem" onClick={aoNova}><Icone nome="mais" />Nova viagem</button>}
        </div>
      </section>
      <Passagens destinos={destinos} aoAbrir={aoDestino} aoAlternar={aoAlternar} />
    </div>
  )
}

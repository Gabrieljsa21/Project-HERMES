import type { Destino } from '../api'
import { dataCurta, reais } from '../formato'
import Folha from './Folha'
import Miniatura, { CreditoFoto } from './Foto'

const INFO = 'Vigia de preço\nO HERMES busca uma vez por dia a viagem mais barata para cada destino e avisa ' +
  'quando sai um novo menor preço. O valor soma a passagem e o ônibus de ida e volta ao aeroporto.'

type ChaveProps = { destino: Destino; aoAlternar: (destino: Destino) => void }

function Chave({ destino, aoAlternar }: ChaveProps) {
  return (
    <input type="checkbox" className="chave" checked={destino.ativo} onChange={() => aoAlternar(destino)}
      aria-label={`Vigiar ${destino.nome}`} />
  )
}

type Props = { destinos: Destino[]; aoAbrir: (destino: Destino) => void; aoAlternar: (destino: Destino) => void }

// Destinos vigiados sem data marcada: o menor custo total de hoje ao lado do menor já visto.
export default function Passagens({ destinos, aoAbrir, aoAlternar }: Props) {
  if (!destinos.length) return null
  const lista = [...destinos].sort((a, b) => Number(b.ativo) - Number(a.ativo))
  return (
    <section className="passagens">
      <h2>Passagens <span className="ajuda-titulo" title={INFO}>ⓘ</span></h2>
      <ul className="tabela-voos">
        <li className="titulos" aria-hidden="true">
          <span className="colunas-voo"><span>Destino</span><span>Datas</span><span>Saída</span><span>Hoje</span><span>Menor já visto</span></span>
          <span>Vigiar</span>
        </li>
        {lista.map((d) => (
          <li key={d.id} className={d.ativo ? '' : 'desligado'}>
            <button className="colunas-voo" onClick={() => aoAbrir(d)}>
              <span className="nome-voo"><Miniatura foto={d.foto} /><strong title={d.nome}>{d.nome}</strong></span>
              <span className="datas-voo">{d.ultimo ? `${dataCurta(d.ultimo.ida)} a ${dataCurta(d.ultimo.volta)}` : 'Primeira busca hoje'}</span>
              <span className="saida-voo">{d.ultimo?.origem_nome}</span>
              <strong className="hoje-voo">{d.ultimo && reais(d.ultimo.total)}</strong>
              <span className="menor-voo">{d.recorde && <><i>menor </i>{reais(d.recorde.total)}</>}</span>
            </button>
            <Chave destino={d} aoAlternar={aoAlternar} />
          </li>
        ))}
      </ul>
    </section>
  )
}

type FichaProps = ChaveProps & { aoFechar: () => void; planejar: { rotulo: string; acao: () => void } | null }

export function FichaDestino({ destino, aoAlternar, aoFechar, planejar }: FichaProps) {
  const { ultimo, recorde } = destino
  const trem = ultimo?.trem
  const trecho = Math.round((ultimo?.terra ?? 0) / 2)
  return (
    <Folha titulo={destino.nome} aoFechar={aoFechar}>
      <div>
        {ultimo && (
          <>
            <div className="linha-ficha"><span>Passagem</span><strong>{reais(ultimo.preco)}</strong></div>
            <div className="linha-ficha">
              <span>
                Ida e volta ao aeroporto
                {ultimo.terra_como && (
                  <span className="ajuda-titulo" title={`Ida e volta ao aeroporto\nEstimativa por pessoa: ${ultimo.terra_como}.`}>ⓘ</span>
                )}
                {ultimo.terra > 0 && <small className="estado">Ida {reais(trecho)} · Volta {reais(ultimo.terra - trecho)}</small>}
              </span>
              <strong>{reais(ultimo.terra)}</strong>
            </div>
            <div className="linha-ficha total"><span>Total</span><strong>{reais(ultimo.total)}</strong></div>
            {trem && (
              <div className="linha-ficha">
                <span>
                  De trem na {trem.trecho}
                  <span className="ajuda-titulo" title={`Trem na ${trem.trecho}\nIda e volta ao aeroporto por ${reais(trem.valor)} em vez de ${reais(ultimo.terra)}, fora do total. Trajeto: ${trem.como}. Confira o horário do trem.`}>ⓘ</span>
                  <small className="estado">Com noite no aeroporto</small>
                </span>
                <span>{reais(trem.valor)}</span>
              </div>
            )}
            <div className="linha-ficha"><span>Saída</span><span className="estado">{ultimo.origem_nome}</span></div>
            <div className="linha-ficha"><span>Datas</span><span className="estado">{dataCurta(ultimo.ida)} a {dataCurta(ultimo.volta)}</span></div>
          </>
        )}
        {recorde && (
          <div className="linha-ficha">
            <span>Menor já visto</span><span className="estado">{reais(recorde.total)}, em {dataCurta(recorde.dia)}</span>
          </div>
        )}
        <div className="linha-ficha">
          <span>Busca</span>
          <span className="estado">{destino.origens_nomes.join(', ')} · {destino.noites_min} a {destino.noites_max} noites</span>
        </div>
        <label className="linha-ficha"><span>Vigiar</span><Chave destino={destino} aoAlternar={aoAlternar} /></label>
      </div>
      <div className="acoes-folha">
        {ultimo?.link && <a className="botao secundario" href={ultimo.link} target="_blank" rel="noreferrer">Ver voo</a>}
        {planejar && <button onClick={planejar.acao}>{planejar.rotulo}</button>}
      </div>
      <CreditoFoto foto={destino.foto} />
    </Folha>
  )
}

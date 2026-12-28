import type { Destino, Trajeto } from '../api'
import { dataCurta, duracao, reais } from '../formato'
import Folha from './Folha'
import Icone from './Icone'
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

// Por onde passa cada trecho, uma linha por sentido, para a dica da opção.
function caminhos(opcao: Trajeto): string {
  return opcao.trechos.map((t) => `- ${t.sentido === 'ida' ? 'Ida' : 'Volta'}: ${t.como}.`).join('\n')
}

// A linha do aeroporto: fechada, o valor que entra no total; aberta, as opções que servem para o voo.
function Trajetos({ valor, opcoes }: { valor: number; opcoes: Trajeto[] }) {
  if (!opcoes.length) {
    return <div className="linha-ficha"><span>Ida e volta ao aeroporto</span><strong>{reais(valor)}</strong></div>
  }
  return (
    <details className="trajetos">
      <summary className="linha-ficha">
        <span>Ida e volta ao aeroporto <Icone nome="abrir" /></span><strong>{reais(valor)}</strong>
      </summary>
      <ul>
        {opcoes.map((o) => (
          <li key={o.nome} className={o.no_total ? 'no-total' : ''}>
            <div>
              <strong>{o.nome}</strong>
              {o.trechos.some((t) => t.como) && <span className="ajuda-titulo" title={`${o.nome}\nEstimativa por pessoa; confira preço e horário. A espera do trem inclui ir da estação ao aeroporto.\n${caminhos(o)}`}>ⓘ</span>}
              {o.no_total && <span className="selo-total">No total</span>}
              <strong className="valor">{reais(o.valor)}</strong>
            </div>
            {o.trechos.map((t) => (
              <div key={t.sentido} className="estado">
                <span>
                  {t.sentido === 'ida' ? 'Ida' : 'Volta'} de {t.meio}{t.minutos ? `, ${duracao(t.minutos)}` : ''}
                  {t.meio === 'trem' && <small>Noite no aeroporto{t.espera ? `, ${duracao(t.espera)} de espera` : ''}</small>}
                </span>
                <span className="valor">{reais(t.valor)}</span>
              </div>
            ))}
          </li>
        ))}
      </ul>
    </details>
  )
}

type FichaProps = ChaveProps & { aoFechar: () => void; planejar: { rotulo: string; acao: () => void } | null }

export function FichaDestino({ destino, aoAlternar, aoFechar, planejar }: FichaProps) {
  const { ultimo, recorde } = destino
  return (
    <Folha titulo={destino.nome} aoFechar={aoFechar}>
      <div>
        {ultimo && (
          <>
            <div className="linha-ficha"><span>Passagem</span><strong>{reais(ultimo.preco)}</strong></div>
            <Trajetos valor={ultimo.terra} opcoes={ultimo.trajetos ?? []} />
            <div className="linha-ficha total"><span>Total</span><strong>{reais(ultimo.total)}</strong></div>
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

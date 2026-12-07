import { api, type Plano, type Viagem } from '../api'

function data(iso: string | null): string {
  return iso ? `${iso.slice(8, 10)}/${iso.slice(5, 7)}` : ''
}

function periodo(inicio: string | null, fim: string | null): string {
  if (!inicio) return 'mês tradicional'
  return !fim || fim === inicio ? data(inicio) : `${data(inicio)} a ${data(fim)}`
}

function capitalizar(texto: string): string {
  return texto.charAt(0).toUpperCase() + texto.slice(1)
}

type Props = {
  viagem: Viagem
  planos: Plano[]
  dias: number
  mesEscolhido: number | null
  inicio: string | null
  aoEscolher: () => void
}

// Um plano por evento curtido: a viagem montada em volta dele, com os outros eventos que
// cabem junto. Em vez de decidir qual evento importa mais, compara os planos lado a lado.
export default function Planos({ viagem, planos, dias, mesEscolhido, inicio, aoEscolher }: Props) {
  async function escolher(plano: Plano) {
    await api.escolherMes(viagem.id, plano.mes)
    if (plano.chegada) await api.definirChegada(viagem.id, plano.chegada)
    aoEscolher()
  }

  if (!planos.length) {
    return <p className="estado">Curta algum evento no deck para o HERMES montar planos em volta dele.</p>
  }
  return (
    <div className="planos">
      <p className="estado">Cada plano é uma viagem de {dias} dias em volta de um evento, com o que cabe junto.</p>
      {planos.map((p, posicao) => {
        // Dois planos no mesmo mês (Comiket e Chichibu em dezembro) se distinguem pela chegada.
        const escolhido = mesEscolhido === p.mes && (!p.chegada || p.chegada === inicio)
        return (
          <article key={`${p.mes}-${posicao}`} className={escolhido ? 'plano escolhido' : 'plano'}>
            <header>
              <strong>{p.eventos.map((e) => e.nome).join(' + ')}</strong>
              <span className={p.nota > 0 ? 'pontos boa' : p.nota < 0 ? 'pontos ruim' : 'pontos'}>
                {p.nota > 0 ? `+${p.nota}` : p.nota}
              </span>
            </header>
            <span className="estado">
              {capitalizar(p.mes_nome)}
              {p.chegada ? ` · chegada em ${data(p.chegada)}` : ''}
            </span>
            {p.justificativa && <span className="estado">{p.justificativa}</span>}
            <ul className="eventos-plano">
              {p.eventos.map((e) => (
                <li key={e.chave}>
                  {e.imperdivel ? '★ ' : ''}{e.nome}: {periodo(e.inicio, e.fim)}
                  {e.fora_da_regiao && <span className="alerta-evento"> (fora do raio)</span>}
                </li>
              ))}
            </ul>
            {(p.boas.length > 0 || p.ruins.length > 0 || p.parciais.length > 0) && (
              <ul className="avisos-mes">
                {p.boas.map((r) => <li key={r} className="bom">{capitalizar(r)}</li>)}
                {p.ruins.map((r) => <li key={r} className="ruim">{capitalizar(r)}</li>)}
                {p.parciais.map((r) => <li key={r} className="parcial">{capitalizar(r)} (parte do mês)</li>)}
              </ul>
            )}
            <button className={escolhido ? 'pequeno' : 'secundario pequeno'} onClick={() => escolher(p)}>
              {escolhido ? 'Plano escolhido ✓' : 'Escolher este plano'}
            </button>
          </article>
        )
      })}
    </div>
  )
}

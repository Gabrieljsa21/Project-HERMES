import { useCallback, useEffect, useState } from 'react'
import { api, type AntesDeIr as Dados, type ItemAntes, type Viagem } from '../api'
import Avisos from '../componentes/Avisos'
import Etapas, { RodapeEtapa, type Etapa } from '../componentes/Etapas'
import { usePraticos } from '../componentes/usePraticos'

type Props = {
  viagem: Viagem
  aoInicio: () => void
  aoIrEtapa: (etapa: Etapa) => void
}

function dataCurta(iso: string): string {
  return `${iso.slice(8, 10)}/${iso.slice(5, 7)}/${iso.slice(0, 4)}`
}

const GRUPOS: { situacao: ItemAntes['situacao']; titulo: string }[] = [
  { situacao: 'agora', titulo: 'Para resolver agora' },
  { situacao: 'depois', titulo: 'Mais para a frente' },
  { situacao: 'feito', titulo: 'Resolvido' },
]

// Etapa 6: o que resolver antes da viagem (reservas do roteiro e itens do país), com a data de cada um.
export default function AntesDeIr({ viagem, aoInicio, aoIrEtapa }: Props) {
  const [dados, setDados] = useState<Dados | null>(null)
  const [erro, setErro] = useState<string | null>(null)

  const carregar = useCallback(() => {
    api.antes(viagem.id).then(setDados).catch((e: Error) => setErro(e.message))
  }, [viagem.id])

  useEffect(carregar, [carregar])
  const conferindo = usePraticos(viagem.id, dados?.praticos_pendentes ?? 0, carregar)

  async function marcar(item: ItemAntes) {
    if (!dados) return
    const feito = item.situacao !== 'feito'
    try {
      await api.marcarAntes(viagem.id, item.chave, feito)
      carregar()
    } catch (e) {
      setErro((e as Error).message)
    }
  }

  return (
    <div className="tela-etapa">
      <header className="barra">
        <button className="secundario" onClick={aoInicio}>Início</button>
        <strong>{viagem.nome}</strong>
        <span className="espaco-barra" />
      </header>
      <Etapas atual="antes" aoIr={aoIrEtapa} />
      {erro && <div className="aviso erro" onClick={() => setErro(null)}>{erro}</div>}
      <Avisos viagem={viagem.id} />
      {!dados ? <p className="estado">Montando a lista...</p> : (
        <div className="antes">
          <section className="resumo-quando">
            <span className="categoria">
              {dados.feitos} de {dados.itens.length} resolvidos · chegada em {dataCurta(dados.inicio)}
            </span>
            <div className="barra-horas">
              <span style={{ width: `${dados.itens.length ? (dados.feitos / dados.itens.length) * 100 : 0}%` }} />
            </div>
            <p className="estado">
              Reservas e ingressos dos lugares do roteiro, com a data a partir da qual dá para reservar, e o que resolver
              antes de embarcar. O HERMES avisa quando cada data chegar.
              {!dados.datas_definidas && ' As datas usam a chegada sugerida: marque a chegada no Roteiro para valer.'}
            </p>
            {conferindo && <p className="aviso-pesquisa">{conferindo}</p>}
          </section>

          {GRUPOS.map((grupo) => {
            const itens = dados.itens.filter((i) => i.situacao === grupo.situacao)
            if (!itens.length) return null
            return (
              <section key={grupo.situacao} className={`dia-roteiro grupo-antes ${grupo.situacao}`}>
                <header><strong>{grupo.titulo} ({itens.length})</strong></header>
                <ul>
                  {itens.map((item) => (
                    <li key={item.chave} className="item-antes">
                      <label>
                        <input type="checkbox" checked={item.situacao === 'feito'} onChange={() => marcar(item)} />
                        <span className="info-opcao">
                          <strong>{item.nome}</strong>
                          <span className="estado">
                            {item.tipo === 'reserva'
                              ? `Reservar a partir de ${dataCurta(item.data)} · visita no dia ${item.dia} (${dataCurta(item.visita ?? item.data)})`
                              : `Até ${dataCurta(item.data)}`}
                          </span>
                          {item.texto && <span className="estado">{item.texto}</span>}
                        </span>
                      </label>
                      {item.url && <a href={item.url} target="_blank" rel="noreferrer">Site</a>}
                    </li>
                  ))}
                </ul>
              </section>
            )
          })}
        </div>
      )}
      <RodapeEtapa atual="antes" aoIr={aoIrEtapa} />
    </div>
  )
}

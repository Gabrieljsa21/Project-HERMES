import { useCallback, useEffect, useState } from 'react'
import { api, type ItemRoteiro, type Roteiro as DadosRoteiro, type Viagem } from '../api'
import Etapas, { RodapeEtapa, type Etapa } from '../componentes/Etapas'

type Props = {
  viagem: Viagem
  aoInicio: () => void
  aoIrEtapa: (etapa: Etapa) => void
}

function horas(valor: number): string {
  return `${String(valor).replace('.', ',')} h`
}

function datasEvento(item: ItemRoteiro): string | null {
  if (!item.evento_periodos?.length) return null
  return item.evento_periodos.map(([inicio, fim]) =>
    inicio === fim ? `${inicio.slice(8, 10)}/${inicio.slice(5, 7)}` : `${inicio.slice(8, 10)} a ${fim.slice(8, 10)}/${fim.slice(5, 7)}`,
  ).join(' e ')
}

// Etapa 4: os dias da viagem, com os lugares agrupados por proximidade.
export default function Roteiro({ viagem, aoInicio, aoIrEtapa }: Props) {
  const [dados, setDados] = useState<DadosRoteiro | null>(null)
  const [erro, setErro] = useState<string | null>(null)

  const carregar = useCallback(() => {
    api.roteiro(viagem.id).then(setDados).catch((e: Error) => setErro(e.message))
  }, [viagem.id])

  useEffect(carregar, [carregar])

  async function alternarNoite() {
    if (!dados) return
    try {
      await api.modoNoite(viagem.id, !dados.noturno)
      carregar()
    } catch (e) {
      setErro((e as Error).message)
    }
  }

  async function trazerDeVolta(item: ItemRoteiro) {
    try {
      await api.reagir(viagem.id, item.chave, 'curtir')
      carregar()
    } catch (e) {
      setErro((e as Error).message)
    }
  }

  async function mover(item: ItemRoteiro, valor: string) {
    try {
      await api.ajustarRoteiro(viagem.id, item.chave, valor === 'auto' ? null : Number(valor))
      carregar()
    } catch (e) {
      setErro((e as Error).message)
    }
  }

  function seletor(item: ItemRoteiro, diaAtual: number | null) {
    if (!dados) return null
    return (
      <select
        className="mover-item"
        value={diaAtual === null ? '' : String(diaAtual)}
        onChange={(e) => mover(item, e.target.value)}
        aria-label={`Mover ${item.nome}`}
      >
        {diaAtual === null && <option value="">Mover para...</option>}
        {dados.dias.map((d) => <option key={d.numero} value={d.numero}>Dia {d.numero}</option>)}
        <option value="0">Tirar do roteiro</option>
        {(item.travado || diaAtual === 0) && <option value="auto">Deixar o HERMES decidir</option>}
      </select>
    )
  }

  function linhaItem(item: ItemRoteiro, diaAtual: number | null) {
    const datas = datasEvento(item)
    return (
      <li key={item.chave} className={item.travado ? 'item-roteiro travado' : 'item-roteiro'}>
        {item.imagem ? <img src={item.imagem.url} alt="" loading="lazy" /> : <div className="miniatura-vazia" />}
        <div className="info-opcao">
          <strong>{item.nome}{item.travado ? ' 🔒' : ''}</strong>
          <span className="estado">
            {[item.tipo_nome ?? item.categoria_nome, horas(item.horas), item.bairro ? `em ${item.bairro}` : item.cidade,
              item.distancia_base_km > 1 ? `${item.distancia_base_km} km da base` : null, datas && `dias ${datas}`]
              .filter(Boolean).join(' · ')}
          </span>
        </div>
        {seletor(item, diaAtual)}
      </li>
    )
  }

  return (
    <div className="tela-etapa">
      <header className="barra">
        <button className="secundario" onClick={aoInicio}>Início</button>
        <strong>{viagem.nome}</strong>
        <span className="espaco-barra" />
      </header>
      <Etapas atual="roteiro" aoIr={aoIrEtapa} />
      {erro && <div className="aviso erro" onClick={() => setErro(null)}>{erro}</div>}
      {!dados ? <p className="estado">Montando o roteiro...</p> : (
        <div className="roteiro">
          <section className="resumo-quando">
            <span className="categoria">
              {dados.numero_dias} dias em {dados.mes_nome}{dados.cidade ? `, a partir de ${dados.cidade}` : ''}
            </span>
            <p className="estado">
              {dados.mes_escolhido ? 'Mês escolhido em "Quando ir".' : 'Mês recomendado em "Quando ir"; escolha outro lá se quiser.'}
              {' '}Os lugares de cada dia ficam perto uns dos outros; os longe viram bate-volta. Use "Mover para" para
              trocar um lugar de dia (ele fica travado 🔒) ou tirar do roteiro.
            </p>
            {dados.avisos.map((a) => <p key={a} className="alerta-evento">{a}</p>)}
            <label className="interruptor-noite">
              <input type="checkbox" checked={dados.noturno} onChange={alternarNoite} />
              <span>
                <strong>Sou da noite</strong>
                <span className="estado">
                  Cada dia ganha {dados.horas_noite} horas à noite para bares, ruas da noite, o Kabukichō, mirantes e
                  encontros de carros, e o HERMES pesquisa os lugares de vida noturna que faltam.
                </span>
              </span>
            </label>
          </section>

          {dados.noturno && dados.noite_descartados.length > 0 && (
            <section className="dia-roteiro removidos">
              <header><strong>Lugares da noite que você descartou ({dados.noite_descartados.length})</strong></header>
              <ol>
                {dados.noite_descartados.map((i) => (
                  <li key={i.chave} className="item-roteiro">
                    {i.imagem ? <img src={i.imagem.url} alt="" loading="lazy" /> : <div className="miniatura-vazia" />}
                    <div className="info-opcao">
                      <strong>{i.nome}</strong>
                      <span className="estado">{[i.tipo_nome ?? i.categoria_nome, i.bairro ? `em ${i.bairro}` : i.cidade].filter(Boolean).join(' · ')}</span>
                    </div>
                    <button className="secundario pequeno" onClick={() => trazerDeVolta(i)}>Trazer de volta</button>
                  </li>
                ))}
              </ol>
            </section>
          )}

          {dados.dias.map((dia) => (
            <section key={dia.numero} className={`dia-roteiro ${dia.tipo}`}>
              <header>
                <strong>Dia {dia.numero} · {dia.titulo}</strong>
                <span className={dia.horas > dia.capacidade ? 'pontos ruim' : 'pontos'}>
                  {horas(dia.horas)} de {horas(dia.capacidade)}
                </span>
              </header>
              <div className="barra-horas"><span style={{ width: `${Math.min(100, (dia.horas / dia.capacidade) * 100)}%` }} /></div>
              {dia.itens.length ? <ol>{dia.itens.map((i) => linhaItem(i, dia.numero))}</ol>
                : <p className="estado">Dia livre: descanso, compras ou o que não coube.</p>}
              {dia.noite.length > 0 && (
                <div className="bloco-noite">
                  <span className="categoria">Noite · {horas(dia.horas_noite)} de {horas(dados.horas_noite)}</span>
                  <ol>{dia.noite.map((i) => linhaItem(i, dia.numero))}</ol>
                </div>
              )}
              {dia.mapa && <a className="link-mapa" href={dia.mapa} target="_blank" rel="noreferrer">Ver a rota do dia no mapa</a>}
            </section>
          ))}

          {dados.nao_coube.length > 0 && (
            <section className="dia-roteiro nao-coube">
              <header><strong>Não coube ({dados.nao_coube.length})</strong></header>
              <p className="estado">Do mais ao menos importante. Mova para um dia ou aumente os dias da viagem.</p>
              <ol>{dados.nao_coube.map((i) => linhaItem(i, null))}</ol>
            </section>
          )}
          {dados.removidos.length > 0 && (
            <section className="dia-roteiro removidos">
              <header><strong>Fora do roteiro ({dados.removidos.length})</strong></header>
              <ol>{dados.removidos.map((i) => linhaItem(i, 0))}</ol>
            </section>
          )}
        </div>
      )}
      <RodapeEtapa atual="roteiro" aoIr={aoIrEtapa} />
    </div>
  )
}

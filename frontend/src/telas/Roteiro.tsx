import { useCallback, useEffect, useState } from 'react'
import { api, type FormatoExportar, type ItemRoteiro, type Roteiro as DadosRoteiro, type Viagem } from '../api'
import Etapas, { RodapeEtapa, type Etapa } from '../componentes/Etapas'
import { numero } from '../formato'
import { usePraticos } from '../componentes/usePraticos'

type Props = {
  viagem: Viagem
  aoInicio: () => void
  aoIrEtapa: (etapa: Etapa) => void
}

function horas(valor: number): string {
  return `${numero(valor, 2)} h`
}

function datasEvento(item: ItemRoteiro): string | null {
  if (!item.evento_periodos?.length) return null
  return item.evento_periodos.map(([inicio, fim]) =>
    inicio === fim ? `${inicio.slice(8, 10)}/${inicio.slice(5, 7)}` : `${inicio.slice(8, 10)} a ${fim.slice(8, 10)}/${fim.slice(5, 7)}`,
  ).join(' e ')
}

const PLURAL_SEMANA = ['segundas', 'terças', 'quartas', 'quintas', 'sextas', 'sábados', 'domingos']

function dataCurta(iso: string): string {
  return `${iso.slice(8, 10)}/${iso.slice(5, 7)}`
}

// "fecha às segundas e terças", "só às sextas e sábados"
function diasDaSemana(dias: number[]): string {
  const nomes = dias.map((d) => PLURAL_SEMANA[d])
  return nomes.length > 1 ? `${nomes.slice(0, -1).join(', ')} e ${nomes[nomes.length - 1]}` : nomes.join('')
}

const INFO_CELULAR = 'Levar no celular\nArquivos do roteiro que abrem sem o HERMES ligado e sem internet.'
const INFO_PDF = 'PDF\nTodos os dias, com a hora de cada lugar, e a lista "Antes de ir", em A4. Leva alguns segundos.'
const INFO_PAGINA = 'Página\nO mesmo conteúdo do PDF, no tamanho da tela do celular. Abre em qualquer navegador.'
const INFO_CALENDARIO = 'Calendário\nUm compromisso por dia da viagem, para importar no Google Agenda.'
const INFO_MAPA = 'Mapa\nUm ponto por lugar, separados por dia, para importar no Google My Maps.'

const ARQUIVOS: [FormatoExportar, string, string][] = [
  ['pdf', 'PDF', INFO_PDF], ['html', 'Página', INFO_PAGINA], ['ics', 'Calendário', INFO_CALENDARIO], ['kml', 'Mapa', INFO_MAPA],
]

// Etapa 4: os dias da viagem, com os lugares agrupados por proximidade.
export default function Roteiro({ viagem, aoInicio, aoIrEtapa }: Props) {
  const [dados, setDados] = useState<DadosRoteiro | null>(null)
  const [erro, setErro] = useState<string | null>(null)

  const carregar = useCallback(() => {
    api.roteiro(viagem.id).then(setDados).catch((e: Error) => setErro(e.message))
  }, [viagem.id])

  useEffect(carregar, [carregar])

  const conferindo = usePraticos(viagem.id, dados?.praticos_pendentes ?? 0, carregar)
  const [endereco, setEndereco] = useState<string | null>(null)
  useEffect(() => {
    api.endereco().then((e) => setEndereco(e.url)).catch(() => undefined)
  }, [])

  const [baixando, setBaixando] = useState<FormatoExportar | null>(null)
  const [erroArquivo, setErroArquivo] = useState<string | null>(null)
  async function baixar(formato: FormatoExportar) {
    setBaixando(formato)
    setErroArquivo(null)
    try {
      await api.exportar(viagem.id, formato)
    } catch (e) {
      setErroArquivo((e as Error).message)
    } finally {
      setBaixando(null)
    }
  }

  async function mudarChegada(valor: string) {
    if (!valor) return
    try {
      await api.definirChegada(viagem.id, valor)
      carregar()
    } catch (e) {
      setErro((e as Error).message)
    }
  }

  // Aplica a sugestão de bases: a primeira vira a cidade base e as outras ficam com os dias delas.
  async function aplicarBases() {
    const sugestao = dados?.sugestao_bases
    if (!sugestao) return
    try {
      const atual = await api.viagem(viagem.id)
      const [primeira, ...outras] = sugestao.bases
      await api.ajustarViagem(viagem.id, {
        dias: atual.dias, ano: atual.ano, cidade_base: primeira.cidade, raio_km: primeira.raio_km,
        bases: outras.map((b) => ({ cidade: b.cidade, raio_km: b.raio_km, dias: b.dias })),
      })
      carregar()
    } catch (e) {
      setErro((e as Error).message)
    }
  }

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
          <strong>
            {item.hora && diaAtual !== null && diaAtual > 0 && <span className="hora-item">{item.hora}</span>}
            {item.nome}{item.travado ? ' 🔒' : ''}{item.data_fixa ? ' 📌' : ''}
          </strong>
          <span className="estado">
            {[item.tipo_nome ?? item.categoria_nome, horas(item.horas), item.bairro ? `em ${item.bairro}` : item.cidade,
              item.distancia_base_km > 1 ? `${item.distancia_base_km} km da base` : null, datas && `dias ${datas}`]
              .filter(Boolean).join(' · ')}
          </span>
          {(item.horario || item.fecha.length > 0 || item.melhor.length > 0 || item.reserva) && (
            <span className="estado pratico">
              {[item.horario && `abre ${item.horario.replace('-', ' às ')}`,
                item.fecha.length > 0 && `fecha às ${diasDaSemana(item.fecha)}`,
                item.melhor.length > 0 && `só às ${diasDaSemana(item.melhor)}`,
                item.reserva && 'reserva antecipada'].filter(Boolean).join(' · ')}
            </span>
          )}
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
              {dados.numero_dias} dias, de {dataCurta(dados.inicio)} a {dataCurta(dados.fim)}
              {dados.cidade ? `, a partir de ${dados.cidade}` : ''}
            </span>
            <label className="chegada-roteiro">
              <span className="estado">Chegada</span>
              <input type="date" value={dados.inicio} onChange={(e) => mudarChegada(e.target.value)} />
              {!dados.datas_definidas && (
                <span className="estado">
                  Data sugerida pelo HERMES ({dados.mes_escolhido ? 'mês escolhido' : 'mês recomendado'} em "Quando ir").
                  Escolha um plano lá ou marque a chegada aqui.
                </span>
              )}
            </label>
            <p className="estado">
              Os lugares de cada dia ficam perto uns dos outros; os longe viram bate-volta. Evento com data oficial entra
              no dia em que acontece (📌) e nenhum lugar cai no dia da semana em que fecha. Use "Mover para" para trocar
              um lugar de dia (ele fica travado 🔒) ou tirar do roteiro.
            </p>
            {dados.bases.length > 0 && (
              <p className="estado">
                {dados.bases.map((b) => `${b.nome}: ${b.dias} ${b.dias === 1 ? 'dia' : 'dias'}`).join(' → ')}
              </p>
            )}
            {dados.sugestao_bases && (
              <div className="sugestao-bases">
                <span className="estado">
                  Sugestão: {dados.sugestao_bases.bases.map((b) => `${b.nome}: ${b.dias} ${b.dias === 1 ? 'dia' : 'dias'}`).join(' → ')}
                  {' '}<span className="ajuda-titulo" title={`Por que mudar\n${dados.sugestao_bases.motivo}`}>ⓘ</span>
                </span>
                <button className="secundario pequeno" onClick={aplicarBases}>Aplicar</button>
              </div>
            )}
            {conferindo && <p className="aviso-pesquisa">{conferindo}</p>}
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
                <strong>
                  Dia {dia.numero} · {dataCurta(dia.data)} ({dia.semana}) · {dia.titulo}
                  {dia.base && dia.tipo !== 'troca' ? <span className="selo-base">{dia.base}</span> : null}
                </strong>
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

          <section className="resumo-quando exportar">
            <span className="categoria">
              Levar no celular<span className="ajuda-titulo" title={INFO_CELULAR}>ⓘ</span>
            </span>
            <div className="links-exportar">
              {ARQUIVOS.map(([formato, rotulo, info]) => (
                <span key={formato}>
                  <button className="secundario" disabled={baixando !== null} onClick={() => baixar(formato)}>
                    {baixando === formato ? 'Gerando...' : rotulo}
                  </button>
                  <span className="ajuda-titulo" title={info}>ⓘ</span>
                </span>
              ))}
            </div>
            {erroArquivo && <p className="alerta-evento">{erroArquivo}</p>}
            {endereco && <p className="estado">No mesmo Wi-Fi, abra {endereco} no celular.</p>}
          </section>
        </div>
      )}
      <RodapeEtapa atual="roteiro" aoIr={aoIrEtapa} />
    </div>
  )
}

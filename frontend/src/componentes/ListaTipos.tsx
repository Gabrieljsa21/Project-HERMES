import { useCallback, useEffect, useState } from 'react'
import { api, type RespostaTipo, type TipoNaRegiao, type Viagem } from '../api'

const RESPOSTAS: { valor: RespostaTipo; nome: string }[] = [
  { valor: 'sim', nome: 'Sim' },
  { valor: 'talvez', nome: 'Talvez' },
  { valor: 'nao', nome: 'Não' },
]

// Ordem das seções: o que vai entrar na viagem primeiro, o que foi recusado por último.
const ORDEM: (RespostaTipo | null)[] = ['sim', 'talvez', null, 'nao']

type Props = { viagem: Viagem; base: string | null }

// Aba "Tipos" da seleção: a resposta de cada pergunta ("Quer visitar um
// aquário?") e o ranking dos lugares do tipo na região, para trocar a escolha.
export default function ListaTipos({ viagem, base }: Props) {
  const [tipos, setTipos] = useState<TipoNaRegiao[] | null>(null)
  const [ativo, setAtivo] = useState<string | null>(null)
  const [erro, setErro] = useState<string | null>(null)

  const carregar = useCallback(() => {
    api.tipos(viagem.id).then(setTipos).catch((e: Error) => setErro(e.message))
  }, [viagem.id])

  useEffect(carregar, [carregar])

  async function executar(acao: Promise<unknown>) {
    try {
      await acao
      carregar()
    } catch (e) {
      setErro((e as Error).message)
    }
  }

  if (tipos === null) return <p className="estado">Carregando...</p>
  const ordenados = [...tipos].sort((a, b) => ORDEM.indexOf(a.resposta) - ORDEM.indexOf(b.resposta))
  // Um tipo por vez, escolhido nas subcategorias: a lista de todos, um embaixo do outro, era longa demais.
  const atual = ordenados.find((t) => t.tipo === ativo) ?? ordenados[0]
  const MARCA: Record<string, string> = { sim: '✓', talvez: '?', nao: '✕' }

  return (
    <div className="lista-tipos">
      {erro && <div className="aviso erro" onClick={() => setErro(null)}>{erro}</div>}
      <nav className="subabas" aria-label="Tipos">
        {ordenados.map((t) => (
          <button key={t.tipo} className={t.tipo === atual?.tipo ? `subaba ativa ${t.resposta ?? 'sem'}` : `subaba ${t.resposta ?? 'sem'}`}
            onClick={() => setAtivo(t.tipo)}>
            {t.resposta ? <span className="marca-resposta">{MARCA[t.resposta]}</span> : null}{t.nome}
          </button>
        ))}
      </nav>
      {atual && [atual].map((t) => (
        <section key={t.tipo} className={`bloco-tipo ${t.resposta === 'nao' ? 'recusado' : ''}`}>
          <header>
            <strong>{t.nome}</strong>
            <span className="estado">{t.resposta === null ? 'sem resposta' : `${t.ranking.length} na região`}</span>
            <div className="trocas">
              {RESPOSTAS.map((r) => (
                <button
                  key={r.valor}
                  className={r.valor === t.resposta ? 'pequeno' : 'secundario pequeno'}
                  onClick={() => executar(r.valor === t.resposta
                    ? api.desfazerTipo(viagem.id, t.tipo)
                    : api.responderTipo(viagem.id, t.tipo, r.valor))}
                >
                  {r.nome}
                </button>
              ))}
            </div>
          </header>
          {(t.resposta === 'sim' || t.resposta === 'talvez') && (
            <ol className="ranking-tipo">
              {t.ranking.map((c) => (
                <li key={c.chave} className={c.escolhido ? 'escolhido' : ''}>
                  {c.imagem ? <img src={c.imagem.url} alt="" loading="lazy" /> : <div className="miniatura-vazia" />}
                  <div className="info-opcao">
                    <strong>{c.nome}</strong>
                    {c.omikuji && (
                      <span className="selo-opcao" title={'Omikuji\nPapel da sorte tradicional, da grande sorte ao azar.'}>Omikuji</span>
                    )}
                    <span className="fama" title={'Fama\nQuanto o lugar é conhecido, pelos artigos na Wikipedia em várias línguas. Nota de visitante não entra.'}>
                      {'★'.repeat(c.fama_estrelas)}<span className="apagada">{'★'.repeat(5 - c.fama_estrelas)}</span>
                      <span className="estado"> fama</span>
                    </span>
                    <span className="estado">
                      {[c.cidade, base && c.distancia_km !== null ? `${c.distancia_km} km de ${base}` : null]
                        .filter(Boolean).join(' · ')}
                    </span>
                    {c.descricao && <p className="resumo-opcao" title={c.descricao}>{c.descricao}</p>}
                  </div>
                  <button
                    className={c.escolhido ? 'pequeno' : 'secundario pequeno'}
                    onClick={() => executar(c.escolhido
                      ? api.desfazer(viagem.id, c.chave)
                      : api.reagir(viagem.id, c.chave, 'curtir'))}
                  >
                    {c.escolhido ? 'Escolhido' : 'Escolher'}
                  </button>
                </li>
              ))}
            </ol>
          )}
        </section>
      ))}
      <p className="estado nota">O ranking pesa a fama do lugar (as estrelas) e a distância da cidade base. As estrelas não
        são nota de visitantes: medem o quanto o lugar é conhecido. Na etapa do roteiro, o ranking passa a seguir a rota de cada dia.</p>
    </div>
  )
}

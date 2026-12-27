import { useEffect, useState } from 'react'
import { api, type Categoria, type Tema } from '../api'

type Props = {
  categorias: Categoria[]
  pais: string
  aoConcluir: () => void
}

const INFO = 'Interesses\nO HERMES pesquisa lugares de cada tema no país, confere no Wikidata ou no OpenStreetMap e mostra todos como cards.'
const CATEGORIA_DOS_TEMAS = 'cultura_pop'

function alternado(conjunto: Set<string>, codigo: string): Set<string> {
  const novo = new Set(conjunto)
  if (novo.has(codigo)) novo.delete(codigo)
  else novo.add(codigo)
  return novo
}

// Pergunta inicial (categorias e temas) e, depois, edição dos temas. As
// categorias só aparecem na primeira vez: depois o peso delas vem das reações,
// e marcar de novo apagaria o que o HERMES aprendeu.
export default function Interesses({ categorias, pais, aoConcluir }: Props) {
  const [temas, setTemas] = useState<Tema[]>([])
  const [primeiraVez, setPrimeiraVez] = useState(true)
  const [escolhidas, setEscolhidas] = useState<Set<string>>(new Set())
  const [temasEscolhidos, setTemasEscolhidos] = useState<Set<string>>(new Set())
  const [salvando, setSalvando] = useState(false)
  const [erro, setErro] = useState<string | null>(null)

  useEffect(() => {
    Promise.all([api.temas(), api.perfil()])
      .then(([lista, perfil]) => {
        setTemas(lista)
        setPrimeiraVez(!perfil.definido)
        setTemasEscolhidos(new Set(perfil.temas))
      })
      .catch((e: Error) => setErro(e.message))
  }, [])

  // Quem marca "Anime, games e cultura pop" quer os lugares desses temas: sem
  // os interesses específicos marcados, o HERMES não pesquisa nenhum deles.
  function escolherCategoria(codigo: string) {
    const novas = alternado(escolhidas, codigo)
    setEscolhidas(novas)
    if (codigo === CATEGORIA_DOS_TEMAS && novas.has(codigo)) {
      const daCategoria = temas.filter((t) => t.grupo === CATEGORIA_DOS_TEMAS).map((t) => t.codigo)
      setTemasEscolhidos(new Set([...temasEscolhidos, ...daCategoria]))
    }
  }

  // Grupos na ordem em que a API manda os temas.
  const grupos = [...new Map(temas.map((t) => [t.grupo ?? '', t.grupo_nome ?? ''])).entries()]

  async function salvar() {
    setSalvando(true)
    try {
      await api.definirInteresses(primeiraVez ? [...escolhidas] : null, [...temasEscolhidos])
      // A pesquisa dos temas novos (e dos principais pontos) roda em segundo plano.
      await api.pesquisarTemas(pais).catch(() => undefined)
      aoConcluir()
    } catch (e) {
      setErro((e as Error).message)
      setSalvando(false)
    }
  }

  return (
    <section className="bloco tela-interesses">
      <h2>{primeiraVez ? 'O que mais te atrai numa viagem?' : 'Seus interesses'}</h2>
      {erro && <div className="aviso erro">{erro}</div>}

      {primeiraVez && (
        <>
          <p className="estado">Escolha quantas quiser. O HERMES continua aprendendo com cada card.</p>
          <div className="chips">
            {categorias.map((c) => (
              <button
                key={c.codigo}
                className={escolhidas.has(c.codigo) ? 'chip escolhido' : 'chip'}
                onClick={() => escolherCategoria(c.codigo)}
                aria-pressed={escolhidas.has(c.codigo)}
              >
                {c.nome}
              </button>
            ))}
          </div>
        </>
      )}

      <h3>Interesses específicos <span className="ajuda-titulo" title={INFO}>ⓘ</span></h3>
      {grupos.map(([grupo, nome]) => (
        <div key={grupo} className="grupo-temas">
          <h4>{nome}</h4>
          <div className="chips">
            {temas.filter((t) => t.grupo === grupo).map((t) => (
              <button
                key={t.codigo}
                className={temasEscolhidos.has(t.codigo) ? 'chip escolhido' : 'chip'}
                onClick={() => setTemasEscolhidos(alternado(temasEscolhidos, t.codigo))}
                aria-pressed={temasEscolhidos.has(t.codigo)}
                title={t.nome.includes(':') ? `# ${t.nome.replace(/:\s*(.)/, (_, letra) => `\n${letra.toUpperCase()}`)}` : ''}
              >
                {t.nome.split(':')[0]}
              </button>
            ))}
          </div>
        </div>
      ))}
      <button onClick={salvar} disabled={salvando}>
        {salvando ? 'Salvando...' : primeiraVez && !escolhidas.size && !temasEscolhidos.size ? 'Pular' : 'Continuar'}
      </button>
    </section>
  )
}

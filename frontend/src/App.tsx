import { useEffect, useState } from 'react'
import { api, type Atracao, type Pais, type Saude } from './api'

// Tela da Fase 0: confirma que backend, banco e provedores conversam.
// O deck de cards substitui a lista na Fase 1.
function App() {
  const [saude, setSaude] = useState<Saude | null>(null)
  const [paises, setPaises] = useState<Pais[]>([])
  const [pais, setPais] = useState<string | null>(null)
  const [atracoes, setAtracoes] = useState<Atracao[]>([])
  const [importando, setImportando] = useState(false)
  const [erro, setErro] = useState<string | null>(null)

  useEffect(() => {
    Promise.all([api.saude(), api.paises()])
      .then(([estado, lista]) => {
        setSaude(estado)
        setPaises(lista)
      })
      .catch((e: Error) => setErro(e.message))
  }, [])

  useEffect(() => {
    if (!pais) return
    api.atracoes(pais).then(setAtracoes).catch((e: Error) => setErro(e.message))
  }, [pais])

  async function importar() {
    if (!pais) return
    setImportando(true)
    try {
      await api.importar(pais)
      setAtracoes(await api.atracoes(pais))
    } catch (e) {
      setErro((e as Error).message)
    } finally {
      setImportando(false)
    }
  }

  return (
    <main className="app">
      <header className="cabecalho">
        <h1>HERMES</h1>
        <span className={erro ? 'estado erro' : 'estado'}>
          {erro ?? (saude ? `v${saude.versao} · esquema ${saude.esquema}` : 'conectando...')}
        </span>
      </header>

      <section className="paises" aria-label="Países">
        {paises.map((p) => (
          <button
            key={p.codigo}
            className={p.codigo === pais ? 'pais selecionado' : 'pais'}
            onClick={() => setPais(p.codigo)}
          >
            {p.nome}
          </button>
        ))}
      </section>

      {pais && (
        <>
          <div className="acoes">
            <button onClick={importar} disabled={importando}>
              {importando ? 'Importando...' : 'Importar catálogo'}
            </button>
            <span className="estado">{atracoes.length} atrações</span>
          </div>
          <ul className="cartoes">
            {atracoes.map((a) => (
              <li key={a.chave} className="cartao">
                <span className="categoria">{a.categoria}</span>
                <h2>{a.nome}</h2>
                {a.descricao && <p>{a.descricao}</p>}
                <div className="fonte">
                  Fonte: {a.fonte ?? 'desconhecida'}
                  {a.fonte_tipo && ` (${a.fonte_tipo})`}
                  {a.licenca && ` · ${a.licenca}`}
                </div>
              </li>
            ))}
          </ul>
        </>
      )}
    </main>
  )
}

export default App

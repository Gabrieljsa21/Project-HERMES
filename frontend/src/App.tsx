import { useCallback, useEffect, useState } from 'react'
import { api, type Categoria, type Pais, type Saude, type Viagem } from './api'
import Deck from './telas/Deck'
import Inicio from './telas/Inicio'
import Interesses from './telas/Interesses'
import Selecao from './telas/Selecao'

type Tela =
  | { nome: 'inicio' }
  | { nome: 'interesses'; viagem: Viagem }
  | { nome: 'deck'; viagem: Viagem }
  | { nome: 'selecao'; viagem: Viagem }

function App() {
  const [saude, setSaude] = useState<Saude | null>(null)
  const [paises, setPaises] = useState<Pais[]>([])
  const [categorias, setCategorias] = useState<Categoria[]>([])
  const [tela, setTela] = useState<Tela>({ nome: 'inicio' })
  const [erro, setErro] = useState<string | null>(null)

  const atualizarPaises = useCallback(() => {
    api.paises().then(setPaises).catch((e: Error) => setErro(e.message))
  }, [])

  useEffect(() => {
    Promise.all([api.saude(), api.categorias()])
      .then(([estado, lista]) => {
        setSaude(estado)
        setCategorias(lista)
      })
      .catch((e: Error) => setErro(e.message))
    atualizarPaises()
  }, [atualizarPaises])

  async function abrirViagem(viagem: Viagem) {
    try {
      const perfil = await api.perfil()
      setTela(perfil.definido ? { nome: 'deck', viagem } : { nome: 'interesses', viagem })
    } catch (e) {
      setErro((e as Error).message)
    }
  }

  return (
    <main className="app">
      {tela.nome === 'inicio' && (
        <header className="cabecalho">
          <h1>HERMES</h1>
          <span className={erro ? 'estado erro' : 'estado'}>
            {erro ?? (saude ? `v${saude.versao}` : 'conectando...')}
          </span>
        </header>
      )}

      {tela.nome === 'inicio' && (
        <Inicio paises={paises} aoAtualizarPaises={atualizarPaises} aoAbrirViagem={abrirViagem} />
      )}
      {tela.nome === 'interesses' && (
        <Interesses
          categorias={categorias}
          pais={tela.viagem.pais}
          aoConcluir={() => setTela({ nome: 'deck', viagem: tela.viagem })}
        />
      )}
      {tela.nome === 'deck' && (
        <Deck
          viagem={tela.viagem}
          categorias={categorias}
          aoVoltar={() => setTela({ nome: 'inicio' })}
          aoAbrirSelecao={() => setTela({ nome: 'selecao', viagem: tela.viagem })}
          aoEditarInteresses={() => setTela({ nome: 'interesses', viagem: tela.viagem })}
        />
      )}
      {tela.nome === 'selecao' && (
        <Selecao viagem={tela.viagem} aoVoltarAoDeck={() => setTela({ nome: 'deck', viagem: tela.viagem })} />
      )}
    </main>
  )
}

export default App

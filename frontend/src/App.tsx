import { useCallback, useEffect, useState } from 'react'
import { api, type Categoria, type Pais, type Saude, type Viagem } from './api'
import type { Etapa } from './componentes/Etapas'
import AntesDeIr from './telas/AntesDeIr'
import Deck from './telas/Deck'
import Inicio from './telas/Inicio'
import Interesses from './telas/Interesses'
import Hospedagem from './telas/Hospedagem'
import Quando from './telas/Quando'
import Roteiro from './telas/Roteiro'
import Selecao from './telas/Selecao'

type Tela =
  | { nome: 'inicio' }
  | { nome: 'interesses'; viagem: Viagem }
  | { nome: 'deck'; viagem: Viagem }
  | { nome: 'selecao'; viagem: Viagem }
  | { nome: 'quando'; viagem: Viagem }
  | { nome: 'roteiro'; viagem: Viagem }
  | { nome: 'orcamento'; viagem: Viagem }
  | { nome: 'antes'; viagem: Viagem }

// Cada etapa da viagem é uma tela; as que ainda não existem não navegam.
const TELA_DA_ETAPA: Partial<Record<Etapa, 'deck' | 'selecao' | 'quando' | 'roteiro' | 'orcamento' | 'antes'>> = {
  descobrir: 'deck',
  revisar: 'selecao',
  quando: 'quando',
  roteiro: 'roteiro',
  orcamento: 'orcamento',
  antes: 'antes',
}

declare global {
  interface Window {
    // Chamada pela janela do Windows (`hermes/janela.py`): "viagem/<id>" ou "inicio".
    irPara?: (destino: string) => boolean
  }
}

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

  function irEtapa(etapa: Etapa, viagem: Viagem) {
    const nome = TELA_DA_ETAPA[etapa]
    if (nome) {
      setTela({ nome, viagem })
      window.scrollTo(0, 0)
    }
  }

  const abrirViagem = useCallback(async (viagem: Viagem) => {
    try {
      const perfil = await api.perfil()
      setTela(perfil.definido ? { nome: 'deck', viagem } : { nome: 'interesses', viagem })
    } catch (e) {
      setErro((e as Error).message)
    }
  }, [])

  useEffect(() => {
    window.irPara = (destino) => {
      const id = Number(/^viagem\/(\d+)$/.exec(destino)?.[1])
      if (!id) {
        setTela({ nome: 'inicio' })
      } else {
        api.viagem(id).then(abrirViagem).catch((e: Error) => {
          setTela({ nome: 'inicio' })
          setErro(e.message)
        })
      }
      window.scrollTo(0, 0)
      return true
    }
    return () => { delete window.irPara }
  }, [abrirViagem])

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
          key={tela.viagem.id}
          categorias={categorias}
          pais={tela.viagem.pais}
          aoConcluir={() => setTela({ nome: 'deck', viagem: tela.viagem })}
        />
      )}
      {tela.nome === 'deck' && (
        <Deck
          key={tela.viagem.id}
          viagem={tela.viagem}
          categorias={categorias}
          aoVoltar={() => setTela({ nome: 'inicio' })}
          aoIrEtapa={(etapa) => irEtapa(etapa, tela.viagem)}
          aoEditarInteresses={() => setTela({ nome: 'interesses', viagem: tela.viagem })}
        />
      )}
      {tela.nome === 'selecao' && (
        <Selecao viagem={tela.viagem} aoInicio={() => setTela({ nome: 'inicio' })}
          aoIrEtapa={(etapa) => irEtapa(etapa, tela.viagem)} />
      )}
      {tela.nome === 'orcamento' && (
        <Hospedagem viagem={tela.viagem} aoInicio={() => setTela({ nome: 'inicio' })}
          aoIrEtapa={(etapa) => irEtapa(etapa, tela.viagem)} />
      )}
      {tela.nome === 'antes' && (
        <AntesDeIr viagem={tela.viagem} aoInicio={() => setTela({ nome: 'inicio' })}
          aoIrEtapa={(etapa) => irEtapa(etapa, tela.viagem)} />
      )}
      {tela.nome === 'roteiro' && (
        <Roteiro viagem={tela.viagem} aoInicio={() => setTela({ nome: 'inicio' })}
          aoIrEtapa={(etapa) => irEtapa(etapa, tela.viagem)} />
      )}
      {tela.nome === 'quando' && (
        <Quando viagem={tela.viagem} aoInicio={() => setTela({ nome: 'inicio' })}
          aoIrEtapa={(etapa) => irEtapa(etapa, tela.viagem)} />
      )}
    </main>
  )
}

export default App

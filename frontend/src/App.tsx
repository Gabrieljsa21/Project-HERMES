import { useCallback, useEffect, useState } from 'react'
import { api, type Aviso, type Categoria, type Destino, type Pais, type Saude, type Viagem } from './api'
import Ajustes from './componentes/Ajustes'
import { agrupar, marcarLidos, type GrupoAvisos } from './avisos'
import { ListaAvisos } from './componentes/Avisos'
import type { Etapa } from './componentes/Etapas'
import FichaViagem from './componentes/FichaViagem'
import Folha from './componentes/Folha'
import Icone from './componentes/Icone'
import Lateral, { AbasCelular, type Aba } from './componentes/Lateral'
import NovaViagem, { type Sugestao } from './componentes/NovaViagem'
import { FichaDestino } from './componentes/Passagens'
import AntesDeIr from './telas/AntesDeIr'
import Deck from './telas/Deck'
import Explorar from './telas/Explorar'
import Inicio from './telas/Inicio'
import Interesses from './telas/Interesses'
import Hospedagem from './telas/Hospedagem'
import Quando from './telas/Quando'
import Roteiro from './telas/Roteiro'
import Selecao from './telas/Selecao'
import { guardarEtapa, ultimaEtapa } from './viagens'

type Tela =
  | { nome: Aba }
  | { nome: 'interesses'; viagem: Viagem }
  | { nome: 'deck'; viagem: Viagem }
  | { nome: 'selecao'; viagem: Viagem }
  | { nome: 'quando'; viagem: Viagem }
  | { nome: 'roteiro'; viagem: Viagem }
  | { nome: 'orcamento'; viagem: Viagem }
  | { nome: 'antes'; viagem: Viagem }

// O que está aberto por cima da tela.
type Janela =
  | { nome: 'nova'; sugestao: Sugestao | null }
  | { nome: 'viagem'; viagem: Viagem }
  | { nome: 'destino'; id: number }
  | { nome: 'avisos' | 'ajustes' }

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
  const [janela, setJanela] = useState<Janela | null>(null)
  const [viagens, setViagens] = useState<Viagem[]>([])
  const [destinos, setDestinos] = useState<Destino[]>([])
  const [avisos, setAvisos] = useState<Aviso[]>([])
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

  // A lista de viagens, os preços e os avisos mudam dentro das telas: confere a cada troca.
  useEffect(() => {
    api.viagens().then(setViagens).catch((e: Error) => setErro(e.message))
    api.destinos().then(setDestinos).catch(() => undefined)
    api.avisos().then(setAvisos).catch(() => undefined)
  }, [tela])

  function irEtapa(etapa: Etapa, viagem: Viagem) {
    const nome = TELA_DA_ETAPA[etapa]
    if (nome) {
      guardarEtapa(viagem.id, etapa)
      setTela({ nome, viagem })
      window.scrollTo(0, 0)
    }
  }

  const abrirViagem = useCallback(async (viagem: Viagem, etapa: Etapa = 'descobrir') => {
    setJanela(null)
    try {
      const perfil = await api.perfil()
      setTela({ nome: perfil.definido ? TELA_DA_ETAPA[etapa] ?? 'deck' : 'interesses', viagem })
      window.scrollTo(0, 0)
    } catch (e) {
      setErro((e as Error).message)
    }
  }, [])

  useEffect(() => {
    window.irPara = (destino) => {
      setJanela(null)
      const id = Number(/^viagem\/(\d+)$/.exec(destino)?.[1])
      if (!id) {
        setTela({ nome: 'inicio' })
      } else {
        api.viagem(id).then((v) => abrirViagem(v)).catch((e: Error) => {
          setTela({ nome: 'inicio' })
          setErro(e.message)
        })
      }
      window.scrollTo(0, 0)
      return true
    }
    return () => { delete window.irPara }
  }, [abrirViagem])

  const grupos = agrupar(avisos)
  const aberta = 'viagem' in tela ? tela.viagem.id : null
  const aba = 'viagem' in tela ? null : tela.nome

  function irAba(nova: Aba) {
    setTela({ nome: nova })
    window.scrollTo(0, 0)
  }

  function lerAvisos(lidos: GrupoAvisos[]) {
    const ids = new Set(lidos.flatMap((g) => g.ids))
    setAvisos((lista) => lista.filter((a) => !ids.has(a.id)))     // somem na hora
    marcarLidos(lidos).catch((e: Error) => setErro(e.message))
  }

  function alternarDestino(destino: Destino) {
    const trocar = (ativo: boolean) => setDestinos((lista) => lista.map((d) => (d.id === destino.id ? { ...d, ativo } : d)))
    trocar(!destino.ativo)
    api.ativarDestino(destino.id, !destino.ativo).catch((e: Error) => {
      trocar(destino.ativo)
      setErro(e.message)
    })
  }

  // Destino com viagem começada abre a viagem; sem ela, "Planejar" já preenche a nova.
  function planejar(destino: Destino) {
    if (!destino.pais) return null
    const pais = destino.pais
    const existente = viagens.find((v) => v.pais === pais && (!destino.cidade || v.cidade_base === destino.cidade))
    if (existente) return { rotulo: 'Abrir viagem', acao: () => abrirViagem(existente, ultimaEtapa(existente.id)) }
    const { ida, volta } = destino.ultimo ?? {}
    const dias = ida && volta ? Math.round((Date.parse(volta) - Date.parse(ida)) / 86_400_000) + 1 : null
    return {
      rotulo: 'Planejar',
      acao: () => setJanela({ nome: 'nova', sugestao: { pais, regiao: {
        cidade_base: destino.cidade, raio_km: destino.cidade ? 150 : null, dias,
        ...(ida ? { ano: Number(ida.slice(0, 4)) } : {}),
      } } }),
    }
  }

  const fechar = () => setJanela(null)
  const novaViagem = () => {
    atualizarPaises()       // o catálogo pode ter acabado de importar
    setJanela({ nome: 'nova', sugestao: null })
  }
  const destinoAberto = janela?.nome === 'destino' ? destinos.find((d) => d.id === janela.id) : undefined

  return (
    <div className="casca">
      <Lateral
        aba={aba} viagens={viagens} aberta={aberta} avisos={grupos.length} aoAba={irAba}
        aoViagem={(v) => abrirViagem(v, ultimaEtapa(v.id))}
        aoOpcoes={(v) => setJanela({ nome: 'viagem', viagem: v })}
        aoNova={novaViagem} aoAvisos={() => setJanela({ nome: 'avisos' })} aoAjustes={() => setJanela({ nome: 'ajustes' })}
      />
      <main className="app">
        {aba && (
          <header className="cabecalho">
            <h1>HERMES</h1>
            <button className="so-icone" onClick={() => setJanela({ nome: 'avisos' })}
              aria-label={grupos.length ? `Avisos: ${grupos.length}` : 'Avisos'}>
              <Icone nome="avisos" />{grupos.length > 0 && <i />}
            </button>
            <button className="so-icone" onClick={() => setJanela({ nome: 'ajustes' })} aria-label="Ajustes"><Icone nome="ajustes" /></button>
          </header>
        )}
        {erro && <button className="aviso erro" onClick={() => setErro(null)}>{erro}</button>}

        {(tela.nome === 'inicio' || tela.nome === 'passagens') && (
          <Inicio
            aba={tela.nome} viagens={viagens} destinos={destinos}
            aoContinuar={(v) => abrirViagem(v, ultimaEtapa(v.id))}
            aoOpcoes={(v) => setJanela({ nome: 'viagem', viagem: v })}
            aoNova={novaViagem}
            aoDestino={(d) => setJanela({ nome: 'destino', id: d.id })} aoAlternar={alternarDestino}
          />
        )}
        {tela.nome === 'explorar' && <Explorar />}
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
        {aba && <AbasCelular aba={aba} aoAba={irAba} />}
      </main>

      {janela?.nome === 'nova' && (
        <NovaViagem paises={paises} sugestao={janela.sugestao} aoFechar={fechar} aoCriar={(v) => abrirViagem(v)}
          aoAjustes={() => setJanela({ nome: 'ajustes' })} />
      )}
      {janela?.nome === 'viagem' && (
        <FichaViagem viagem={janela.viagem} aoFechar={fechar} aoExcluir={(v) => {
          fechar()
          setViagens((lista) => lista.filter((outra) => outra.id !== v.id))
          if (aberta === v.id) irAba('inicio')
        }} />
      )}
      {destinoAberto && (
        <FichaDestino destino={destinoAberto} aoAlternar={alternarDestino} aoFechar={fechar} planejar={planejar(destinoAberto)} />
      )}
      {janela?.nome === 'avisos' && (
        <Folha titulo="Avisos" aoFechar={fechar}>
          {grupos.length ? (
            <>
              <ListaAvisos grupos={grupos} destinos={destinos} aoLer={(g) => lerAvisos([g])} />
              <button className="secundario" onClick={() => lerAvisos(grupos)}>Limpar tudo</button>
            </>
          ) : <p className="estado">Nada novo.</p>}
        </Folha>
      )}
      {janela?.nome === 'ajustes' && (
        <Ajustes paises={paises} versao={saude?.versao ?? null} aoAtualizarPaises={atualizarPaises} aoFechar={fechar} />
      )}
    </div>
  )
}

export default App

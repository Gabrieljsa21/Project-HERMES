import { useEffect, useState } from 'react'
import { api, type Importacao, type Pais, type Regiao, type Viagem } from '../api'
import Avisos from '../componentes/Avisos'
import CamposRegiao from '../componentes/CamposRegiao'
import Destinos from '../componentes/Destinos'
import MaisBarato from '../componentes/MaisBarato'

type Props = {
  paises: Pais[]
  aoAtualizarPaises: () => void
  aoAbrirViagem: (viagem: Viagem) => void
}

export default function Inicio({ paises, aoAtualizarPaises, aoAbrirViagem }: Props) {
  const [viagens, setViagens] = useState<Viagem[]>([])
  const [pais, setPais] = useState('')
  const [nome, setNome] = useState('')
  const [regiao, setRegiao] = useState<Regiao>({ dias: null, cidade_base: null, raio_km: null, ano: new Date().getFullYear() + 1 })
  const [importacoes, setImportacoes] = useState<Record<string, Importacao>>({})
  const [erro, setErro] = useState<string | null>(null)
  // Viagem cujo "Excluir" já foi clicado uma vez e espera a confirmação.
  const [confirmando, setConfirmando] = useState<number | null>(null)

  useEffect(() => {
    api.viagens().then(setViagens).catch((e: Error) => setErro(e.message))
  }, [])

  useEffect(() => {
    if (!pais && paises.length) setPais(paises[0].codigo)
  }, [paises, pais])

  function trocarPais(codigo: string) {
    setPais(codigo)
    setRegiao({ ...regiao, cidade_base: null, raio_km: null })
  }

  // Acompanha as importações em andamento.
  const andamento = Object.entries(importacoes)
    .filter(([, estado]) => estado.situacao === 'importando')
    .map(([codigo]) => codigo)
    .join(',')
  useEffect(() => {
    if (!andamento) return
    const intervalo = setInterval(async () => {
      for (const codigo of andamento.split(',')) {
        const estado = await api.importacao(codigo)
        setImportacoes((anterior) => ({ ...anterior, [codigo]: estado }))
        if (estado.situacao !== 'importando') aoAtualizarPaises()
      }
    }, 2000)
    return () => clearInterval(intervalo)
  }, [andamento, aoAtualizarPaises])

  useEffect(() => {
    paises.forEach((p) => api.importacao(p.codigo)
      .then((estado) => setImportacoes((anterior) => ({ ...anterior, [p.codigo]: estado })))
      .catch(() => undefined))
  }, [paises])

  async function importar(codigo: string) {
    try {
      const estado = await api.importar(codigo)
      setImportacoes((anterior) => ({ ...anterior, [codigo]: estado }))
    } catch (e) {
      setErro((e as Error).message)
    }
  }

  async function criar() {
    try {
      aoAbrirViagem(await api.criarViagem(pais, nome, regiao))
    } catch (e) {
      setErro((e as Error).message)
    }
  }

  // Excluir pede um segundo clique: as reações da viagem somem e não dá para desfazer.
  async function excluir(viagem: Viagem) {
    if (confirmando !== viagem.id) {
      setConfirmando(viagem.id)
      return
    }
    try {
      await api.excluirViagem(viagem.id)
      setViagens((anterior) => anterior.filter((v) => v.id !== viagem.id))
    } catch (e) {
      setErro((e as Error).message)
    } finally {
      setConfirmando(null)
    }
  }

  const paisEscolhido = paises.find((p) => p.codigo === pais)

  return (
    <div className="tela-inicio">
      {erro && <div className="aviso erro" onClick={() => setErro(null)}>{erro}</div>}
      <Avisos />

      <section className="bloco">
        <h2>Para onde vamos?</h2>
        <div className="formulario">
          <select value={pais} onChange={(e) => trocarPais(e.target.value)} aria-label="País">
            {paises.map((p) => <option key={p.codigo} value={p.codigo}>{p.nome}</option>)}
          </select>
          <input placeholder="Nome da viagem (opcional)" value={nome} onChange={(e) => setNome(e.target.value)} />
        </div>
        {pais && <CamposRegiao pais={pais} valor={regiao} aoMudar={setRegiao} />}
        <button onClick={criar} disabled={!paisEscolhido?.atracoes}>Começar</button>
        {paisEscolhido && !paisEscolhido.atracoes && (
          <p className="estado">Importe o catálogo de {paisEscolhido.nome} antes de começar.</p>
        )}
      </section>

      {viagens.length > 0 && (
        <section className="bloco">
          <h2>Suas viagens</h2>
          <ul className="lista">
            {viagens.map((v) => (
              <li key={v.id} className="linha-viagem">
                <button className="linha" onClick={() => aoAbrirViagem(v)}>
                  <strong>{v.nome}</strong>
                  <span className="estado">{v.curtidas ?? 0} curtidas · {typeof v.reacoes === 'number' ? v.reacoes : 0} reações</span>
                </button>
                {confirmando === v.id ? (
                  <span className="confirmar-exclusao">
                    <button className="perigo pequeno" onClick={() => excluir(v)}>Excluir de vez</button>
                    <button className="secundario pequeno" onClick={() => setConfirmando(null)}>Cancelar</button>
                  </span>
                ) : (
                  <button className="secundario pequeno" onClick={() => excluir(v)} title={'Excluir a viagem\nApaga também as reações e o roteiro dela. Pede confirmação.'}>
                    Excluir
                  </button>
                )}
              </li>
            ))}
          </ul>
        </section>
      )}

      <Destinos />
      <MaisBarato />

      <section className="bloco">
        <h2>Catálogo</h2>
        <ul className="lista">
          {paises.map((p) => {
            const estado = importacoes[p.codigo]
            return (
              <li key={p.codigo} className="linha-catalogo">
                <div>
                  <strong>{p.nome}</strong>
                  <div className="estado">
                    {estado?.situacao === 'importando' ? estado.mensagem
                      : estado?.situacao === 'erro' ? `Erro: ${estado.mensagem}`
                        : `${p.atracoes} atrações`}
                  </div>
                </div>
                <button className="secundario" onClick={() => importar(p.codigo)} disabled={estado?.situacao === 'importando'}>
                  {estado?.situacao === 'importando' ? 'Importando...' : p.atracoes ? 'Atualizar' : 'Importar'}
                </button>
              </li>
            )
          })}
        </ul>
        <p className="estado">A importação consulta Wikidata, Wikipedia e Commons e leva alguns minutos.</p>
      </section>
    </div>
  )
}

import { useState } from 'react'
import { api, type Pais, type Regiao, type Viagem } from '../api'
import CamposRegiao from './CamposRegiao'
import Folha from './Folha'

export type Sugestao = { pais: string; regiao: Partial<Regiao> }

type Props = {
  paises: Pais[]
  sugestao: Sugestao | null
  aoFechar: () => void
  aoCriar: (viagem: Viagem) => void
  aoAjustes: () => void
}

export default function NovaViagem({ paises, sugestao, aoFechar, aoCriar, aoAjustes }: Props) {
  const [pais, setPais] = useState(sugestao?.pais ?? paises[0]?.codigo ?? '')
  const [nome, setNome] = useState('')
  const [regiao, setRegiao] = useState<Regiao>({
    dias: null, cidade_base: null, raio_km: null, ano: new Date().getFullYear() + 1, ...sugestao?.regiao,
  })
  const [erro, setErro] = useState<string | null>(null)
  const [criando, setCriando] = useState(false)
  const escolhido = paises.find((p) => p.codigo === pais)

  function trocarPais(codigo: string) {
    setPais(codigo)
    setRegiao({ ...regiao, cidade_base: null, raio_km: null, bases: [] })
  }

  async function criar() {
    setCriando(true)
    try {
      aoCriar(await api.criarViagem(pais, nome, regiao))
    } catch (e) {
      setErro((e as Error).message)
      setCriando(false)
    }
  }

  return (
    <Folha titulo="Nova viagem" aoFechar={aoFechar}>
      {erro && <p className="alerta-evento">{erro}</p>}
      <label className="campo">
        <span className="estado">País</span>
        <select value={pais} onChange={(e) => trocarPais(e.target.value)}>
          {paises.map((p) => <option key={p.codigo} value={p.codigo}>{p.nome}</option>)}
        </select>
      </label>
      {pais && <CamposRegiao pais={pais} valor={regiao} aoMudar={setRegiao} />}
      <label className="campo">
        <span className="estado">Nome</span>
        <input placeholder="Opcional" value={nome} onChange={(e) => setNome(e.target.value)} />
      </label>
      {escolhido && !escolhido.atracoes ? (
        <>
          <p className="estado">Falta importar o catálogo de {escolhido.nome}.</p>
          <button onClick={aoAjustes}>Abrir ajustes</button>
        </>
      ) : (
        <button onClick={criar} disabled={!escolhido || criando}>{criando ? 'Criando...' : 'Começar'}</button>
      )}
    </Folha>
  )
}

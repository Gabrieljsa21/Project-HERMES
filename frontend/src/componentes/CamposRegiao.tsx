import { useEffect, useState } from 'react'
import { api, type Cidade, type Regiao } from '../api'

// Raio a partir da cidade base. Os rótulos dizem o tipo de passeio, não só a distância.
const RAIOS = [
  { km: 30, nome: 'Só a cidade (30 km)' },
  { km: 80, nome: 'Arredores (80 km)' },
  { km: 150, nome: 'Bate-voltas (150 km)' },
  { km: 300, nome: 'Fins de semana fora (300 km)' },
]
const RAIO_PADRAO = 150
const CIDADES_NA_LISTA = 60

type Props = {
  pais: string
  valor: Regiao
  aoMudar: (regiao: Regiao) => void
}

// Quantos dias, a cidade de destino e até onde ir a partir dela. Sem destino
// definido ("Não definido"), o deck usa o país todo.
// Ano da viagem: define de qual edição o HERMES busca as datas dos eventos.
const ANOS = [0, 1, 2].map((n) => new Date().getFullYear() + n)

export default function CamposRegiao({ pais, valor, aoMudar }: Props) {
  const [cidades, setCidades] = useState<Cidade[]>([])

  useEffect(() => {
    if (!pais) return
    api.cidades(pais).then((lista) => setCidades(lista.slice(0, CIDADES_NA_LISTA))).catch(() => setCidades([]))
  }, [pais])

  return (
    <div className="campos-regiao">
      <label>
        <span className="estado">Dias</span>
        <input
          type="number"
          min={1}
          max={90}
          placeholder="?"
          value={valor.dias ?? ''}
          onChange={(e) => aoMudar({ ...valor, dias: e.target.value ? Number(e.target.value) : null })}
        />
      </label>
      <label>
        <span className="estado">Ano</span>
        <select value={valor.ano ?? ''} onChange={(e) => aoMudar({ ...valor, ano: e.target.value ? Number(e.target.value) : null })}>
          <option value="">Não sei</option>
          {ANOS.map((ano) => <option key={ano} value={ano}>{ano}</option>)}
        </select>
      </label>
      <label className="cresce">
        <span className="estado">Destino</span>
        <select
          value={valor.cidade_base ?? ''}
          onChange={(e) => aoMudar({
            ...valor,
            cidade_base: e.target.value || null,
            raio_km: e.target.value ? (valor.raio_km ?? RAIO_PADRAO) : null,
          })}
        >
          <option value="">Não definido</option>
          {cidades.map((c) => (
            <option key={c.chave} value={c.chave}>{c.regiao && c.regiao !== c.nome ? `${c.nome} (${c.regiao})` : c.nome}</option>
          ))}
        </select>
      </label>
      {valor.cidade_base && (
        <label className="cresce">
          <span className="estado">Até onde</span>
          <select value={valor.raio_km ?? RAIO_PADRAO} onChange={(e) => aoMudar({ ...valor, raio_km: Number(e.target.value) })}>
            {RAIOS.map((r) => <option key={r.km} value={r.km}>{r.nome}</option>)}
          </select>
        </label>
      )}
    </div>
  )
}

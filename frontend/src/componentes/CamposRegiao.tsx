import { useEffect, useState } from 'react'
import { api, type BaseExtra, type Cidade, type Regiao } from '../api'

// Raio a partir da cidade base. Os rótulos dizem o tipo de passeio, não só a distância.
const RAIOS = [
  { km: 30, nome: 'Só a cidade (30 km)' },
  { km: 80, nome: 'Arredores (80 km)' },
  { km: 150, nome: 'Bate-voltas (150 km)' },
  { km: 300, nome: 'Fins de semana fora (300 km)' },
]
const RAIO_PADRAO = 150
const RAIO_OUTRA_BASE = 80
const DIAS_OUTRA_BASE = 3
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

  const extras = valor.bases ?? []
  const nomeCidade = (c: Cidade) => (c.regiao && c.regiao !== c.nome ? `${c.nome} (${c.regiao})` : c.nome)
  const diasExtras = extras.reduce((soma, b) => soma + b.dias, 0)
  const principal = cidades.find((c) => c.chave === valor.cidade_base)

  function mudarBase(posicao: number, mudanca: Partial<BaseExtra>) {
    aoMudar({ ...valor, bases: extras.map((b, i) => (i === posicao ? { ...b, ...mudanca } : b)) })
  }

  function incluirBase() {
    const usada = new Set([valor.cidade_base, ...extras.map((b) => b.cidade)])
    const livre = cidades.find((c) => !usada.has(c.chave))
    if (!livre) return
    aoMudar({
      ...valor,
      // Os dias da base nova entram no total: a primeira base não perde os dela.
      dias: (valor.dias ?? 7) + DIAS_OUTRA_BASE,
      bases: [...extras, { cidade: livre.chave, raio_km: RAIO_OUTRA_BASE, dias: DIAS_OUTRA_BASE }],
    })
  }

  function tirarBase(posicao: number) {
    const dias = Math.max(1, (valor.dias ?? 7) - extras[posicao].dias)
    aoMudar({ ...valor, dias, bases: extras.filter((_, i) => i !== posicao) })
  }

  return (
    <div className="campos-regiao">
      <label>
        <span className="estado">{extras.length ? 'Dias no total' : 'Dias'}</span>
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
      {valor.cidade_base && (
        <div className="outras-bases">
          {extras.length > 0 && (
            <span className="estado">
              {principal?.nome ?? 'A primeira base'} fica com {Math.max(1, (valor.dias ?? 7) - diasExtras)} dias; depois:
            </span>
          )}
          {extras.map((base, posicao) => (
            <div key={posicao} className="linha-base">
              <select value={base.cidade} onChange={(e) => mudarBase(posicao, { cidade: e.target.value })}
                aria-label={`Base ${posicao + 2}`}>
                {cidades.map((c) => <option key={c.chave} value={c.chave}>{nomeCidade(c)}</option>)}
              </select>
              <select value={base.raio_km} onChange={(e) => mudarBase(posicao, { raio_km: Number(e.target.value) })}
                aria-label="Até onde">
                {RAIOS.map((r) => <option key={r.km} value={r.km}>{r.nome}</option>)}
              </select>
              <label className="dias-base">
                <input type="number" min={1} max={60} value={base.dias}
                  onChange={(e) => mudarBase(posicao, { dias: Math.max(1, Number(e.target.value) || 1) })} />
                <span className="estado">dias</span>
              </label>
              <button type="button" className="secundario pequeno" onClick={() => tirarBase(posicao)}>Tirar</button>
            </div>
          ))}
          <button type="button" className="secundario pequeno" onClick={incluirBase}>+ Outra cidade na mesma viagem</button>
        </div>
      )}
    </div>
  )
}

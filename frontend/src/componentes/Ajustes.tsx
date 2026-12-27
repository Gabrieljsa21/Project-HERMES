import { useEffect, useState } from 'react'
import { api, type Importacao, type Pais } from '../api'
import { numero } from '../formato'
import Folha from './Folha'

const INFO = 'Catálogo\nOs lugares de cada país, vindos do Wikidata, da Wikipedia e do Commons. Atualizar leva ' +
  'alguns minutos e não apaga reações nem viagens.'

type Props = { paises: Pais[]; versao: string | null; aoAtualizarPaises: () => void; aoFechar: () => void }

export default function Ajustes({ paises, versao, aoAtualizarPaises, aoFechar }: Props) {
  const [importacoes, setImportacoes] = useState<Record<string, Importacao>>({})
  const [erro, setErro] = useState<string | null>(null)
  const codigos = paises.map((p) => p.codigo).join(',')

  useEffect(() => {
    codigos.split(',').filter(Boolean).forEach((codigo) => api.importacao(codigo)
      .then((estado) => setImportacoes((anterior) => ({ ...anterior, [codigo]: estado })))
      .catch(() => undefined))
  }, [codigos])

  // Acompanha as importações em andamento.
  const andamento = Object.entries(importacoes)
    .filter(([, estado]) => estado.situacao === 'importando')
    .map(([codigo]) => codigo)
    .join(',')
  useEffect(() => {
    if (!andamento) return
    const intervalo = setInterval(async () => {
      for (const codigo of andamento.split(',')) {
        const estado = await api.importacao(codigo).catch(() => null)
        if (!estado) continue
        setImportacoes((anterior) => ({ ...anterior, [codigo]: estado }))
        if (estado.situacao !== 'importando') aoAtualizarPaises()
      }
    }, 2000)
    return () => clearInterval(intervalo)
  }, [andamento, aoAtualizarPaises])

  async function importar(codigo: string) {
    try {
      const estado = await api.importar(codigo)
      setImportacoes((anterior) => ({ ...anterior, [codigo]: estado }))
    } catch (e) {
      setErro((e as Error).message)
    }
  }

  return (
    <Folha titulo="Ajustes" aoFechar={aoFechar}>
      {erro && <p className="alerta-evento">{erro}</p>}
      <h3>Catálogo <span className="ajuda-titulo" title={INFO}>ⓘ</span></h3>
      <div>
        {paises.map((p) => {
          const estado = importacoes[p.codigo]
          const importando = estado?.situacao === 'importando'
          return (
            <div key={p.codigo} className="linha-ficha">
              <span>
                <strong>{p.nome}</strong><br />
                <span className="estado">
                  {importando ? estado.mensagem : estado?.situacao === 'erro' ? `Erro: ${estado.mensagem}`
                    : `${numero(p.atracoes)} atrações`}
                </span>
              </span>
              <button className="secundario" onClick={() => importar(p.codigo)} disabled={importando}>
                {importando ? 'Importando...' : p.atracoes ? 'Atualizar' : 'Importar'}
              </button>
            </div>
          )
        })}
      </div>
      {versao && <p className="estado">Versão {versao}</p>}
    </Folha>
  )
}

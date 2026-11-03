import { useState } from 'react'
import { api, type Categoria } from '../api'

type Props = {
  categorias: Categoria[]
  aoConcluir: () => void
}

// Pergunta inicial: ordena os primeiros cards antes de existir qualquer reação.
export default function Interesses({ categorias, aoConcluir }: Props) {
  const [escolhidas, setEscolhidas] = useState<Set<string>>(new Set())
  const [erro, setErro] = useState<string | null>(null)

  function alternar(codigo: string) {
    setEscolhidas((anterior) => {
      const nova = new Set(anterior)
      if (nova.has(codigo)) nova.delete(codigo)
      else nova.add(codigo)
      return nova
    })
  }

  async function salvar() {
    try {
      await api.definirInteresses([...escolhidas])
      aoConcluir()
    } catch (e) {
      setErro((e as Error).message)
    }
  }

  return (
    <section className="bloco tela-interesses">
      <h2>O que mais te atrai numa viagem?</h2>
      <p className="estado">Escolha quantas quiser. O HERMES continua aprendendo com cada card.</p>
      {erro && <div className="aviso erro">{erro}</div>}
      <div className="chips">
        {categorias.map((c) => (
          <button
            key={c.codigo}
            className={escolhidas.has(c.codigo) ? 'chip escolhido' : 'chip'}
            onClick={() => alternar(c.codigo)}
            aria-pressed={escolhidas.has(c.codigo)}
          >
            {c.nome}
          </button>
        ))}
      </div>
      <button onClick={salvar}>{escolhidas.size ? 'Continuar' : 'Pular'}</button>
    </section>
  )
}

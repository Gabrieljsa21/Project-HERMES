import { useEffect, useRef, type ReactNode } from 'react'
import Icone from './Icone'

type Props = { titulo: string; aoFechar: () => void; children: ReactNode }

// Janela sobre a tela: no centro no PC, presa embaixo no celular. Esc, o X e o clique fora fecham.
export default function Folha({ titulo, aoFechar, children }: Props) {
  const janela = useRef<HTMLDialogElement>(null)
  useEffect(() => {
    const atual = janela.current
    if (atual && !atual.open) atual.showModal()
  }, [])
  return (
    <dialog
      ref={janela}
      className="folha"
      aria-label={titulo}
      onCancel={(e) => { e.preventDefault(); aoFechar() }}
      onMouseDown={(e) => { if (e.target === janela.current) aoFechar() }}
    >
      <div className="folha-corpo">
        <header>
          <h2>{titulo}</h2>
          <button className="so-icone" onClick={aoFechar} aria-label="Fechar"><Icone nome="fechar" /></button>
        </header>
        {children}
      </div>
    </dialog>
  )
}

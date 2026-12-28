import { useEffect, useRef, useState } from 'react'

const ZOOM = 15
const LADO = 256   // lado de cada quadro do mapa, em px

type Props = { latitude: number; longitude: number; nome: string }

// Mapa parado do lugar, no espaço da foto que ele não tem: só os quadros do OpenStreetMap que
// cobrem a área, com o alfinete no centro. A política de uso pede a atribuição sempre à vista.
export default function MapaLocal({ latitude, longitude, nome }: Props) {
  const caixa = useRef<HTMLDivElement>(null)
  const [tamanho, setTamanho] = useState({ largura: 0, altura: 0 })

  useEffect(() => {
    if (!caixa.current) return
    const observador = new ResizeObserver(([entrada]) => {
      const { width, height } = entrada.contentRect
      setTamanho({ largura: Math.ceil(width), altura: Math.ceil(height) })
    })
    observador.observe(caixa.current)
    return () => observador.disconnect()
  }, [])

  // Posição do lugar em px do mapa inteiro (projeção Web Mercator).
  const total = 2 ** ZOOM
  const x = ((longitude + 180) / 360) * total * LADO
  const y = ((1 - Math.asinh(Math.tan((latitude * Math.PI) / 180)) / Math.PI) / 2) * total * LADO
  const esquerda = x - tamanho.largura / 2
  const topo = y - tamanho.altura / 2
  const quadros = []
  if (tamanho.largura && tamanho.altura) {
    for (let coluna = Math.floor(esquerda / LADO); coluna * LADO < esquerda + tamanho.largura; coluna++) {
      for (let linha = Math.max(0, Math.floor(topo / LADO)); linha * LADO < topo + tamanho.altura && linha < total; linha++) {
        quadros.push({ coluna: ((coluna % total) + total) % total, linha,
          left: Math.round(coluna * LADO - esquerda), top: Math.round(linha * LADO - topo) })
      }
    }
  }

  return (
    <div className="mapa-local" ref={caixa} role="img" aria-label={`Mapa de ${nome}`}>
      {quadros.map((q) => (
        <img
          key={`${q.coluna}/${q.linha}`}
          src={`https://tile.openstreetmap.org/${ZOOM}/${q.coluna}/${q.linha}.png`}
          style={{ left: q.left, top: q.top }}
          alt=""
          draggable={false}
          onError={(e) => { e.currentTarget.style.visibility = 'hidden' }}
        />
      ))}
      <svg className="alfinete" viewBox="0 0 24 24" aria-hidden="true">
        <path d="M12 22s7-6.2 7-12a7 7 0 1 0-14 0c0 5.8 7 12 7 12z" />
        <circle cx="12" cy="10" r="2.5" />
      </svg>
      <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noreferrer">© OpenStreetMap</a>
    </div>
  )
}

import type { FotoDestino } from '../api'
import { naLargura } from '../formato'
import Icone from './Icone'

export default function Miniatura({ foto }: { foto?: FotoDestino | null }) {
  return foto
    ? <img className="mini" src={naLargura(foto.url, 250)} alt="" loading="lazy" />
    : <span className="mini"><Icone nome="aviao" /></span>
}

export function CreditoFoto({ foto }: { foto?: FotoDestino | null }) {
  if (!foto) return null
  const texto = `Foto: ${[foto.lugar, foto.autor, foto.licenca].filter(Boolean).join(' · ')}`
  return <p className="estado">{foto.pagina ? <a href={foto.pagina} target="_blank" rel="noreferrer">{texto}</a> : texto}</p>
}

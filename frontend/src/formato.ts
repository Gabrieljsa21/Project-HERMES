// Números na tela, no formato brasileiro: ponto a cada 3 casas e vírgula no decimal.

export function numero(valor: number, casas = 0): string {
  return valor.toLocaleString('pt-BR', { maximumFractionDigits: casas })
}

export function reais(valor: number): string {
  return valor.toLocaleString('pt-BR', { style: 'currency', currency: 'BRL', maximumFractionDigits: 0 })
}

// 330 -> "5h30"; 45 -> "45 min"
export function duracao(minutos: number): string {
  const resto = minutos % 60
  if (minutos < 60) return `${minutos} min`
  return `${Math.floor(minutos / 60)}h${resto ? String(resto).padStart(2, '0') : ''}`
}

// "2027-02-15" -> "15/02"
export function dataCurta(iso: string | null | undefined): string {
  return iso ? `${iso.slice(8, 10)}/${iso.slice(5, 7)}` : '?'
}

// O Commons entrega a foto na largura pedida: a miniatura não baixa a imagem grande.
export function naLargura(url: string, largura: number): string {
  return url.replace(/([?&]width=)\d+/, `$1${largura}`)
}

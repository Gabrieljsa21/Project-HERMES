// Números na tela, no formato brasileiro: ponto a cada 3 casas e vírgula no decimal.

export function numero(valor: number, casas = 0): string {
  return valor.toLocaleString('pt-BR', { maximumFractionDigits: casas })
}

export function reais(valor: number): string {
  return valor.toLocaleString('pt-BR', { style: 'currency', currency: 'BRL', maximumFractionDigits: 0 })
}

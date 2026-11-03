import type { Card } from '../api'

const NOMES_FONTE: Record<string, string> = {
  'wikipedia-pt': 'Wikipedia',
  'wikipedia-en': 'Wikipedia (inglês)',
  wikidata: 'Wikidata',
  'wikimedia-commons': 'Wikimedia Commons',
  exemplo: 'exemplo',
}

function nome(provedor: string | null): string {
  return provedor ? (NOMES_FONTE[provedor] ?? provedor) : 'desconhecida'
}

// Atribuição exigida pelas licenças CC BY-SA (texto) e pelas licenças de cada foto.
export default function Creditos({ card }: { card: Card }) {
  return (
    <div className="creditos">
      {card.imagem && (
        <div>
          Foto:{' '}
          {card.imagem.pagina ? (
            <a href={card.imagem.pagina} target="_blank" rel="noreferrer">{card.imagem.autor ?? 'autor desconhecido'}</a>
          ) : (
            card.imagem.autor ?? 'autor desconhecido'
          )}
          {card.imagem.licenca && ` · ${card.imagem.licenca}`}
        </div>
      )}
      {card.fonte_descricao && (
        <div>
          Texto:{' '}
          {card.fonte_descricao.url ? (
            <a href={card.fonte_descricao.url} target="_blank" rel="noreferrer">{nome(card.fonte_descricao.provedor)}</a>
          ) : (
            nome(card.fonte_descricao.provedor)
          )}
          {card.fonte_descricao.licenca && ` · ${card.fonte_descricao.licenca}`}
        </div>
      )}
      <div>
        Dados:{' '}
        {card.fonte.url ? (
          <a href={card.fonte.url} target="_blank" rel="noreferrer">{nome(card.fonte.provedor)}</a>
        ) : (
          nome(card.fonte.provedor)
        )}
        {card.fonte.licenca && ` · ${card.fonte.licenca}`}
      </div>
    </div>
  )
}

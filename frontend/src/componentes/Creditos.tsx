import type { Card } from '../api'

const NOMES_FONTE: Record<string, string> = {
  wikidata: 'Wikidata',
  'wikimedia-commons': 'Wikimedia Commons',
  openstreetmap: 'OpenStreetMap',
  'llm-pt': 'frase gerada por IA, sem fonte aberta',
  exemplo: 'exemplo',
}

const IDIOMAS: Record<string, string> = {
  en: 'inglês',
  es: 'espanhol',
  it: 'italiano',
  fr: 'francês',
  de: 'alemão',
}

// "wikipedia-es" -> "Wikipedia (espanhol)"; "wikidata-descricao-en" -> "Wikidata (inglês)".
function nome(provedor: string | null): string {
  if (!provedor) return 'desconhecida'
  const texto = provedor.match(/^(wikipedia|wikivoyage|wikidata-descricao)-(\w+)$/)
  if (texto) {
    const base = { wikipedia: 'Wikipedia', wikivoyage: 'Wikivoyage' }[texto[1]] ?? 'Wikidata'
    return IDIOMAS[texto[2]] ? `${base} (${IDIOMAS[texto[2]]})` : base
  }
  return NOMES_FONTE[provedor] ?? provedor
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
          {card.traducao && (card.fonte_descricao.provedor?.startsWith('wikivoyage-')
            ? ` · resumido por IA (${card.traducao.modelo.replace(/^.*\//, '')}) a partir do guia, veja o original no link`
            : ` · traduzido por IA (${card.traducao.modelo.replace(/^.*\//, '')}), veja o original no link`)}
        </div>
      )}
      {card.fonte && (
        <div>
          Dados:{' '}
          {card.fonte.url ? (
            <a href={card.fonte.url} target="_blank" rel="noreferrer">{nome(card.fonte.provedor)}</a>
          ) : (
            nome(card.fonte.provedor)
          )}
          {card.fonte.licenca && ` · ${card.fonte.licenca}`}
        </div>
      )}
      {card.curioso_url && (
        <div>
          Lugar curioso:{' '}
          <a href={card.curioso_url} target="_blank" rel="noreferrer">ver no Atlas Obscura</a> · indicado pelo Wikidata
        </div>
      )}
      {card.temas?.some((t) => t !== 'curiosos') ? (
        <div>Encontrado na pesquisa por tema (sugerido por IA, conferido no Wikidata)</div>
      ) : null}
    </div>
  )
}

export type Saude = { status: string; versao: string; esquema: number }

export type Pais = { codigo: string; nome: string; moeda: string; atracoes: number }

export type Categoria = { codigo: string; nome: string }

export type TipoReacao = 'curtir' | 'descartar' | 'talvez' | 'ja_conheco'

export type Importacao = {
  situacao: 'parada' | 'importando' | 'concluida' | 'erro'
  mensagem?: string
  resultado?: { cidades?: number; atracoes?: number; aviso?: string | null }
}

export type Perfil = { definido: boolean; pesos: Record<string, number>; temas: string[] }

export type Tema = { codigo: string; nome: string; grupo?: string; grupo_nome?: string }

export type EstadoTemas = {
  tarefa: Importacao
  pendentes: string[]
  temas: (Tema & { escolhido: boolean; encontrados?: number; pesquisado_em?: string })[]
}

export type RespostaTipo = 'sim' | 'nao' | 'talvez'

export type Opcao = {
  chave: string
  nome: string
  cidade: string | null
  distancia_km: number | null
  imagem: Card['imagem']
}

export type TipoNaRegiao = {
  tipo: string
  nome: string
  pergunta: string
  resposta: RespostaTipo | null
  ranking: (Card & { escolhido: boolean; fama_estrelas: number; omikuji?: boolean })[]
}

export type MesAvaliado = {
  mes: number
  nome: string
  nota: number
  clima: {
    tmax: number | null
    tmin: number | null
    chuva_mm: number | null
    dias_chuva: number | null
    neve_cm: number | null
  } | null
  eventos: { chave: string; nome: string; reacao: TipoReacao }[]
  avisos: { texto: string; rotulo: string; efeito: number; origem: string; parcial?: boolean }[]
  restricoes: string[]
}

export type EventoAvaliado = {
  chave: string
  nome: string
  reacao: TipoReacao
  meses: number[]
  imperdivel: boolean
  imagem: Card['imagem']
  edicao: {
    inicio: string
    fim: string | null
    local: string | null
    cidade: string | null
    situacao: 'confirmada' | 'estimada'
    fonte_url: string
    distancia_km: number | null
    periodos: { inicio: string; fim: string }[]
  } | null
}

export type ItemRoteiro = {
  chave: string
  nome: string
  tipo: string | null
  tipo_nome: string | null
  categoria_nome: string
  imagem: Card['imagem']
  cidade: string | null
  bairro: string | null
  distancia_base_km: number
  horas: number
  evento_periodos: [string, string][] | null
  travado: boolean
  data_fixa: boolean
  horario: string | null
  hora?: string | null
  fecha: number[]
  melhor: number[]
  reserva: boolean
}

export type FormatoExportar = 'pdf' | 'html' | 'ics' | 'kml'

export type Roteiro = {
  dias: { numero: number; tipo: string; titulo: string; horas: number; capacidade: number; itens: ItemRoteiro[];
    mapa: string | null; noite: ItemRoteiro[]; horas_noite: number; data: string; semana: string;
    base: string | null }[]
  inicio: string
  fim: string
  datas_definidas: boolean
  bases: { nome: string; dias: number; primeiro_dia: number | null }[]
  // Dias e ordem das bases sugeridos (null: já estão assim). A primeira vira a cidade base.
  sugestao_bases: { bases: { indice: number; nome: string; cidade: string; raio_km: number; dias: number }[];
    motivo: string } | null
  praticos_pendentes: number
  noturno: boolean
  horas_noite: number
  noite_descartados: ItemRoteiro[]
  nao_coube: ItemRoteiro[]
  removidos: ItemRoteiro[]
  mes: number
  mes_nome: string
  mes_escolhido: boolean
  numero_dias: number
  cidade: string | null
  avisos: string[]
}

export type Hotel = {
  id: string
  nome: string
  estrelas: number | null
  nota: number | null
  avaliacoes: number
  local: string | null
  imagem: string | null
  comodidades: string | null
  anunciante: string | null
  total: number
  por_noite: number
  link: string
  cancelamento_gratis: boolean
  cafe: boolean
}

export type Voo = {
  preco: number
  horas: number
  ida: { saida: string | null; chegada: string | null; paradas: number | null; rota: string[] | null }
  volta: { saida: string | null; chegada: string | null; paradas: number | null; rota: string[] | null }
  companhias: string[]
  link: string
  // Ida até a primeira base e volta saindo da última, em duas passagens só de ida.
  link_volta?: string
  volta_por?: string
  fonte?: 'Kiwi' | 'Skiplagged'
}

export type BaseHospedagem = {
  indice: number
  nome: string
  chegada: string
  saida: string
  noites: number
  hoteis: Hotel[]
  escolhido: Hotel | null
  aviso_escolhido: string | null   // o escolhido saiu da lista (datas mudaram ou o Trivago deixou de mostrar)
  ponto: { latitude: number; longitude: number; descricao: string }
}

export type ItemAntes = {
  chave: string
  tipo: 'reserva' | 'geral'
  nome: string
  texto: string | null
  data: string
  visita: string | null
  dia: number | null
  url: string | null
  situacao: 'feito' | 'agora' | 'depois'
}

export type AntesDeIr = {
  itens: ItemAntes[]
  inicio: string
  datas_definidas: boolean
  feitos: number
  praticos_pendentes: number
}

export type Aviso = { id: number; viagem_id: number | null; alvo_id: number | null; viagem: string; tipo: string; texto: string; link: string | null }

// Uma forma de ir e voltar de casa até o aeroporto que serve para o horário do voo. `minutos` é o
// tempo de viagem e `espera`, os minutos no aeroporto entre o voo e o trem.
export type Trajeto = { nome: string; valor: number; no_total: boolean
  trechos: { sentido: string; meio: string; valor: number; minutos: number | null; espera: number | null; como: string | null }[] }

// `total` = passagem (`preco`) + ônibus de ida e volta até o aeroporto (`terra`).
type PrecoDestino = { dia: string; preco: number; terra: number; total: number; link: string | null;
  origem: string | null; origem_nome: string | null; ida: string | null; volta: string | null
  trajetos: Trajeto[] }

// Para onde é mais barato voar, sem país escolhido (Skiplagged).
export type MaisBarato = {
  origem: string
  ida: string
  volta: string
  destinos: { destino: string; aeroporto: string | null; regiao: string | null; preco: number; link: string }[]
}

// Foto do lugar mais conhecido do destino, com o crédito do Commons.
export type FotoDestino = { lugar: string; url: string; autor: string | null; licenca: string | null; pagina: string | null }

// Destino vigiado sem data: a passagem mais barata de 1 a 6 meses à frente.
export type Destino = {
  id: number
  nome: string
  destino: string
  origens: string
  noites_min: number
  noites_max: number
  dias_de: number
  dias_ate: number
  ativo: boolean
  origens_nomes: string[]
  ultimo: PrecoDestino | null
  recorde: PrecoDestino | null
  dias_acompanhados: number
  // Onde o destino está no catálogo: país inteiro ou cidade.
  pais: string | null
  cidade: string | null
  foto: FotoDestino | null
}

export type Hospedagem = {
  bases: BaseHospedagem[]
  precos: { alerta: boolean; historico: { dia: string; preco: number; link: string | null }[] }
  inicio: string | null
  fim?: string
  noites?: number
  dias: number
  origem: string | null
  sugestao_inicio: string | null
  mes_nome: string
  ponto?: { latitude: number; longitude: number; descricao: string }
  hoteis: Hotel[]
  voos: Voo[]
  escolhidos: { hotel: Hotel | null; voo: Voo | null }
  // `estimativa`: sem datas, pela diária prevista no mês e pelo calendário de passagens.
  orcamento?: {
    partes: Record<string, number[]>; total: number[]; estimativa?: boolean; mes?: string
    passe?: { nome: string; preco: number; dias: number } | null; trens_avulso?: number[] | null
  }
  custos_locais?: { fonte?: string; moeda?: string
    cambio?: { referencia: number; efetiva: number; spread: number; iof: number; fonte: string | null } | null }
  erros: Record<string, string>
  consultas: { hoteis?: string; voos?: string }
  falta?: string
}

export type Plano = {
  mes: number
  mes_nome: string
  nota: number
  chegada: string | null
  eventos: { chave: string; nome: string; imperdivel: boolean; inicio: string | null; fim: string | null;
    fora_da_regiao: boolean }[]
  boas: string[]
  ruins: string[]
  parciais: string[]
  imperdivel: boolean
  // Com chegada: os feriados curtos pelo dia exato ("Evita: Golden Week (29/04 a 05/05).").
  justificativa: string | null
}

// Preço por mês em "Quando ir": diária média prevista (por "AAAA-MM") e a ida mais barata nos meses pedidos.
export type PrecosMes = { hotel: Record<string, number>; ida: Record<string, number>; erros: Record<string, string>;
  cidade: string | null }

export type QuandoIr = {
  ano: number
  cidade: string | null
  erro_clima: string | null
  recomendados: number[]
  meses: MesAvaliado[]
  conflitos: { tipo: string; texto: string }[]
  eventos: EventoAvaliado[]
  edicoes_pendentes: number
  planos: Plano[]
  dias: number
  inicio: string | null
  mes_escolhido: number | null
  temporadas: {
    nome: string
    texto: string
    efeito: number
    meses: number[]
    meses_parciais: number[]
    tema: string | null
  }[]
  fontes: { clima: string | null; temporadas: string | null; eventos: string }
}

// Mais uma base da viagem, depois da cidade base: quantos dias ficar e até onde ir a partir dela.
export type BaseExtra = { cidade: string; raio_km: number; dias: number; nome?: string }

export type Regiao = {
  dias: number | null
  cidade_base: string | null
  raio_km: number | null
  ano: number | null
  bases?: BaseExtra[]
}

export type Cidade = { chave: string; nome: string; regiao: string | null; populacao: number | null }

export type Viagem = Regiao & {
  id: number
  pais: string
  nome: string
  criado_em: string
  mes?: number | null
  inicio?: string | null
  // Escolhas da etapa 5 (JSON); aqui só importa se existem.
  voo?: string | null
  hospedagem?: string | null
  foto?: FotoDestino | null
  cidade_base_nome?: string | null
  bases?: BaseExtra[]
  curtidas?: number
  reacoes?: number | Record<TipoReacao, number>
  atracoes?: number
}

type Origem = { provedor: string | null; url: string | null; licenca: string | null }

// `especie` "tipo" é a pergunta "Quer visitar um aquário?": sem descrição nem
// fonte própria, com `pergunta`, `opcoes` (os melhores da região) e `total`.
export type Card = {
  especie: 'lugar' | 'tipo'
  chave: string
  nome: string
  tipo: string | null
  tipo_nome?: string | null
  temas?: string[]
  curioso_url?: string | null      // página do lugar no Atlas Obscura
  pergunta?: string
  opcoes?: Opcao[]
  total?: number
  descricao: string | null
  categoria: string
  categoria_nome: string
  cidade: string | null
  regiao: string | null
  reacao: TipoReacao | null
  exploracao?: boolean
  latitude?: number | null
  longitude?: number | null
  distancia_km: number | null
  bairro?: string | null
  meses?: number[]
  fonte?: Origem
  fonte_descricao?: Origem | null
  traducao?: { modelo: string } | null
  imagem: { url: string; autor: string | null; licenca: string | null; pagina: string | null } | null
}

const NOMES_MES = ['janeiro', 'fevereiro', 'março', 'abril', 'maio', 'junho', 'julho', 'agosto',
  'setembro', 'outubro', 'novembro', 'dezembro']

// [8, 12] -> "agosto e dezembro"
export function nomesDosMeses(meses: number[]): string {
  const nomes = meses.map((m) => NOMES_MES[m - 1])
  return nomes.length > 1 ? `${nomes.slice(0, -1).join(', ')} e ${nomes[nomes.length - 1]}` : nomes.join('')
}

async function pedir<T>(caminho: string, metodo = 'GET', corpo?: unknown): Promise<T> {
  const resposta = await fetch(caminho, {
    method: metodo,
    headers: corpo === undefined ? undefined : { 'Content-Type': 'application/json' },
    body: corpo === undefined ? undefined : JSON.stringify(corpo),
  })
  if (!resposta.ok) {
    let detalhe = ''
    try {
      detalhe = (await resposta.json()).detail ?? ''
    } catch {
      // resposta sem JSON
    }
    throw new Error(detalhe || `${metodo} ${caminho}: ${resposta.status}`)
  }
  return resposta.json() as Promise<T>
}

// Gera o arquivo no servidor e entrega ao navegador para salvar: a tela sabe quando ficou pronto.
async function baixar(caminho: string): Promise<void> {
  const resposta = await fetch(caminho)
  if (!resposta.ok) {
    const corpo = await resposta.json().catch(() => null) as { detail?: string } | null
    throw new Error(corpo?.detail || `GET ${caminho}: ${resposta.status}`)
  }
  const nome = /filename="([^"]+)"/.exec(resposta.headers.get('Content-Disposition') ?? '')?.[1] ?? 'roteiro'
  const url = URL.createObjectURL(await resposta.blob())
  const link = document.createElement('a')
  link.href = url
  link.download = nome
  link.click()
  setTimeout(() => URL.revokeObjectURL(url), 60_000)      // a janela de salvar pode demorar
}

function consulta(parametros: Record<string, string | number | undefined>): string {
  const busca = new URLSearchParams()
  for (const [nome, valor] of Object.entries(parametros)) {
    if (valor !== undefined && valor !== '') busca.set(nome, String(valor))
  }
  const texto = busca.toString()
  return texto ? `?${texto}` : ''
}

const codificar = encodeURIComponent

export const api = {
  saude: () => pedir<Saude>('/api/saude'),
  paises: () => pedir<Pais[]>('/api/paises'),
  categorias: () => pedir<Categoria[]>('/api/categorias'),
  importar: (pais: string) => pedir<Importacao>(`/api/paises/${pais}/importar`, 'POST'),
  importacao: (pais: string) => pedir<Importacao>(`/api/paises/${pais}/importacao`),
  perfil: () => pedir<Perfil>('/api/perfil'),
  definirInteresses: (categorias: string[] | null, temas: string[]) =>
    pedir<Perfil>('/api/perfil/interesses', 'PUT', { categorias, temas }),
  temas: () => pedir<Tema[]>('/api/temas'),
  estadoTemas: (pais: string) => pedir<EstadoTemas>(`/api/paises/${pais}/temas`),
  pesquisarTemas: (pais: string) => pedir<Importacao>(`/api/paises/${pais}/temas/pesquisar`, 'POST'),
  tipos: (id: number) => pedir<TipoNaRegiao[]>(`/api/viagens/${id}/tipos`),
  quando: (id: number) => pedir<QuandoIr>(`/api/viagens/${id}/quando`),
  precosMes: (id: number, meses: number[]) =>
    pedir<PrecosMes>(`/api/viagens/${id}/precos-mes${consulta({ meses: meses.join(',') })}`),
  hospedagem: (id: number) => pedir<Hospedagem>(`/api/viagens/${id}/hospedagem`),
  definirDatas: (id: number, inicio: string | null, origem: string | null) =>
    pedir<{ ok: boolean }>(`/api/viagens/${id}/datas`, 'PUT', { inicio, origem }),
  definirChegada: (id: number, inicio: string) => pedir<{ ok: boolean }>(`/api/viagens/${id}/datas`, 'PUT', { inicio }),
  escolher: (id: number, tipo: 'hotel' | 'voo', item: Hotel | Voo | null, base = 0) =>
    pedir<{ ok: boolean }>(`/api/viagens/${id}/escolha`, 'PUT', { tipo, item, base }),
  alertaPreco: (id: number, ativo: boolean) => pedir<{ ok: boolean }>(`/api/viagens/${id}/alerta`, 'PUT', { ativo }),
  conferirPraticos: (id: number) => pedir<Importacao>(`/api/viagens/${id}/praticos`, 'POST'),
  estadoPraticos: (id: number) => pedir<Importacao>(`/api/viagens/${id}/praticos`),
  antes: (id: number) => pedir<AntesDeIr>(`/api/viagens/${id}/antes`),
  marcarAntes: (id: number, chave: string, feito: boolean) =>
    pedir<{ ok: boolean }>(`/api/viagens/${id}/antes/${encodeURIComponent(chave)}`, 'PUT', { feito }),
  avisos: (viagem?: number) => pedir<Aviso[]>(`/api/avisos${consulta({ viagem })}`),
  avisoLido: (id: number) => pedir<{ ok: boolean }>(`/api/avisos/${id}/lido`, 'POST'),
  destinos: () => pedir<Destino[]>('/api/destinos'),
  ativarDestino: (id: number, ativo: boolean) => pedir<{ ok: boolean }>(`/api/destinos/${id}`, 'PUT', { ativo }),
  maisBarato: (origem?: string) => pedir<MaisBarato>(`/api/mais-barato${consulta({ origem })}`),
  endereco: () => pedir<{ url: string | null }>('/api/endereco'),
  escolherMes: (id: number, mes: number | null) => pedir<{ ok: boolean }>(`/api/viagens/${id}/mes`, 'PUT', { mes }),
  roteiro: (id: number) => pedir<Roteiro>(`/api/viagens/${id}/roteiro`),
  exportar: (id: number, formato: FormatoExportar) => baixar(`/api/viagens/${id}/exportar/${formato}`),
  modoNoite: (id: number, noturno: boolean) => pedir<{ ok: boolean }>(`/api/viagens/${id}/noturno`, 'PUT', { noturno }),
  ajustarRoteiro: (id: number, chave: string, dia: number | null) =>
    pedir<{ ok: boolean }>(`/api/viagens/${id}/roteiro/${encodeURIComponent(chave)}`, 'PUT', { dia }),
  conferirEdicoes: (id: number) => pedir<Importacao>(`/api/viagens/${id}/edicoes`, 'POST'),
  estadoEdicoes: (id: number) => pedir<Importacao>(`/api/viagens/${id}/edicoes`),
  marcarImperdivel: (id: number, chave: string) =>
    pedir<{ ok: boolean }>(`/api/viagens/${id}/imperdiveis/${encodeURIComponent(chave)}`, 'PUT'),
  desmarcarImperdivel: (id: number, chave: string) =>
    pedir<{ ok: boolean }>(`/api/viagens/${id}/imperdiveis/${encodeURIComponent(chave)}`, 'DELETE'),
  responderTipo: (id: number, tipo: string, resposta: RespostaTipo) =>
    pedir<{ ok: boolean }>(`/api/viagens/${id}/tipos`, 'POST', { tipo, resposta }),
  desfazerTipo: (id: number, tipo: string) =>
    pedir<{ ok: boolean }>(`/api/viagens/${id}/tipos/${encodeURIComponent(tipo)}`, 'DELETE'),
  viagens: () => pedir<Viagem[]>('/api/viagens'),
  viagem: (id: number) => pedir<Viagem & { reacoes: Record<TipoReacao, number> }>(`/api/viagens/${id}`),
  criarViagem: (pais: string, nome: string, regiao: Regiao) =>
    pedir<Viagem>('/api/viagens', 'POST', { pais, nome, ...regiao }),
  ajustarViagem: (id: number, regiao: Regiao) =>
    pedir<Viagem & { reacoes: Record<TipoReacao, number> }>(`/api/viagens/${id}`, 'PATCH', regiao),
  cidades: (pais: string) => pedir<Cidade[]>(`/api/paises/${pais}/cidades`),
  deck: (id: number, filtros: { categoria?: string; busca?: string; excluir?: string[] }) =>
    pedir<Card[]>(`/api/viagens/${id}/deck${consulta({
      quantidade: 8, categoria: filtros.categoria, busca: filtros.busca, excluir: filtros.excluir?.join(','),
    })}`),
  cards: (id: number, reacao: TipoReacao) => pedir<Card[]>(`/api/viagens/${id}/cards${consulta({ reacao })}`),
  reagir: (id: number, chave: string, tipo: TipoReacao) =>
    pedir<{ ok: boolean }>(`/api/viagens/${id}/reacoes`, 'POST', { chave, tipo }),
  excluirViagem: (id: number) => pedir<{ ok: boolean }>(`/api/viagens/${id}`, 'DELETE'),
  desfazer: (id: number, chave: string) =>
    pedir<{ ok: boolean }>(`/api/viagens/${id}/reacoes/${codificar(chave)}`, 'DELETE'),
  detalhes: (id: number, chave: string) =>
    pedir<{ contou: boolean }>(`/api/viagens/${id}/detalhes/${codificar(chave)}`, 'POST'),
}

// Reação no card de tipo: direita = sim, esquerda = não, baixo = talvez ("já conheço" não se aplica).
export const RESPOSTA_DA_REACAO: Partial<Record<TipoReacao, RespostaTipo>> = {
  curtir: 'sim',
  descartar: 'nao',
  talvez: 'talvez',
}

export const ROTULOS_TIPO: Partial<Record<TipoReacao, string>> = {
  curtir: 'Sim',
  descartar: 'Não',
  talvez: 'Talvez',
}

export const ROTULOS_REACAO: Record<TipoReacao, string> = {
  curtir: 'Curtir',
  descartar: 'Descartar',
  talvez: 'Talvez',
  ja_conheco: 'Já conheço',
}

// Tradução de EPUB no navegador. É a mesma lógica de tradutor-epub/tradutor_epub.py:
// ao mudar uma, mude a outra.
import { unzipSync, zipSync, type Zippable } from 'fflate'

const URL_GOOGLE = 'https://translate.googleapis.com/translate_a/t?client=gtx&sl=en&tl=pt&format=html'
const IDIOMA = 'pt-BR'
const MAX_CARACTERES = 8000
const MAX_TRECHOS = 60
const ESPERAS = [2, 5, 15, 30, 60]
const INVALIDO = 'Este arquivo não é um EPUB válido ou está danificado.'

export class ErroTraducao extends Error {}
class TrechoRecusado extends Error {}

type Tr = (fonte: string) => string
type Tradutor = (lote: string[], sinal?: AbortSignal) => Promise<string[]>
/** null: o serviço recusou o trecho, que fica em inglês. */
type Memoria = Map<string, string | null>

// ---------- Serviço de tradução ----------

function esperar(segundos: number, sinal?: AbortSignal) {
  return new Promise<void>((ok, falha) => {
    const timer = setTimeout(ok, segundos * 1000)
    sinal?.addEventListener('abort', () => {
      clearTimeout(timer)
      falha(sinal.reason)
    })
  })
}

const google: Tradutor = async (lote, sinal) => {
  for (const espera of [...ESPERAS, null]) {
    sinal?.throwIfAborted()
    // Um pedido preso (tela bloqueada, troca de rede) é cancelado e refeito.
    const controle = new AbortController()
    const cancelar = () => controle.abort()
    const limite = setTimeout(cancelar, 60_000)
    sinal?.addEventListener('abort', cancelar)
    try {
      const resposta = await fetch(URL_GOOGLE, {
        method: 'POST',
        body: new URLSearchParams(lote.map((t) => ['q', t])),
        referrerPolicy: 'no-referrer',
        signal: controle.signal,
      })
      if (resposta.status === 400 || resposta.status === 413) throw new TrechoRecusado()
      if (resposta.ok) {
        const dados: unknown = await resposta.json()
        if (Array.isArray(dados) && dados.length === lote.length && dados.every((t) => typeof t === 'string')) {
          return dados
        }
      }
    } catch (erro) {
      if (erro instanceof TrechoRecusado) throw erro
    } finally {
      clearTimeout(limite)
      sinal?.removeEventListener('abort', cancelar)
    }
    if (espera !== null) await esperar(espera, sinal)
  }
  throw new ErroTraducao(
    'O Google Tradutor não respondeu. O que já foi traduzido está guardado: espere um pouco e escolha o mesmo livro de novo para continuar.',
  )
}

// ---------- XHTML: só o texto é trocado ----------

type Pedaco = { tipo: 'texto' | 'abre' | 'fecha' | 'solto' | 'bloco'; bruto: string; nome: string }
type Marca = ['texto' | 'bruto', string] | ['abre' | 'fecha' | 'solto', number]

const TAG = '<(/?)([A-Za-z][^\\s>/]*)(?:"[^"]*"|\'[^\']*\'|[^\'">])*>'
const MARCACAO = `<!--[^]*?-->|<!\\[CDATA\\[[^]*?\\]\\]>|<\\?[^]*?\\?>|<!DOCTYPE[^>\\[]*(?:\\[[^]*?\\])?[^>]*>|${TAG}`
const TAG_INTEIRA = new RegExp(`^${TAG}$`)
const conjunto = (nomes: string) => new Set(nomes.split(' '))
const EM_LINHA = conjunto(
  'a abbr acronym b bdi bdo big br cite code data del dfn em font i img ins kbd label mark math q s samp small span strike strong sub sup svg time tt u var wbr',
)
const SEM_FECHAMENTO = conjunto('area base br col embed hr img input link meta source track wbr')
const NAO_TRADUZIR = conjunto('code docauthor kbd math pre samp script style svg tt')

const LETRA = /\p{L}/u
const ROMANO = /^(?=[IVXLCDM])M{0,3}(CM|CD|D?C{0,3})(XC|XL|L?X{0,3})(IX|IV|V?I{0,3})$/
const ENDERECO = /^((https?:\/\/|www\.)\S+|\S+@\S+\.[\p{L}\d_]+|\S+\.(jpe?g|png|gif|svg|webp))$/iu

function traduzivel(texto: string) {
  const limpo = texto.replace(/^[ \t\r\n\u00a0.:()[\]–—\-*]+|[ \t\r\n\u00a0.:()[\]–—\-*]+$/g, '')
  return LETRA.test(limpo) && !ROMANO.test(limpo) && !ENDERECO.test(limpo)
}

const entidades = new Map<string, string>()

function desescapar(texto: string) {
  return texto.replace(/&(?:#\d+|#[xX][\da-fA-F]+|[A-Za-z]\w*);/g, (entidade) => {
    let valor = entidades.get(entidade)
    if (valor === undefined) {
      const campo = document.createElement('textarea')
      campo.innerHTML = entidade
      valor = campo.value
      entidades.set(entidade, valor)
    }
    return valor
  })
}

const escapar = (t: string) => t.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
const normalizar = (t: string) => desescapar(t).replace(/[ \t\r\n]+/g, ' ')

function separar(documento: string): Pedaco[] {
  const pedacos: Pedaco[] = []
  let pos = 0
  let pular = ''
  let nivel = 0
  let inicio = 0
  for (const m of documento.matchAll(new RegExp(MARCACAO, 'gi'))) {
    const bruto = m[0]
    const fimDaTag = m.index + bruto.length
    const nome = (m[2] ?? '').split(':').pop()!.toLowerCase()
    const fechado = bruto.endsWith('/>') || SEM_FECHAMENTO.has(nome)
    if (pular) {
      if (nome === pular && !fechado) {
        nivel += m[1] ? -1 : 1
        if (nivel === 0) {
          const tipo = EM_LINHA.has(pular) ? 'solto' : 'bloco'
          pedacos.push({ tipo, bruto: documento.slice(inicio, fimDaTag), nome: pular })
          pular = ''
          pos = fimDaTag
        }
      }
      continue
    }
    if (m.index > pos) pedacos.push({ tipo: 'texto', bruto: documento.slice(pos, m.index), nome: '' })
    pos = fimDaTag
    if (!nome) pedacos.push({ tipo: 'solto', bruto, nome })
    else if (!m[1] && !fechado && (NAO_TRADUZIR.has(nome) || /\stranslate\s*=\s*["']no["']/.test(bruto))) {
      pular = nome
      nivel = 1
      inicio = pos = m.index
    } else if (!EM_LINHA.has(nome)) pedacos.push({ tipo: 'bloco', bruto, nome })
    else if (fechado) pedacos.push({ tipo: 'solto', bruto, nome })
    else pedacos.push({ tipo: m[1] ? 'fecha' : 'abre', bruto, nome })
  }
  if (pos < documento.length) {
    pedacos.push({ tipo: pular ? 'bloco' : 'texto', bruto: documento.slice(pos), nome: '' })
  }
  return pedacos
}

/** Índices abre->fecha e fecha->abre das tags bem aninhadas. */
function pares(pedacos: Pedaco[]) {
  const mapa = new Map<number, number>()
  const pilha: number[] = []
  pedacos.forEach((p, i) => {
    if (p.tipo === 'abre') pilha.push(i)
    else if (p.tipo === 'fecha') {
      const j = pilha.at(-1)
      if (j !== undefined && pedacos[j].nome === p.nome) {
        pilha.pop()
        mapa.set(i, j).set(j, i)
      } else pilha.length = 0 // nenhum par pode atravessar uma tag solta
    }
  })
  return mapa
}

export function traduzirDocumento(documento: string, tr: Tr): string {
  const saida: string[] = []
  let grupo: Pedaco[] = []

  const descarregar = () => {
    const mapa = pares(grupo)
    let trecho: Pedaco[] = []
    grupo.forEach((p, i) => {
      if ((p.tipo === 'abre' || p.tipo === 'fecha') && !mapa.has(i)) {
        // Tag que começa num bloco e termina em outro: vira fronteira.
        saida.push(traduzirTrecho(trecho, tr), traduzirAtributos(p.bruto, tr))
        trecho = []
      } else trecho.push(p)
    })
    saida.push(traduzirTrecho(trecho, tr))
    grupo = []
  }

  for (const p of separar(documento)) {
    if (p.tipo === 'bloco') {
      descarregar()
      saida.push(NAO_TRADUZIR.has(p.nome) || !p.nome ? p.bruto : traduzirAtributos(p.bruto, tr))
    } else grupo.push(p)
  }
  descarregar()
  return saida.join('')
}

function traduzirAtributos(tag: string, tr: Tr) {
  if (!TAG_INTEIRA.test(tag)) return tag
  return tag
    .replace(/(\s(?:alt|title)\s*=\s*)(["'])([^]*?)\2/g, (tudo, inicio: string, aspas: string, valor: string) => {
      if (!traduzivel(desescapar(valor))) return tudo
      const novo = desescapar(tr(escapar(normalizar(valor).trim())))
      return inicio + aspas + escapar(novo).replace(/"/g, '&quot;').replace(/'/g, '&#x27;') + aspas
    })
    .replace(/(\s(?:xml:)?lang\s*=\s*)(["'])en(?:[-_]\w+)*\2/gi, `$1$2${IDIOMA}$2`)
}

const temLetra = (pedacos: Pedaco[]) =>
  pedacos.some((p) => p.tipo === 'texto' && LETRA.test(desescapar(p.bruto)))

const juntar = (pedacos: Pedaco[], tr: Tr) =>
  pedacos.map((p) => (p.tipo === 'texto' ? p.bruto : traduzirAtributos(p.bruto, tr))).join('')

/** Traduz um parágrafo; as tags internas viajam como <b i=N> e <img i=N>. */
function traduzirTrecho(pedacos: Pedaco[], tr: Tr): string {
  const texto = pedacos.filter((p) => p.tipo === 'texto').map((p) => p.bruto)
  if (!traduzivel(desescapar(texto.join('')))) return juntar(pedacos, tr)

  // Tira das pontas o que não é texto: tags que envolvem tudo, notas, imagens.
  const fora = pares(pedacos)
  const vazio = (p: Pedaco) => p.tipo === 'solto' || (p.tipo === 'texto' && !p.bruto.trim())
  let ini = 0
  let fim = pedacos.length
  for (;;) {
    const a = pedacos[ini]
    const z = pedacos[fim - 1]
    if (vazio(a)) ini++
    else if (vazio(z)) fim--
    else if (a.tipo === 'abre' && fora.get(ini) === fim - 1) {
      ini++
      fim--
    } else if (a.tipo === 'abre' && !temLetra(pedacos.slice(ini, fora.get(ini)))) ini = fora.get(ini)! + 1
    else if (z.tipo === 'fecha' && !temLetra(pedacos.slice(fora.get(fim - 1), fim))) fim = fora.get(fim - 1)!
    else break
  }
  const antes = juntar(pedacos.slice(0, ini), tr)
  const depois = juntar(pedacos.slice(fim), tr)
  const { meio, capitular } = separarCapitular(pedacos.slice(ini, fim))

  // Monta o texto com marcadores no lugar das tags.
  const mapa = pares(meio)
  const origem: Marca[] = []
  const guardados = new Map<number, [string, string]>()
  for (let i = 0; i < meio.length; i++) {
    const p = meio[i]
    const par = mapa.get(i)!
    if (p.tipo === 'texto') origem.push(['texto', normalizar(p.bruto)])
    else if (p.tipo === 'solto') {
      guardados.set(i, [traduzirAtributos(p.bruto, tr), ''])
      origem.push(['solto', i])
    } else if (p.tipo === 'abre' && !temLetra(meio.slice(i, par))) {
      // Número de nota, âncora vazia: vai inteiro, sem traduzir.
      guardados.set(i, [juntar(meio.slice(i, par + 1), tr), ''])
      origem.push(['solto', i])
      i = par
    } else if (p.tipo === 'abre') {
      guardados.set(i, [traduzirAtributos(p.bruto, tr), meio[par].bruto])
      origem.push(['abre', i])
    } else origem.push(['fecha', par])
  }
  const primeiro = origem[0]
  const ultimo = origem[origem.length - 1]
  const esq = primeiro[0] === 'texto' && primeiro[1].startsWith(' ') ? ' ' : ''
  const dir = ultimo[0] === 'texto' && ultimo[1].endsWith(' ') ? ' ' : ''

  const fonte = origem.map(marcador).join('').trim()
  let resultado = lerMarcadores(tr(fonte))
  if (resultado === null || assinatura(resultado) !== assinatura(origem)) {
    // O tradutor perdeu alguma tag: traduz texto por texto, sem risco.
    resultado = origem.map((x): Marca => (x[0] === 'texto' ? ['texto', traduzirSolto(x[1], tr)] : x))
  } else {
    resultado = ajustarEspacos(origem, resultado)
    if (fonte.includes('“') && !fonte.includes('"')) resultado = curvarAspas(resultado)
  }
  if (capitular) resultado = devolverCapitular(resultado, capitular)

  const partes = resultado.map((x) => {
    if (x[0] === 'texto') return escapar(x[1] as string)
    if (x[0] === 'bruto') return x[1] as string
    return guardados.get(x[1] as number)![x[0] === 'fecha' ? 1 : 0]
  })
  return antes + esq + partes.join('').replace(/^ +| +$/g, '') + dir + depois
}

const assinatura = (marcas: Marca[]) =>
  marcas
    .filter((x) => x[0] !== 'texto')
    .map((x) => x.join(' '))
    .sort()
    .join()

function traduzirSolto(texto: string, tr: Tr) {
  if (!traduzivel(texto)) return texto
  const novo = desescapar(tr(escapar(texto.trim())).replace(/<[^>]*>/g, '')).trim()
  return (texto.startsWith(' ') ? ' ' : '') + novo + (texto.endsWith(' ') ? ' ' : '')
}

type Capitular = [abre: string, fecha: string]

/** Letra capitular (<span>O</span>nce): junta a letra à palavra para traduzir. */
function separarCapitular(meio: Pedaco[]): { meio: Pedaco[]; capitular: Capitular | null } {
  const nada = { meio, capitular: null }
  if (meio[0].tipo !== 'abre') return nada
  const fim = pares(meio).get(0)!
  const cabeca = meio.slice(0, fim + 1)
  const letra = normalizar(cabeca.map((p) => (p.tipo === 'texto' ? p.bruto : '')).join(''))
  if (!/^["'“‘]?\p{L}$/u.test(letra) || cabeca.some((p) => p.tipo === 'solto')) return nada
  for (let j = fim + 1; j < meio.length; j++) {
    if (meio[j].tipo === 'texto') {
      if (!/^\p{L}/u.test(desescapar(meio[j].bruto))) break
      const resto = meio.slice(fim + 1)
      resto[j - fim - 1] = { tipo: 'texto', bruto: escapar(letra) + meio[j].bruto, nome: '' }
      const tags = (tipo: string) => cabeca.map((p) => (p.tipo === tipo ? p.bruto : '')).join('')
      return { meio: resto, capitular: [tags('abre'), tags('fecha')] }
    }
    if (meio[j].tipo !== 'abre') break
  }
  return nada
}

function devolverCapitular(resultado: Marca[], [abre, fecha]: Capitular): Marca[] {
  const i = resultado.findIndex((x) => x[0] === 'texto' && x[1].trim())
  const m = i < 0 ? null : /^\s*(["'“‘—–]?\s?[\p{L}\p{N}_])([^]*)$/u.exec(resultado[i][1] as string)
  if (!m) return resultado
  return [
    ['bruto', abre + escapar(m[1]) + fecha],
    ...resultado.slice(0, i),
    ['texto', m[2]],
    ...resultado.slice(i + 1),
  ]
}

function marcador([tipo, valor]: Marca) {
  if (tipo === 'abre') return `<b i=${valor}>`
  if (tipo === 'fecha') return '</b>'
  if (tipo === 'solto') return `<img i=${valor}>`
  return escapar(valor as string)
}

/** Lê a resposta do tradutor; null se as marcações vierem quebradas. */
function lerMarcadores(texto: string): Marca[] | null {
  texto = texto
    .replace(/\u200b/g, '') // espaços invisíveis do Google
    .replace(/&quot;/g, '"')
    .replace(/(<\/b>|<img [^>]*>)\s+(?=["”’]?[,.;:!?])/g, '$1')
  const lista: Marca[] = []
  const pilha: number[] = []
  let pos = 0
  for (const m of texto.matchAll(/<[^>]*>/g)) {
    if (m.index > pos) lista.push(['texto', desescapar(texto.slice(pos, m.index))])
    pos = m.index + m[0].length
    const tag = /^<(b|img) i="?(\d+)"?\s*\/?>$/.exec(m[0])
    if (tag) {
      lista.push([tag[1] === 'b' ? 'abre' : 'solto', Number(tag[2])])
      if (tag[1] === 'b') pilha.push(Number(tag[2]))
    } else if (m[0] === '</b>' && pilha.length) lista.push(['fecha', pilha.pop()!])
    else return null
  }
  if (pos < texto.length) lista.push(['texto', desescapar(texto.slice(pos))])
  return pilha.length ? null : lista
}

/** O tradutor às vezes come ou inventa espaços ao lado das tags. */
function ajustarEspacos(origem: Marca[], resultado: Marca[]): Marca[] {
  const texto = (lista: Marca[], i: number) => (lista[i]?.[0] === 'texto' ? (lista[i][1] as string) : null)
  const antes = new Set(origem.filter((_, i) => texto(origem, i - 1)?.endsWith(' ')).map(String))
  const depois = new Set(origem.filter((_, i) => texto(origem, i + 1)?.startsWith(' ')).map(String))
  const novo = [...resultado]
  novo.forEach((x, i) => {
    if (x[0] === 'texto') return
    const esq = texto(novo, i - 1)
    const dir = texto(novo, i + 1)
    const chave = String(x)
    if (x[0] === 'solto') {
      if (esq !== null) novo[i - 1] = ['texto', esq.replace(/ +$/, '') + (antes.has(chave) ? ' ' : '')]
      if (dir !== null) novo[i + 1] = ['texto', (depois.has(chave) ? ' ' : '') + dir.replace(/^ +/, '')]
    } else if (esq && dir && /[\p{L}\p{N}]$/u.test(esq) && /^[\p{L}\p{N}]/u.test(dir)) {
      if (x[0] === 'abre' && antes.has(chave)) novo[i - 1] = ['texto', esq + ' ']
      else if (x[0] === 'fecha' && depois.has(chave)) novo[i + 1] = ['texto', ' ' + dir]
    }
  })
  return novo
}

/** O tradutor devolve aspas retas mesmo quando o livro usa “curvas”. */
function curvarAspas(resultado: Marca[]): Marca[] {
  let anterior = ' '
  return resultado.map((x): Marca => {
    if (x[0] !== 'texto') return x
    const letras = [...x[1]].map((c) => {
      if (c === '"') c = /[\s([—–]/.test(anterior) ? '“' : '”'
      anterior = c
      return c
    })
    return ['texto', letras.join('')]
  })
}

// ---------- EPUB ----------

function decodificar(dados: Uint8Array) {
  const inicio = new TextDecoder('latin1').decode(dados.subarray(0, 200))
  const declarado = /<\?xml[^>]*encoding\s*=\s*["']([\w.-]+)/.exec(inicio)?.[1]
  const codigos = ['utf-8', declarado ?? 'windows-1252', 'windows-1252']
  if (dados[0] === 0xff && dados[1] === 0xfe) codigos.unshift('utf-16le')
  if (dados[0] === 0xfe && dados[1] === 0xff) codigos.unshift('utf-16be')
  let texto = ''
  for (const codigo of codigos) {
    try {
      texto = new TextDecoder(codigo, { fatal: true }).decode(dados)
      break
    } catch {
      // tenta a próxima codificação
    }
  }
  // O arquivo é gravado em UTF-8, então as declarações precisam dizer isso.
  return texto
    .replace(/(<\?xml[^>]*encoding\s*=\s*["'])[\w.-]+/, '$1utf-8')
    .replace(/(<meta[^>]*charset\s*=\s*["']?)[\w.-]+/i, '$1utf-8')
}

function lerXml(dados: Uint8Array | undefined) {
  if (!dados) throw new ErroTraducao(INVALIDO)
  const xml = new DOMParser().parseFromString(decodificar(dados), 'application/xml')
  if (xml.querySelector('parsererror')) throw new ErroTraducao(INVALIDO)
  return xml
}

type Arquivos = Record<string, Uint8Array>

function verificarProtecao(arquivos: Arquivos) {
  const dados = arquivos['META-INF/encryption.xml']
  if (!dados) return
  // Embaralhar fontes é comum e não impede a tradução; o resto é DRM.
  const fontes = ['http://www.idpf.org/2008/embedding', 'http://ns.adobe.com/pdf/enc#RC']
  for (const item of lerXml(dados).getElementsByTagNameNS('*', 'EncryptedData')) {
    const metodo = [...item.children].find((e) => e.localName === 'EncryptionMethod')
    if (!fontes.includes(metodo?.getAttribute('Algorithm') ?? '')) {
      throw new ErroTraducao('Este livro tem proteção contra cópia (DRM) e não pode ser lido.')
    }
  }
}

function localizar(arquivos: Arquivos) {
  const raiz = lerXml(arquivos['META-INF/container.xml']).getElementsByTagNameNS('*', 'rootfile')[0]
  const opf = raiz?.getAttribute('full-path') ?? ''
  const tipos = ['application/xhtml+xml', 'text/html', 'application/x-dtbncx+xml']
  const textos = new Set<string>()
  for (const item of lerXml(arquivos[opf]).getElementsByTagNameNS('*', 'item')) {
    if (!tipos.includes(item.getAttribute('media-type') ?? '')) continue
    const partes = opf.split('/').slice(0, -1)
    let href = item.getAttribute('href') ?? ''
    try {
      href = decodeURIComponent(href)
    } catch {
      // "%" solto no nome: usa como está
    }
    for (const parte of href.split('/')) {
      if (parte === '..') partes.pop()
      else if (parte && parte !== '.') partes.push(parte)
    }
    const caminho = partes.join('/')
    if (arquivos[caminho]) textos.add(caminho)
  }
  return { opf, textos: [...textos] }
}

function traduzirOpf(opf: string, tr: Tr) {
  return opf
    .replace(
      /(<dc:(?:title|description)(?:\s(?:[^>]*[^>/])?)?>)([^<]*)(<\/dc:)/g,
      (tudo, abre: string, texto: string, fecha: string) =>
        traduzivel(desescapar(texto))
          ? abre + escapar(desescapar(tr(escapar(normalizar(texto).trim())))) + fecha
          : tudo,
    )
    .replace(/(<dc:language\b[^>]*>)\s*en[^<]*(<\/dc:)/gi, `$1${IDIOMA}$2`)
}

function* lotes(trechos: Iterable<string>) {
  let lote: string[] = []
  let tamanho = 0
  for (const t of trechos) {
    if (lote.length && (tamanho + t.length > MAX_CARACTERES || lote.length >= MAX_TRECHOS)) {
      yield lote
      lote = []
      tamanho = 0
    }
    lote.push(t)
    tamanho += t.length
  }
  if (lote.length) yield lote
}

async function traduzirLote(lote: string[], tradutor: Tradutor, sinal?: AbortSignal): Promise<(string | null)[]> {
  try {
    return await tradutor(lote, sinal)
  } catch (erro) {
    if (!(erro instanceof TrechoRecusado)) throw erro
    if (lote.length === 1) return [null]
    const meio = lote.length >> 1
    return [
      ...(await traduzirLote(lote.slice(0, meio), tradutor, sinal)),
      ...(await traduzirLote(lote.slice(meio), tradutor, sinal)),
    ]
  }
}

type Opcoes = { progresso?: (fracao: number) => void; sinal?: AbortSignal; tradutor?: Tradutor }

export async function traduzirEpub(arquivo: File, { progresso, sinal, tradutor = google }: Opcoes = {}) {
  let arquivos: Arquivos
  try {
    arquivos = unzipSync(new Uint8Array(await arquivo.arrayBuffer()))
  } catch {
    throw new ErroTraducao(INVALIDO)
  }
  verificarProtecao(arquivos)
  const { opf, textos } = localizar(arquivos)
  const documentos = [opf, ...textos].map((nome) => [nome, decodificar(arquivos[nome])] as const)

  const guardado = await abrirGuardado(`${arquivo.name}|${arquivo.size}`)
  const memoria: Memoria = await guardado.ler()
  let prontos: Map<string, string>
  // Cada volta monta os documentos com o que já foi traduzido e anota o que falta.
  for (;;) {
    const faltam = new Set<string>()
    const tr: Tr = (fonte) => {
      if (!memoria.has(fonte)) faltam.add(fonte)
      return memoria.get(fonte) || fonte
    }
    prontos = new Map(
      documentos.map(([nome, texto]) => [nome, (nome === opf ? traduzirOpf : traduzirDocumento)(texto, tr)]),
    )
    if (!faltam.size) break
    const soma = (itens: Iterable<string>) => [...itens].reduce((n, t) => n + t.length, 0)
    let feito = soma(memoria.keys())
    const total = feito + soma(faltam)
    progresso?.(feito / total)
    for (const lote of lotes(faltam)) {
      const traduzidos = await traduzirLote(lote, tradutor, sinal)
      sinal?.throwIfAborted()
      lote.forEach((fonte, i) => memoria.set(fonte, traduzidos[i]))
      await guardado.salvar(lote.map((fonte, i) => [fonte, traduzidos[i]]))
      feito += soma(lote)
      progresso?.(Math.min(feito / total, 0.99))
    }
  }

  // O padrão exige "mimetype" em primeiro lugar e sem compressão.
  const novo: Zippable = { mimetype: [new TextEncoder().encode('application/epub+zip'), { level: 0 }] }
  for (const [nome, dados] of Object.entries(arquivos)) {
    if (nome === 'mimetype' || nome.endsWith('/')) continue
    const texto = prontos.get(nome)
    const comprimido = /\.(jpe?g|png|gif|webp|mp[34]|m4a|woff2?)$/i.test(nome)
    novo[nome] = [texto === undefined ? dados : new TextEncoder().encode(texto), { level: comprimido ? 0 : 6 }]
  }
  const livro = new File(
    [zipSync(novo) as Uint8Array<ArrayBuffer>],
    `${arquivo.name.replace(/\.epub$/i, '')} (português).epub`,
    { type: 'application/epub+zip' },
  )
  await guardado.apagar()
  progresso?.(1)
  return { livro, recusados: [...memoria.values()].filter((t) => t === null).length }
}

// ---------- Progresso guardado no aparelho ----------

/** Guarda as traduções no IndexedDB para continuar depois de uma interrupção. */
async function abrirGuardado(livro: string) {
  const prometer = <T>(pedido: IDBRequest<T>) =>
    new Promise<T>((ok, falha) => {
      pedido.onsuccess = () => ok(pedido.result)
      pedido.onerror = () => falha(pedido.error)
    })
  const faixa = IDBKeyRange.bound([livro], [livro, []])
  let banco: IDBDatabase | null = null
  try {
    const pedido = indexedDB.open('tradutor-epub', 1)
    pedido.onupgradeneeded = () => pedido.result.createObjectStore('trechos')
    banco = await prometer(pedido)
  } catch {
    // Sem espaço ou navegação privada: traduz do mesmo jeito, só não guarda.
  }
  const usar = async <T>(acao: (trechos: IDBObjectStore) => IDBRequest<T>, padrao: T) => {
    try {
      return banco ? await prometer(acao(banco.transaction('trechos', 'readwrite').objectStore('trechos'))) : padrao
    } catch {
      return padrao
    }
  }
  return {
    ler: async () =>
      new Map((await usar((s) => s.getAll(faixa), [] as [string, string][])).flat() as [string, string][]) as Memoria,
    salvar: async (novos: [string, string | null][]) => {
      const bons = novos.filter(([, t]) => t !== null)
      if (bons.length) await usar((s) => s.put(bons, [livro, bons[0][0]]) as IDBRequest<unknown>, null)
    },
    apagar: async () => {
      await usar((s) => s.delete(faixa) as IDBRequest<unknown>, null)
      banco?.close()
    },
  }
}

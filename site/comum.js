// Funções das páginas. As de cálculo não tocam na página e têm teste em tests/comum.test.js.
const SVG = 'http://www.w3.org/2000/svg'

/** Cria um elemento. Textos entram como texto, nunca como HTML. */
export function el(nome, atributos = {}, ...filhos) {
  const no = ['svg', 'g', 'path', 'line', 'text', 'title'].includes(nome) ? document.createElementNS(SVG, nome) : document.createElement(nome)
  for (const [k, v] of Object.entries(atributos)) k.startsWith('on') ? no.addEventListener(k.slice(2), v) : no.setAttribute(k, v)
  no.append(...filhos)
  return no
}

export const data = (iso) => iso.split('-').reverse().join('/')
export const metros = (cm) => `${(cm / 100).toLocaleString('pt-BR', { minimumFractionDigits: 2 })} m`
export const semAcento = (t) => t.normalize('NFD').replace(/\p{M}/gu, '').toLowerCase()

export function formatar(valor, unidade) {
  const n = (v, casas = 0) => v.toLocaleString('pt-BR', { maximumFractionDigits: casas })
  if (unidade === 'reais') return valor >= 1e9 ? `R$ ${n(valor / 1e9, 1)} bi` : valor >= 1e6 ? `R$ ${n(valor / 1e6, 1)} mi` : `R$ ${n(valor / 1e3)} mil`
  if (unidade === 'reais por morador') return `R$ ${n(valor)}`
  if (unidade === '%') return `${n(valor, 1)}%`
  return n(valor, 1)
}

export const ultimo = (anos) => Object.keys(anos).sort().at(-1)

/** Municípios com dado no mesmo ano, do maior para o menor. Comparar anos diferentes enganaria. */
export function ordenar(valores, ano) {
  return Object.entries(valores).filter(([, anos]) => anos[ano] !== undefined).map(([codigo, anos]) => ({ codigo, valor: anos[ano] }))
    .sort((a, b) => b.valor - a.valor)
}

/**
 * Valores que podem ser comparados num mapa: contagens e reais viram "por morador", senão o mapa só mostraria
 * onde mora mais gente. Usa a população do mesmo ano ou a mais próxima, até 2 anos de distância.
 */
export function porMorador({ unidade, valores }, ano, populacao) {
  const vezes = { reais: 1, pessoas: 1000, bebês: 1000, famílias: 1000, veículos: 1000 }[unidade]
  const doAno = Object.entries(valores).filter(([, anos]) => anos[ano] !== undefined)
  if (!vezes || valores === populacao) return { unidade, valores: Object.fromEntries(doAno.map(([c, anos]) => [c, anos[ano]])) }
  const pares = doAno.flatMap(([codigo, anos]) => {
    const base = Object.keys(populacao[codigo] ?? {}).sort((a, b) => Math.abs(a - ano) - Math.abs(b - ano))[0]
    return base && Math.abs(base - ano) <= 2 ? [[codigo, (anos[ano] / populacao[codigo][base]) * vezes]] : []
  })
  return { unidade: vezes === 1 ? 'reais por morador' : `${unidade} por mil moradores`, valores: Object.fromEntries(pares) }
}

/** As cidades de população mais parecida com a escolhida, da mais próxima para a mais distante. */
export function parecidas(codigo, populacao, quantas = 8) {
  const atual = (c) => populacao[c][ultimo(populacao[c])]
  // Pela razão, não pela diferença: 10 mil moradores a mais pesam muito para quem tem 10 mil e pouco para quem tem 100 mil.
  const distancia = (c) => Math.abs(Math.log(atual(c) / atual(codigo)))
  return Object.keys(populacao).filter((c) => c !== codigo && Object.keys(populacao[c]).length).sort((a, b) => distancia(a) - distancia(b)).slice(0, quantas)
}

/** Uma frase que diz a diferença entre dois valores do mesmo ano. */
export function diferenca(a, b, nomeA, nomeB, unidade) {
  if (a === b) return `${nomeA} e ${nomeB} têm o mesmo valor.`
  const [maior, menor, x, y] = a > b ? [nomeA, nomeB, a, b] : [nomeB, nomeA, b, a]
  if (unidade === '%') return `${maior} tem ${(x - y).toLocaleString('pt-BR', { maximumFractionDigits: 1 })} pontos a mais que ${menor}.`
  if (y <= 0) return `${maior} tem mais que ${menor}.`
  const vezes = x / y
  if (vezes < 1.02) return `${nomeA} e ${nomeB} têm quase o mesmo valor.`
  return vezes < 1.95 ? `${maior} tem ${Math.round((vezes - 1) * 100)}% a mais que ${menor}.` : `${maior} tem ${vezes.toLocaleString('pt-BR', { maximumFractionDigits: 1 })} vezes o valor de ${menor}.`
}

/** Limites que dividem os valores em grupos com o mesmo tanto de cidades. Valores repetidos juntam grupos. */
export function limites(valores, grupos = 5) {
  const ordem = [...valores].sort((a, b) => a - b)
  const cortes = Array.from({ length: grupos - 1 }, (_, i) => ordem[Math.ceil((ordem.length * (i + 1)) / grupos)])
  return [...new Set(cortes)].filter((c) => c > ordem[0])
}
export const grupo = (valor, cortes) => cortes.filter((c) => valor >= c).length

/** Posição de 0 a 364. Em ano bissexto, 29/2 usa a posição de 28/2. */
export function diaDoAno(iso) {
  const [, mes, dia] = iso.split('-').map(Number)
  return (Date.UTC(2001, mes - 1, mes === 2 ? Math.min(dia, 28) : dia) - Date.UTC(2001, 0, 1)) / 864e5
}

export function situacao({ cm, minimo, mediana, maximo }) {
  if (cm > maximo) return 'acima do maior valor já medido nesta época'
  if (cm < minimo) return 'abaixo do menor valor já medido nesta época'
  const diferenca = cm - mediana
  if (Math.abs(diferenca) < 10) return 'perto do normal para a época'
  return `${metros(Math.abs(diferenca))} ${diferenca > 0 ? 'acima' : 'abaixo'} do normal para a época`
}

/** Dias de `iso` até a próxima vez que o calendário marca `mesDia`. */
export function diasAte(mesDia, iso) {
  const ano = Number(iso.slice(0, 4))
  const alvo = mesDia >= iso.slice(5) ? ano : ano + 1
  return Math.round((Date.parse(`${alvo}-${mesDia}`) - Date.parse(iso)) / 864e5)
}

/** Quando a cheia e a seca costumam chegar, contado do dia da leitura. Descreve o passado, não prevê. */
export function costume({ dia, cm, cheia, seca }) {
  const dm = (d) => d.split('-').reverse().map(Number).join('/')
  const frase = (nome, e) => {
    if (!e) return []
    const dias = diasAte(e.comum, dia)
    const diferenca = e.cm - cm
    const nivel = Math.abs(diferenca) < 10 ? 'no nível desta leitura' : `${metros(Math.abs(diferenca))} ${diferenca > 0 ? 'acima' : 'abaixo'} desta leitura`
    return [{ dias, texto: `${nome}: costuma chegar perto de ${dm(e.comum)}, ${dias} dias depois desta leitura, em ${metros(e.cm)} (${nivel}). Em 8 de cada 10 anos veio entre ${dm(e.cedo)} e ${dm(e.tarde)}. Conta com ${e.anos} anos.` }]
  }
  return [...frase('Ponto mais alto do ano', cheia), ...frase('Ponto mais baixo do ano', seca)].sort((a, b) => a.dias - b.dias).map((f) => f.texto)
}

export const diasDeAtraso = (dia, agora = Date.now()) => Math.floor((agora - Date.parse(dia)) / 864e5)

/** Trechos contínuos: um buraco nos dados vira buraco na linha, não uma reta inventada. */
export function caminho(pontos, passo = 1) {
  return pontos.map(([x, y, px, py], i) => `${i && x - pontos[i - 1][0] <= passo ? 'L' : 'M'}${px.toFixed(1)} ${py.toFixed(1)}`).join('')
}

export function paraCsv(colunas, linhas) {
  const campo = (c) => (/[;"\n]/.test(String(c)) ? `"${String(c).replaceAll('"', '""')}"` : String(c))
  return '\uFEFF' + [colunas, ...linhas].map((l) => l.map(campo).join(';')).join('\r\n') + '\r\n'
}

export function baixarCsv(arquivo, colunas, linhas) {
  const url = URL.createObjectURL(new Blob([paraCsv(colunas, linhas)], { type: 'text/csv;charset=utf-8' }))
  el('a', { href: url, download: `${arquivo}.csv` }).click()
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}

export async function ler(caminho) {
  const r = await fetch(`dados/${caminho}.json`)
  if (!r.ok) throw new Error(`${caminho}: ${r.status}`)
  return r.json()
}

export function falhou(onde, erro) {
  console.error(erro)
  onde.replaceChildren(el('div', { role: 'alert' }, el('p', {}, 'Não foi possível carregar os dados. Verifique a conexão e recarregue a página.')))
}

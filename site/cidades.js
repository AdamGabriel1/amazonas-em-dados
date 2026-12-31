import { baixarCsv, caminho, data, el, falhou, formatar, ler, ordenar, ultimo } from './comum.js'

const conteudo = document.getElementById('conteudo')
const escolha = document.getElementById('cidade')
const uf = (new URLSearchParams(location.search).get('uf') ?? 'AM').toUpperCase()

/** Linha por ano. O eixo começa no zero para não exagerar a variação. */
function grafico(anos, unidade, nome) {
  const pares = Object.entries(anos).map(([a, v]) => [Number(a), v])
  if (pares.length < 2) return ''
  const [L, A] = [320, 110]
  const [x0, x1] = [pares[0][0], pares.at(-1)[0]]
  const topo = Math.max(...pares.map((p) => p[1])) || 1
  const pontos = pares.map(([a, v]) => [a, v, ((a - x0) / (x1 - x0)) * L, A - (v / topo) * A])
  // O IDEB sai a cada dois anos: só um intervalo maior que esse quebra a linha.
  return el('svg', { viewBox: `-4 -18 ${L + 8} ${A + 38}`, role: 'img', 'aria-label': `${nome}, de ${x0} a ${x1}. Valores na tabela.` },
    el('line', { x1: 0, x2: L, y1: A, y2: A, class: 'grade-y' }), el('line', { x1: 0, x2: L, y1: 0, y2: 0, class: 'grade-y' }),
    el('path', { d: caminho(pontos, 2), class: 'traco' }),
    el('text', { x: 0, y: -5 }, formatar(topo, unidade)), el('text', { x: 0, y: A + 17 }, String(x0)),
    el('text', { x: L, y: A + 17, 'text-anchor': 'end' }, String(x1)))
}

function tabela(titulo, colunas, linhas) {
  return el('details', {}, el('summary', {}, titulo), el('div', { class: 'rolagem', tabindex: 0, role: 'region', 'aria-label': titulo },
    el('table', {}, el('thead', {}, el('tr', {}, ...colunas.map((c) => el('th', { scope: 'col' }, c)))),
      el('tbody', {}, ...linhas))))
}

function cartao(indicador, codigo, cidades) {
  const { nome, unidade, fonte, url, coletado_em, valores } = indicador
  const anos = valores[codigo]
  const ano = ultimo(anos)
  const rodape = el('p', { class: 'menor' }, 'Fonte: ', el('a', { href: url }, fonte), `. Coletado em ${data(coletado_em)}.`)
  if (!ano) return el('section', { class: 'cartao' }, el('h2', {}, nome), el('p', {}, 'A fonte não publicou este dado para a cidade.'), rodape)
  const ordem = ordenar(valores, ano)
  const posicao = ordem.filter((o) => o.valor > anos[ano]).length + 1
  const medida = ['reais', '%'].includes(unidade) ? '' : ` ${unidade}`
  return el('section', { class: 'cartao' },
    el('h2', {}, nome),
    el('p', { class: 'valor' }, formatar(anos[ano], unidade)),
    el('p', { class: 'menor' }, `${medida.trim()}${medida ? ', ' : ''}em ${ano}. ${posicao}º maior valor entre ${ordem.length} cidades.`),
    grafico(anos, unidade, nome),
    tabela('Comparar cidades', ['Cidade', String(ano)], ordem.map((o) => el('tr', o.codigo === codigo ? { class: 'atual' } : {},
      el('th', { scope: 'row' }, el('a', { href: `#${o.codigo}` }, cidades[o.codigo])), el('td', {}, formatar(o.valor, unidade))))),
    tabela('Ver por ano', ['Ano', unidade], Object.entries(anos).reverse().map(([a, v]) =>
      el('tr', {}, el('th', { scope: 'row' }, a), el('td', {}, formatar(v, unidade))))),
    rodape)
}

try {
  const doc = await ler(encodeURIComponent(uf))
  const nomes = Object.entries(doc.municipios).sort((a, b) => a[1].localeCompare(b[1], 'pt-BR'))
  escolha.append(...nomes.map(([codigo, nome]) => el('option', { value: codigo }, nome)))
  const mostrar = () => {
    const pedido = location.hash.slice(1)
    const codigo = pedido in doc.municipios ? pedido : nomes[0][0]
    escolha.value = codigo
    document.title = `${doc.municipios[codigo]} (${uf}) | Amazonas em Dados`
    document.getElementById('titulo').textContent = doc.municipios[codigo]
    conteudo.replaceChildren(...Object.values(doc.indicadores).map((i) => cartao(i, codigo, doc.municipios)))
    scrollTo(0, 0)
  }
  escolha.addEventListener('change', () => { location.hash = escolha.value })
  addEventListener('hashchange', mostrar)
  document.getElementById('csv').addEventListener('click', () => {
    const codigo = escolha.value
    baixarCsv(`${uf}-${codigo}`, ['Cidade', 'Indicador', 'Unidade', 'Ano', 'Valor', 'Fonte', 'Coletado em'],
      Object.values(doc.indicadores).flatMap((i) => Object.entries(i.valores[codigo]).map(([a, v]) =>
        [doc.municipios[codigo], i.nome, i.unidade, a, String(v).replace('.', ','), i.fonte, data(i.coletado_em)])))
  })
  mostrar()
} catch (erro) {
  falhou(conteudo, erro)
}

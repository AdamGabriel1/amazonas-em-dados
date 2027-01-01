import { baixarCsv, data, el, falhou, formatar, ler, ordenar, parecidas, ultimo } from './comum.js'

const MINIMO = 15
const conteudo = document.getElementById('conteudo')
const escolha = document.getElementById('cidade')

try {
  const { municipios, indicadores: { saude, saude_impostos: impostos, populacao } } = await ler('AM')
  const por = (i) => formatar(i, 'reais por morador')
  /** Último ano em que pelo menos metade das cidades declarou: no ano mais novo faltam muitas. */
  const anoDe = ({ valores }) => [...new Set(Object.values(valores).flatMap(Object.keys))].sort().reverse().find((a) => ordenar(valores, a).length >= Object.keys(municipios).length / 2)
  const [ano, anoImpostos] = [anoDe(saude), anoDe(impostos)]
  escolha.append(...Object.entries(municipios).sort((a, b) => a[1].localeCompare(b[1], 'pt-BR')).map(([c, nome]) => el('option', { value: c }, nome)))

  const linhas = (codigo) => [codigo, ...parecidas(codigo, populacao.valores)].map((c) => ({
    codigo: c, nome: municipios[c], moradores: populacao.valores[c][ultimo(populacao.valores[c])], gasto: saude.valores[c][ano], impostos: impostos.valores[c][anoImpostos],
  }))

  const mostrar = () => {
    const codigo = location.hash.slice(1) in municipios ? location.hash.slice(1) : '1302900'
    escolha.value = codigo
    const nome = municipios[codigo]
    document.title = `Dinheiro da saúde em ${nome} | Amazonas em Dados`
    const lista = linhas(codigo)
    const com = lista.filter((l) => l.gasto !== undefined).sort((a, b) => b.gasto - a.gasto)
    const [minha] = lista
    const maior = com[0]?.gasto ?? 1
    conteudo.replaceChildren(
      el('p', {}, ...(minha.gasto === undefined ? [`${nome} não tem a declaração de ${ano} publicada.`]
        : [el('strong', {}, `${nome} gastou ${por(minha.gasto)} por morador com saúde em ${ano}.`), ` É o ${com.indexOf(minha) + 1}º maior valor entre as ${com.length} cidades abaixo, que são as de população mais parecida no estado.`])),
      el('ul', { class: 'barras' }, ...com.map((l) => el('li', l.codigo === codigo ? { class: 'atual' } : {},
        el('span', {}, l.nome), el('strong', {}, por(l.gasto)), el('div', { class: 'trilho' }, el('div', { style: `width:${(100 * l.gasto) / maior}%` }))))),
      el('h2', {}, 'O mínimo que a lei exige'),
      el('p', {}, `A Constituição manda cada prefeitura aplicar em saúde pelo menos ${MINIMO}% do que arrecada com impostos. `,
        minha.impostos === undefined ? `${nome} não tem este número publicado para ${anoImpostos}.` : el('strong', {}, `${nome} declarou ${formatar(minha.impostos, '%')} em ${anoImpostos}.`)),
      el('div', { class: 'rolagem', tabindex: 0, role: 'region', 'aria-label': 'Tabela: cidades parecidas' }, el('table', {},
        el('thead', {}, el('tr', {}, ...['Cidade', 'Moradores', `Por morador, ${ano}`, `% dos impostos, ${anoImpostos}`].map((c) => el('th', { scope: 'col' }, c)))),
        el('tbody', {}, ...lista.map((l) => el('tr', l.codigo === codigo ? { class: 'atual' } : {}, el('th', { scope: 'row' }, el('a', { href: `#${l.codigo}` }, l.nome)),
          el('td', {}, formatar(l.moradores)), el('td', {}, l.gasto === undefined ? 'sem dado' : por(l.gasto)), el('td', {}, l.impostos === undefined ? 'sem dado' : formatar(l.impostos, '%'))))))),
      el('p', { class: 'menor' }, 'São números que cada prefeitura declarou ao Tesouro. Valor muito fora do comum, para mais ou para menos, costuma ser erro de preenchimento: confira com o Tribunal de Contas antes de concluir. '
        + 'O gasto por morador junta o dinheiro próprio e o do SUS que passa pela prefeitura, e não conta o que o estado gasta direto na cidade. Gastar mais não quer dizer atender melhor.'),
      el('p', { class: 'menor' }, 'Fonte: ', el('a', { href: saude.url }, saude.fonte), `. Coletado em ${data(saude.coletado_em)}. População: ${populacao.fonte}.`))
  }
  escolha.addEventListener('change', () => { location.hash = escolha.value })
  addEventListener('hashchange', mostrar)
  document.getElementById('csv').addEventListener('click', () => baixarCsv(`saude-${escolha.value}`, ['Cidade', 'Moradores', `Reais por morador ${ano}`, `% dos impostos ${anoImpostos}`],
    linhas(escolha.value).map((l) => [l.nome, l.moradores, l.gasto ?? '', l.impostos ?? ''].map((v) => (typeof v === 'number' ? String(v).replace('.', ',') : v)))))
  mostrar()
} catch (erro) {
  falhou(conteudo, erro)
}

import { caminho, costume, data, diaDoAno, diasDeAtraso, el, falhou, ler, metros, semAcento, situacao } from './comum.js'

const $ = (id) => document.getElementById(id)
const ATRASO = 7
const MESES = ['jan', 'mar', 'mai', 'jul', 'set', 'nov']

function grafico(e) {
  const ano = e.recente.at(-1)[0].slice(0, 4)
  const doAno = e.recente.filter(([d]) => d.startsWith(ano)).map(([d, cm]) => [diaDoAno(d), cm])
  const todos = [...doAno.map((p) => p[1]), ...e.faixa.flat()]
  const passo = Math.max(...todos) - Math.min(...todos) > 1200 ? 400 : 200
  const [base, topo] = [Math.floor(Math.min(...todos) / passo) * passo, Math.ceil(Math.max(...todos) / passo) * passo]
  const [L, A] = [640, 220]
  const px = (dia) => (dia / 364) * L
  const py = (cm) => A - ((cm - base) / (topo - base)) * A
  const linha = (pontos) => caminho(pontos.map(([d, cm]) => [d, cm, px(d), py(cm)]))
  const area = [...e.faixa.map((f, d) => [d, f[0]]), ...e.faixa.map((f, d) => [d, f[2]]).reverse()].map(([d, cm], i) => `${i ? 'L' : 'M'}${px(d).toFixed(1)} ${py(cm).toFixed(1)}`).join('')
  const marcas = Array.from({ length: (topo - base) / passo + 1 }, (_, i) => base + i * passo)
  return el('div', {},
    el('ul', { class: 'legenda' }, el('li', { style: '--cor: var(--fruto)' }, ano), el('li', { style: '--cor: var(--rio)' }, 'Normal (mediana)'),
      el('li', { style: '--cor: var(--faixa)' }, 'Do menor ao maior já medido no dia')),
    el('svg', { viewBox: `-48 -10 ${L + 52} ${A + 36}`, role: 'img', 'aria-label': `Nível do rio em ${e.nome} ao longo de ${ano}, comparado com os anos anteriores` },
      ...marcas.flatMap((m) => [el('line', { x1: 0, x2: L, y1: py(m), y2: py(m), class: 'grade-y' }), el('text', { x: -8, y: py(m) + 4, 'text-anchor': 'end' }, `${m / 100} m`)]),
      ...MESES.map((m, i) => el('text', { x: px(diaDoAno(`2001-${String(i * 2 + 1).padStart(2, '0')}-01`)), y: A + 20 }, m)),
      el('path', { d: area, class: 'area' }), el('path', { d: linha(e.faixa.map((f, d) => [d, f[1]])), class: 'traco normal' }),
      el('path', { d: linha(doAno), class: 'traco ano' })),
    el('p', { class: 'menor' }, `Maior nível medido: ${metros(e.maior.cm)}, em ${data(e.maior.data)}. Menor: ${metros(e.menor.cm)}, em ${data(e.menor.data)}. Medições desde ${e.inicio}, com falhas em alguns períodos.`))
}

function cartao(e) {
  const atraso = diasDeAtraso(e.dia)
  const lugar = el('div', {})
  const detalhes = el('details', {}, el('summary', {}, 'Ver o ano inteiro'), lugar)
  detalhes.addEventListener('toggle', async () => {
    if (!detalhes.open || lugar.childNodes.length) return
    lugar.replaceChildren('Carregando…')
    try {
      lugar.replaceChildren(grafico(await ler(`rios/${e.codigo}`)))
    } catch (erro) {
      falhou(lugar, erro)
      detalhes.addEventListener('toggle', () => lugar.replaceChildren(), { once: true })
    }
  })
  return el('li', { class: 'cartao' }, el('h3', { style: 'margin:0' }, e.nome), el('p', { class: 'menor' }, e.municipio),
    el('p', { class: 'valor' }, metros(e.cm)), el('p', {}, `Em ${data(e.dia)}, ${situacao(e)}.`),
    atraso > ATRASO ? el('p', { class: 'antigo' }, `Leitura de ${atraso} dias atrás: não mostra a situação de hoje.`) : '',
    el('details', {}, el('summary', {}, 'Quando sobe e quando desce'), ...costume(e).map((f) => el('p', {}, f)),
      el('p', { class: 'menor' }, 'É o que aconteceu nos outros anos, não uma previsão.')), detalhes)
}

const FILTROS = {
  alto: (e) => e.cm - e.mediana >= 10, baixo: (e) => e.mediana - e.cm >= 10, antigo: (e) => diasDeAtraso(e.dia) > ATRASO,
}

try {
  const doc = await ler('rios')
  const mostrar = () => {
    const termos = semAcento($('busca').value).split(/\s+/)
    const passa = FILTROS[$('filtro').value] ?? (() => true)
    const lista = doc.estacoes.filter((e) => passa(e) && termos.every((t) => semAcento(`${e.rio} ${e.nome} ${e.municipio}`).includes(t)))
    const rios = Map.groupBy(lista, (e) => e.rio || 'Sem nome informado')
    $('total').textContent = `${lista.length} de ${doc.estacoes.length} estações. ${lista.filter(FILTROS.antigo).length} com leitura atrasada.`
    $('conteudo').replaceChildren(...[...rios].sort((a, b) => b[1].length - a[1].length).map(([rio, estacoes]) =>
      el('section', {}, el('h2', { style: 'font-size:1.5rem;margin-top:2.5rem' }, `Rio ${rio}`), el('ul', { class: 'grade' }, ...estacoes.map(cartao)))))
  }
  $('busca').addEventListener('input', mostrar)
  $('filtro').addEventListener('change', mostrar)
  $('fonte').append('Fonte: ', el('a', { href: doc.url }, doc.fonte), `. Coletado em ${data(doc.coletado_em)}.`)
  $('ausencias').append(...doc.ausencias.map((a) => el('li', {}, `${a.nome} (${a.municipio}): ${a.motivo}.`)))
  mostrar()
} catch (erro) {
  $('total').textContent = ''
  falhou($('conteudo'), erro)
}

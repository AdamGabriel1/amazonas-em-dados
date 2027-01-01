import { data, diferenca, el, falhou, formatar, ler, porMorador } from './comum.js'

const $ = (id) => document.getElementById(id)
const conteudo = $('conteudo')
// O que interessa a mais gente, na imagem para redes sociais.
const NA_IMAGEM = ['populacao', 'ideb', 'agua', 'esgoto', 'saude', 'mortalidade_infantil']

try {
  const { municipios, indicadores } = await ler('AM')
  const nomes = Object.entries(municipios).sort((a, b) => a[1].localeCompare(b[1], 'pt-BR'))
  for (const id of ['a', 'b']) $(id).append(...nomes.map(([c, nome]) => el('option', { value: c }, nome)))

  /** Um item por indicador com dado das duas no mesmo ano. Contagens e reais viram "por morador"; a população fica como é. */
  const itens = (a, b) => Object.entries(indicadores).flatMap(([id, i]) => {
    const ano = Object.keys(i.valores[a]).filter((x) => i.valores[b][x] !== undefined).sort().at(-1)
    if (!ano) return []
    const { unidade, valores } = porMorador(i, ano, indicadores.populacao.valores)
    if (valores[a] === undefined || valores[b] === undefined) return []
    return [{ id, nome: i.nome, unidade, ano, a: valores[a], b: valores[b], fonte: i.fonte, url: i.url, coletado_em: i.coletado_em,
      frase: diferenca(valores[a], valores[b], municipios[a], municipios[b], unidade) }]
  })
  const medida = ({ unidade }) => (['reais', '%'].includes(unidade) ? '' : `, ${unidade}`)
  let atual

  const mostrar = () => {
    const pedido = location.hash.slice(1).split(',')
    const a = pedido[0] in municipios ? pedido[0] : '1302900'
    const b = pedido[1] in municipios && pedido[1] !== a ? pedido[1] : a === '1303403' ? '1302900' : '1303403'
    ;[$('a').value, $('b').value] = [a, b]
    atual = { a: municipios[a], b: municipios[b], codigos: [a, b], itens: itens(a, b) }
    document.title = `${atual.a} e ${atual.b} | Amazonas em Dados`
    $('aviso').textContent = ''
    conteudo.replaceChildren(...atual.itens.map((i) => {
      const maior = Math.max(i.a, i.b) || 1
      return el('section', { class: 'cartao' }, el('h2', {}, i.nome), el('p', {}, i.frase),
        el('ul', { class: 'barras' }, ...[[atual.a, i.a], [atual.b, i.b]].map(([nome, v]) => el('li', {}, el('span', {}, nome), el('strong', {}, formatar(v, i.unidade)),
          el('div', { class: 'trilho' }, el('div', { style: `width:${(100 * v) / maior}%` }))))),
        el('p', { class: 'menor' }, `Em ${i.ano}${medida(i)}. Fonte: `, el('a', { href: i.url }, i.fonte), `. Coletado em ${data(i.coletado_em)}.`))
    }))
  }
  const trocar = (mudou, outro) => {
    // Escolheu a mesma cidade dos dois lados: a outra passa a ser a que estava aqui.
    const antes = atual.codigos[mudou === 'a' ? 0 : 1]
    if ($('a').value === $('b').value) $(outro).value = antes
    location.hash = `${$('a').value},${$('b').value}`
  }
  $('a').addEventListener('change', () => trocar('a', 'b'))
  $('b').addEventListener('change', () => trocar('b', 'a'))
  addEventListener('hashchange', mostrar)
  $('link').addEventListener('click', () => {
    const url = `${location.origin}${location.pathname}#${atual.codigos}`
    navigator.clipboard.writeText(url).then(() => { $('aviso').textContent = 'Link copiado.' }, () => { $('aviso').textContent = `Copie o link: ${url}` })
  })
  $('imagem').addEventListener('click', () => {
    const escolhidos = NA_IMAGEM.flatMap((id) => atual.itens.filter((i) => i.id === id))
    desenhar(atual, escolhidos).toBlob((blob) => {
      const url = URL.createObjectURL(blob)
      el('a', { href: url, download: `comparar-${atual.codigos.join('-')}.png` }).click()
      setTimeout(() => URL.revokeObjectURL(url), 1000)
    })
  })
  mostrar()
} catch (erro) {
  falhou(conteudo, erro)
}

/** Imagem 1080x1350, o formato de publicação em pé. As cores são fixas: ela sai igual no tema claro e no escuro. */
function desenhar({ a, b }, itens) {
  const tela = el('canvas', { width: 1080, height: 1350 })
  const c = tela.getContext('2d')
  const escrever = (texto, x, y, px, peso, cor, lado = 'left', largura = 952) => {
    c.font = `${peso} ${px}px system-ui, sans-serif`
    Object.assign(c, { fillStyle: cor, textAlign: lado })
    c.fillText(texto, x, y, largura)
  }
  c.fillStyle = '#12352d'
  c.fillRect(0, 0, 1080, 1350)
  escrever(a, 64, 130, 64, 800, '#4cc3a2', 'left', 460)
  escrever(b, 1016, 130, 64, 800, '#f0705c', 'right', 460)
  const passo = 1040 / itens.length
  itens.forEach((i, n) => {
    const y = 190 + n * passo
    const maior = Math.max(i.a, i.b) || 1
    c.fillStyle = '#2b5349'
    c.fillRect(64, y, 952, 2)
    escrever(`${i.nome}${['reais', '%', 'pessoas'].includes(i.unidade) ? '' : ` (${i.unidade})`}, ${i.ano}`, 540, y + 44, 28, 600, '#d5e6df', 'center')
    escrever(formatar(i.a, i.unidade), 64, y + 100, 46, 800, '#fff', 'left', 440)
    escrever(formatar(i.b, i.unidade), 1016, y + 100, 46, 800, '#fff', 'right', 440)
    // As barras saem do meio, uma para cada lado.
    c.fillStyle = '#4cc3a2'
    c.fillRect(530 - (466 * i.a) / maior, y + 122, (466 * i.a) / maior, 16)
    c.fillStyle = '#f0705c'
    c.fillRect(550, y + 122, (466 * i.b) / maior, 16)
  })
  escrever(`Fontes: ${[...new Set(itens.map((i) => i.fonte.split(',')[0]))].join(', ')}`, 64, 1270, 24, 400, '#a9c4ba')
  escrever('Amazonas em Dados', 64, 1312, 28, 700, '#fff')
  return tela
}

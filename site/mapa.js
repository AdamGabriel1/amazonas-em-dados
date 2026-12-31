import { data, diasDeAtraso, el, falhou, formatar, grupo, ler, limites, metros, porMorador, situacao } from './comum.js'

const $ = (id) => document.getElementById(id)
const params = new URLSearchParams(location.search)
const uf = (params.get('uf') ?? 'AM').toUpperCase()
const ATRASO = 7
const LARGURA = 800

/** Forma e nome de cada situação do rio. A forma diferente dispensa distinguir cores. */
const SINAIS = {
  alto: ['▲', 'Acima do normal', 'M0-9 8 6H-8Z'],
  normal: ['●', 'Perto do normal', 'M-6 0a6 6 0 1 0 12 0a6 6 0 1 0-12 0Z'],
  baixo: ['▼', 'Abaixo do normal', 'M0 9 8-6H-8Z'],
  antigo: ['○', `Leitura com mais de ${ATRASO} dias`, 'M-5 0a5 5 0 1 0 10 0a5 5 0 1 0-10 0Z'],
}
const sinal = (e) => (diasDeAtraso(e.dia) > ATRASO ? 'antigo' : Math.abs(e.cm - e.mediana) < 10 ? 'normal' : e.cm > e.mediana ? 'alto' : 'baixo')

/** Perto do equador basta esticar a longitude pelo cosseno da latitude média. */
function projecao(formas) {
  const pontos = Object.values(formas).flat(2)
  const [lons, lats] = [pontos.map((p) => p[0]), pontos.map((p) => p[1])]
  const [oeste, leste, sul, norte] = [Math.min(...lons), Math.max(...lons), Math.min(...lats), Math.max(...lats)]
  const cos = Math.cos((((sul + norte) / 2) * Math.PI) / 180)
  const escala = LARGURA / ((leste - oeste) * cos)
  return { altura: (norte - sul) * escala, xy: ([lon, lat]) => [(lon - oeste) * cos * escala, (norte - lat) * escala] }
}

try {
  const [doc, formas, rios] = await Promise.all([
    ler(encodeURIComponent(uf)), ler(`malha-${encodeURIComponent(uf)}`), uf === 'AM' ? ler('rios').catch(() => null) : null])
  const { altura, xy } = projecao(formas)
  const populacao = doc.indicadores.populacao.valores
  const nomes = Object.entries(doc.municipios).sort((a, b) => a[1].localeCompare(b[1], 'pt-BR'))
  const endereco = (codigo) => `index.html${uf === 'AM' ? '' : `?uf=${uf}`}#${codigo}`
  const mostrarValor = (v, unidade) => (unidade === 'reais por morador' ? `R$ ${Math.round(v).toLocaleString('pt-BR')}` : formatar(v, unidade))

  const cidades = Object.fromEntries(nomes.map(([codigo, nome]) => [codigo, el('path', {
    d: formas[codigo].map((anel) => `M${anel.map((p) => xy(p).map((n) => n.toFixed(1)).join(' ')).join('L')}Z`).join(''),
    'fill-rule': 'evenodd', onclick: () => escolher(codigo),
  }, el('title', {}, nome))]))
  const sinais = el('g', { hidden: '' }, ...(rios?.estacoes ?? []).map((e) => {
    const [x, y] = xy([e.lon, e.lat])
    return el('path', { d: SINAIS[sinal(e)][2], class: `sinal ${sinal(e)}`, transform: `translate(${x.toFixed(1)} ${y.toFixed(1)})`, onclick: () => mostrarEstacao(e) },
      el('title', {}, `${e.nome}, rio ${e.rio}: ${situacao(e)}`))
  }))
  const contorno = el('path', { class: 'escolhida' })
  const desenho = el('svg', { viewBox: `-10 -10 ${LARGURA + 20} ${altura + 20}`, role: 'img', class: 'cidades' }, ...Object.values(cidades), contorno, sinais)

  $('assunto').append(...Object.entries(doc.indicadores).map(([id, i]) => el('option', { value: id }, i.nome)))
  $('cidade').append(...nomes.map(([codigo, nome]) => el('option', { value: codigo }, nome)))
  if (params.get('assunto') in doc.indicadores) $('assunto').value = params.get('assunto')
  if (params.get('cidade') in doc.municipios) $('cidade').value = params.get('cidade')

  let atual
  function preencherAnos() {
    const contagem = {}
    for (const anos of Object.values(doc.indicadores[$('assunto').value].valores)) for (const a in anos) contagem[a] = (contagem[a] ?? 0) + 1
    // Ano em que quase ninguém tem dado daria um mapa vazio.
    const anos = Object.keys(contagem).filter((a) => contagem[a] >= nomes.length * 0.8).sort().reverse()
    $('ano').replaceChildren(...anos.map((a) => el('option', {}, a)))
  }

  function pintar() {
    const indicador = doc.indicadores[$('assunto').value]
    const ano = $('ano').value
    const { unidade, valores } = porMorador(indicador, ano, populacao)
    const ordem = Object.entries(valores).sort((a, b) => b[1] - a[1])
    const cortes = limites(ordem.map((o) => o[1]))
    atual = { indicador, ano, unidade, valores, ordem }
    // Com menos de 5 grupos, usa os tons mais distantes entre si.
    const tom = (i) => 1 + Math.round((i * 4) / Math.max(1, cortes.length))
    for (const [codigo, forma] of Object.entries(cidades)) {
      const v = valores[codigo]
      forma.setAttribute('class', v === undefined ? 'sem-dado' : `t${tom(grupo(v, cortes))}`)
      forma.querySelector('title').textContent = `${doc.municipios[codigo]}: ${v === undefined ? 'sem dado' : mostrarValor(v, unidade)}`
    }
    desenho.setAttribute('aria-label', `Mapa: ${indicador.nome}, ${ano}. Os valores estão na tabela abaixo.`)
    const grupos = Array.from({ length: cortes.length + 1 }, (_, i) => ordem.map((o) => o[1]).filter((v) => grupo(v, cortes) === i))
    $('legenda').replaceChildren(...grupos.map((g, i) => {
      const [de, ate] = [mostrarValor(Math.min(...g), unidade), mostrarValor(Math.max(...g), unidade)]
      return el('li', { style: `--cor: var(--t${tom(i)})` }, de === ate ? de : `${de} a ${ate}`)
    }), ...(ordem.length < nomes.length ? [el('li', { style: '--cor: var(--sem-dado)' }, 'Sem dado')] : []))
    const convertido = unidade !== indicador.unidade
    $('nota').replaceChildren(`${indicador.nome}, em ${unidade}, ${ano}. Cada cor tem perto do mesmo número de cidades. `,
      convertido ? 'Dividimos pela população estimada do mesmo ano ou do ano mais próximo, para comparar cidades grandes e pequenas. ' : '',
      'Cidade com área grande chama mais atenção, mas não tem mais gente por isso. ',
      'Fonte: ', el('a', { href: indicador.url }, indicador.fonte), `. Coletado em ${data(indicador.coletado_em)}. Limites: IBGE.`)
    $('tabela').replaceChildren(el('details', {}, el('summary', {}, 'Ver tabela'), el('div', { class: 'rolagem', tabindex: 0, role: 'region', 'aria-label': 'Valores do mapa' },
      el('table', {}, el('thead', {}, el('tr', {}, el('th', { scope: 'col' }, 'Cidade'), el('th', { scope: 'col' }, `${ano} (${unidade})`))),
        el('tbody', {}, ...ordem.map(([codigo, v]) => el('tr', {}, el('th', { scope: 'row' }, el('a', { href: endereco(codigo) }, doc.municipios[codigo])), el('td', {}, mostrarValor(v, unidade)))))))))
    mostrarCidade()
  }

  function mostrarCidade() {
    const codigo = $('cidade').value
    contorno.setAttribute('d', codigo ? cidades[codigo].getAttribute('d') : '')
    const novo = new URLSearchParams({ ...(uf === 'AM' ? {} : { uf }), assunto: $('assunto').value, ...(codigo ? { cidade: codigo } : {}) })
    history.replaceState(null, '', `?${novo}`)
    if (!codigo) return $('detalhe').replaceChildren(el('p', {}, 'Toque numa cidade do mapa ou escolha na lista.'))
    const { indicador, ano, unidade, valores, ordem } = atual
    const v = valores[codigo]
    $('detalhe').replaceChildren(el('h2', {}, doc.municipios[codigo]),
      ...(v === undefined ? [el('p', {}, `Sem dado em ${ano}.`)] : [
        el('p', { class: 'valor' }, mostrarValor(v, unidade)),
        el('p', { class: 'menor' }, `${indicador.nome}${['reais', '%'].includes(unidade) ? '' : `, ${unidade}`}, em ${ano}. ${ordem.filter((o) => o[1] > v).length + 1}º maior valor entre ${ordem.length} cidades.`)]),
      el('p', {}, el('a', { href: endereco(codigo) }, 'Ver todos os números')))
  }
  function escolher(codigo) {
    $('cidade').value = codigo
    mostrarCidade()
  }
  function mostrarEstacao(e) {
    const atraso = diasDeAtraso(e.dia)
    $('detalhe').replaceChildren(el('h2', {}, `Rio ${e.rio || 'sem nome informado'} em ${e.nome}`), el('p', { class: 'menor' }, e.municipio),
      el('p', { class: 'valor' }, metros(e.cm)), el('p', {}, `Em ${data(e.dia)}, ${situacao(e)}.`),
      atraso > ATRASO ? el('p', { class: 'antigo' }, `Leitura de ${atraso} dias atrás: não mostra a situação de hoje.`) : '',
      el('p', {}, el('a', { href: 'rios.html' }, 'Ver os rios')))
  }

  if (rios) {
    $('opcao-rios').hidden = false
    $('legenda-rios').append(...Object.values(SINAIS).map(([forma, nome]) => el('li', {}, `${forma} ${nome}`)))
    $('rios').addEventListener('change', () => {
      sinais.toggleAttribute('hidden', !$('rios').checked)
      $('legenda-rios').hidden = !$('rios').checked
    })
  }
  $('assunto').addEventListener('change', () => { preencherAnos(); pintar() })
  $('ano').addEventListener('change', pintar)
  $('cidade').addEventListener('change', mostrarCidade)
  $('mapa').replaceChildren(desenho)
  preencherAnos()
  pintar()
} catch (erro) {
  falhou($('mapa'), erro)
}

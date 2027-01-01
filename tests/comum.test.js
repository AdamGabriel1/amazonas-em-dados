import assert from 'node:assert/strict'
import { test } from 'node:test'
import { caminho, costume, diasAte, diferenca, parecidas, diaDoAno, formatar, grupo, limites, ordenar, paraCsv, porMorador, situacao } from '../site/comum.js'

test('a ordem só compara cidades com dado no mesmo ano', () => {
  assert.deepEqual(ordenar({ a: { 2020: 1 }, b: { 2020: 5 }, c: { 2019: 9 } }, '2020'), [{ codigo: 'b', valor: 5 }, { codigo: 'a', valor: 1 }])
})
test('zero é um valor, não ausência', () => assert.equal(ordenar({ a: { 2020: 0 } }, '2020').length, 1))
test('buraco nos dados quebra a linha', () => {
  assert.equal(caminho([[1, 0, 0, 0], [2, 0, 1, 0], [9, 0, 2, 0]]), 'M0.0 0.0L1.0 0.0M2.0 0.0')
})
test('29 de fevereiro usa o dia 28', () => assert.equal(diaDoAno('2024-02-29'), diaDoAno('2023-02-28')))
test('situação do rio', () => {
  const faixa = { minimo: 100, mediana: 200, maximo: 300 }
  assert.match(situacao({ cm: 301, ...faixa }), /^acima do maior/)
  assert.match(situacao({ cm: 99, ...faixa }), /^abaixo do menor/)
  assert.match(situacao({ cm: 205, ...faixa }), /^perto do normal/)
  assert.equal(situacao({ cm: 150, ...faixa }), '0,50 m abaixo do normal para a época')
})
test('reais mudam de escala', () => {
  assert.equal(formatar(2.5e9, 'reais'), 'R$ 2,5 bi')
  assert.equal(formatar(5e5, 'reais'), 'R$ 500 mil')
})
test('CSV escapa separador e aspas', () => assert.match(paraCsv(['a'], [['x;"y"']]), /"x;""y"""/))
test('mapa compara por morador, com a população mais próxima, e não inventa quando ela está longe', () => {
  const populacao = { a: { 2021: 1000, 2024: 2000 }, b: { 2010: 1000 } }
  const r = porMorador({ unidade: 'famílias', valores: { a: { 2023: 100 }, b: { 2023: 100 }, c: { 2022: 1 } } }, '2023', populacao)
  assert.deepEqual(r, { unidade: 'famílias por mil moradores', valores: { a: 50 } })
  assert.deepEqual(porMorador({ unidade: '%', valores: { a: { 2022: 0 } } }, '2022', populacao), { unidade: '%', valores: { a: 0 } })
  assert.equal(porMorador({ unidade: 'pessoas', valores: populacao }, '2024', populacao).valores.a, 2000)
})
test('grupos do mapa têm tamanho parecido e nenhum fica vazio', () => {
  const valores = Array.from({ length: 62 }, (_, i) => i)
  const cortes = limites(valores)
  const tamanhos = [0, 1, 2, 3, 4].map((g) => valores.filter((v) => grupo(v, cortes) === g).length)
  assert.ok(Math.min(...tamanhos) >= 12, String(tamanhos))
  assert.deepEqual(limites([0, 0, 0, 0, 0, 0, 0, 0, 3, 5]).filter((c) => c <= 0), [])
  assert.deepEqual(limites([4, 4, 4]), [])
})
test('dias até a próxima cheia atravessam a virada do ano', () => {
  assert.equal(diasAte('01-10', '2026-12-31'), 10)
  assert.equal(diasAte('12-31', '2026-12-31'), 0)
  const e = { cedo: '06-01', comum: '06-20', tarde: '07-01', cm: 1500, anos: 40 }
  const [primeira, segunda] = costume({ dia: '2026-12-31', cm: 1000, cheia: e, seca: { ...e, comum: '02-01', cm: 1005 } })
  assert.match(primeira, /^Ponto mais baixo do ano: .*1\/2, 32 dias .*no nível desta leitura/)
  assert.match(segunda, /5,00 m acima desta leitura.*entre 1\/6 e 1\/7/)
  assert.deepEqual(costume({ dia: '2026-12-31', cm: 1, cheia: null, seca: null }), [])
})
test('cidades parecidas saem pela proporção, sem a própria', () => {
  const p = Object.fromEntries(Object.entries({ a: 100, b: 110, c: 200, d: 52, e: 1000 }).map(([k, v]) => [k, { 2025: 1, 2026: v }]))
  assert.deepEqual(parecidas('a', { ...p, f: {} }, 3), ['b', 'd', 'c'])
})
test('a frase da diferença serve para os dois lados', () => {
  assert.equal(diferenca(10, 15, 'A', 'B', 'pessoas'), 'B tem 50% a mais que A.')
  assert.equal(diferenca(30, 10, 'A', 'B', 'reais'), 'A tem 3 vezes o valor de B.')
  assert.equal(diferenca(60, 50.5, 'A', 'B', '%'), 'A tem 9,5 pontos a mais que B.')
  assert.equal(diferenca(0, 5, 'A', 'B', 'x'), 'B tem mais que A.')
  assert.equal(diferenca(100, 101, 'A', 'B', 'x'), 'A e B têm quase o mesmo valor.')
  assert.equal(diferenca(5, 5, 'A', 'B', 'x'), 'A e B têm o mesmo valor.')
})

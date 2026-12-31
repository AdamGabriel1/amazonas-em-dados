import assert from 'node:assert/strict'
import { test } from 'node:test'
import { caminho, diaDoAno, formatar, ordenar, paraCsv, situacao } from '../site/comum.js'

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

import io
import json
import sys
import unittest
import xml.etree.ElementTree as ET
from datetime import date, timedelta
from pathlib import Path
from unittest.mock import patch

RAIZ = Path(__file__).parent.parent
sys.path.insert(0, str(RAIZ))
import dados_municipais as d
import gerar
import rios
from dados_municipais import ana


class Biblioteca(unittest.TestCase):
    def test_codigo_errado_nao_chega_na_fonte(self):
        for codigo in ("130290", "abc", [], "1302900,1"):
            with self.assertRaises(d.ErroDados):
                d.populacao(codigo)

    def test_aceita_um_ou_varios_e_consulta_em_lotes(self):
        pedidos = []
        @d.por_municipio(2)
        def falsa(codigos):
            pedidos.append(codigos)
            return {codigos[0]: {"2020": 1}}
        self.assertEqual(falsa(1302900), {"1302900": {"2020": 1}})
        self.assertEqual(falsa(["1000001", "1000002", "1000003"]), {"1000001": {"2020": 1}, "1000002": {}, "1000003": {"2020": 1}})
        self.assertEqual([len(p) for p in pedidos], [1, 2, 1])

    def test_sem_dado_fica_de_fora_e_traco_e_zero(self):
        s = [{"localidade": {"id": "1"}, "serie": {"1994": "9", "2020": "...", "2021": "-", "2022": "7", "2023": "X"}}]
        self.assertEqual(d.ler_series(s, 10, 1995), {"1": {"2021": 0, "2022": 70}})

    def test_parcela_avisa_quando_a_categoria_some(self):
        r = lambda nome, v: {"classificacoes": [{"categoria": {"0": nome}}], "series": [{"localidade": {"id": "1"}, "serie": {"2022": v}}]}
        self.assertEqual(d.ler_parcela([r("Total", "200"), r("Rede", "50")], ["Rede"]), {"1": {"2022": 25.0}})
        with self.assertRaises(d.ErroDados):
            d.ler_parcela([r("Total", "200")], ["Rede"])

    def test_saude_usa_a_populacao_do_mesmo_documento(self):
        i = lambda conta, coluna, valor: {"conta": conta, "coluna": coluna, "valor": valor, "populacao": 50}
        itens = [i("10 - Saúde", "Despesas Empenhadas", 900), i("10 - Saúde", "Despesas Liquidadas", 800), i("10.301 - Atenção Básica", "Despesas Liquidadas", 5)]
        self.assertEqual(d.ler_saude(itens), 16)
        self.assertIsNone(d.ler_saude([]))
        conta = "Despesas com Ações e Serviços Públicos de Saúde Executadas com Recursos de Impostos"
        self.assertEqual(d.ler_minimo_da_saude([i(conta, "% Mínimo a Aplicar no Exercício", 15), i(conta, "% Aplicado Até o Bimestre", 15.87)]), 15.87)

    def test_receita_desconta_deducoes_com_qualquer_sinal(self):
        i = lambda conta, coluna, valor: {"conta": conta + ".0.0 - x", "coluna": coluna, "valor": valor}
        bruta, ded = "Receitas Brutas Realizadas", "Deduções - FUNDEB"
        self.assertEqual(d.ler_receita([i("1.0.0.0.00", bruta, 100), i("1.0.0.0.00", ded, -10), i("2.0.0.0.00", bruta, 5)]), 95)
        self.assertIsNone(d.ler_receita([]))


class Rios(unittest.TestCase):
    HOJE = date(2026, 6, 30)

    def dias(self, valor=500):
        inicio = date(2000, 1, 1)
        return {inicio + timedelta(i): valor for i in range((self.HOJE - inicio).days - 60)}

    def test_sensor_com_outro_zero_e_ignorado(self):
        regua = self.dias()
        ultimos = sorted(regua)[-10:]
        self.assertEqual(rios.sensor_confiavel(regua, {x: 900 for x in ultimos}), {})
        self.assertEqual(rios.sensor_confiavel(regua, {self.HOJE: 505}), {})  # nenhum dia em comum: não dá para conferir

    def test_sensor_que_continua_a_regua_no_mesmo_nivel_serve(self):
        regua = self.dias()
        dia = max(regua) + timedelta(1)
        self.assertEqual(rios.sensor_confiavel(regua, {dia: 492}), {dia: 492})
        self.assertEqual(rios.sensor_confiavel(regua, {dia: 900}), {})

    def test_leitura_absurda_do_sensor_sai(self):
        regua = self.dias()
        sensor = {x: 502 for x in sorted(regua)[-10:]} | {self.HOJE: 9000}
        self.assertNotIn(self.HOJE, rios.sensor_confiavel(regua, sensor))

    def test_montar_e_atualizar(self):
        regua = self.dias()
        sensor = {x: 502 for x in sorted(regua)[-10:]} | {self.HOJE: 700}
        doc = rios.montar("1", {"nome": "X", "municipio": "Y", "rio": "Z", "lat": 0, "lon": 0}, regua, sensor, self.HOJE)
        self.assertEqual((len(doc["faixa"]), doc["recente"][-1], doc["maior"]["cm"]), (365, ["2026-06-30", 700], 700))
        novo = rios.atualizar(doc, {date(2026, 7, 1): 710, date(2026, 7, 2): 99999})
        self.assertEqual((novo["recente"][-1], novo["maior"]), (["2026-07-01", 710], {"data": "2026-07-01", "cm": 710}))
        self.assertEqual(rios.resumo(novo)["mediana"], 500)

    def test_pouca_historia_nao_vira_normal(self):
        poucos = {k: v for k, v in self.dias().items() if k.year > 2015}
        with self.assertRaises(d.ErroDados):
            rios.montar("1", {}, poucos, {}, self.HOJE)

    def test_regua_trocada_e_estacao_parada_ficam_de_fora(self):
        trocada = {k: v + (2000 if k.year > 2023 else 0) for k, v in self.dias().items()}
        with self.assertRaisesRegex(d.ErroDados, "incompatíveis"):
            rios.montar("1", {}, trocada, {}, self.HOJE)
        with self.assertRaisesRegex(d.ErroDados, "última leitura"):
            rios.exigir_recente(rios.montar("1", {}, self.dias(), {}, self.HOJE), date(2028, 1, 1))

    def test_pico_de_um_dia_sai_mas_subida_fica(self):
        dia = lambda n: date(2026, 1, n)
        self.assertEqual(list(rios.sem_picos({dia(1): 1015, dia(2): 556, dia(3): 1001})), [dia(1), dia(3)])
        self.assertEqual(len(rios.sem_picos({dia(1): 500, dia(2): 800, dia(3): 850})), 3)

    def test_31_de_junho_nao_derruba_a_estacao(self):
        x = ET.fromstring("<r><SerieHistorica><NivelConsistencia>1</NivelConsistencia><MediaDiaria>1</MediaDiaria>"
                          "<DataHora>2025-06-01 00:00:00</DataHora><Cota30>10</Cota30><Cota31>12</Cota31></SerieHistorica></r>")
        self.assertEqual(ana.ler_regua(x), {date(2025, 6, 30): 10.0})

    def test_nomes(self):
        self.assertEqual(ana.nome_proprio("SÃO GABRIEL  DA CACHOEIRA"), "São Gabriel da Cachoeira")

    def test_so_estacao_ativa_e_operando(self):
        t = lambda **c: "<Table>" + "".join(f"<{k}>{v}</{k}>" for k, v in c.items()) + "</Table>"
        e = lambda cod, op: t(Codigo=cod, Nome="A", RioNome="RIO NEGRO", Operando=op, Latitude="-1", Longitude="-2")
        s = lambda cod, st: t(**{"CodEstacao": cod, "Municipio-UF": "MANAUS-AM", "StatusEstacao": st})
        r = ana.ler_estacoes(ET.fromstring(f"<r>{e('1', 1)}{e('2', 0)}{e('3', 1)}</r>"),
                             ET.fromstring(f"<r>{s('1', 'Ativo')}{s('2', 'Ativo')}{s('3', 'Inativo')}</r>"))
        self.assertEqual(r, {"1": {"nome": "A", "municipio": "Manaus", "rio": "Negro", "lat": -1.0, "lon": -2.0}})


class Epoca(unittest.TestCase):
    def dias(self, pico):
        """Uma onda por ano, com o topo no dia-do-ano `pico(ano)`."""
        saida = {}
        for ano in range(2000, 2021):
            for i in range(-182, 183):
                saida[date(ano, 1, 1) + timedelta(pico(ano) + i)] = 1000 - abs(i)
        return saida

    def faixa(self, topo):
        return [[0, 1000 - min(abs(i - topo), 365 - abs(i - topo)), 2000] for i in range(365)]

    def test_pico_no_meio_do_ano(self):
        e = rios.epoca(self.dias(lambda a: 150 + a % 5), self.faixa(152), 2020, max)
        self.assertEqual((e["cedo"], e["comum"], e["tarde"], e["cm"]), ("05-31", "06-02", "06-04", 1000))

    def test_pico_na_virada_do_ano_nao_e_cortado(self):
        e = rios.epoca(self.dias(lambda a: a % 3 - 1), self.faixa(0), 2020, max)
        self.assertEqual((e["cedo"], e["comum"], e["tarde"]), ("12-31", "01-01", "01-02"))

    def test_poucos_anos_nao_viram_costume(self):
        dias = {d: v for d, v in self.dias(lambda a: 150).items() if d.year >= 2013}
        self.assertIsNone(rios.epoca(dias, self.faixa(150), 2020, max))


class Malha(unittest.TestCase):
    def test_junta_os_aneis_de_poligono_e_multipoligono(self):
        anel = [[0, 0], [1, 0], [1, 1], [0, 0]]
        f = lambda c, tipo, coord: {"properties": {"codarea": c}, "geometry": {"type": tipo, "coordinates": coord}}
        doc = {"features": [f("1", "Polygon", [anel]), f("2", "MultiPolygon", [[anel], [anel, anel]])]}
        with patch.object(d, "municipios", lambda uf: {"1300029": "x"}), patch.object(d, "_json", lambda url: doc):
            self.assertEqual({k: len(v) for k, v in d.malha("AM").items()}, {"1": 1, "2": 3})


class Gerador(unittest.TestCase):
    def test_receita_so_pede_os_anos_que_faltam(self):
        pedidos = []
        def falsa(codigo, anos):
            pedidos.append(list(anos))
            return {codigo: {str(a): 1 for a in anos}}
        r = gerar.completar_anos(falsa, ["1302900"], {"1302900": {"2023": 7, "2024": 8}}, date(2026, 5, 1))
        self.assertEqual(pedidos, [[2021, 2022, 2025]])
        self.assertEqual(r["1302900"], {"2021": 1, "2022": 1, "2023": 7, "2024": 8, "2025": 1})

    def test_porcentagem_acima_de_cem_e_recusada(self):
        with self.assertRaises(d.ErroDados):
            gerar.validar("agua", {"1": {"2022": 101}}, ["1"])

    def test_arquivos_publicados(self):
        for arquivo in (RAIZ / "site" / "dados").glob("??.json"):
            doc = json.loads(arquivo.read_text("utf-8"))
            formas = json.loads(arquivo.with_name(f"malha-{arquivo.name}").read_text("utf-8"))
            self.assertEqual(set(formas), set(doc["municipios"]))
            self.assertTrue(all(len(anel) > 3 and anel[0] == anel[-1] for aneis in formas.values() for anel in aneis))
            self.assertEqual(set(doc["indicadores"]), set(d.INDICADORES))
            for nome, i in doc["indicadores"].items():
                gerar.validar(nome, i["valores"], doc["municipios"])
        resumo = json.loads((RAIZ / "site" / "dados" / "rios.json").read_text("utf-8"))
        self.assertGreater(len(resumo["estacoes"]), 30)
        for e in resumo["estacoes"]:
            self.assertTrue((RAIZ / "site" / "dados" / "rios" / f'{e["codigo"]}.json').exists())
            self.assertTrue(e["minimo"] <= e["mediana"] <= e["maximo"], e["nome"])


if __name__ == "__main__":
    unittest.main()

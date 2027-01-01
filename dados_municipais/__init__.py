"""Dados públicos de qualquer município brasileiro, só com a biblioteca padrão.

  from dados_municipais import populacao, municipios
  populacao(1302900)                -> {"1302900": {"2001": 41345, ...}}
  populacao(municipios("AM"))       -> os 62 municípios do Amazonas de uma vez

Toda função recebe um código do IBGE (7 dígitos) ou vários, e devolve {código: {ano: valor}}.
Ano sem dado na fonte fica de fora: nada é estimado nem vira zero.
"""
from collections import defaultdict, namedtuple
from datetime import date
from functools import wraps
import io
import json
import re
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
import zipfile
from urllib.parse import quote

IBGE = "https://servicodados.ibge.gov.br/api"
SICONFI = "https://apidatalake.tesouro.gov.br/ords/siconfi/tt/dca"
MDS = "https://aplicacoes.mds.gov.br/sagi/servicos/misocial"
INEP_IDEB = "https://download.inep.gov.br/ideb/resultados"


class ErroDados(Exception):
    """A fonte respondeu algo diferente do esperado."""


def exigir(condicao, mensagem):
    if not condicao:
        raise ErroDados(mensagem)


def baixar(url, tentativas=4):
    """Conteúdo inteiro do endereço. Espera e repete quando a fonte cai ou pede calma (429)."""
    pedido = urllib.request.Request(url, headers={"User-Agent": "dados-municipais"})
    for tentativa in range(tentativas):
        try:
            with urllib.request.urlopen(pedido, timeout=90) as r:
                return r.read()
        except OSError as erro:
            codigo = getattr(erro, "code", None)
            if tentativa == tentativas - 1 or (codigo and codigo < 500 and codigo != 429):
                raise
            time.sleep((10 if codigo == 429 else 3) * (tentativa + 1))


def _json(url):
    return json.loads(baixar(url))


def por_municipio(tamanho=100):
    """Aceita um código ou vários, confere o formato e consulta em lotes que cabem no endereço."""
    def decorar(funcao):
        @wraps(funcao)
        def consultar(codigos, *args, **kwargs):
            lista = [str(c) for c in ([codigos] if isinstance(codigos, (str, int)) else codigos)]
            exigir(lista and all(re.fullmatch(r"\d{7}", c) for c in lista), "use o código do IBGE com 7 dígitos")
            saida = {}
            for i in range(0, len(lista), tamanho):
                saida.update(funcao(lista[i:i + tamanho], *args, **kwargs))
            return {c: saida.get(c, {}) for c in lista}
        return consultar
    return decorar


def municipios(uf):
    """{código: nome} dos municípios de um estado, pela sigla."""
    exigir(re.fullmatch(r"[A-Za-z]{2}", uf), "use a sigla do estado, como AM")
    lista = _json(f"{IBGE}/v1/localidades/estados/{uf.upper()}/municipios")
    exigir(lista, f"estado desconhecido: {uf}")
    return {str(m["id"]): m["nome"] for m in lista}


# ---------- IBGE ----------

def _numero(texto):
    """None quando o IBGE não tem o dado ("...", "X"). "-" é zero de verdade."""
    if texto == "-":
        return 0
    if not texto or not re.fullmatch(r"-?\d+(\.\d+)?", texto):
        return None
    return float(texto) if "." in texto else int(texto)


def ler_series(series, fator=1, desde=0):
    saida = {}
    for s in series:
        anos = {a: _numero(v) for a, v in s["serie"].items() if int(a) >= desde}
        saida[s["localidade"]["id"]] = {a: v * fator for a, v in anos.items() if v is not None}
    return saida


def agregado(tabela, variavel, codigos, periodos="all", classificacao=""):
    """Resultados crus de uma tabela do SIDRA, para o que não tiver função pronta aqui."""
    url = f'{IBGE}/v3/agregados/{tabela}/periodos/{periodos}/variaveis/{variavel}?localidades=N6[{",".join(codigos)}]'
    resposta = _json(url + (f"&classificacao={classificacao}" if classificacao else ""))
    exigir(resposta, f"tabela {tabela}: sem resposta")
    return resposta[0]["resultados"]


@por_municipio()
def populacao(codigos):
    return ler_series(agregado(6579, 9324, codigos)[0]["series"])


@por_municipio()
def pib(codigos):
    """Em reais da época."""
    return ler_series(agregado(5938, 37, codigos)[0]["series"], 1000)


@por_municipio()
def lavouras(codigos):
    """Valor da produção, em reais da época. Antes de 1995 a moeda era outra."""
    return ler_series(agregado(5457, 215, codigos, classificacao="782[0]")[0]["series"], 1000, 1995)


@por_municipio()
def ocupados(codigos):
    return ler_series(agregado(9509, 707, codigos)[0]["series"])


@por_municipio()
def nascimentos(codigos):
    """Registrados no ano, inclusive com atraso."""
    return ler_series(agregado(2609, 217, codigos, classificacao="232[0]|240[0]|2[0]")[0]["series"])


def ler_parcela(resultados, categorias):
    """Porcentagem do total que cai nas categorias pedidas."""
    valores = defaultdict(dict)
    for r in resultados:
        nome = next(iter(r["classificacoes"][0]["categoria"].values()))
        for codigo, anos in ler_series(r["series"]).items():
            for ano, v in anos.items():
                valores[codigo, ano][nome] = v
    saida = defaultdict(dict)
    for (codigo, ano), v in valores.items():
        exigir(all(c in v for c in ("Total", *categorias)), f"Censo: categorias mudaram ({codigo})")
        if v["Total"]:
            saida[codigo][ano] = round(100 * sum(v[c] for c in categorias) / v["Total"], 1)
    return dict(saida)


@por_municipio()
def agua_da_rede(codigos):
    """% dos domicílios em que a rede geral é a principal fonte de água."""
    return ler_parcela(agregado(6803, 381, codigos, 2022, "1821[all]"),
                       ["Possui ligação à rede geral e a utiliza como forma principal"])


@por_municipio()
def esgoto_na_rede(codigos):
    return ler_parcela(agregado(6805, 381, codigos, 2022, "11558[all]"),
                       ["Rede geral ou pluvial", "Fossa séptica ou fossa filtro ligada à rede"])


@por_municipio()
def lixo_coletado(codigos):
    return ler_parcela(agregado(6892, 381, codigos, 2022, "67[all]"),
                       ["Coletado no domicílio por serviço de limpeza", "Depositado em caçamba de serviço de limpeza"])


def ler_pesquisa(resposta, codigos):
    """Esta API usa o código sem o último dígito."""
    curtos = {c[:6]: c for c in codigos}
    return {curtos[r["localidade"]]: {a: n for a, v in sorted(r["res"].items()) if (n := _numero(v)) is not None}
            for r in resposta[0]["res"]}


@por_municipio(50)
def mortalidade_infantil(codigos):
    """Óbitos antes de um ano por mil nascidos vivos (Ministério da Saúde)."""
    return ler_pesquisa(_json(f'{IBGE}/v1/pesquisas/indicadores/30279/resultados/{"|".join(c[:6] for c in codigos)}'), codigos)


@por_municipio(50)
def veiculos(codigos):
    return ler_pesquisa(_json(f'{IBGE}/v1/pesquisas/22/indicadores/28120/resultados/{"|".join(c[:6] for c in codigos)}'), codigos)


# ---------- assistência social ----------

def _dezembro(codigos, campo):
    """Valor de dezembro de cada ano: misturar meses faria parecer que o número mudou."""
    curtos = {c[:6]: c for c in codigos}
    consulta = quote(f'codigo_ibge:({" OR ".join(curtos)}) AND anomes_s:*12')
    resposta = _json(f"{MDS}?q={consulta}&wt=json&rows={len(codigos) * 60}&fl=codigo_ibge,anomes_s,{campo}")["response"]
    exigir(resposta["numFound"] <= len(codigos) * 60, "MDS: resposta cortada")
    saida = defaultdict(dict)
    for d in sorted(resposta["docs"], key=lambda d: d["anomes_s"]):
        if d.get(campo) not in (None, ""):
            saida[curtos[str(d["codigo_ibge"])]][d["anomes_s"][:4]] = round(float(d[campo]))
    return dict(saida)


@por_municipio()
def bolsa_familia(codigos):
    """Famílias beneficiárias em dezembro."""
    return _dezembro(codigos, "qtd_familias_beneficiarias_bolsa_familia_i")


@por_municipio()
def cadunico(codigos):
    """Famílias cadastradas em dezembro."""
    return _dezembro(codigos, "cadun_qtd_familias_cadastradas_i")


# ---------- contas da prefeitura ----------

def ler_receita(itens):
    """Receita corrente e de capital, já sem as deduções. None se não houve declaração."""
    def liquida(prefixo):
        linhas = [i for i in itens if i["conta"].startswith(prefixo)]
        bruta = [i["valor"] for i in linhas if i["coluna"] == "Receitas Brutas Realizadas"]
        exigir(len(bruta) <= 1, f"Siconfi: conta {prefixo} repetida")
        # O sinal das deduções muda de um ano para outro na fonte.
        return sum(bruta) - sum(abs(i["valor"]) for i in linhas if i["coluna"].startswith("Deduções"))
    if not itens:
        return None
    correntes = liquida("1.0.0.0.00")
    return round(correntes + liquida("2.0.0.0.00")) if correntes > 0 else None


@por_municipio(1)
def receita(codigos, anos):
    """Receita da prefeitura, em reais da época. Uma consulta por município e ano: peça só os anos que faltam."""
    valores = {}
    for ano in anos:
        doc = _json(f"{SICONFI}?an_exercicio={ano}&no_anexo=DCA-Anexo%20I-C&id_ente={codigos[0]}")
        exigir(not doc.get("hasMore"), f"Siconfi {codigos[0]} {ano}: resposta em várias páginas")
        if (v := ler_receita(doc["items"])) is not None:
            valores[str(ano)] = v
    return {codigos[0]: valores}


def _por_ano(codigo, anos, enderecos, ler):
    """O primeiro endereço que tiver o dado vale para aquele ano."""
    valores = {}
    for ano in anos:
        for endereco in enderecos:
            doc = _json(f"{SICONFI.removesuffix('dca')}{endereco}&an_exercicio={ano}&id_ente={codigo}")
            exigir(not doc.get("hasMore"), f"Siconfi {codigo} {ano}: resposta em várias páginas")
            if (v := ler(doc["items"])) is not None:
                valores[str(ano)] = v
                break
    return {codigo: valores}


def ler_saude(itens):
    """Despesa liquidada na função Saúde, dividida pela população que o Tesouro usou no mesmo ano."""
    for i in itens:
        if i["conta"] == "10 - Saúde" and i["coluna"] == "Despesas Liquidadas" and i["populacao"]:
            return round(i["valor"] / i["populacao"], 2)


def ler_minimo_da_saude(itens):
    for i in itens:
        if i["conta"].startswith("Despesas com Ações e Serviços Públicos de Saúde") and i["coluna"].startswith("% Aplicado"):
            return i["valor"]


@por_municipio(1)
def saude(codigos, anos):
    """Gasto da prefeitura com saúde por morador, em reais da época. Inclui o dinheiro do SUS que passa por ela."""
    return _por_ano(codigos[0], anos, ["dca?no_anexo=DCA-Anexo%20I-E"], ler_saude)


@por_municipio(1)
def saude_impostos(codigos, anos):
    """Parte dos impostos aplicada em saúde no ano. A Constituição exige 15% dos municípios."""
    # Cidade com menos de 50 mil moradores pode entregar a versão simplificada do relatório.
    return _por_ano(codigos[0], anos, [f"rreo?nr_periodo=6&co_tipo_demonstrativo={tipo}&no_anexo=RREO-Anexo%2014" for tipo in ("RREO", "RREO%20Simplificado")],
                    ler_minimo_da_saude)


# ---------- IDEB ----------

XLSX = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"


def _linhas_xlsx(arquivo):
    with zipfile.ZipFile(arquivo) as z:
        with z.open("xl/sharedStrings.xml") as f:
            textos = ["".join(t.text or "" for t in si.iter(f"{XLSX}t")) for si in ET.parse(f).getroot()]
        with z.open("xl/worksheets/sheet1.xml") as f:
            for _, linha in ET.iterparse(f):
                if linha.tag != f"{XLSX}row":
                    continue
                yield {re.sub(r"\d", "", c.get("r")): textos[int(v.text)] if c.get("t") == "s" else v.text
                       for c in linha if (v := c.find(f"{XLSX}v")) is not None}
                linha.clear()


def ler_ideb(linhas, codigos, rede):
    colunas, notas = None, {}
    for linha in linhas:
        if colunas is None:
            if "CO_MUNICIPIO" in linha.values():
                colunas = {nome: letra for letra, nome in linha.items()}
            continue
        codigo = linha.get(colunas["CO_MUNICIPIO"])
        if codigo in codigos and linha.get(colunas["REDE"]) == rede:
            anos = {m[1]: linha.get(letra, "").replace(",", ".") for nome, letra in colunas.items()
                    if (m := re.fullmatch(r"VL_OBSERVADO_(\d{4})", nome))}
            notas[codigo] = {a: round(float(v), 1) for a, v in sorted(anos.items()) if re.fullmatch(r"\d+(\.\d+)?", v)}
    exigir(colunas, "IDEB: a planilha mudou de formato")
    return notas


@por_municipio(10_000)
def ideb(codigos, etapa="anos_iniciais", rede="Pública"):
    """Nota de 0 a 10. Baixa a planilha nacional (uns 20 MB) da edição mais nova."""
    ano = date.today().year
    for edicao in range(ano if ano % 2 else ano - 1, 2018, -2):
        try:
            conteudo = baixar(f"{INEP_IDEB}/divulgacao_{etapa}_municipios_{edicao}.zip")
            break
        except urllib.error.HTTPError as erro:
            if erro.code != 404:
                raise
    else:
        raise ErroDados("IDEB: nenhuma edição encontrada")
    with zipfile.ZipFile(io.BytesIO(conteudo)) as z:
        planilha = next(n for n in z.namelist() if n.endswith(".xlsx"))
        return ler_ideb(_linhas_xlsx(io.BytesIO(z.read(planilha))), set(codigos), rede)


# ---------- catálogo ----------

Indicador = namedtuple("Indicador", "nome unidade fonte url coletar")
_SIDRA = "https://sidra.ibge.gov.br/tabela/"
INDICADORES = {
    "populacao": Indicador("População estimada", "pessoas", "IBGE, Estimativas da População", _SIDRA + "6579", populacao),
    "nascimentos": Indicador("Nascimentos registrados", "bebês", "IBGE, Registro Civil", _SIDRA + "2609", nascimentos),
    "mortalidade_infantil": Indicador("Mortalidade infantil", "por mil nascidos", "Ministério da Saúde, pelo IBGE Cidades",
                                      "https://cidades.ibge.gov.br/", mortalidade_infantil),
    "ideb": Indicador("IDEB dos anos iniciais, rede pública", "nota de 0 a 10", "INEP",
                      "https://www.gov.br/inep/pt-br/areas-de-atuacao/pesquisas-estatisticas-e-indicadores/ideb", ideb),
    "pib": Indicador("PIB", "reais", "IBGE, PIB dos Municípios", _SIDRA + "5938", pib),
    "lavouras": Indicador("Valor das lavouras", "reais", "IBGE, Produção Agrícola Municipal", _SIDRA + "5457", lavouras),
    "ocupados": Indicador("Pessoas ocupadas em empresas e órgãos", "pessoas", "IBGE, Cadastro Central de Empresas",
                          _SIDRA + "9509", ocupados),
    "receita": Indicador("Receita da prefeitura", "reais", "Tesouro Nacional, Siconfi", "https://siconfi.tesouro.gov.br/", receita),
    "saude": Indicador("Gasto da prefeitura com saúde", "reais por morador", "Tesouro Nacional, Siconfi", "https://siconfi.tesouro.gov.br/", saude),
    "saude_impostos": Indicador("Impostos aplicados em saúde (mínimo de 15%)", "%", "Tesouro Nacional, Siconfi", "https://siconfi.tesouro.gov.br/", saude_impostos),
    "bolsa_familia": Indicador("Famílias no Bolsa Família (dezembro)", "famílias", "Ministério do Desenvolvimento Social",
                               "https://aplicacoes.mds.gov.br/sagi/portal/", bolsa_familia),
    "cadunico": Indicador("Famílias no CadÚnico (dezembro)", "famílias", "Ministério do Desenvolvimento Social",
                          "https://aplicacoes.mds.gov.br/sagi/portal/", cadunico),
    "agua": Indicador("Casas com água da rede", "%", "IBGE, Censo 2022", _SIDRA + "6803", agua_da_rede),
    "esgoto": Indicador("Casas com esgoto na rede", "%", "IBGE, Censo 2022", _SIDRA + "6805", esgoto_na_rede),
    "lixo": Indicador("Casas com lixo coletado", "%", "IBGE, Censo 2022", _SIDRA + "6892", lixo_coletado),
    "veiculos": Indicador("Veículos registrados", "veículos", "Senatran, pelo IBGE Cidades", "https://cidades.ibge.gov.br/", veiculos),
}


def malha(uf):
    """Contorno simplificado de cada município do estado: {código: [anel, ...]}, em longitude e latitude."""
    estado = next(iter(municipios(uf)))[:2]
    doc = _json(f"{IBGE}/v3/malhas/estados/{estado}?intrarregiao=municipio&qualidade=minima&formato=application/vnd.geo%2Bjson")
    formas = {}
    for f in doc["features"]:
        g = f["geometry"]
        poligonos = [g["coordinates"]] if g["type"] == "Polygon" else g["coordinates"]
        formas[f["properties"]["codarea"]] = [anel for poligono in poligonos for anel in poligono]
    return formas

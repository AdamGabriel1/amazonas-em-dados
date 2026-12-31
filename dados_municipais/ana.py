"""Nível dos rios, da rede hidrometeorológica da ANA. Cotas em centímetros, cada régua com o seu próprio zero."""
import statistics
import xml.etree.ElementTree as ET
from collections import defaultdict
from datetime import date

from urllib.parse import quote

from . import baixar

ANA = "https://telemetriaws1.ana.gov.br/ServiceANA.asmx"
MINUSCULAS = {"De", "Da", "Do", "Das", "Dos", "E", "Ou", "Com"}


def _xml(url):
    return ET.fromstring(baixar(url, 6))


def nome_proprio(texto):
    palavras = " ".join(texto.split()).title().split(" ")
    return " ".join(p.lower() if i and p in MINUSCULAS else "UHE" if p == "Uhe" else p for i, p in enumerate(palavras))


def ler_estacoes(inventario, telemetricas):
    """Estações de rio do inventário que têm sensor transmitindo."""
    ativas = {t.findtext("CodEstacao"): t.findtext("Municipio-UF") for t in telemetricas.iter("Table")
              if t.findtext("StatusEstacao") == "Ativo"}
    saida = {}
    for t in inventario.iter("Table"):
        codigo = t.findtext("Codigo")
        if codigo in ativas and t.findtext("Operando") == "1":
            saida[codigo] = {
                "nome": nome_proprio(t.findtext("Nome")), "municipio": nome_proprio(ativas[codigo].rsplit("-", 1)[0]),
                "rio": nome_proprio(t.findtext("RioNome") or "").removeprefix("Rio "),
                "lat": float(t.findtext("Latitude")), "lon": float(t.findtext("Longitude")),
            }
    return saida


def estacoes(estado):
    """{código: dados} das estações de rio com telemetria de um estado, pelo nome por extenso ("Amazonas")."""
    inventario = _xml(f"{ANA}/HidroInventario?codEstDE=&codEstATE=&tpEst=1&nmEst=&nmRio=&codSubBacia=&codBacia=&nmMunicipio="
                      f"&nmEstado={quote(estado.upper())}&sgResp=&sgOper=&telemetrica=")
    return ler_estacoes(inventario, _xml(f"{ANA}/ListaEstacoesTelemetricas?statusEstacoes=0&origem="))


def ler_regua(raiz):
    """{dia: cota}. Prefere o dado consistido e a média diária pronta."""
    meses = defaultdict(list)
    for x in raiz.iter("SerieHistorica"):
        prioridade = (int(x.findtext("NivelConsistencia")), x.findtext("MediaDiaria") == "1")
        meses[x.findtext("DataHora")[:7]].append((prioridade, x))
    dias = {}
    for mes, linhas in meses.items():
        melhor = max(p for p, _ in linhas)
        for d in range(1, 32):
            # Sem média pronta, há uma linha para cada leitura do dia (7h e 17h).
            valores = [float(v) for p, x in linhas if p == melhor and (v := x.findtext(f"Cota{d:02}"))]
            if valores:
                try:
                    dias[date.fromisoformat(f"{mes}-{d:02}")] = sum(valores) / len(valores)
                except ValueError:
                    pass  # a fonte às vezes traz leitura em 31 de junho: não há dia onde guardar
    return dias


def ler_sensor(raiz):
    """Mediana de cada dia: resiste a leituras isoladas com defeito."""
    dias = defaultdict(list)
    for x in raiz.iter("DadosHidrometereologicos"):
        nivel, hora = x.findtext("Nivel"), x.findtext("DataHora")
        if nivel and hora:
            dias[date.fromisoformat(hora.strip()[:10])].append(float(nivel))
    return {d: statistics.median(v) for d, v in dias.items()}


def regua(codigo, desde=1970):
    return ler_regua(_xml(f"{ANA}/HidroSerieHistorica?codEstacao={codigo}&dataInicio=01/01/{desde}&dataFim="
                          "&tipoDados=1&nivelConsistencia="))


def sensor(codigo, inicio, fim=None):
    fim = fim or date.today()
    return ler_sensor(_xml(f"{ANA}/DadosHidrometeorologicos?codEstacao={codigo}&dataInicio={inicio:%d/%m/%Y}&dataFim={fim:%d/%m/%Y}"))

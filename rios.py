"""Coleta o nível dos rios do Amazonas e grava site/dados/rios.json (resumo) e site/dados/rios/<estação>.json.

  python rios.py            a história de cada régua é relida uma vez por mês; nos outros dias, só o sensor
  python rios.py 16350002   só as estações pedidas

A ANA recusa muitos pedidos juntos: são dois por vez. A primeira coleta leva alguns minutos.
"""
import json
import statistics
import sys
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path

from dados_municipais import ErroDados, ana, exigir

DESTINO = Path(__file__).parent / "site" / "dados"
ESTADO = "Amazonas"
ANOS_MINIMOS = 15  # por dia do ano, para "normal" ter sentido
RECENTES = 400  # dias guardados para o gráfico
RELER_REGUA = 30  # dias
COBERTURA = 330  # dias medidos numa janela de 365 para saber quando foi o pico
PARADA = 365  # dias sem leitura para a estação sair da lista
ASSIMETRIA = 2.5  # acima disso o histórico mistura réguas com zeros diferentes (as boas ficam até 1,9)


def faixa_historica(dias, ano):
    """[mínimo, mediana, máximo] de cada um dos 365 dias, só com anos anteriores a `ano`."""
    por_dia = defaultdict(list)
    for d, v in dias.items():
        if d.year < ano and (d.month, d.day) != (2, 29):
            por_dia[d.month, d.day].append(v)
    if len(por_dia) < 365 or min(map(len, por_dia.values())) < ANOS_MINIMOS:
        return None
    return [[round(min(v)), round(statistics.median(v)), round(max(v))] for _, v in sorted(por_dia.items())]


def historico_coerente(faixa):
    """Quando a régua é trocada sem ajuste, os níveis novos ficam metros acima e o "normal" deixa de valer."""
    acima = statistics.mean(c - b for _, b, c in faixa)
    abaixo = statistics.mean(b - a for a, b, _ in faixa)
    return max(acima, abaixo) <= ASSIMETRIA * max(min(acima, abaixo), 50)


def epoca(dias, faixa, ano, qual):
    """Quando o rio chega ao ponto mais alto (max) ou mais baixo (min) do ano, nos anos bem medidos antes de `ano`.

    A janela de cada ano é centrada na época normal, para um pico na virada do ano não ser cortado em dois.
    Devolve as datas (mês-dia) em que 1, 5 e 9 de cada 10 anos já tinham chegado lá, e o nível do meio.
    """
    medianas = [f[1] for f in faixa]
    centro = date(2001, 1, 1) + timedelta(medianas.index(qual(medianas)))
    desvios, niveis = [], []
    for a in range(min(dias).year, ano):
        meio = date(a, centro.month, centro.day)
        janela = {d: dias[d] for i in range(-182, 183) if (d := meio + timedelta(i)) in dias}
        if len(janela) >= COBERTURA and max(janela).year <= ano:
            dia = qual(janela, key=janela.get)
            desvios.append((dia - meio).days)
            niveis.append(janela[dia])
    if len(desvios) < 10:
        return None
    dez = statistics.quantiles(desvios, n=10, method="inclusive")
    cedo, comum, tarde = ((centro + timedelta(round(q))).strftime("%m-%d") for q in (dez[0], dez[4], dez[8]))
    return {"anos": len(desvios), "cedo": cedo, "comum": comum, "tarde": tarde, "cm": round(statistics.median(niveis))}


def sem_picos(dias):
    """Tira o dia que foge mais de 2 m dos dois vizinhos quando eles concordam: rio não sobe e volta assim."""
    ordem = sorted(dias)
    ruins = {b for a, b, c in zip(ordem, ordem[1:], ordem[2:])
             if (c - a).days <= 4 and abs(dias[a] - dias[c]) < 100 and min(abs(dias[b] - dias[a]), abs(dias[b] - dias[c])) > 200}
    return {d: v for d, v in dias.items() if d not in ruins}


def sensor_confiavel(regua, sensor):
    """Só aceita o sensor se ele bater com a régua nos dias em comum: os zeros podem ser diferentes."""
    juntos = [abs(sensor[d] - regua[d]) for d in sensor if d in regua]
    if len(juntos) >= 5:
        if statistics.median(juntos) > 10:
            return {}
    else:
        # Sem dias em comum, só serve se um continuar o outro: sensor começando logo depois da régua, no mesmo nível.
        ultimo = max(regua)
        seguinte = min((d for d in sensor if d > ultimo), default=None)
        if not seguinte or (seguinte - ultimo).days > 3 or abs(sensor[seguinte] - regua[ultimo]) > 30:
            return {}
    # Três metros além do que já se mediu é defeito, não cheia.
    menor, maior = min(regua.values()) - 300, max(regua.values()) + 300
    return sem_picos({d: v for d, v in sensor.items() if menor <= v <= maior})


def montar(codigo, dados, regua, sensor, hoje):
    exigir(regua, "sem leituras da régua")
    aceito = sensor_confiavel(regua, sensor)
    dias = {**aceito, **regua}
    ultimo = max(dias)
    exigir(ultimo <= hoje, "leitura com data no futuro")
    faixa = faixa_historica(dias, ultimo.year)
    exigir(faixa, f"menos de {ANOS_MINIMOS} anos de medição para comparar")
    exigir(historico_coerente(faixa), "o histórico mistura medições incompatíveis, como as de uma régua trocada")
    marca = lambda f: (lambda d: {"data": d.isoformat(), "cm": round(dias[d])})(f(dias, key=dias.get))
    return {"codigo": codigo, **dados, "inicio": min(dias).year, "maior": marca(max), "menor": marca(min), "sensor": bool(aceito),
            "regua_em": hoje.isoformat(), "faixa": faixa,
            "cheia": epoca(dias, faixa, ultimo.year, max), "seca": epoca(dias, faixa, ultimo.year, min),
            "recente": [[d.isoformat(), round(dias[d])] for d in sorted(dias) if d > ultimo - timedelta(RECENTES)]}


def atualizar(doc, sensor):
    """Acrescenta as leituras novas do sensor sem reler a história."""
    limites = doc["menor"]["cm"] - 300, doc["maior"]["cm"] + 300
    novas = {d: round(v) for d, v in sensor.items() if limites[0] <= v <= limites[1]}
    dias = {d.isoformat(): v for d, v in sem_picos({**{date.fromisoformat(d): v for d, v in doc["recente"]}, **novas}).items()}
    ultimo = date.fromisoformat(max(dias))
    recente = [[d, dias[d]] for d in sorted(dias) if d > (ultimo - timedelta(RECENTES)).isoformat()]
    novos = {nome: f(({"data": d, "cm": v} for d, v in [*recente, (doc[nome]["data"], doc[nome]["cm"])]), key=lambda m: m["cm"])
             for nome, f in (("maior", max), ("menor", min))}
    return {**doc, **novos, "recente": recente}


def exigir_recente(doc, hoje):
    ultimo = date.fromisoformat(doc["recente"][-1][0])
    exigir((hoje - ultimo).days <= PARADA, f"última leitura em {ultimo:%d/%m/%Y}")


def coletar(codigo, dados, hoje):
    arquivo = DESTINO / "rios" / f"{codigo}.json"
    antigo = json.loads(arquivo.read_text("utf-8")) if arquivo.exists() else None
    if antigo and "cheia" in antigo and hoje - date.fromisoformat(antigo["regua_em"]) < timedelta(RELER_REGUA) \
            and antigo["regua_em"][:4] == str(hoje.year):
        novo = ana.sensor(codigo, hoje - timedelta(15)) if antigo["sensor"] else {}
        doc = atualizar(antigo, novo)
    else:
        regua = ana.regua(codigo)
        exigir(regua, "sem leituras da régua")
        # O sensor precisa de dias em comum com a régua, que chega com meses de atraso.
        inicio = max(max(regua) - timedelta(200), hoje - timedelta(RECENTES))
        doc = montar(codigo, dados, regua, ana.sensor(codigo, inicio), hoje)
    exigir_recente(doc, hoje)
    arquivo.write_text(json.dumps(doc, ensure_ascii=False, separators=(",", ":")) + "\n", "utf-8")
    return doc


def resumo(doc):
    dia, cm = doc["recente"][-1]
    d = date.fromisoformat(dia)
    minimo, mediana, maximo = doc["faixa"][date(2001, d.month, 28 if (d.month, d.day) == (2, 29) else d.day).timetuple().tm_yday - 1]
    return {k: doc[k] for k in ("codigo", "nome", "municipio", "rio", "lat", "lon", "inicio")} | {
        "cheia": doc["cheia"], "seca": doc["seca"], "dia": dia, "cm": cm, "minimo": minimo, "mediana": mediana, "maximo": maximo}


def main(pedidas):
    hoje = date.today()
    (DESTINO / "rios").mkdir(parents=True, exist_ok=True)
    todas = ana.estacoes(ESTADO)
    exigir(len(todas) > 30, f"só {len(todas)} estações: a lista da ANA mudou")
    exigir(set(pedidas) <= set(todas), "estação desconhecida ou sem sensor ativo")
    ausencias, falhas = [], []

    def tentar(codigo):
        try:
            coletar(codigo, todas[codigo], hoje)
        except ErroDados as erro:
            (DESTINO / "rios" / f"{codigo}.json").unlink(missing_ok=True)
            ausencias.append({"codigo": codigo, "nome": todas[codigo]["nome"], "municipio": todas[codigo]["municipio"], "motivo": str(erro)})
        except Exception as erro:  # uma estação fora do ar não derruba as outras
            falhas.append(codigo)
            print(f"ERRO {codigo}: {type(erro).__name__}: {erro}", file=sys.stderr, flush=True)
        else:
            print(codigo, todas[codigo]["nome"], flush=True)

    with ThreadPoolExecutor(2) as fila:
        list(fila.map(tentar, pedidas or todas))
    prontas = [json.loads(a.read_text("utf-8")) for a in sorted((DESTINO / "rios").glob("*.json"))]
    exigir(prontas, "nenhuma estação coletada")
    if not pedidas:
        (DESTINO / "rios.json").write_text(json.dumps({
            "fonte": "ANA, Rede Hidrometeorológica Nacional", "url": "https://www.snirh.gov.br/hidroweb/",
            "coletado_em": hoje.isoformat(), "estacoes": [resumo(d) for d in prontas],
            "ausencias": sorted(ausencias, key=lambda a: a["codigo"])}, ensure_ascii=False, separators=(",", ":")) + "\n", "utf-8")
    print(f"{len(prontas)} estações, {len(ausencias)} sem história suficiente")
    exigir(not falhas, f"falharam e ficaram com o dado anterior: {', '.join(falhas)}")


if __name__ == "__main__":
    try:
        main(sys.argv[1:])
    except (ErroDados, OSError) as erro:
        sys.exit(f"ERRO: {erro}")

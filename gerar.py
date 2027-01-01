"""Gera site/dados/<UF>.json com os indicadores de todos os municípios de um estado, e malha-<UF>.json com o mapa.

  python gerar.py              Amazonas
  python gerar.py PA           outro estado; o painel abre em ?uf=PA
  python gerar.py AM pib ideb  só alguns indicadores

A fonte que falhar mantém o que já estava no arquivo, e o script termina com erro dizendo qual foi.
"""
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

from dados_municipais import INDICADORES, ErroDados, exigir, malha, municipios

DESTINO = Path(__file__).parent / "site" / "dados"
POR_ANO = ("receita", "saude", "saude_impostos")  # o Siconfi responde um município e um ano por vez, em uns 2 segundos
ANOS_SICONFI = 5


def completar_anos(consulta, cidades, antigos, hoje):
    """Só pede os anos que ainda não temos: declaração publicada raramente muda."""
    anos = range(hoje.year - ANOS_SICONFI, hoje.year)

    def uma(codigo):
        tem = antigos.get(codigo, {})
        faltam = [a for a in anos if str(a) not in tem]
        novos = consulta(codigo, faltam)[codigo] if faltam else {}
        return codigo, dict(sorted({**tem, **novos}.items()))
    with ThreadPoolExecutor(3) as fila:
        return dict(fila.map(uma, cidades))


def validar(nome, valores, cidades):
    exigir(set(valores) == set(cidades), f"{nome}: municípios inesperados")
    com_dado = sum(bool(v) for v in valores.values())
    exigir(com_dado >= 0.8 * len(cidades), f"{nome}: só {com_dado} de {len(cidades)} municípios com dado")
    numeros = [v for anos in valores.values() for v in anos.values()]
    teto = {"%": 100, "nota de 0 a 10": 10, "por mil nascidos": 1000}.get(INDICADORES[nome].unidade, 1e13)
    # O PIB e a receita nunca são negativos; os demais são contagens e porcentagens.
    exigir(all(0 <= v <= teto for v in numeros), f"{nome}: valor fora do esperado")


def main(argumentos):
    uf = (argumentos[0] if argumentos else "AM").upper()
    pedidos = argumentos[1:] or list(INDICADORES)
    exigir(set(pedidos) <= set(INDICADORES), f"indicadores: {', '.join(INDICADORES)}")
    hoje, arquivo = date.today(), DESTINO / f"{uf}.json"
    antigo = json.loads(arquivo.read_text("utf-8"))["indicadores"] if arquivo.exists() else {}
    cidades = municipios(uf)

    def coletar(nome):
        i = INDICADORES[nome]
        try:
            valores = (completar_anos(i.coletar, cidades, antigo.get(nome, {}).get("valores", {}), hoje) if nome in POR_ANO
                       else i.coletar(cidades))
            validar(nome, valores, cidades)
        except Exception as erro:  # uma fonte fora do ar não derruba as outras
            print(f"ERRO em {nome}: {type(erro).__name__}: {erro}", file=sys.stderr, flush=True)
            return nome, None
        print(f"{nome}: {sum(map(bool, valores.values()))} municípios", flush=True)
        return nome, {"nome": i.nome, "unidade": i.unidade, "fonte": i.fonte, "url": i.url, "coletado_em": hoje.isoformat(),
                      "valores": valores}

    with ThreadPoolExecutor(4) as fila:
        novos = dict(fila.map(coletar, pedidos))
    prontos = {n: novos.get(n) or antigo.get(n) for n in INDICADORES}
    exigir(any(prontos.values()), "nenhum indicador coletado")
    DESTINO.mkdir(parents=True, exist_ok=True)
    arquivo.write_text(json.dumps({"uf": uf, "municipios": cidades, "indicadores": {n: d for n, d in prontos.items() if d}},
                                  ensure_ascii=False, separators=(",", ":")) + "\n", "utf-8")
    mapa = DESTINO / f"malha-{uf}.json"
    if not mapa.exists():  # os limites quase nunca mudam: para atualizar, apague o arquivo
        formas = malha(uf)
        exigir(set(formas) == set(cidades), "malha: municípios diferentes dos do painel")
        mapa.write_text(json.dumps(formas, separators=(",", ":")) + "\n", "utf-8")
    falhas = [n for n in pedidos if not novos[n]]
    exigir(not falhas, f"falharam e ficaram com o dado anterior: {', '.join(falhas)}")


if __name__ == "__main__":
    try:
        main(sys.argv[1:])
    except (ErroDados, OSError) as erro:
        sys.exit(f"ERRO: {erro}")

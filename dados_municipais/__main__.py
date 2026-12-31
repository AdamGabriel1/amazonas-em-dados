"""python -m dados_municipais 1302900 [indicador ...]: imprime os dados em JSON."""
import json
import sys
from datetime import date

from . import INDICADORES, ErroDados, exigir

try:
    exigir(len(sys.argv) > 1, f"uso: python -m dados_municipais CÓDIGO [{' '.join(INDICADORES)}]")
    codigo, *pedidos = sys.argv[1:]
    exigir(set(pedidos) <= set(INDICADORES), f"indicadores: {', '.join(INDICADORES)}")
    saida = {}
    for nome in pedidos or [n for n in INDICADORES if n != "ideb"]:  # o IDEB baixa 20 MB: só quando pedido
        extra = [range(date.today().year - 3, date.today().year)] if nome == "receita" else []
        saida[nome] = INDICADORES[nome].coletar(codigo, *extra)[codigo]
    print(json.dumps(saida, ensure_ascii=False, indent=1))
except (ErroDados, OSError) as erro:
    sys.exit(f"ERRO: {erro}")

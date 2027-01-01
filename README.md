# Amazonas em Dados

Seis coisas que se apoiam uma na outra, nascidas do [Maués em Dados](https://github.com/AdamGabriel1/maues-em-dados):

1. **Cidades** (`site/index.html`): 16 indicadores dos 62 municípios do Amazonas, com a posição de cada cidade no estado. Funciona para qualquer estado.
2. **Comparar** (`site/comparar.html`): duas cidades lado a lado, com a diferença em uma frase e imagem pronta para redes sociais.
3. **Saúde** (`site/saude.html`): quanto cada prefeitura gasta com saúde por morador, ao lado das cidades de população mais parecida, e o mínimo de 15% dos impostos.
4. **Mapa** (`site/mapa.html`): os municípios coloridos por indicador, com as estações de rio por cima. Contagens e reais aparecem por morador.
5. **Rios** (`site/rios.html`): o nível das estações da ANA no Amazonas comparado com a história de cada uma, e quando a cheia e a seca costumam chegar.
6. **`dados_municipais`**: a biblioteca Python que busca tudo isso, sem dependências e sem chave.

Projeto independente, sem vínculo com governos.

## Como rodar

Requer Python 3.11 ou mais novo. O Node só é usado nos testes.

```sh
python -m http.server -d site 8000     # abra http://localhost:8000
python -m unittest discover tests
node --test "tests/*.test.js"
```

## Como atualizar

```sh
python gerar.py              # Amazonas
python gerar.py PA           # outro estado: abra com ?uf=PA
python gerar.py AM pib ideb  # só alguns indicadores
python rios.py               # nível dos rios
```

A primeira execução demora: o Tesouro responde um município e um ano por vez, e a ANA recusa muitos pedidos juntos. Depois, só o que falta é buscado. A fonte que falhar mantém o dado anterior, e o script termina com erro dizendo qual foi.

## A biblioteca

```python
from dados_municipais import municipios, pib, populacao

populacao(1302900)["1302900"]     # {"2001": ..., "2025": ...}
pib(municipios("AM"))             # todos os do estado, em lotes
```

```sh
pip install .
python -m dados_municipais 1302900 populacao pib
```

Toda função recebe um código do IBGE de 7 dígitos, ou vários, e devolve `{código: {ano: valor}}`. Ano sem dado na fonte fica de fora. Os rios estão em `dados_municipais.ana`.

## Publicação

No GitHub, escolha **GitHub Actions** em **Settings > Pages** e envie para a `main`. O workflow testa e publica; todo dia atualiza os rios e, no dia 6 de cada mês, as cidades.

## Limitações

- O nível dos rios não é alerta de cheia ou seca, e não se comparam réguas de lugares diferentes.
- Só entram estações com sensor ativo, leitura no último ano e pelo menos 15 anos de medição. A página lista as que ficaram de fora e o motivo. **Manaus é uma delas**: na ANA, a régua histórica do porto para em 2014.
- O sensor só é usado quando bate com a régua nos dias em comum ou, se não houver nenhum, quando continua a régua no mesmo nível.
- Estações cujo histórico mistura réguas com zeros diferentes são descartadas por uma regra de assimetria (`ASSIMETRIA` em `rios.py`).
- Posição alta não quer dizer melhor: cidades maiores têm números maiores.
- Os limites do mapa são os simplificados do IBGE e servem para localizar, não para medir. Para atualizá-los, apague `site/dados/malha-AM.json` e rode `gerar.py`.
- Valores em reais não são corrigidos pela inflação. A receita cobre só os últimos cinco anos declarados.
- Não estão aqui, e estão no Maués em Dados: escolas uma a uma, queimadas, emprego mensal, eleições, energia, homicídios e telefones.

## Licença

Código MIT. Os dados pertencem a cada fonte, citada em cada cartão.

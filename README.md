# Comitê Financeiro — pipeline de DRE, fluxo de caixa e meios de pagamento

Eu sou a única responsável pela área de dados de uma rede varejista com várias
unidades, e o fechamento mensal para o comitê financeiro era um trabalho de
juntar peças: DRE por unidade, extrato bancário classificado, fechamento por
meio de pagamento e a comparação entre realizado e orçado, tudo vindo de
fontes e planilhas diferentes. Este projeto é a automação que eu construí
para esse processo: coletar, classificar, consolidar e entregar um payload
único para o portal interno onde o comitê acompanha os números.

Esta versão pública reproduz as regras de cálculo e a arquitetura do
pipeline com **dados 100% sintéticos**. Nenhum valor, unidade, conta ou
credencial real aparece aqui — os nomes e números da simulação são fictícios
e servem apenas para demonstrar o comportamento do código.

## O problema

- A DRE de cada unidade chega em planilha, com contas identificadas por
  código e valores exportados sem uma convenção de sinal consistente:
  deduções, custos e despesas às vezes vêm positivos, às vezes negativos.
- O extrato bancário precisa ser classificado lançamento a lançamento para
  virar fluxo de caixa (DFC) por pilar e categoria, sem contar
  transferências entre contas próprias como entrada ou saída.
- O fechamento por meio de pagamento entrega o consolidado e o recorte de
  venda direta; o recorte das lojas físicas precisa ser derivado e conferido.
- A planilha de acompanhamento, com fórmulas e gráficos, precisa ser
  atualizada sem quebrar a estrutura — e sem depender da posição fixa das
  linhas, que muda quando o layout muda.

## A solução

Eu organizei o pipeline em módulos pequenos, um por responsabilidade:

| Módulo | O que faz |
| --- | --- |
| `dre.py` | Mapeia contas pelo código, normaliza o sinal por grupo e calcula receita líquida, margens de contribuição, EBITDA, lucro e a variação realizado × orçado. |
| `dfc.py` | Classifica lançamentos do extrato por regras de palavras-chave em pilares (operacional, investimento, financiamento) e categorias; o que não casa com nenhuma regra fica visível como não classificado. |
| `meios_pagamento.py` | Deriva o recorte das lojas por diferença (consolidado − venda direta), meio a meio, e trata diferença negativa como inconsistência da fonte, não como zero. |
| `planilha.py` | Atualiza a planilha de acompanhamento casando linhas pelo código da conta, escrevendo só os valores e reportando contas sem linha correspondente. |
| `etl.py` | Monta o payload JSON do comitê com checksum e só envia se houver destino configurado por variável de ambiente; sem destino, roda em dry-run. |
| `config.py` | Configuração externa em JSON e segredos exclusivamente por variável de ambiente. |

No processo real, a coleta das fontes é feita com automação de navegador e
leitura de planilhas, e o payload alimenta um portal interno. Essa parte de
coleta não está nesta versão: aqui eu isolei as regras de cálculo, que são o
coração do projeto, para poder demonstrá-las e testá-las sem nenhum dado
real.

## Arquitetura

```text
fontes (coleta fora desta versão)
        │
        ▼
┌──────────────┐   ┌──────────────┐   ┌────────────────────┐
│     DRE      │   │  DFC/extrato │   │ meios de pagamento │
│ código+sinal │   │ classificação│   │  derivação lojas   │
└──────┬───────┘   └──────┬───────┘   └─────────┬──────────┘
       └──────────────────┼─────────────────────┘
                          ▼
                 payload JSON + checksum
                          │
              dry-run ou envio ao portal
              (só com variáveis de ambiente)
```

Decisões que eu mantive do processo real:

- **Código da conta como chave**, nunca a posição da linha. Layout muda;
  código, não.
- **Sinal normalizado por grupo**, de forma idempotente: aplicar duas vezes
  não inverte o valor de volta.
- **Nada some em silêncio**: lançamento não classificado, conta sem linha na
  planilha e diferença negativa em meios de pagamento aparecem no resultado
  ou viram erro explícito.
- **Segredo só no ambiente**: usuário, senha, URL de sincronização e chave
  de API nunca vivem no código nem em arquivo versionado.

## Como rodar a simulação

Requer Python 3.11+ e nenhuma dependência externa:

```bash
python3 rodar_simulacao.py --config config.example.json
```

Isso lê `examples/dados_sinteticos.json` (três unidades fictícias, um mês
fictício) e gera:

- `exemplos_saida/resumo_sintetico.json` — DRE por unidade e consolidada,
  DFC, meios de pagamento e o checksum do payload;
- `exemplos_saida/resumo_sintetico.md` — o mesmo resumo em tabela legível.

Os testes das regras de cálculo rodam com a biblioteca padrão:

```bash
python3 -m unittest discover -s tests -v
```

## Limitações

- A coleta real (automação de navegador sobre sistemas internos e leitura
  de planilhas com macros) ficou fora desta versão, porque depende de
  credenciais, caminhos e telas internas. O que está aqui é a camada de
  regras, que é onde os erros de cálculo realmente acontecem.
- A classificação do extrato é por palavras-chave: funciona bem para
  descrições padronizadas, mas exige manutenção das regras quando surgem
  descrições novas — por isso o não classificado é reportado, e não
  descartado.
- O plano de contas da simulação é simplificado em relação ao real; a
  estrutura de grupos (receita, deduções, custo, despesas, pessoal, fixas)
  é a mesma ideia, com menos níveis.

## Privacidade

Dados financeiros reais são sensíveis por natureza. Por isso esta versão foi
reescrita a partir das regras, e não copiada do código operacional: unidades,
contas, valores, caminhos e endereços são fictícios; o `.gitignore` bloqueia
planilhas, documentos, `.env` e pastas de dados; e os segredos só podem vir
de variáveis de ambiente (veja `.env.example`).

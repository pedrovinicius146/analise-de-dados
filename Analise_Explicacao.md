# Explicação do Script `Analise.py`

Este documento descreve as funcionalidades do arquivo `Analise.py` em cada etapa do processo de análise de cobrança.

## 1. Objetivo do Script

O script realiza uma análise de cobrança a partir de duas fontes:
- `cobranca_assessorias.csv`: dados das carteiras de cobrança e desempenho das assessorias.
- `fluxo_pagamentos.xlsx`: dados de pagamentos realizados pelos contratos.

O resultado inclui métricas de eficiência, indicadores financeiros, gráficos de apoio e uma planilha Excel de relatório.

## 2. Importações e Configurações Iniciais

O script importa:
- `pandas` para manipulação de dados.
- `matplotlib` e `seaborn` para visualização.
- `openpyxl` para exportar resultados para Excel.
- `numpy` para operações numéricas.
- `datetime` para manipulação de datas.

Também ajusta opções visuais do `pandas` e configura estilo padrão dos gráficos.

## 3. Leitura de Dados

O bloco de leitura carrega:
- `cobranca_assessorias.csv` sempre, usando `pd.read_csv`.
- `fluxo_pagamentos.xlsx` com `pd.read_excel` quando disponível.

Se o arquivo de pagamentos não existir, o script segue a análise apenas com a base de cobrança.

## 4. Limpeza e Tratamento

O script faz:
- remoção de espaços extras em colunas textuais.
- normalização de nomes de assessorias para evitar duplicidade por diferença de maiúsculas/minúsculas.
- conversão de datas em `datetime`.
- conversão de valores monetários para `float`.
- preenchimento de valores faltantes de score de risco pela mediana.
- remoção de duplicatas.

## 5. Criação de Features

Quando há base de pagamentos, são geradas colunas adicionais:
- `Dias_Para_Pagar`: diferença entre pagamento e vencimento.
- `Status_Pagamento`: `Em Dia` ou `Atrasado`.
- `Valor_Excedente`: valor pago menos parcela.

Além disso, é criada a coluna `Faixa_Risco` na base de cobrança, classificando o score em `Baixo`, `Médio` ou `Alto`.

## 6. União das Bases

As bases são combinadas com um merge à esquerda por `ID_Contrato`:
- quando há pagamentos, os dados são combinados com os dados de cobrança.
- quando não há pagamentos, utiliza-se apenas a base de cobrança.

Também há conversão de colunas categóricas para o tipo `category` para melhorar performance.

## 7. Análise de Eficiência das Assessorias

O script calcula uma matriz de performance agregando por `Nome_Assessoria`:
- total de contratos.
- acordos firmados.
- valores enviados.
- dias médios de atraso.
- score de risco médio.
- valor recuperado (quando disponível).

A partir disso, calcula-se:
- taxa de sucesso.
- taxa de insucesso.
- taxa de recuperação.
- ticket médio.

Também gera um gráfico comparativo com taxa de sucesso e uma tabela de métricas.

## 8. Análise Exploratória e KPIs Gerais

O script calcula indicadores gerais de desempenho:
- valor total inadimplente.
- valor total pago.
- taxa de recuperação.
- média de dias em atraso.
- percentual de pagamentos atrasados.
- média do score de risco.
- percentual de acordos firmados.
- taxa de insucesso.

## 9. Padrões Identificados

São identificados padrões como:
- regiões com maior inadimplência.
- assessorias com maior valor recuperado.
- formas de pagamento mais utilizadas.
- distribuição de status de cobrança.

## 10. Análise de Remuneração das Assessorias

O script cria cenários de remuneração com comissões de 1% a 5% sobre o valor recuperado.

Também define uma remuneração recomendada escalonada de acordo com a taxa de sucesso:
- 5% para taxa de sucesso >= 70%
- 4% para taxa de sucesso >= 50%
- 3% para taxa de sucesso >= 30%
- 2% caso contrário

A partir disso, calcula-se o custo total de remuneração e a margem líquida.

## 11. KPIs por Stakeholder

O script monta indicadores resumidos para três públicos:
- Diretoria.
- Financeiro.
- Operação de Cobrança.

Esses KPIs conectam a análise de cobranças com impacto financeiro e operacional.

## 12. Insights e Recomendações

Ao final, o código imprime recomendações baseadas em:
- eficiência relativa das assessorias.
- concentração regional da inadimplência.
- modelo de remuneração por performance.
- prazo médio de resolução.
- forma de pagamento preferida.

## 13. Visualizações Geradas

O script produz uma série de gráficos salvos em PNG:
- comparação de taxa de sucesso por assessoria.
- inadimplência por região.
- distribuição de status de cobrança.
- valor enviado vs recuperado por assessoria.
- score de risco vs taxa de sucesso.
- formas de pagamento utilizadas.
- remuneração recomendada por assessoria.
- matriz de correlação entre variáveis financeiras e de prazo.

## 14. Exportação para Excel

Ao final, o script exporta um arquivo `analise_completa_cobranca.xlsx` com várias abas:
- base unificada.
- KPIs gerais.
- performance das assessorias.
- remuneração das assessorias.
- KPIs por stakeholder.
- inadimplência por região.
- status de cobrança.

## 15. Observações Técnicas

- O script agora trata casos em que o arquivo de pagamentos não está disponível.
- O uso de `observed=False` em `groupby` evita warnings do pandas em agrupamentos de colunas categóricas.
- As métricas financeiras são calculadas de forma condicional para não quebrar quando dados de pagamento estiverem ausentes.

## 16. Análise Exploratória (resumo dos resultados gerados)

- Contratos analisados: 10.000 (base de cobrança).
- Registros de pagamento: 100.000 (fluxo de pagamentos).
- Valor total inadimplente (base): ~R$ 603.204.869
- Valor total pago (base de pagamentos): ~R$ 55.440.309
- Formas de pagamento mais frequentes: `Boleto`, `Pix`, `Débito Automático` (nesta ordem).
- Percentual de pagamentos com atraso: ~25,5% — atraso médio ~12 dias.
- Regiões com maior concentração de dívida: `Sudeste`, `Nordeste`, `Sul` (por ordem de valor).
- Top assessorias por taxa de sucesso: `Acerta Crédito Integrado`, `Vértice Asset & Cobrança`, `Fênix Recuperação de Crédito`.

Observações de qualidade de dados:
- Há inconsistências de capitalização e variações textuais em campos categóricos (por exemplo `Regiao_Cliente`), por isso o script normaliza `Nome_Assessoria` e padroniza `Regiao_Cliente` quando possível.
- Valores monetários são limpos de símbolos e formatados antes da conversão para numérico; verifique entradas atípicas ou registros com valores nulos.

## 17. Sobre `base_unificada_powerbi.xlsx`

O arquivo `base_unificada_powerbi.xlsx` é uma exportação pronta para consumo por dashboards (Power BI ou similares). Contém ao menos duas abas:

- `BASE_UNIFICADA`: tabela integrada com pagamentos e dados de cobrança (colunas típicas: `ID_Pagamento`, `ID_Contrato`, `Data_Vencimento`, `Data_Pagamento`, `Valor_Parcela`, `Valor_Pago`, `Forma_Pagamento`, `Status_Pagamento`, `Nome_Assessoria`, `Valor_Inadimplente_Inicial`, `Score_Interno_Risco`, `Regiao_Cliente`, `Faixa_Risco`, entre outras). Esta base já traz colunas calculadas úteis (ex.: `Dias_Para_Pagar`, `Valor_Excedente`, `Status_Pagamento`).
- `KPIS`: planilha resumida com indicadores-chave (por exemplo, `Valor Total Inadimplente`, `Valor Total Pago`).

Finalidade prática:
- Servir como "fonte de verdade" para visualizações e relatórios: permite conectar diretamente ao Power BI sem necessidade de recomputar joins ou transformações pesadas.
- Facilita auditoria e rastreabilidade, pois reúne o histórico de pagamentos com os metadados de cobrança por contrato.

## 18. Como rodar (comandos rápidos)

No terminal (assumindo Python 3.11+ e dependências instaladas):

```bash
python Analise.py
```

Dependências principais (instalar se necessário):

```bash
pip install pandas openpyxl matplotlib seaborn numpy
```

Se quiser que eu inclua uma célula de validação extra (checagens de qualidade) ou exporte um CSV com as linhas com problemas de padronização, diga qual saída prefere.

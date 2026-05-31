
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
from openpyxl import load_workbook
from matplotlib.ticker import FuncFormatter
import numpy as np
from datetime import datetime

# =========================================================
# CONFIGURAÇÕES
# =========================================================

pd.set_option('display.max_columns', None)
pd.set_option('display.width', 200)

sns.set(style='whitegrid')
plt.rcParams['figure.figsize'] = (12, 6)
plt.rcParams['font.size'] = 10

# =========================================================
# LEITURA DAS BASES
# =========================================================

print('Lendo arquivos...')

cobranca_df = pd.read_csv('cobranca_assessorias.csv')

pagamentos_df = None
tem_pagamentos = True
try:
    pagamentos_df = pd.read_excel('fluxo_pagamentos.xlsx')
except FileNotFoundError:
    tem_pagamentos = False
    print("Arquivo 'fluxo_pagamentos.xlsx' não encontrado. Executando análise apenas com cobranca_assessorias.csv.")

# =========================================================
# LIMPEZA E TRATAMENTO DOS DADOS
# =========================================================

# Removendo espaços extras

colunas_texto_cobranca = cobranca_df.select_dtypes(include='object').columns.tolist()
if colunas_texto_cobranca:
    cobranca_df[colunas_texto_cobranca] = (
        cobranca_df[colunas_texto_cobranca]
        .astype(str)
        .apply(lambda s: s.str.strip())
    )

    if 'Nome_Assessoria' in cobranca_df.columns:
        cobranca_df['Nome_Assessoria'] = (
            cobranca_df['Nome_Assessoria']
            .astype(str)
            .str.replace(r'\s+', ' ', regex=True)
            .str.title()
        )

if tem_pagamentos:
    colunas_texto_pagamentos = pagamentos_df.select_dtypes(include='object').columns.tolist()
    if colunas_texto_pagamentos:
        pagamentos_df[colunas_texto_pagamentos] = (
            pagamentos_df[colunas_texto_pagamentos]
            .astype(str)
            .apply(lambda s: s.str.strip())
        )

# Conversão de datas

cobranca_df['Data_Envio_Assessoria'] = pd.to_datetime(
    cobranca_df['Data_Envio_Assessoria'],
    errors='coerce'
)

if tem_pagamentos:
    pagamentos_df['Data_Vencimento'] = pd.to_datetime(
        pagamentos_df['Data_Vencimento'],
        errors='coerce'
    )
    pagamentos_df['Data_Pagamento'] = pd.to_datetime(
        pagamentos_df['Data_Pagamento'],
        errors='coerce'
    )

# Conversão monetária

cobranca_df['Valor_Inadimplente_Inicial'] = (
    cobranca_df['Valor_Inadimplente_Inicial']
    .astype(str)
    .str.replace('R$', '', regex=False)
    .str.replace('.', '', regex=False)
    .str.replace(',', '.', regex=False)
)

cobranca_df['Valor_Inadimplente_Inicial'] = pd.to_numeric(
    cobranca_df['Valor_Inadimplente_Inicial'],
    errors='coerce'
)

if tem_pagamentos:
    pagamentos_df['Valor_Parcela'] = pd.to_numeric(
        pagamentos_df['Valor_Parcela'],
        errors='coerce'
    )
    pagamentos_df['Valor_Pago'] = pd.to_numeric(
        pagamentos_df['Valor_Pago'],
        errors='coerce'
    )

# Tratamento de valores nulos

mediana_score = cobranca_df['Score_Interno_Risco'].median()

cobranca_df['Score_Interno_Risco'] = cobranca_df[
    'Score_Interno_Risco'
].fillna(mediana_score)

cobranca_df.drop_duplicates(inplace=True)
if tem_pagamentos:
    pagamentos_df.drop_duplicates(inplace=True)

# =========================================================
# CRIAÇÃO DE FEATURES
# =========================================================

if tem_pagamentos:
    pagamentos_df['Dias_Para_Pagar'] = (
        pagamentos_df['Data_Pagamento'] - pagamentos_df['Data_Vencimento']
    ).dt.days

    pagamentos_df['Status_Pagamento'] = np.where(
        pagamentos_df['Dias_Para_Pagar'] <= 0,
        'Em Dia',
        'Atrasado'
    )

    pagamentos_df['Valor_Excedente'] = (
        pagamentos_df['Valor_Pago'] - pagamentos_df['Valor_Parcela']
    )

# Faixa de risco
cobranca_df['Faixa_Risco'] = pd.cut(
    cobranca_df['Score_Interno_Risco'],
    bins=[0, 30, 70, 100],
    labels=['Baixo', 'Médio', 'Alto']
)

# Normalizar região para padrão: NORDESTE, SUDESTE, NORTE, SUL, CENTRO-OESTE
if 'Regiao_Cliente' in cobranca_df.columns:
    reg = cobranca_df['Regiao_Cliente'].astype(str).str.strip().str.lower()
    conds = [
        reg.str.contains('nordest', na=False),
        reg.str.contains('sudest', na=False) | reg.str.contains('sudeste', na=False),
        reg.str.contains('norte', na=False) & ~reg.str.contains('nordest', na=False),
        reg.str.contains('sul', na=False) & ~reg.str.contains('sudest', na=False),
        reg.str.contains('centro', na=False) | reg.str.contains('oeste', na=False)
    ]
    choices = ['NORDESTE', 'SUDESTE', 'NORTE', 'SUL', 'CENTRO-OESTE']
    cobranca_df['Regiao_Cliente'] = np.select(conds, choices, default=cobranca_df['Regiao_Cliente'].astype(str).str.upper())

# =========================================================
# JOIN DAS BASES
# =========================================================

if tem_pagamentos:
    base_unificada = pagamentos_df.merge(
        cobranca_df,
        how='left',
        on='ID_Contrato'
    )
else:
    base_unificada = cobranca_df.copy()

print('\nBase unificada criada com sucesso!')

# Converter colunas categóricas de modo vetorizado para performance
categorical_candidates = [
    'Nome_Assessoria', 'Regiao_Cliente', 'Status_Cobranca', 'Forma_Pagamento'
]
existing_cats = [c for c in categorical_candidates if c in base_unificada.columns]
if existing_cats:
    base_unificada[existing_cats] = base_unificada[existing_cats].apply(lambda s: s.astype('category'))

# =========================================================
# ANÁLISE DE EFICIÊNCIA DAS ASSESSORIAS
# =========================================================

print('\n' + '='*60)
print('ANÁLISE DE EFICIÊNCIA DAS ASSESSORIAS')
print('='*60)

# Matriz de performance das assessorias
# Vetorizado: criar coluna booleana e agregar sem lambdas
base_unificada['Is_Acordo'] = (base_unificada['Status_Cobranca'] == 'Acordo Firmado').astype(int)
agg_dict = {
    'ID_Contrato': 'count',
    'Is_Acordo': 'sum',
    'Valor_Inadimplente_Inicial': 'sum',
    'Dias_Em_Atraso_Inicial': 'mean',
    'Score_Interno_Risco': 'mean'
}
if 'Valor_Pago' in base_unificada.columns:
    agg_dict['Valor_Pago'] = 'sum'

performance_assessorias = base_unificada.groupby('Nome_Assessoria', observed=False).agg(agg_dict).rename(columns={
    'ID_Contrato': 'Total_Casos',
    'Is_Acordo': 'Acordos_Firmados',
    'Valor_Inadimplente_Inicial': 'Valor_Enviado',
    'Valor_Pago': 'Valor_Recuperado',
    'Dias_Em_Atraso_Inicial': 'Dias_Atraso_Medio',
    'Score_Interno_Risco': 'Score_Risco_Medio'
})

# Calcular indicadores de performance
performance_assessorias['Taxa_Sucesso_%'] = (
    (performance_assessorias['Acordos_Firmados'] / 
     performance_assessorias['Total_Casos']) * 100
).round(2)

performance_assessorias['Taxa_Insucesso_%'] = (
    100 - performance_assessorias['Taxa_Sucesso_%']
).round(2)

if 'Valor_Recuperado' in performance_assessorias.columns:
    performance_assessorias['Taxa_Recuperacao_%'] = (
        (performance_assessorias['Valor_Recuperado'] / 
         performance_assessorias['Valor_Enviado']) * 100
    ).round(2)
else:
    performance_assessorias['Taxa_Recuperacao_%'] = np.nan

performance_assessorias['Ticket_Medio'] = (
    performance_assessorias['Valor_Enviado'] / 
    performance_assessorias['Total_Casos']
).round(2)

# Ordenar por taxa de sucesso
performance_assessorias = performance_assessorias.sort_values('Taxa_Sucesso_%', ascending=False)

# Gráfico de comparação de assessorias com tabela de métricas
comparacao_columns = [
    'Total_Casos', 'Taxa_Sucesso_%', 'Taxa_Recuperacao_%',
    'Valor_Recuperado', 'Ticket_Medio'
]
comparacao_columns = [c for c in comparacao_columns if c in performance_assessorias.columns]
comparacao_assessorias = performance_assessorias[comparacao_columns].reset_index()

fig, (ax1, ax2) = plt.subplots(
    nrows=2, ncols=1,
    figsize=(14, 12),
    gridspec_kw={'height_ratios': [2, 1], 'hspace': 0.35}
)
cores_comparacao = [
    '#e74c3c' if x < 50 else '#f39c12' if x < 70 else '#2ecc71'
    for x in comparacao_assessorias['Taxa_Sucesso_%']
]
ax1.barh(
    comparacao_assessorias['Nome_Assessoria'],
    comparacao_assessorias['Taxa_Sucesso_%'],
    color=cores_comparacao,
    edgecolor='black',
    linewidth=1.2
)
ax1.set_title('Comparação de Taxa de Sucesso por Assessoria', fontsize=16, fontweight='bold', pad=15)
ax1.set_xlabel('Taxa de Sucesso (%)', fontsize=12)
ax1.set_ylabel('Assessoria', fontsize=12)
ax1.set_xlim(0, 100)
ax1.grid(axis='x', alpha=0.3)
for i, v in enumerate(comparacao_assessorias['Taxa_Sucesso_%']):
    ax1.text(v + 1, i, f'{v:.1f}%', va='center', fontweight='bold')

# Formatar a tabela de métricas
table_data = comparacao_assessorias[[
    'Total_Casos', 'Taxa_Sucesso_%', 'Taxa_Recuperacao_%', 'Ticket_Medio'
]].copy()
table_data['Taxa_Sucesso_%'] = table_data['Taxa_Sucesso_%'].map('{:.1f}%'.format)
table_data['Taxa_Recuperacao_%'] = table_data['Taxa_Recuperacao_%'].map(lambda x: '{:.1f}%'.format(x) if pd.notna(x) else 'N/A')
table_data['Ticket_Medio'] = table_data['Ticket_Medio'].map('R$ {:,.2f}'.format)

ax2.axis('off')
table = ax2.table(
    cellText=table_data.values,
    colLabels=table_data.columns,
    cellLoc='center',
    loc='center',
    colColours=['#f5f5f5'] * len(table_data.columns)
)
table.auto_set_font_size(False)
table.set_fontsize(10)
table.scale(1, 1.4)
fig.subplots_adjust(left=0.10, right=0.98, top=0.95, bottom=0.05)
plt.savefig('grafico_comparacao_assessorias_com_tabela.png', dpi=300, bbox_inches='tight')
plt.close()

print('\nMATRIZ DE PERFORMANCE DAS ASSESSORIAS:')
print(performance_assessorias.to_string())

# Identificar melhor e pior assessoria
melhor_assessoria = performance_assessorias.index[0]
pior_assessoria = performance_assessorias.index[-1]

melhor_taxa = performance_assessorias.loc[melhor_assessoria, 'Taxa_Sucesso_%']
pior_taxa = performance_assessorias.loc[pior_assessoria, 'Taxa_Sucesso_%']

print(f'\n✓ MELHOR ASSESSORIA: {melhor_assessoria} ({melhor_taxa}% de sucesso)')
print(f'✗ PIOR ASSESSORIA: {pior_assessoria} ({pior_taxa}% de sucesso)')

# =========================================================
# ANÁLISE EXPLORATÓRIA
# =========================================================

print('\n' + '='*60)
print('ANÁLISE EXPLORATÓRIA')
print('='*60)

# =========================================================
# KPIs GERAIS
# =========================================================

print('\n' + '='*60)
print('KPIs GERAIS')
print('='*60)

valor_total_inadimplencia = base_unificada[
    'Valor_Inadimplente_Inicial'
].sum()

valor_total_pago = base_unificada['Valor_Pago'].sum() if 'Valor_Pago' in base_unificada.columns else np.nan

media_dias_atraso = base_unificada[
    'Dias_Em_Atraso_Inicial'
].mean()

percentual_atrasados = np.nan
if 'Status_Pagamento' in base_unificada.columns and 'Valor_Pago' in base_unificada.columns:
    pagamentos_com_valor = base_unificada[base_unificada['Valor_Pago'] > 0]
    percentual_atrasados = (
        (base_unificada['Status_Pagamento'] == 'Atrasado').sum() /
        len(pagamentos_com_valor) if len(pagamentos_com_valor) > 0 else np.nan
    ) * 100

media_score_risco = base_unificada['Score_Interno_Risco'].mean()

percentual_acordos = (
    (base_unificada['Status_Cobranca'] == 'Acordo Firmado').sum() / 
    len(base_unificada)
) * 100

taxa_insucesso = (
    (base_unificada['Status_Cobranca'] == 'Insucesso').sum() / 
    len(base_unificada)
) * 100

print(f'\nValor Total Inadimplente: R$ {valor_total_inadimplencia:,.2f}')
if pd.notna(valor_total_pago):
    print(f'Valor Total Pago: R$ {valor_total_pago:,.2f}')
    print(f'Taxa de Recuperação: {(valor_total_pago/valor_total_inadimplencia)*100:.2f}%')
else:
    print('Valor Total Pago: N/A')
    print('Taxa de Recuperação: N/A')
print(f'Média de Dias em Atraso: {media_dias_atraso:.2f}')
print(f'% Pagamentos Atrasados: {percentual_atrasados:.2f}%')
print(f'Média Score de Risco: {media_score_risco:.2f}')
print(f'% de Acordos Firmados: {percentual_acordos:.2f}%')
print(f'Taxa de Insucesso: {taxa_insucesso:.2f}%')
print('\nDistribuição de Regiões (por número de contratos):')
if 'Regiao_Cliente' in base_unificada.columns:
    print(base_unificada['Regiao_Cliente'].value_counts(dropna=False).to_string())
else:
    print('Região do cliente não disponível.')

print('\nDistribuição por faixa de risco:')
if 'Faixa_Risco' in base_unificada.columns:
    print(base_unificada['Faixa_Risco'].value_counts(dropna=False).to_string())
else:
    print('Faixa de risco não calculada.')

print('\nEstatísticas de Valor Inadimplente:')
valor_stats = base_unificada['Valor_Inadimplente_Inicial'].describe()
print(f"Mínimo: R$ {valor_stats['min']:,.2f}")
print(f"Mediana: R$ {base_unificada['Valor_Inadimplente_Inicial'].median():,.2f}")
print(f"Média: R$ {valor_stats['mean']:,.2f}")
print(f"Máximo: R$ {valor_stats['max']:,.2f}")
print(f"25%: R$ {valor_stats['25%']:,.2f}")
print(f"75%: R$ {valor_stats['75%']:,.2f}")

print('\nTop 5 assessorias por valor enviado:')
if 'Valor_Enviado' in performance_assessorias.columns:
    print(performance_assessorias['Valor_Enviado'].sort_values(ascending=False).head(5).to_string())
else:
    print('Não há dados de valor enviado para ordenar.')

print('\nTop 5 assessorias por taxa de sucesso:')
print(performance_assessorias['Taxa_Sucesso_%'].sort_values(ascending=False).head(5).to_string())

if 'Status_Pagamento' in base_unificada.columns:
    print('\nContagem de status de pagamento:')
    print(base_unificada['Status_Pagamento'].value_counts(dropna=False).to_string())

if 'Forma_Pagamento' in base_unificada.columns:
    print('\nContagem de formas de pagamento:')
    print(base_unificada['Forma_Pagamento'].value_counts(dropna=False).to_string())
# =========================================================
# PADRÕES IDENTIFICADOS
# =========================================================

# Região com maior inadimplência
inadimplencia_regiao = (
    base_unificada.groupby('Regiao_Cliente', observed=False)['Valor_Inadimplente_Inicial']
    .sum()
    .sort_values(ascending=False)
)

# Assessoria com melhor recuperação
recuperacao_assessoria = None
if 'Valor_Pago' in base_unificada.columns:
    recuperacao_assessoria = (
        base_unificada.groupby('Nome_Assessoria', observed=False)['Valor_Pago']
        .sum()
        .sort_values(ascending=False)
    )

# Forma de pagamento mais utilizada
forma_pagamento = None
if 'Forma_Pagamento' in base_unificada.columns:
    forma_pagamento = base_unificada['Forma_Pagamento'].value_counts()

# Status de cobrança
status_cobranca = base_unificada['Status_Cobranca'].value_counts()

print('\nInadimplência por Região:')
print(inadimplencia_regiao)

if recuperacao_assessoria is not None:
    print('\nValor Recuperado por Assessoria:')
    print(recuperacao_assessoria)
else:
    print('\nValor Recuperado por Assessoria: N/A (sem dados de pagamento)')

if forma_pagamento is not None:
    print('\nFormas de Pagamento Utilizadas:')
    print(forma_pagamento)
else:
    print('\nFormas de Pagamento Utilizadas: N/A (sem dados de pagamento)')

print('\nStatus de Cobrança:')
print(status_cobranca)

# =========================================================
# ANÁLISE DE REMUNERAÇÃO DAS ASSESSORIAS
# =========================================================

print('\n' + '='*60)
print('ANÁLISE DE REMUNERAÇÃO DAS ASSESSORIAS')
print('='*60)

# Cenários de remuneração (% sobre valor recuperado)
cenarios_remuneracao = [1, 2, 3, 4, 5]

remuneracao_assessorias = performance_assessorias.copy()
if 'Valor_Recuperado' not in remuneracao_assessorias.columns:
    remuneracao_assessorias['Valor_Recuperado'] = np.nan

for percentual in cenarios_remuneracao:
    remuneracao_assessorias[f'Remuneracao_{percentual}%'] = (
        remuneracao_assessorias['Valor_Recuperado'] * (percentual / 100)
    ).round(2)

print('\nCENÁRIOS DE REMUNERAÇÃO (Comissão sobre Valor Recuperado):')
print(remuneracao_assessorias[[
    'Total_Casos', 'Valor_Recuperado',
    'Remuneracao_1%', 'Remuneracao_2%', 'Remuneracao_3%',
    'Remuneracao_4%', 'Remuneracao_5%'
]].to_string())

conditions = [
    remuneracao_assessorias['Taxa_Sucesso_%'] >= 70,
    remuneracao_assessorias['Taxa_Sucesso_%'] >= 50,
    remuneracao_assessorias['Taxa_Sucesso_%'] >= 30,
]
choices = [5, 4, 3]
remuneracao_assessorias['Remuneracao_Recomendada_%'] = np.select(conditions, choices, default=2)

remuneracao_assessorias['Remuneracao_Recomendada_R$'] = (
    remuneracao_assessorias['Valor_Recuperado'] * 
    remuneracao_assessorias['Remuneracao_Recomendada_%'] / 100
).round(2)

print('\nREMUNERAÇÃO RECOMENDADA (Escalonada por Performance):')
print(remuneracao_assessorias[[
    'Taxa_Sucesso_%', 'Valor_Recuperado',
    'Remuneracao_Recomendada_%',
    'Remuneracao_Recomendada_R$'
]].to_string())

custo_total_remuneracao = remuneracao_assessorias['Remuneracao_Recomendada_R$'].sum()
if pd.notna(valor_total_pago):
    margem_liquida = valor_total_pago - custo_total_remuneracao
else:
    margem_liquida = np.nan

print(f'\nCusto Total com Remuneração (Recomendado): R$ {custo_total_remuneracao:,.2f}')
print(f'Margem Líquida (Valor Recuperado - Remuneração): R$ {margem_liquida:,.2f}')
if pd.notna(valor_total_pago):
    print(f'Margem Líquida %: {(margem_liquida/valor_total_pago)*100:.2f}%')
else:
    print('Margem Líquida %: N/A')

# =========================================================
# KPIs POR STAKEHOLDER
# =========================================================

print('\n' + '='*60)
print('KPIs POR STAKEHOLDER')
print('='*60)

# DIRETORIA
print('\n--- DIRETORIA ---')
print(f'Inadimplência Total a Recuperar: R$ {valor_total_inadimplencia:,.2f}')
print(f'Já Recuperado: R$ {valor_total_pago:,.2f}')
print(f'Ainda em Processamento: R$ {valor_total_inadimplencia - valor_total_pago:,.2f}')
roi = np.nan
if custo_total_remuneracao != 0:
    roi = ((valor_total_pago - custo_total_remuneracao) / custo_total_remuneracao * 100)

print(f'ROI (Return on Investment): {roi:.2f}%')
print(f'Taxa de Resolução: {percentual_acordos:.2f}%')
print(f'Ticket Médio por Contrato: R$ {(valor_total_inadimplencia / len(base_unificada)):,.2f}')

# FINANCEIRO
print('\n--- FINANCEIRO ---')
print(f'Fluxo de Caixa Realizado: R$ {valor_total_pago:,.2f}')
print(f'Custo com Assessorias (Remuneração): R$ {custo_total_remuneracao:,.2f}')
print(f'Resultado Líquido: R$ {margem_liquida:,.2f}')
if valor_total_pago != 0:
    print(f'Custo Operacional %: {(custo_total_remuneracao / valor_total_pago * 100):.2f}%')
else:
    print('Custo Operacional %: N/A')
print(f'Taxa de Recuperação: {(valor_total_pago / valor_total_inadimplencia * 100):.2f}%')
print(f'Tempo Médio de Resolução: {media_dias_atraso:.0f} dias')

# OPERAÇÃO DE COBRANÇA
print('\n--- OPERAÇÃO DE COBRANÇA ---')
print(f'Total de Casos: {len(base_unificada)}')
print(f'Acordos Firmados: {(base_unificada["Status_Cobranca"] == "Acordo Firmado").sum()}')
print(f'Insucesso: {(base_unificada["Status_Cobranca"] == "Insucesso").sum()}')
print(f'Em Aberto: {(base_unificada["Status_Cobranca"] == "Em Aberto").sum()}')
print(f'Melhor Assessoria: {melhor_assessoria} ({melhor_taxa}%)')
print(f'Pior Assessoria: {pior_assessoria} ({pior_taxa}%)')
print(f'Diferença de Eficiência: {melhor_taxa - pior_taxa:.2f}%')

# =========================================================
# INSIGHTS E RECOMENDAÇÕES
# =========================================================

print('\n' + '='*60)
print('INSIGHTS E RECOMENDAÇÕES')
print('='*60)

# Insight 1: Comparação de eficiência
diferenca_taxa = melhor_taxa - pior_taxa
print(f'\n1. EFICIÊNCIA DAS ASSESSORIAS:')
print(f'   • {melhor_assessoria} possui {diferenca_taxa:.2f}% melhor taxa de sucesso')
print(f'     que {pior_assessoria}')
print(f'   • Recomendação: Analisar processos da melhor assessoria para')
print(f'     implementação nas demais ou considerar realocação de casos')

# Insight 2: Região crítica
maior_inadimplencia = inadimplencia_regiao.index[0]
print(f'\n2. CONCENTRAÇÃO REGIONAL:')
print(f'   • {maior_inadimplencia} concentra R$ {inadimplencia_regiao.iloc[0]:,.2f}')
print(f'     ({(inadimplencia_regiao.iloc[0]/valor_total_inadimplencia*100):.1f}% do total)')
print(f'   • Recomendação: Fortalecer atuação nesta região ou analisar')
print(f'     características dos clientes dessa região')

# Insight 3: Remuneração escalonada
print(f'\n3. MODELO DE REMUNERAÇÃO:')
print(f'   • Modelo escalonado por performance reduz custos fixos')
print(f'   • Incentiva assessorias de baixo desempenho a melhorarem')
if pd.notna(valor_total_pago) and valor_total_pago != 0:
    print(f'   • Custo estimado: {(custo_total_remuneracao/valor_total_pago*100):.2f}% do valor recuperado')
else:
    print('   • Custo estimado: N/A (sem dados de pagamento)')

# Insight 4: Atraso médio
if media_dias_atraso > 60:
    print(f'\n4. PRAZOS DE RESOLUÇÃO:')
    print(f'   • Média de {media_dias_atraso:.0f} dias em atraso é elevada')
    print(f'   • Recomendação: Implementar SLAs com assessorias para')
    print(f'     reduzir tempo médio de resolução')
else:
    print(f'\n4. PRAZOS DE RESOLUÇÃO:')
    print(f'   • Média de {media_dias_atraso:.0f} dias está dentro de parâmetros')
    print(f'   • Continuar monitorando para manutenção de eficiência')

# Insight 5: Forma de pagamento
if forma_pagamento is not None and len(forma_pagamento) > 0:
    forma_principal = forma_pagamento.index[0]
    percentual_forma = (forma_pagamento.iloc[0] / forma_pagamento.sum() * 100)
    print(f'\n5. FORMAS DE PAGAMENTO:')
    print(f'   • {forma_principal} é a forma preferida ({percentual_forma:.1f}%)')
    print(f'   • Recomendação: Manter canais de pagamento e facilitar')
    print(f'     transações nesta modalidade')
else:
    print('\n5. FORMAS DE PAGAMENTO: N/A (sem dados de pagamento)')

# =========================================================
# VISUALIZAÇÕES
# =========================================================

print('\n' + '='*60)
print('Gerando gráficos...')

print('='*60)

# 1. Eficiência das Assessorias (Taxa de Sucesso)
plt.figure(figsize=(12, 6))
performance_plot = performance_assessorias.sort_values('Taxa_Sucesso_%')
cores = ['#e74c3c' if x < 50 else '#f39c12' if x < 70 else '#2ecc71' 
         for x in performance_plot['Taxa_Sucesso_%']]
ax = performance_plot['Taxa_Sucesso_%'].plot(kind='barh', color=cores, edgecolor='black', linewidth=1.2)
plt.title('Taxa de Sucesso por Assessoria', fontsize=14, fontweight='bold', pad=20)
plt.xlabel('Taxa de Sucesso (%)', fontsize=11)
plt.ylabel('Assessoria', fontsize=11)
for i, v in enumerate(performance_plot['Taxa_Sucesso_%']):
    ax.text(v + 1, i, f'{v:.1f}%', va='center', fontweight='bold')
plt.xlim(0, 100)
plt.grid(axis='x', alpha=0.3)
plt.tight_layout()
plt.savefig('grafico_eficiencia_assessorias.png', dpi=300, bbox_inches='tight')
plt.close()

# 2. Inadimplência por Região
plt.figure(figsize=(12, 6))
inadimplencia_regiao_sorted = inadimplencia_regiao.sort_values()
inadimplencia_regiao_sorted.plot(kind='barh', color='#3498db', edgecolor='black', linewidth=1.2)
plt.title('Inadimplência por Região', fontsize=14, fontweight='bold', pad=20)
plt.xlabel('Valor Inadimplente (R$)', fontsize=11)
plt.ylabel('Região', fontsize=11)
def moeda_formatter(x, p):
    return f'R$ {x/1e3:.0f}K' if x >= 1e3 else f'R$ {x:.0f}'
plt.gca().xaxis.set_major_formatter(FuncFormatter(moeda_formatter))
plt.grid(axis='x', alpha=0.3)
plt.tight_layout()
plt.savefig('grafico_inadimplencia_regiao.png', dpi=300, bbox_inches='tight')
plt.close()

# 3. Status de Cobrança
plt.figure(figsize=(10, 6))
status_colors = {'Acordo Firmado': '#2ecc71', 'Insucesso': '#e74c3c', 
                 'Em Aberto': '#f39c12', 'Ajuizado': '#9b59b6'}
status_plot = base_unificada['Status_Cobranca'].value_counts()
colors = [status_colors.get(x, '#95a5a6') for x in status_plot.index]
ax = status_plot.plot(kind='bar', color=colors, edgecolor='black', linewidth=1.2)
plt.title('Distribuição de Status de Cobrança', fontsize=14, fontweight='bold', pad=20)
plt.xlabel('Status', fontsize=11)
plt.ylabel('Quantidade', fontsize=11)
plt.xticks(rotation=45, ha='right')
for i, v in enumerate(status_plot):
    ax.text(i, v + 0.5, str(v), ha='center', fontweight='bold')
plt.grid(axis='y', alpha=0.3)
plt.tight_layout()
plt.savefig('grafico_status_cobranca.png', dpi=300, bbox_inches='tight')
plt.close()

# 4. Valor Recuperado vs Enviado por Assessoria
if 'Valor_Recuperado' in performance_assessorias.columns:
    plt.figure(figsize=(12, 6))
    comparacao_valor = performance_assessorias[['Valor_Enviado', 'Valor_Recuperado']].sort_values('Valor_Recuperado')
    comparacao_valor.plot(kind='barh', color=['#95a5a6', '#2ecc71'], edgecolor='black', linewidth=1.2)
    plt.title('Valor Enviado vs Recuperado por Assessoria', fontsize=14, fontweight='bold', pad=20)
    plt.xlabel('Valor (R$)', fontsize=11)
    plt.ylabel('Assessoria', fontsize=11)
    plt.gca().xaxis.set_major_formatter(FuncFormatter(moeda_formatter))
    plt.legend(['Enviado', 'Recuperado'], loc='lower right')
    plt.grid(axis='x', alpha=0.3)
    plt.tight_layout()
    plt.savefig('grafico_valor_enviado_vs_recuperado.png', dpi=300, bbox_inches='tight')
    plt.close()
else:
    print('Pulo do gráfico Valor Enviado vs Recuperado: sem dados de pagamento.')

# 5. Score de Risco vs Taxa de Sucesso
plt.figure(figsize=(12, 6))
scatter_data = performance_assessorias.sort_values('Score_Risco_Medio')
scatter = plt.scatter(scatter_data['Score_Risco_Medio'], 
                      scatter_data['Taxa_Sucesso_%'],
                      s=scatter_data['Total_Casos']*30,
                      alpha=0.6,
                      c=scatter_data['Taxa_Sucesso_%'],
                      cmap='RdYlGn',
                      edgecolors='black',
                      linewidth=1.5,
                      vmin=0, vmax=100)
for idx, row in scatter_data.iterrows():
    plt.annotate(idx.replace('Vértice Asset & Cobrança', 'Vértice').replace('Acerta Crédito Integrado', 'Acerta'), 
                 (row['Score_Risco_Medio'], row['Taxa_Sucesso_%']),
                 xytext=(5, 5), textcoords='offset points', fontsize=9, fontweight='bold')
plt.xlabel('Score de Risco Médio', fontsize=11)
plt.ylabel('Taxa de Sucesso (%)', fontsize=11)
plt.title('Score de Risco vs Taxa de Sucesso por Assessoria', fontsize=14, fontweight='bold', pad=20)
cbar = plt.colorbar(scatter)
cbar.set_label('Taxa de Sucesso (%)', fontsize=10)
plt.grid(alpha=0.3)
plt.tight_layout()
plt.savefig('grafico_risco_vs_sucesso.png', dpi=300, bbox_inches='tight')
plt.close()

# 6. Formas de Pagamento
if 'Forma_Pagamento' in base_unificada.columns:
    plt.figure(figsize=(10, 6))
    forma_plot = base_unificada['Forma_Pagamento'].value_counts()
    colors_forma = plt.cm.Set3(range(len(forma_plot)))
    ax = forma_plot.plot(kind='bar', color=colors_forma, edgecolor='black', linewidth=1.2)
    plt.title('Formas de Pagamento Utilizadas', fontsize=14, fontweight='bold', pad=20)
    plt.xlabel('Forma de Pagamento', fontsize=11)
    plt.ylabel('Quantidade', fontsize=11)
    plt.xticks(rotation=45, ha='right')
    for i, v in enumerate(forma_plot):
        ax.text(i, v + 0.5, str(v), ha='center', fontweight='bold')
    plt.grid(axis='y', alpha=0.3)
    plt.tight_layout()
    plt.savefig('grafico_formas_pagamento.png', dpi=300, bbox_inches='tight')
    plt.close()
else:
    print('Pulo do gráfico de formas de pagamento: sem dados de pagamento.')

# 7. Remuneração Recomendada
if 'Remuneracao_Recomendada_R$' in remuneracao_assessorias.columns:
    plt.figure(figsize=(12, 6))
    remuneracao_plot = remuneracao_assessorias.sort_values('Remuneracao_Recomendada_R$')
    cores_remuneracao = plt.cm.Greens(np.linspace(0.3, 0.9, len(remuneracao_plot)))
    ax = remuneracao_plot['Remuneracao_Recomendada_R$'].plot(kind='barh', color=cores_remuneracao, 
                                                               edgecolor='black', linewidth=1.2)
    plt.title('Remuneração Recomendada por Assessoria', fontsize=14, fontweight='bold', pad=20)
    plt.xlabel('Remuneração (R$)', fontsize=11)
    plt.ylabel('Assessoria', fontsize=11)
    plt.gca().xaxis.set_major_formatter(FuncFormatter(moeda_formatter))
    for i, (idx, v) in enumerate(remuneracao_plot['Remuneracao_Recomendada_R$'].items()):
        pct = remuneracao_plot.loc[idx, 'Remuneracao_Recomendada_%']
        ax.text(v + 100, i, f'R$ {v:.0f} ({pct:.0f}%)', va='center', fontweight='bold')
    plt.grid(axis='x', alpha=0.3)
    plt.tight_layout()
    plt.savefig('grafico_remuneracao_recomendada.png', dpi=300, bbox_inches='tight')
    plt.close()
else:
    print('Pulo do gráfico de remuneração recomendada: sem dados de pagamento.')

# 8. Correlação
plt.figure(figsize=(12, 10))
correlation_columns = [
    'Valor_Inadimplente_Inicial',
    'Valor_Pago',
    'Valor_Excedente',
    'Dias_Para_Pagar',
    'Dias_Em_Atraso_Inicial',
    'Score_Interno_Risco'
]
correlation_columns = [col for col in correlation_columns if col in base_unificada.columns]

if not correlation_columns:
    print('Nenhuma coluna numérica relevante disponível para gerar a matriz de correlação.')
else:
    df_corr = base_unificada[correlation_columns].dropna()
    if df_corr.shape[0] < 2:
        print('Dados insuficientes para calcular a correlação de forma confiável.')
    else:
        correlacao = df_corr.corr()
        sns.heatmap(
            correlacao,
            annot=True,
            fmt='.2f',
            cmap='RdBu_r',
            center=0,
            vmin=-1,
            vmax=1,
            square=True,
            linewidths=0.5,
            linecolor='gray',
            cbar_kws={'label': 'Coeficiente de Correlação', 'shrink': 0.8},
            annot_kws={'size': 10, 'weight': 'bold'},
            xticklabels=True,
            yticklabels=True
        )
        plt.title('Matriz de Correlação - Variáveis Financeiras e de Prazo', fontsize=16, fontweight='bold', pad=20)
        plt.xlabel('Variáveis', fontsize=12, fontweight='bold')
        plt.ylabel('Variáveis', fontsize=12, fontweight='bold')
        plt.xticks(rotation=45, ha='right')
        plt.yticks(rotation=0)
        plt.tight_layout()
        plt.savefig('grafico_correlacao.png', dpi=300, bbox_inches='tight')
        plt.close()

print('Gráficos gerados com sucesso!')

# =========================================================
# EXPORTAÇÃO PARA EXCEL
# =========================================================

arquivo_saida = 'analise_completa_cobranca.xlsx'

with pd.ExcelWriter(arquivo_saida, engine='openpyxl') as writer:
    # Sheet 1: Base Unificada
    base_unificada.to_excel(
        writer,
        sheet_name='BASE_UNIFICADA',
        index=False
    )

    # Sheet 2: KPIs Gerais
    kpis_gerais_df = pd.DataFrame({
        'Indicador': [
            'Valor Total Inadimplente',
            'Valor Total Pago',
            'Taxa de Recuperação (%)',
            'Valor Ainda Pendente',
            'Média Dias Atraso',
            '% Pagamentos Atrasados',
            'Média Score Risco',
            '% Acordos Firmados',
            'Taxa de Insucesso (%)',
            'Total de Casos'
        ],
        'Valor': [
            f'R$ {valor_total_inadimplencia:,.2f}',
            f'R$ {valor_total_pago:,.2f}',
            f'{(valor_total_pago/valor_total_inadimplencia)*100:.2f}%',
            f'R$ {valor_total_inadimplencia - valor_total_pago:,.2f}',
            f'{media_dias_atraso:.2f}',
            f'{percentual_atrasados:.2f}%',
            f'{media_score_risco:.2f}',
            f'{percentual_acordos:.2f}%',
            f'{taxa_insucesso:.2f}%',
            str(len(base_unificada))
        ]
    })

    kpis_gerais_df.to_excel(
        writer,
        sheet_name='KPIs_GERAIS',
        index=False
    )

    # Sheet 3: Performance Assessorias
    performance_export = performance_assessorias.reset_index()
    performance_export.to_excel(
        writer,
        sheet_name='PERFORMANCE_ASSESSORIAS',
        index=False
    )

    # Sheet 4: Remuneração Assessorias
    remuneracao_export = remuneracao_assessorias[
        ['Total_Casos', 'Taxa_Sucesso_%', 'Valor_Enviado', 'Valor_Recuperado',
         'Remuneracao_Recomendada_%', 'Remuneracao_Recomendada_R$']
    ].reset_index()
    remuneracao_export.to_excel(
        writer,
        sheet_name='REMUNERACAO_ASSESSORIAS',
        index=False
    )

    # Sheet 5: KPIs por Stakeholder
    kpis_stakeholders = pd.DataFrame({
        'Stakeholder': ['DIRETORIA', 'FINANCEIRO', 'OPERAÇÃO DE COBRANÇA'],
        'KPI Principal': [
            'Taxa de Resolução',
            'Fluxo de Caixa Realizado',
            'Taxa de Sucesso Assessorias'
        ],
        'Valor': [
            f'{percentual_acordos:.2f}%',
            f'R$ {valor_total_pago:,.2f}',
            f'{performance_assessorias["Taxa_Sucesso_%"].mean():.2f}%'
        ]
    })

    kpis_stakeholders.to_excel(
        writer,
        sheet_name='KPIs_STAKEHOLDERS',
        index=False
    )

    # Sheet 6: Inadimplência por Região
    inadimplencia_regiao_export = inadimplencia_regiao.reset_index()
    inadimplencia_regiao_export.columns = ['Região', 'Valor_Inadimplente']
    inadimplencia_regiao_export.to_excel(
        writer,
        sheet_name='INADIMPLENCIA_REGIAO',
        index=False
    )

    # Sheet 7: Status Cobrança
    status_export = status_cobranca.reset_index()
    status_export.columns = ['Status', 'Quantidade']
    status_export.to_excel(
        writer,
        sheet_name='STATUS_COBRANCA',
        index=False
    )

print(f'\nArquivo {arquivo_saida} criado com sucesso!')
print('\n' + '='*60)
print('PROCESSO ETL FINALIZADO COM SUCESSO!')
print('='*60)


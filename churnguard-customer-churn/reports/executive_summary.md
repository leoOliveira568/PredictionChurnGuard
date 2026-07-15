# ChurnGuard — Resumo Executivo

## Decisão recomendada

Criar uma operação de retenção em duas filas: contato imediato para os **1.161
clientes ativos de alto risco** e ações de prevenção de menor custo para os **860
clientes de médio risco**. A priorização deve combinar probabilidade prevista,
cobrança mensal e capacidade diária de contato.

## Problema de negócio

A carteira histórica apresenta churn de **26,54%**. O custo não está apenas no
cancelamento observado: a empresa precisa encontrar clientes vulneráveis antes
da saída, entender os padrões associados ao risco e concentrar recursos onde a
ação de retenção tem maior potencial.

O ChurnGuard organiza essa decisão em três camadas:

1. modelo preditivo para ordenar clientes por risco;
2. segmentação operacional em baixo, médio e alto risco;
3. fila priorizada para campanhas de retenção.

## Indicadores para a liderança

| Indicador | Resultado | Leitura executiva |
|---|---:|---|
| Clientes na base histórica | 7.043 | Universo usado no estudo |
| Clientes ativos | 5.174 | Carteira elegível para retenção |
| Ativos em alto risco | 1.161 | 22,44% da carteira ativa |
| Ativos em médio risco | 860 | 16,62% da carteira ativa |
| Fila total de retenção | 2.021 | Médio + alto risco |
| Cobranças mensais do alto risco | 87.085,90 | Exposição observada, não receita garantida |
| Recall operacional no holdout | 74,87% | Churners corretamente identificados |
| ROC-AUC no holdout | 0,847 | Boa capacidade de ordenação |

## Principais descobertas

- Contratos mensais registraram churn de **42,71%**, contra **2,83%** nos
  contratos de dois anos.
- Cheque eletrônico apresentou churn de **45,29%**, enquanto pagamentos
  automáticos ficaram em **15,98%**.
- Clientes com até seis meses de permanência tiveram churn de **52,94%**; após
  60 meses, a taxa foi de **6,61%**.
- Entre clientes de internet, a ausência de suporte técnico esteve associada a
  churn de **41,64%**, frente a **15,17%** para quem possuía o serviço.
- O recorte contrato mensal + cheque eletrônico + até 12 meses reuniu **954
  clientes**, com churn de **63,10%** e risco relativo de **2,38 vezes** a média.

No grupo ativo de alto risco, **94,3%** têm contrato mensal, **83,2%** não possuem
suporte técnico, **83,2%** não possuem segurança online, **70,3%** usam fibra
óptica e **56,8%** pagam por cheque eletrônico. Esses percentuais descrevem a
concentração do perfil e não provam causalidade.

## Modelo e limiar operacional

Logistic Regression, Random Forest e Gradient Boosting foram comparados com
validação cruzada estratificada em cinco folds. O **Gradient Boosting** foi
selecionado pelo maior ROC-AUC médio (**0,8488**).

O limiar padrão de 0,50 deixava de identificar 173 churners no holdout. Um limiar
de **0,303**, escolhido somente com previsões out-of-fold do treino, elevou o
recall de **53,74% para 74,87%** e reduziu os falsos negativos de **173 para 94**.
Isso trouxe 79 churners adicionais para a fila, com o custo operacional de 147
falsos positivos adicionais.

| Configuração | Recall | Precision | F1 | Falsos negativos |
|---|---:|---:|---:|---:|
| Padrão, limiar 0,500 | 53,74% | 67,00% | 0,596 | 173 |
| Operacional, limiar 0,303 | 74,87% | 53,23% | 0,622 | 94 |

A configuração operacional é adequada quando o custo de não abordar um cliente
que cancelará é maior que o custo de um contato adicional.

## Explicabilidade e calibração

A permutation importance no holdout apontou `tenure`, `contract`,
`total_charges`, contrato de longo prazo e `monthly_charges` como os principais
drivers globais do modelo. Segurança online e suporte técnico também aparecem
entre as dez variáveis mais relevantes. Importância preditiva não representa
efeito causal e pode ser dividida entre variáveis correlacionadas.

O diagnóstico probabilístico apresentou **Brier Score de 0,1347**, **Log Loss de
0,4143** e **Expected Calibration Error de 1,82%**. A probabilidade média prevista
foi 26,61%, próxima do churn observado de 26,54% no holdout. Nenhum calibrador foi
ajustado usando o holdout, preservando a independência da avaliação.

## Segmentação e uso da fila

| Segmento | Regra | Clientes ativos | Ação sugerida |
|---|---|---:|---|
| Baixo risco | probabilidade < 0,15 | 3.153 | Comunicação de relacionamento |
| Médio risco | 0,15 ≤ probabilidade < 0,303 | 860 | Prevenção digital e ofertas leves |
| Alto risco | probabilidade ≥ 0,303 | 1.161 | Contato prioritário de retenção |

As probabilidades históricas são **out-of-fold**: cada cliente foi pontuado por
um modelo que não utilizou sua linha no treinamento. A fila operacional está em
`data/processed/churnguard_retention_priority.csv`.

Um cenário adicional prioriza a fila por risco e valor. Com taxa de sucesso de
retenção de 20%, margem de 60%, horizonte de 12 meses, custo de contato de 15 e
capacidade para 500 clientes, o piloto estima **30.909,34 de valor líquido** sobre
7.500,00 de custo. Esse número é uma simulação de decisão, não uma previsão
financeira ou estimativa causal.

## Recomendações de negócio

### 1. Ativar a célula de retenção

Começar pelos clientes de alto risco, ordenando probabilidade e cobrança mensal.
Registrar responsável, canal, oferta, data, resultado e motivo da recusa. Medir
taxa de contato, aceite, retenção em 30/60/90 dias e custo por cliente retido.

### 2. Testar migração do contrato mensal

Executar teste A/B com benefício transparente para migração a contrato anual.
Priorizar clientes novos de fibra óptica e comparar o churn incremental contra
um grupo de controle. Evitar medir sucesso apenas pelo aceite da oferta.

### 3. Reforçar onboarding, suporte e segurança

Criar uma jornada para os primeiros seis meses e testar bundles de suporte
técnico e segurança online. A ação deve resolver fricção real, não apenas aplicar
desconto indiscriminado.

### 4. Migrar pagamento com consentimento

Para clientes que usam cheque eletrônico, testar incentivo à migração para
pagamento automático. A hipótese deve ser validada por experimento, pois a
associação observada pode refletir outros aspectos do perfil.

## Plano de implantação

| Horizonte | Entrega |
|---|---|
| 0–30 dias | Validar dados no CRM, definir capacidade e lançar piloto no alto risco |
| 31–60 dias | Comparar ofertas, canais e segmentos com grupos de controle |
| 61–90 dias | Recalibrar regras, automatizar scoring e ampliar ações eficazes |

## Métricas de acompanhamento

- churn incremental por faixa de risco e grupo de controle;
- clientes retidos e valor preservado após 30, 60 e 90 dias;
- taxa de contato, conversão e recusa por canal e oferta;
- custo por cliente retido e retorno incremental da campanha;
- cobertura da fila, falsos positivos e estabilidade dos segmentos;
- drift de dados, ROC-AUC, recall e calibração do modelo ao longo do tempo.

## Limitações e governança

- As análises são associações e não demonstram causalidade.
- A calibração agregada foi avaliada no holdout e apresentou bom resultado, mas
  ainda precisa de validação temporal antes de uso financeiro.
- O dataset público não contém custo da oferta, margem, histórico de contatos ou
  resposta a campanhas.
- O modelo deve ser monitorado e reavaliado antes de uso real, com revisão de
  privacidade, viés, regras de contato e consentimento.

## Artefatos da entrega

- dashboard interativo: `dashboard/`;
- fila de retenção: `data/processed/churnguard_retention_priority.csv`;
- segmentação completa: `data/processed/churnguard_risk_segments.csv`;
- pipeline de produção: `models/churnguard_production_model.joblib`;
- model card: `reports/model_card.md`;
- explicabilidade e calibração: `reports/model_diagnostics.json`;
- cenário por valor: `data/processed/churnguard_retention_value_priority.csv`;
- desenho do teste controlado: `reports/experiment_design.md`;
- baseline de monitoramento: `reports/monitoring_baseline.json`;
- métricas e figuras: `reports/` e `reports/figures/`.

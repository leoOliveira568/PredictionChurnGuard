# ChurnGuard — Model Card

## Visão geral

| Item | Definição |
|---|---|
| Problema | Classificação binária de customer churn |
| Modelo | Gradient Boosting com pré-processamento em pipeline |
| População | Clientes de telecomunicações do Telco Customer Churn |
| Saída | Probabilidade de churn e segmento de risco |
| Uso principal | Ranking e priorização de retenção |
| Não recomendado | Decisão automática de elegibilidade, crédito ou preço |

## Dados e validação

- 7.043 clientes e 39 variáveis preditoras;
- divisão estratificada de 80% para treino e 20% para holdout;
- `random_state=42` e hash dos IDs do holdout registrado;
- seleção entre Logistic Regression, Random Forest e Gradient Boosting usando
  somente validação cruzada no treino;
- holdout de 1.409 clientes avaliado após o modelo e o critério de seleção serem
  definidos.

## Desempenho

| Métrica | Limiar padrão 0,500 | Limiar operacional 0,303 |
|---|---:|---:|
| Accuracy | 80,70% | 75,87% |
| Precision | 67,00% | 53,23% |
| Recall | 53,74% | 74,87% |
| F1 | 0,596 | 0,622 |
| ROC-AUC | 0,847 | 0,847 |
| Average Precision | 0,664 | 0,664 |

O limiar operacional foi escolhido com previsões out-of-fold do treino para
maximizar precision mantendo pelo menos 75% de recall. Ele reduz falsos
negativos de 173 para 94 no holdout.

## Calibração

No holdout, o modelo apresentou:

- Brier Score: **0,1347**;
- Log Loss: **0,4143**;
- Expected Calibration Error: **1,82%**;
- Maximum Calibration Error entre decis: **4,33%**;
- probabilidade média: **26,61%**;
- churn observado: **26,54%**.

Esses resultados indicam boa calibração agregada neste holdout. Nenhum
calibrador foi escolhido ou ajustado usando o holdout. Para uso financeiro,
recomenda-se revalidar calibração em dados temporais e externos.

## Explicabilidade global

Permutation importance por queda de ROC-AUC no holdout identificou como
principais variáveis:

1. `tenure`;
2. `contract`;
3. `total_charges`;
4. `has_long_term_contract`;
5. `monthly_charges`;
6. `online_security`;
7. `is_month_to_month`;
8. `tech_support`;
9. `multiple_lines`;
10. `internet_service`.

Importância preditiva não representa causalidade. Variáveis correlacionadas e
features derivadas podem dividir ou reduzir a importância medida por permutação.

## Uso operacional

- baixo risco: probabilidade abaixo de 0,15;
- médio risco: probabilidade entre 0,15 e 0,303;
- alto risco: probabilidade maior ou igual a 0,303;
- fila operacional: clientes ativos de médio e alto risco;
- fila por valor: cenário configurável que combina risco, cobrança, margem,
  horizonte, custo de contato e taxa de sucesso assumida.

## Riscos e limitações

- dataset público, estático e sem data de referência;
- ausência de histórico de campanhas, margem real e custo real de oferta;
- associações não devem ser interpretadas como efeitos causais;
- risco de drift em preços, produtos, canais e comportamento do cliente;
- ausência de validação externa ou temporal;
- o modelo não deve executar decisões sensíveis sem revisão humana.

## Monitoramento

O baseline em `reports/monitoring_baseline.json` permite acompanhar PSI por
variável. Recomenda-se:

- investigar PSI a partir de 0,10;
- tratar PSI a partir de 0,25 como sinal crítico;
- acompanhar ROC-AUC, Average Precision, Brier Score e recall no limiar
  operacional quando os rótulos estiverem disponíveis;
- comparar resultados de campanha por grupo de controle antes de atribuir valor
  financeiro ao modelo.

## Artefatos

- `models/churnguard_best_model.joblib`;
- `models/churnguard_production_model.joblib`;
- `src/predict_churn.py` para scoring em lote de clientes sem rótulo;
- `reports/model_diagnostics.json`;
- `reports/feature_importance.csv`;
- `reports/calibration_table.csv`;
- `reports/monitoring_baseline.json`.

# ChurnGuard — Customer Churn Prediction

Projeto de portfólio de Ciência de Dados para analisar e prever o cancelamento
de clientes de uma empresa de telecomunicações.

## Contexto de negócio

Uma empresa de telecomunicações está perdendo clientes e precisa entender quais
fatores aumentam a chance de cancelamento. Antecipar esse comportamento permite
priorizar campanhas de retenção, oferecer ações adequadas a cada perfil e usar o
orçamento de relacionamento com mais eficiência.

## Objetivo

Responder à pergunta:

> Quais clientes têm maior probabilidade de cancelar e quais fatores explicam
> esse risco?

O projeto evoluirá da preparação e exploração dos dados até a previsão de churn,
segmentação de risco e comunicação de recomendações de negócio.

## Fonte dos dados

O projeto utiliza o dataset público **Telco Customer Churn**, disponibilizado no
Kaggle. O CSV contém características demográficas, serviços contratados, tempo
de permanência, cobranças, contrato, pagamento e o indicador de churn.

Por segurança e reprodutibilidade, arquivos brutos não são versionados. Coloque
o CSV em **data/raw/**. Os nomes abaixo são reconhecidos automaticamente:

- WA_Fn-UseC_-Telco-Customer-Churn.csv
- Telco-Customer-Churn.csv

Também é possível usar outro nome por meio do argumento **--input**.

## Estrutura do projeto

~~~text
churnguard-customer-churn/
├── data/
│   ├── raw/                    # Dados originais (não versionados)
│   └── processed/              # Bases tratadas
├── notebooks/
│   ├── 01_data_understanding.ipynb
│   ├── 02_exploratory_analysis.ipynb
│   ├── 03_modeling.ipynb
│   ├── 04_model_evaluation.ipynb
│   ├── 05_risk_segmentation.ipynb
│   └── 06_model_explainability.ipynb
├── reports/
│   ├── figures/
│   ├── feature_dictionary.md
│   ├── model_comparison.csv
│   ├── model_metadata.json
│   ├── evaluation_metrics.csv
│   ├── evaluation_summary.json
│   ├── model_diagnostics.json
│   ├── model_card.md
│   ├── monitoring_baseline.json
│   ├── experiment_design.md
│   ├── risk_segment_summary.csv
│   ├── risk_segmentation.json
│   └── executive_summary.md
├── dashboard/
├── src/
│   ├── __init__.py
│   ├── make_dataset.py
│   ├── features.py
│   ├── train_model.py
│   ├── evaluate_model.py
│   ├── segment_risk.py
│   ├── model_insights.py
│   ├── retention_strategy.py
│   ├── design_experiment.py
│   ├── predict_churn.py
│   ├── export_dashboard_data.py
│   └── monitor_model.py
├── models/
├── .gitignore
├── requirements.txt
└── README.md
~~~

Preparação, entendimento dos dados, análise exploratória, feature engineering,
modelagem, avaliação, segmentação de risco e comunicação executiva estão
implementados. O Dashboard 2.0 transforma os artefatos em módulos interativos
de operação, estratégia, experimentação e monitoramento.

## Tecnologias

- Python
- pandas e NumPy
- Matplotlib, Seaborn e Plotly
- scikit-learn
- Jupyter Notebook
- joblib, openpyxl e python-dotenv
- Next.js, React, TypeScript e CSS responsivo
- Node.js 22.13 ou superior para executar o dashboard

## Status do projeto

- [x] Etapa 1 — preparação e entendimento dos dados;
- [x] Etapa 2 — análise exploratória e recomendações iniciais;
- [x] Etapa 3 — feature engineering;
- [x] Etapa 4 — modelagem e comparação por validação cruzada;
- [x] Etapa 5 — avaliação detalhada no holdout;
- [x] Etapa 6 — segmentação preditiva de risco;
- [x] Etapa 7 — dashboard e relatório executivo.
- [x] Etapa 8 — explicabilidade, calibração e model card;
- [x] Etapa 9 — priorização por valor e desenho de experimento;
- [x] Etapa 10 — baseline de monitoramento de drift.
- [x] Dashboard 2.0 — explorador de clientes, simuladores, laboratório do
  modelo, planejador A/B e monitor local de PSI.

## Como executar

Os comandos abaixo consideram PowerShell no Windows e execução a partir da raiz
do projeto:

~~~powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python src/make_dataset.py
python src/features.py
python src/train_model.py
python src/evaluate_model.py
python src/segment_risk.py
python src/model_insights.py
python src/retention_strategy.py
python src/design_experiment.py
python src/monitor_model.py --create-baseline
python src/export_dashboard_data.py
jupyter notebook
~~~

Para executar o dashboard localmente, abra outro terminal:

~~~powershell
cd dashboard
npm install
npm run dev
~~~

Depois, acesse `http://localhost:3000`. O dashboard oferece:

- visão executiva da carteira;
- fila completa com busca, filtros, ordenação, paginação e exportação;
- importação local de um novo arquivo de scoring;
- benchmark de perfis por coortes históricas out-of-fold;
- simulador financeiro de campanhas;
- laboratório interativo do limiar e dos diagnósticos do modelo;
- dimensionamento de teste A/B;
- monitor de drift por PSI com upload processado no navegador.

O dashboard é independente de backend e pode ser publicado na plataforma web
escolhida para o portfólio.

### Publicação no Netlify

O dashboard está configurado como exportação estática do Next.js. O build gera
`dashboard/out/`, com um `index.html` e todas as rotas prontas para publicação.
O `netlify.toml` na raiz do repositório já direciona o Netlify para
`churnguard-customer-churn/dashboard`, sem configuração manual de diretórios.

Os pipelines de dados criam:

~~~text
data/processed/churnguard_clean.csv
data/processed/churnguard_features.csv
data/processed/churnguard_risk_segments.csv
data/processed/churnguard_retention_priority.csv
models/churnguard_best_model.joblib
models/churnguard_production_model.joblib
dashboard/public/data/churnguard-dashboard.json
reports/model_comparison.csv
reports/model_metadata.json
reports/evaluation_metrics.csv
reports/evaluation_summary.json
reports/risk_segment_summary.csv
reports/risk_segmentation.json
reports/figures/*.png
~~~

Para informar explicitamente outro arquivo ou destino:

~~~powershell
python src/make_dataset.py --input data/raw/meu_arquivo.csv
python src/make_dataset.py --output data/processed/outra_base.csv
python src/features.py --input data/processed/churnguard_clean.csv
python src/features.py --output data/processed/outras_features.csv
~~~

## Tratamento realizado

O script **src/make_dataset.py**:

1. localiza e carrega o CSV bruto;
2. padroniza nomes de colunas em snake_case;
3. remove espaços excedentes e reconhece textos vazios como ausentes;
4. converte total_charges para tipo numérico;
5. preenche total_charges com zero quando o cliente tem tenure igual a zero;
6. usa mediana ou moda para eventuais ausências restantes nas variáveis
   explicativas;
7. valida identificadores e valores da variável alvo;
8. cria churn_binary, com Yes igual a 1 e No igual a 0;
9. salva a base tratada sem índice.

A variável alvo não é imputada: valores ausentes ou inesperados em churn
interrompem o processamento para evitar rótulos artificiais.

## Feature engineering

O script **src/features.py** valida a base limpa e cria 20 variáveis orientadas
ao negócio, incluindo:

- faixas de permanência e cobrança mensal;
- quantidade total de serviços;
- quantidade de serviços de proteção e streaming;
- indicadores de cliente novo e cliente fiel;
- indicadores de contrato mensal ou de longo prazo;
- pagamento automático e cheque eletrônico;
- presença de parceiro, dependentes, internet e fibra óptica;
- segurança online, suporte técnico e bundles de proteção e streaming.

O resultado é salvo em **data/processed/churnguard_features.csv**. O identificador
customer_id é mantido para rastreabilidade, mas deverá ser excluído do
treinamento. As definições completas estão em
**reports/feature_dictionary.md**.

## Modelagem

O script **src/train_model.py**:

1. separa 80% da base para treino e reserva 20% como holdout estratificado;
2. remove customer_id, churn e churn_binary da matriz de preditores;
3. aplica imputação pela mediana e padronização nas variáveis numéricas;
4. aplica imputação pela moda e One-Hot Encoding nas variáveis categóricas;
5. encapsula o pré-processamento dentro de cada pipeline;
6. compara Logistic Regression, Random Forest e Gradient Boosting com cinco
   folds estratificados;
7. seleciona o maior ROC-AUC médio e ajusta o vencedor somente no treino;
8. salva o pipeline, a comparação completa e os metadados reproduzíveis.

Resultados da validação cruzada:

| Modelo | ROC-AUC | Average Precision | Recall | F1 |
|---|---:|---:|---:|---:|
| Gradient Boosting | 0,8488 | 0,6685 | 0,5358 | 0,5937 |
| Logistic Regression | 0,8474 | 0,6599 | 0,7960 | 0,6303 |
| Random Forest | 0,8456 | 0,6584 | 0,7344 | 0,6324 |

Gradient Boosting foi salvo como vencedor técnico por ROC-AUC. Entretanto,
Logistic Regression possui o maior recall e Random Forest o maior F1 médio. A
seleção do Gradient Boosting foi mantida pelo critério definido no treino; os
modelos alternativos não foram usados para escolher resultados no holdout.

## Avaliação no holdout

O script **src/evaluate_model.py** escolhe um limiar operacional sem acessar o
holdout. Para isso, usa previsões out-of-fold do treino e maximiza precision
mantendo uma meta mínima de 75% de recall. Depois, avalia o pipeline uma única
vez nos 1.409 clientes reservados.

| Configuração | Limiar | Accuracy | Precision | Recall | F1 | ROC-AUC | AP |
|---|---:|---:|---:|---:|---:|---:|---:|
| Padrão | 0,500 | 80,70% | 67,00% | 53,74% | 0,596 | 0,847 | 0,664 |
| Operacional | 0,303 | 75,87% | 53,23% | 74,87% | 0,622 | 0,847 | 0,664 |

Com o limiar operacional:

- falsos negativos caem de 173 para 94;
- 79 churners adicionais são identificados;
- clientes sinalizados aumentam de 300 para 526;
- surgem 147 falsos positivos adicionais;
- o F1 melhora apesar da redução de accuracy e precision.

Essa configuração é adequada quando perder um cliente em churn custa mais do
que abordar clientes adicionais. A decisão final deve incorporar custo de
contato, valor do cliente e efetividade da oferta.

## Segmentação de risco

O script **src/segment_risk.py** gera probabilidades out-of-fold para todos os
clientes históricos. Assim, nenhuma linha é pontuada por um modelo que a
utilizou no treinamento.

Regras:

- baixo risco: probabilidade menor que 0,15;
- médio risco: probabilidade entre 0,15 e 0,303;
- alto risco: probabilidade maior ou igual ao limiar operacional de 0,303.

| Segmento | Clientes | Ativos | Probabilidade média | Churn observado |
|---|---:|---:|---:|---:|
| Baixo risco | 3.352 | 3.153 | 5,49% | 5,94% |
| Médio risco | 1.130 | 860 | 22,23% | 23,89% |
| Alto risco | 2.561 | 1.161 | 56,03% | 54,67% |

A fila de retenção contém **2.021 clientes ativos** de médio ou alto risco. Os
1.161 clientes ativos de alto risco representam **87.085,90** em cobranças
mensais observadas. O pipeline final também foi reajustado em toda a base
rotulada e salvo em **models/churnguard_production_model.joblib** para pontuar
novos clientes após o mesmo feature engineering.

As probabilidades históricas foram avaliadas no holdout com Brier Score de
**0,1347** e Expected Calibration Error de **1,82%**. A calibração agregada é boa
nesse conjunto, mas projeções financeiras ainda exigem validação temporal,
premissas reais de margem e experimentos controlados.

## Explicabilidade e calibração

O script **src/model_insights.py** reproduz exatamente o holdout reservado,
calcula permutation importance pela queda de ROC-AUC e gera uma curva de
calibração em decis. Os principais drivers globais foram:

1. tempo de permanência;
2. tipo de contrato;
3. cobrança total;
4. contrato de longo prazo;
5. cobrança mensal.

Também são gerados `reports/feature_importance.csv`,
`reports/calibration_table.csv`, `reports/model_diagnostics.json` e as figuras
correspondentes. O documento `reports/model_card.md` consolida uso pretendido,
métricas, riscos e limites.

## Priorização por valor

O script **src/retention_strategy.py** combina probabilidade, cobrança mensal,
margem, horizonte, custo de contato e taxa de sucesso assumida. Todas as
premissas são argumentos configuráveis. No cenário padrão, os 500 primeiros
clientes formam um piloto com custo de 7.500,00 e valor líquido simulado de
30.909,34.

Esses valores são proxies para planejamento e não estimativas causais. O arquivo
final é salvo em
`data/processed/churnguard_retention_value_priority.csv`.

## Experimento e monitoramento

O script **src/design_experiment.py** dimensiona um teste controlado. Com churn
histórico de 45,25% no público de médio e alto risco, redução mínima detectável
de 8 pontos percentuais, poder de 80% e 10% de perda esperada, são necessários
**660 clientes por grupo**.

O script **src/monitor_model.py** cria um baseline de distribuições e calcula PSI
quando uma nova base feature-engineered estiver disponível:

~~~powershell
python src/monitor_model.py --create-baseline
python src/monitor_model.py --input data/processed/nova_safra_features.csv
~~~

PSI abaixo de 0,10 é tratado como estável, entre 0,10 e 0,25 como atenção e a
partir de 0,25 como crítico. Se a nova base contiver `churn_binary`, o script
também calcula ROC-AUC, Average Precision, Brier Score, precision e recall.

## Scoring de novos clientes

O script **src/predict_churn.py** aceita uma base limpa sem `churn` ou
`churn_binary`, aplica o mesmo feature engineering e devolve probabilidade,
segmento, ranking e ação recomendada:

~~~powershell
python src/predict_churn.py --input data/processed/novos_clientes_limpos.csv
~~~

Se a entrada já possuir todas as features, use `--input-format features`.

## Resultados iniciais da análise exploratória

A análise em **notebooks/02_exploratory_analysis.ipynb** encontrou:

- churn geral de **26,54%**;
- churn de **42,71%** em contratos mensais e **2,83%** em contratos de dois anos;
- churn de **45,29%** para cheque eletrônico e **15,98%** para pagamentos
  automáticos;
- churn de **52,94%** entre clientes com até seis meses, contra **6,61%** após
  60 meses;
- entre clientes de internet, churn de **41,64%** sem suporte técnico e
  **15,17%** com suporte;
- um segmento prioritário com contrato mensal, cheque eletrônico e até 12 meses:
  **954 clientes**, churn de **63,10%** e risco relativo de **2,38 vezes** a
  média da carteira.

Esses resultados são associações descritivas e não demonstram causalidade.

## Perguntas de negócio

Análise exploratória, modelagem e segmentação já respondem às principais
questões analíticas e preditivas:

- Qual é a taxa geral de churn?
- Quais contratos e métodos de pagamento concentram maior churn?
- Tempo de permanência e valor mensal estão associados ao cancelamento?
- Quais serviços contratados impactam o churn?
- Quais variáveis mais explicam o cancelamento?
- Quais clientes estão em alto risco e quais ações devem ser priorizadas?

## Próximos passos

1. integrar o scoring ao CRM e atribuir responsáveis pela fila de retenção;
2. substituir as premissas do cenário pelos custos e margens reais;
3. executar o teste controlado e medir uplift incremental;
4. monitorar novas safras e definir uma política de retreinamento;
5. adicionar validação temporal e análise de equidade entre grupos.

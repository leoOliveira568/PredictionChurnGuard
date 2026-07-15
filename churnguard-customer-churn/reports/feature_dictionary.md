# ChurnGuard — Dicionário de Features

Este documento descreve as variáveis criadas por **src/features.py** a partir de
**data/processed/churnguard_clean.csv**.

## Princípios

- Nenhuma feature utiliza churn ou churn_binary em sua construção.
- customer_id é preservado somente para rastreabilidade e para a futura tabela
  de risco; deve ser excluído do treinamento.
- As variáveis originais são preservadas. A Etapa 4 decidirá quais entram em
  cada modelo e aplicará a codificação dentro de um pipeline.
- Os cortes foram definidos por interpretação de negócio e pelos padrões
  observados na EDA. Eles podem ser revisados por validação cruzada.

## Variáveis criadas

| Feature | Tipo | Definição |
|---|---|---|
| tenure_band | Categórica ordinal | Faixas de 0–6, 7–12, 13–24, 25–48, 49–60 e 61+ meses |
| monthly_charge_band | Categórica ordinal | Faixas até 35, 35–70, 70–100 e acima de 100 |
| total_services | Inteiro 0–9 | Quantidade de serviços ativos, incluindo telefonia, linhas, internet e adicionais |
| protection_services_count | Inteiro 0–4 | Soma de segurança, backup, proteção do dispositivo e suporte técnico |
| streaming_services_count | Inteiro 0–2 | Quantidade de serviços de streaming ativos |
| is_new_customer | Binária | 1 quando tenure é menor ou igual a 12 meses |
| is_loyal_customer | Binária | 1 quando tenure é maior ou igual a 49 meses |
| is_month_to_month | Binária | 1 para contrato mensal |
| has_long_term_contract | Binária | 1 para contrato de um ou dois anos |
| uses_automatic_payment | Binária | 1 para transferência bancária ou cartão automáticos |
| uses_electronic_check | Binária | 1 para cheque eletrônico |
| has_partner | Binária | Conversão da variável partner para 0/1 |
| has_dependents | Binária | Conversão da variável dependents para 0/1 |
| has_internet | Binária | 1 quando o cliente possui DSL ou fibra óptica |
| has_fiber_optic | Binária | 1 quando o serviço de internet é fibra óptica |
| has_online_security | Binária | 1 quando segurança online está ativa |
| has_tech_support | Binária | 1 quando suporte técnico está ativo |
| has_protection_bundle | Binária | 1 quando segurança online e suporte técnico estão ativos |
| has_streaming_bundle | Binária | 1 quando streaming de TV e filmes estão ativos |
| paperless_billing_binary | Binária | Conversão de paperless_billing para 0/1 |

## Saída

O pipeline gera **data/processed/churnguard_features.csv**, com:

- identificador do cliente;
- variáveis originais;
- 20 features derivadas;
- churn e churn_binary nas últimas colunas.

Na modelagem, customer_id, churn e churn_binary não devem fazer parte da matriz
de variáveis explicativas. churn_binary será usado somente como alvo.

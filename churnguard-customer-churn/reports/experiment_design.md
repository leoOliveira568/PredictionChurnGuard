# ChurnGuard — Desenho do Experimento de Retenção

## Objetivo

Medir se uma ação de retenção reduz churn de forma **incremental**, comparando um
grupo elegível que recebe a intervenção com um grupo de controle que mantém a
jornada atual.

## Hipótese e dimensionamento

- churn histórico do público elegível: **45.25%**;
- redução mínima detectável: **8.00%**;
- churn-alvo do tratamento: **37.25%**;
- significância: **5%**;
- poder estatístico: **80%**;
- perda esperada de acompanhamento: **10%**;
- amostra necessária por grupo: **660 clientes**;
- amostra total: **1,320 clientes**;
- viável com a fila atual: **Sim**.

## Execução recomendada

1. Congelar critérios de elegibilidade antes da randomização.
2. Estratificar por segmento de risco e faixa de cobrança mensal.
3. Randomizar por `customer_id`, mantendo grupos mutuamente exclusivos.
4. Registrar oferta, canal, tentativas de contato, aceite, custo e motivo de recusa.
5. Medir churn após 90 dias com análise por intenção de tratar.

## Métricas

**Primária:** churn em 90 dias.

**Secundárias:** contato, aceite, retenção incremental, custo por cliente retido e
margem incremental.

**Guardrails:** reclamações, opt-out e custo de desconto.

## Cuidados

- Não retirar do controle clientes após falha de contato.
- Não escolher a oferta vencedora apenas pela taxa de aceite.
- Não misturar clientes do mesmo indivíduo entre grupos.
- Recalcular a amostra se a métrica primária ou o público mudar.

O dimensionamento usa aproximação normal para duas proporções. A redução mínima
detectável é uma premissa de planejamento, não uma previsão do modelo.

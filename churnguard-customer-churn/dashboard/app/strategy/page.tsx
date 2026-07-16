"use client";

import { useMemo, useState } from "react";
import { useDashboardData } from "../components/DashboardProvider";
import { InfoNote, Kpi, LoadingState, PageHeader } from "../components/Ui";
import { calculateScenario, downloadCsv, formatInteger, formatMoney, formatPercent } from "../lib/analytics";

export default function StrategyPage() {
  const { data, loading, error } = useDashboardData();
  const defaults = data?.business_case.assumptions;
  const [retentionOverride, setRetentionOverride] = useState<number | null>(null);
  const [marginOverride, setMarginOverride] = useState<number | null>(null);
  const [monthsOverride, setMonthsOverride] = useState<number | null>(null);
  const [contactCostOverride, setContactCostOverride] = useState<number | null>(null);
  const [capacityOverride, setCapacityOverride] = useState<number | null>(null);
  const retentionRate = retentionOverride ?? defaults?.retention_success_rate ?? .2;
  const marginRate = marginOverride ?? defaults?.gross_margin_rate ?? .6;
  const months = monthsOverride ?? defaults?.value_horizon_months ?? 12;
  const contactCost = contactCostOverride ?? defaults?.contact_cost ?? 15;
  const capacity = capacityOverride ?? defaults?.pilot_capacity ?? 500;
  const scenario = useMemo(() => calculateScenario(data?.priority_customers ?? [], { retentionRate, marginRate, months, contactCost, capacity }), [capacity, contactCost, data, marginRate, months, retentionRate]);
  const hasSelectedCustomers = scenario.selected.length > 0;
  const reset = () => {
    setRetentionOverride(null); setMarginOverride(null); setMonthsOverride(null); setContactCostOverride(null); setCapacityOverride(null);
  };
  const exportPilot = () => downloadCsv("churnguard_piloto_retencao.csv", scenario.selected.map((customer) => ({
    scenario_rank: customer.scenarioRank, customer_id: customer.customer_id, risk_segment: customer.risk_segment,
    churn_probability: customer.churn_probability, monthly_charges: customer.monthly_charges,
    expected_preserved_margin: customer.preservedMargin, contact_cost: contactCost, scenario_net_value: customer.netValue,
    contract: customer.contract, recommended_action: customer.recommended_action,
  })));

  return (
    <main className="content-page">
      <PageHeader eyebrow="DECISÃO · CAMPANHA DE RETENÇÃO" title="Simulador de valor e capacidade" description="Transforme a fila de risco em um piloto priorizado por valor esperado, com premissas totalmente ajustáveis." action={<div className="action-row"><button className="secondary-button" onClick={reset}>Restaurar cenário</button><button className="primary-button" onClick={exportPilot} disabled={!scenario.selected.length}>Exportar piloto</button></div>} />
      {loading || error || !data ? <LoadingState error={error} /> : (
        <>
          <section className="strategy-layout">
            <article className="panel controls-panel">
              <div className="panel-head"><div><p className="section-kicker">PREMISSAS</p><h2>Parâmetros do cenário</h2></div><span>Alteração em tempo real</span></div>
              <div className="range-stack">
                <label className="range-control"><div><span>Sucesso da retenção</span><strong>{formatPercent(retentionRate)}</strong></div><input aria-label="Sucesso da retenção" type="range" min="0.05" max="0.6" step="0.01" value={retentionRate} onChange={(event) => setRetentionOverride(Number(event.target.value))} /><small>Percentual dos contatos que evitaria churn no cenário.</small></label>
                <label className="range-control"><div><span>Margem bruta</span><strong>{formatPercent(marginRate)}</strong></div><input aria-label="Margem bruta" type="range" min="0.1" max="0.9" step="0.05" value={marginRate} onChange={(event) => setMarginOverride(Number(event.target.value))} /><small>Parcela da cobrança mensal tratada como margem.</small></label>
                <label className="range-control"><div><span>Horizonte de valor</span><strong>{months} meses</strong></div><input aria-label="Horizonte de valor" type="range" min="1" max="24" step="1" value={months} onChange={(event) => setMonthsOverride(Number(event.target.value))} /></label>
                <label className="range-control"><div><span>Custo por contato</span><strong>R$ {formatMoney(contactCost)}</strong></div><input aria-label="Custo por contato" type="range" min="0" max="100" step="1" value={contactCost} onChange={(event) => setContactCostOverride(Number(event.target.value))} /></label>
                <label className="range-control"><div><span>Capacidade do piloto</span><strong>{formatInteger(capacity)}</strong></div><input aria-label="Capacidade do piloto" type="range" min="50" max={data.priority_customers.length} step="25" value={capacity} onChange={(event) => setCapacityOverride(Number(event.target.value))} /><small>É o limite operacional; apenas clientes com valor líquido esperado positivo são selecionados.</small></label>
              </div>
            </article>

            <div className="strategy-results">
              <section className="scenario-hero">
                <p>VALOR LÍQUIDO DO CENÁRIO</p><strong>R$ {formatMoney(scenario.net)}</strong><span className={!hasSelectedCustomers ? "neutral" : scenario.net >= 0 ? "positive" : "negative"}>{!hasSelectedCustomers ? "Sem clientes elegíveis" : scenario.net >= 0 ? "Cenário positivo" : "Cenário negativo"}</span>
                <div><span>ROI estimado</span><b>{scenario.roi === null ? "—" : `${scenario.roi.toFixed(2).replace(".", ",")}x`}</b></div>
              </section>
              <section className="metric-grid two compact">
                <Kpi label="Custo total" value={`R$ ${formatMoney(scenario.cost)}`} detail={`${formatInteger(scenario.selected.length)} contatos`} />
                <Kpi label="Margem preservada" value={`R$ ${formatMoney(scenario.preserved)}`} detail={`${months} meses de horizonte`} tone="green" />
                <Kpi label="Risco médio" value={hasSelectedCustomers ? formatPercent(scenario.selected.reduce((sum, row) => sum + row.churn_probability, 0) / scenario.selected.length) : "—"} detail="Clientes selecionados" tone="coral" />
                <Kpi label="Ticket médio" value={hasSelectedCustomers ? `R$ ${formatMoney(scenario.selected.reduce((sum, row) => sum + row.monthly_charges, 0) / scenario.selected.length)}` : "—"} detail="Cobrança mensal" />
              </section>
            </div>
          </section>

          <section className="panel">
            <div className="panel-head"><div><p className="section-kicker">PILOTO PRIORIZADO</p><h2>Clientes com maior valor esperado</h2></div><span>Top 10 do cenário</span></div>
            <div className="data-table-shell"><table className="data-table"><thead><tr><th>#</th><th>Cliente</th><th>Risco</th><th>Mensalidade</th><th>Margem preservada</th><th>Valor líquido</th><th>Ação</th></tr></thead><tbody>{scenario.selected.slice(0, 10).map((customer) => <tr key={customer.customer_id}><td><span className="rank-chip">{customer.scenarioRank}</span></td><td><strong>{customer.customer_id}</strong><small>{customer.contract}</small></td><td>{formatPercent(customer.churn_probability)}</td><td>R$ {formatMoney(customer.monthly_charges)}</td><td>R$ {formatMoney(customer.preservedMargin)}</td><td><strong className={customer.netValue >= 0 ? "positive-text" : "negative-text"}>R$ {formatMoney(customer.netValue)}</strong></td><td className="action-cell">{customer.recommended_action}</td></tr>)}</tbody></table></div>
          </section>
          <InfoNote>Este módulo é apoio à decisão, não previsão causal de receita. O valor depende das premissas e deve ser validado pelo uplift observado no experimento.</InfoNote>
        </>
      )}
    </main>
  );
}

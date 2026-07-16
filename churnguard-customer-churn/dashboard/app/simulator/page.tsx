"use client";

import { useMemo, useState } from "react";
import { useDashboardData } from "../components/DashboardProvider";
import { InfoNote, Kpi, LoadingState, PageHeader } from "../components/Ui";
import { formatInteger, formatMoney, formatPercent } from "../lib/analytics";
import type { CohortCustomer } from "../lib/types";

type Selection = {
  contract: string;
  tenure_band: string;
  payment_method: string;
  internet_service: string;
  tech_support: string;
  online_security: string;
};

const labels: Record<string, string> = {
  "Month-to-month": "Mensal", "One year": "Um ano", "Two year": "Dois anos",
  "01_0_6_months": "0–6 meses", "02_7_12_months": "7–12 meses", "03_13_24_months": "13–24 meses",
  "04_25_48_months": "25–48 meses", "05_49_60_months": "49–60 meses", "06_61_plus_months": "61+ meses",
  "Electronic check": "Cheque eletrônico", "Mailed check": "Cheque enviado",
  "Bank transfer (automatic)": "Transferência automática", "Credit card (automatic)": "Cartão automático",
  "Fiber optic": "Fibra óptica", "DSL": "DSL", "No": "Não", "Yes": "Sim", "No internet service": "Sem internet",
};

const initial: Selection = {
  contract: "Month-to-month", tenure_band: "01_0_6_months", payment_method: "Electronic check",
  internet_service: "Fiber optic", tech_support: "No", online_security: "No",
};
const selectionKeys = Object.keys(initial) as Array<keyof Selection>;

function cohortStats(rows: CohortCustomer[]) {
  const count = rows.length;
  return {
    count,
    averageRisk: rows.reduce((sum, row) => sum + row.churn_probability, 0) / Math.max(1, count),
    observedRate: rows.filter((row) => row.customer_status === "Churn observado").length / Math.max(1, count),
    highRiskRate: rows.filter((row) => row.risk_segment === "Alto risco").length / Math.max(1, count),
    averageCharge: rows.reduce((sum, row) => sum + row.monthly_charges, 0) / Math.max(1, count),
  };
}

export default function SimulatorPage() {
  const { data, loading, error } = useDashboardData();
  const [selection, setSelection] = useState<Selection>(initial);
  const cohorts = useMemo(() => data?.cohort_customers ?? [], [data]);
  const options = useMemo(() => Object.fromEntries(selectionKeys.map((key) => [key, [...new Set(cohorts.map((row) => row[key]))]])) as Record<keyof Selection, string[]>, [cohorts]);
  const matches = useMemo(() => cohorts.filter((row) => selectionKeys.every((key) => selection[key] === "Todos" || row[key] === selection[key])), [cohorts, selection]);
  const stats = cohortStats(matches);
  const comparisons = useMemo(() => options.contract.map((contract) => {
    const rows = cohorts.filter((row) => selectionKeys.every((key) => key === "contract" || selection[key] === "Todos" || row[key] === selection[key]) && row.contract === contract);
    return { contract, ...cohortStats(rows) };
  }), [cohorts, options.contract, selection]);
  const change = (key: keyof Selection, value: string) => setSelection((current) => ({ ...current, [key]: value }));

  return (
    <main className="content-page">
      <PageHeader eyebrow="EXPLORAÇÃO · COORTES HISTÓRICAS" title="Simulador de perfil de risco" description="Monte um perfil e compare sua probabilidade média com clientes históricos semelhantes, pontuados fora da amostra." action={<button className="secondary-button" onClick={() => setSelection(initial)}>Restaurar perfil</button>} />
      {loading || error || !data ? <LoadingState error={error} /> : (
        <>
          <section className="simulator-layout">
            <article className="panel controls-panel">
              <div className="panel-head"><div><p className="section-kicker">PERFIL DE REFERÊNCIA</p><h2>Características da coorte</h2></div><span>Filtros combinados</span></div>
              <div className="control-stack">
                {([
                  ["contract", "Contrato"], ["tenure_band", "Tempo de permanência"], ["payment_method", "Pagamento"],
                  ["internet_service", "Internet"], ["tech_support", "Suporte técnico"], ["online_security", "Segurança online"],
                ] as Array<[keyof Selection, string]>).map(([key, label]) => <label className="control" key={key}><span>{label}</span><select value={selection[key]} onChange={(event) => change(key, event.target.value)}><option value="Todos">Todos</option>{options[key].map((option) => <option value={option} key={option}>{labels[option] ?? option}</option>)}</select></label>)}
              </div>
            </article>

            <div className="simulator-results">
              <section className="risk-result-card">
                <div><p>RISCO MÉDIO DA COORTE</p><strong>{stats.count ? formatPercent(stats.averageRisk) : "—"}</strong><span className={`risk-badge ${stats.averageRisk >= data.risk.thresholds.high_risk_minimum ? "high" : stats.averageRisk >= data.risk.thresholds.medium_risk_minimum ? "medium" : "low"}`}>{stats.count ? stats.averageRisk >= data.risk.thresholds.high_risk_minimum ? "Perfil de alto risco" : stats.averageRisk >= data.risk.thresholds.medium_risk_minimum ? "Perfil de médio risco" : "Perfil de baixo risco" : "Sem correspondências"}</span></div>
                <p>{stats.count ? `${formatInteger(stats.count)} clientes históricos correspondem aos filtros.` : "Amplie os filtros para encontrar clientes comparáveis."}</p>
              </section>
              <section className="metric-grid three compact">
                <Kpi label="Churn observado" value={stats.count ? formatPercent(stats.observedRate) : "—"} detail="Taxa histórica da coorte" tone="coral" />
                <Kpi label="Alto risco" value={stats.count ? formatPercent(stats.highRiskRate) : "—"} detail="Participação prevista" />
                <Kpi label="Mensalidade média" value={stats.count ? `R$ ${formatMoney(stats.averageCharge)}` : "—"} detail="Ticket da coorte" tone="green" />
              </section>
            </div>
          </section>

          <section className="panel">
            <div className="panel-head"><div><p className="section-kicker">CENÁRIO COMPARATIVO</p><h2>Como o risco varia por contrato</h2></div><span>Demais filtros preservados</span></div>
            <div className="comparison-cards">{comparisons.map((item) => <article className={item.contract === selection.contract ? "selected" : ""} key={item.contract}><span>{labels[item.contract]}</span><strong>{item.count ? formatPercent(item.averageRisk) : "—"}</strong><small>{formatInteger(item.count)} clientes comparáveis</small><div><i style={{ width: `${item.averageRisk * 100}%` }} /></div><button onClick={() => change("contract", item.contract)}>Usar este contrato</button></article>)}</div>
          </section>

          <InfoNote>Este simulador é um benchmark de coorte, não uma previsão individual nem uma estimativa causal. Para pontuar novos clientes com o pipeline treinado, use <code>python src/predict_churn.py</code> e importe o CSV na fila.</InfoNote>
        </>
      )}
    </main>
  );
}

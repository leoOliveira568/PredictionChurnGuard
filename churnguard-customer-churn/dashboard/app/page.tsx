"use client";

import Link from "next/link";
import { useDashboardData } from "./components/DashboardProvider";
import { InfoNote, Kpi, LoadingState, PageHeader } from "./components/Ui";
import { formatInteger, formatMoney, formatPercent } from "./lib/analytics";

const driverLabels: Record<string, string> = {
  tenure: "Tempo de permanência",
  contract: "Tipo de contrato",
  total_charges: "Cobrança acumulada",
  has_long_term_contract: "Contrato de longo prazo",
  monthly_charges: "Cobrança mensal",
  online_security: "Segurança online",
  is_month_to_month: "Contrato mensal",
  tech_support: "Suporte técnico",
};

export default function Home() {
  const { data, loading, error } = useDashboardData();

  return (
    <main className="content-page">
      <PageHeader
        eyebrow="RETENTION INTELLIGENCE · VISÃO EXECUTIVA"
        title="Antecipe o churn. Priorize quem importa."
        description="Um centro de comando para transformar probabilidades de cancelamento em decisões de retenção mensuráveis."
        action={<Link className="primary-button" href="/customers">Abrir fila prioritária <span>↗</span></Link>}
      />
      {loading || error || !data ? <LoadingState error={error} /> : <ExecutiveContent data={data} />}
    </main>
  );
}

function ExecutiveContent({ data }: { data: NonNullable<ReturnType<typeof useDashboardData>["data"]> }) {
  const attention = data.risk.active_medium_risk + data.risk.active_high_risk;
  const totalActive = data.project.active_customers;
  const highShare = data.risk.active_high_risk / totalActive;
  const operational = data.evaluation.holdout_metrics.operational;
  const defaultMetrics = data.evaluation.holdout_metrics.default_0_50;
  const maxImportance = Math.max(Number.EPSILON, ...data.feature_importance.map((item) => item.importance_mean));

  return (
    <>
      <section className="hero-command">
        <div className="hero-command-copy">
          <p className="eyebrow">SINAL OPERACIONAL</p>
          <strong>{formatInteger(data.risk.active_high_risk)}</strong>
          <h2>clientes ativos em alto risco</h2>
          <p>O limiar operacional foi definido com previsões out-of-fold para encontrar mais churners sem consultar o holdout.</p>
          <div className="hero-links">
            <Link href="/strategy">Simular campanha</Link>
            <Link href="/model">Ajustar limiar</Link>
          </div>
        </div>
        <div className="signal-board">
          <div><span>Recall no holdout</span><strong>{formatPercent(Number(operational.recall))}</strong></div>
          <div><span>Limiar operacional</span><strong>{Number(data.evaluation.threshold_selection.selected_threshold).toFixed(3).replace(".", ",")}</strong></div>
          <div><span>Churners adicionais</span><strong>+{Number(operational.true_positives) - Number(defaultMetrics.true_positives)}</strong></div>
          <div><span>Calibração · ECE</span><strong>{formatPercent(data.diagnostics.calibration.expected_calibration_error, 2)}</strong></div>
        </div>
      </section>

      <section className="metric-grid four">
        <Kpi label="Clientes ativos" value={formatInteger(totalActive)} detail={`${formatPercent(totalActive / data.project.customers_total)} da base histórica`} />
        <Kpi label="Alto risco ativo" value={formatInteger(data.risk.active_high_risk)} detail={`${formatPercent(highShare)} dos clientes ativos`} tone="coral" />
        <Kpi label="Fila de retenção" value={formatInteger(data.risk.retention_priority_customers)} detail="Clientes de médio e alto risco" tone="dark" />
        <Kpi label="Exposição mensal" value={`R$ ${formatMoney(data.risk.active_high_risk_monthly_charges_exposure)}`} detail="Cobranças do grupo de alto risco" tone="green" />
      </section>

      <section className="grid-2">
        <article className="panel">
          <div className="panel-head"><div><p className="section-kicker">CARTEIRA ATIVA</p><h2>Distribuição por risco</h2></div><span>{formatInteger(totalActive)} ativos</span></div>
          <div className="segment-layout">
            <div className="risk-donut" style={{ "--low": `${data.risk.active_low_risk / totalActive * 360}deg`, "--medium": `${attention / totalActive * 360}deg` } as React.CSSProperties}>
              <div><strong>{formatPercent(attention / totalActive)}</strong><span>exigem atenção</span></div>
            </div>
            <div className="segment-legend">
              {[
                ["Baixo risco", data.risk.active_low_risk, "low"],
                ["Médio risco", data.risk.active_medium_risk, "medium"],
                ["Alto risco", data.risk.active_high_risk, "high"],
              ].map(([label, count, tone]) => <div key={String(label)}><i className={String(tone)} /><span>{label}</span><strong>{formatInteger(Number(count))}</strong><small>{formatPercent(Number(count) / totalActive)}</small></div>)}
            </div>
          </div>
        </article>

        <article className="panel">
          <div className="panel-head"><div><p className="section-kicker">EXPLICABILIDADE</p><h2>Principais drivers do modelo</h2></div><Link href="/model">Ver diagnóstico</Link></div>
          <div className="bar-list">
            {data.feature_importance.slice(0, 6).map((item) => (
              <div className="bar-item" key={item.feature}>
                <div><span>{driverLabels[item.feature] ?? item.feature}</span><strong>{item.importance_mean.toFixed(4).replace(".", ",")}</strong></div>
                <span><i style={{ width: `${Math.max(3, item.importance_mean / maxImportance * 100)}%` }} /></span>
              </div>
            ))}
          </div>
          <p className="panel-foot">Importância por permutação: queda média de ROC-AUC após embaralhar cada variável.</p>
        </article>
      </section>

      <section className="launch-grid">
        <Link href="/customers"><span>02</span><h3>Explorar clientes</h3><p>Filtre, ordene, importe e exporte a fila de risco completa.</p><b>Entrar →</b></Link>
        <Link href="/simulator"><span>03</span><h3>Simular perfil</h3><p>Compare um perfil com coortes históricas semelhantes.</p><b>Explorar →</b></Link>
        <Link href="/strategy"><span>04</span><h3>Planejar campanha</h3><p>Ajuste custo, capacidade, margem e taxa de retenção.</p><b>Simular →</b></Link>
        <Link href="/experiments"><span>06</span><h3>Desenhar teste A/B</h3><p>Dimensione tratamento e controle antes do piloto.</p><b>Calcular →</b></Link>
      </section>

      <InfoNote>Probabilidade não é causalidade. Use o ranking para priorização; valide o impacto financeiro e a retenção incremental com grupo de controle.</InfoNote>
    </>
  );
}

"use client";

import { useMemo, useState } from "react";
import { useDashboardData } from "../components/DashboardProvider";
import { InfoNote, Kpi, LoadingState, PageHeader } from "../components/Ui";
import { formatInteger, formatPercent, thresholdMetrics } from "../lib/analytics";

const featureLabels: Record<string, string> = {
  tenure: "Tempo de permanência", contract: "Tipo de contrato", total_charges: "Cobrança acumulada",
  has_long_term_contract: "Contrato de longo prazo", monthly_charges: "Cobrança mensal", online_security: "Segurança online",
  is_month_to_month: "Contrato mensal", tech_support: "Suporte técnico", multiple_lines: "Múltiplas linhas", internet_service: "Serviço de internet",
};

export default function ModelPage() {
  const { data, loading, error } = useDashboardData();
  const defaultThreshold = data?.evaluation.threshold_selection.selected_threshold ?? .303;
  const [threshold, setThreshold] = useState<number | null>(null);
  const activeThreshold = threshold ?? defaultThreshold;
  const metrics = useMemo(() => thresholdMetrics(data?.holdout_predictions ?? [], activeThreshold), [activeThreshold, data]);
  const maxImportance = Math.max(
    Number.EPSILON,
    ...(data?.feature_importance.map((item) => item.importance_mean) ?? []),
  );

  return (
    <main className="content-page">
      <PageHeader eyebrow="MACHINE LEARNING · LABORATÓRIO" title="Entenda e ajuste o modelo" description="Explore o trade-off operacional do limiar, a matriz de confusão, a calibração e os drivers do Gradient Boosting." action={<button className="secondary-button" onClick={() => setThreshold(null)}>Limiar recomendado</button>} />
      {loading || error || !data ? <LoadingState error={error} /> : (
        <>
          <section className="threshold-lab panel">
            <div className="threshold-control">
              <div><p className="section-kicker">LIMIAR OPERACIONAL</p><strong>{activeThreshold.toFixed(3).replace(".", ",")}</strong><span>{activeThreshold === defaultThreshold ? "Recomendado pelo pipeline" : "Cenário personalizado"}</span></div>
              <label><span>Mais recall</span><input aria-label="Limiar de classificação" type="range" min="0.05" max="0.8" step="0.005" value={activeThreshold} onChange={(event) => setThreshold(Number(event.target.value))} /><span>Mais precisão</span></label>
            </div>
            <div className="metric-grid four compact">
              <Kpi label="Recall" value={formatPercent(metrics.recall)} detail={`${formatInteger(metrics.truePositives)} churners encontrados`} tone="coral" />
              <Kpi label="Precisão" value={formatPercent(metrics.precision)} detail={`${formatInteger(metrics.falsePositives)} falsos positivos`} />
              <Kpi label="F1-score" value={formatPercent(metrics.f1)} detail="Equilíbrio precisão–recall" tone="green" />
              <Kpi label="Clientes sinalizados" value={formatInteger(metrics.flagged)} detail={`${formatPercent(metrics.flaggedRate)} do holdout`} tone="dark" />
            </div>
          </section>

          <section className="grid-2 model-grid">
            <article className="panel">
              <div className="panel-head"><div><p className="section-kicker">ERROS E ACERTOS</p><h2>Matriz de confusão</h2></div><span>{formatInteger(data.holdout_predictions.length)} clientes</span></div>
              <div className="confusion-wrap"><div className="axis-label vertical">REAL</div><div className="confusion-matrix"><div className="matrix-head" /><div className="matrix-head">Previsto: não</div><div className="matrix-head">Previsto: churn</div><div className="matrix-head">Real: não</div><div className="matrix-cell correct"><strong>{formatInteger(metrics.trueNegatives)}</strong><span>verdadeiros negativos</span></div><div className="matrix-cell error"><strong>{formatInteger(metrics.falsePositives)}</strong><span>falsos positivos</span></div><div className="matrix-head">Real: churn</div><div className="matrix-cell error"><strong>{formatInteger(metrics.falseNegatives)}</strong><span>falsos negativos</span></div><div className="matrix-cell correct"><strong>{formatInteger(metrics.truePositives)}</strong><span>verdadeiros positivos</span></div></div></div>
            </article>

            <article className="panel">
              <div className="panel-head"><div><p className="section-kicker">CALIBRAÇÃO</p><h2>Previsto × observado</h2></div><span>Brier {data.diagnostics.calibration.brier_score.toFixed(4).replace(".", ",")}</span></div>
              <div className="calibration-chart"><svg aria-hidden="true" className="perfect-line" preserveAspectRatio="none" viewBox="0 0 100 100"><line vectorEffect="non-scaling-stroke" x1="0" x2="100" y1="100" y2="0" /></svg>{data.calibration.map((bin) => <div className="calibration-point" key={bin.bin} title={`Previsto ${formatPercent(bin.average_probability)} · observado ${formatPercent(bin.observed_churn_rate)}`} style={{ left: `${bin.average_probability * 100}%`, bottom: `${bin.observed_churn_rate * 100}%` }}><span /></div>)}<div className="chart-y-label">Churn observado</div><div className="chart-x-label">Probabilidade média</div></div>
              <div className="chart-legend"><span><i className="point-key" />Decis de probabilidade</span><span><i className="line-key" />Calibração perfeita</span></div>
              <p className="panel-foot">ECE de {formatPercent(data.diagnostics.calibration.expected_calibration_error, 2)} no holdout. Quanto mais perto da diagonal, melhor.</p>
            </article>
          </section>

          <section className="grid-2">
            <article className="panel">
              <div className="panel-head"><div><p className="section-kicker">EXPLICABILIDADE GLOBAL</p><h2>Importância por permutação</h2></div><span>ROC-AUC</span></div>
              <div className="bar-list detailed">{data.feature_importance.slice(0, 10).map((item) => <div className="bar-item" key={item.feature}><div><span>{featureLabels[item.feature] ?? item.feature}</span><strong>{item.importance_mean.toFixed(4).replace(".", ",")}</strong></div><span><i style={{ width: `${Math.max(2, item.importance_mean / maxImportance * 100)}%` }} /></span><small>± {item.importance_std.toFixed(4).replace(".", ",")}</small></div>)}</div>
            </article>

            <article className="panel">
              <div className="panel-head"><div><p className="section-kicker">VALIDAÇÃO CRUZADA</p><h2>Comparação dos modelos</h2></div><span>5 folds</span></div>
              <div className="model-list">{data.model_comparison.map((model, index) => <article className={index === 0 ? "selected" : ""} key={String(model.model)}><div><span>{index + 1}</span><strong>{String(model.model)}</strong>{index === 0 && <small>selecionado</small>}</div><dl><div><dt>ROC-AUC</dt><dd>{formatPercent(Number(model.cv_roc_auc_mean), 2)}</dd></div><div><dt>Recall</dt><dd>{formatPercent(Number(model.cv_recall_mean), 2)}</dd></div><div><dt>F1</dt><dd>{formatPercent(Number(model.cv_f1_mean), 2)}</dd></div></dl></article>)}</div>
            </article>
          </section>
          <InfoNote>Alterar o limiar aqui recalcula as métricas sobre o holdout intocado; é uma ferramenta de compreensão. Uma decisão de produção deve ser feita com custo do erro, capacidade operacional e nova validação.</InfoNote>
        </>
      )}
    </main>
  );
}

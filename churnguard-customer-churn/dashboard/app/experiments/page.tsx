"use client";

import { useState } from "react";
import { useDashboardData } from "../components/DashboardProvider";
import { InfoNote, Kpi, LoadingState, PageHeader } from "../components/Ui";
import { experimentSampleSize, formatInteger, formatPercent } from "../lib/analytics";

export default function ExperimentsPage() {
  const { data, loading, error } = useDashboardData();
  const defaults = data?.experiment.parameters;
  const [baselineOverride, setBaselineOverride] = useState<number | null>(null);
  const [reductionOverride, setReductionOverride] = useState<number | null>(null);
  const [alphaOverride, setAlphaOverride] = useState<number | null>(null);
  const [powerOverride, setPowerOverride] = useState<number | null>(null);
  const [attritionOverride, setAttritionOverride] = useState<number | null>(null);
  const [eligibleOverride, setEligibleOverride] = useState<number | null>(null);
  const baseline = baselineOverride ?? defaults?.baseline_churn_rate ?? .4525;
  const reduction = reductionOverride ?? defaults?.minimum_detectable_reduction ?? .08;
  const alpha = alphaOverride ?? defaults?.alpha ?? .05;
  const power = powerOverride ?? defaults?.power ?? .8;
  const attrition = attritionOverride ?? defaults?.expected_attrition ?? .1;
  const eligible = eligibleOverride ?? defaults?.eligible_customers ?? 2021;
  const perGroup = experimentSampleSize(baseline, reduction, alpha, power, attrition);
  const total = perGroup === null ? null : perGroup * 2;
  const feasible = total !== null && total <= eligible;
  const reset = () => {
    setBaselineOverride(null); setReductionOverride(null); setAlphaOverride(null); setPowerOverride(null); setAttritionOverride(null); setEligibleOverride(null);
  };

  return (
    <main className="content-page">
      <PageHeader eyebrow="CAUSALIDADE · TESTE CONTROLADO" title="Planejador de experimento A/B" description="Dimensione um piloto randomizado para medir retenção incremental — a diferença que a campanha realmente causa." action={<button className="secondary-button" onClick={reset}>Restaurar desenho</button>} />
      {loading || error || !data ? <LoadingState error={error} /> : (
        <>
          <section className="experiment-layout">
            <article className="panel controls-panel">
              <div className="panel-head"><div><p className="section-kicker">PARÂMETROS ESTATÍSTICOS</p><h2>Hipótese e sensibilidade</h2></div><span>Duas proporções</span></div>
              <div className="range-stack">
                <label className="range-control"><div><span>Churn de referência</span><strong>{formatPercent(baseline)}</strong></div><input aria-label="Churn de referência" type="range" min="0.1" max="0.7" step="0.005" value={baseline} onChange={(event) => setBaselineOverride(Number(event.target.value))} /></label>
                <label className="range-control"><div><span>Redução mínima detectável</span><strong>{formatPercent(reduction)}</strong></div><input aria-label="Redução mínima detectável" type="range" min="0.01" max={Math.max(.02, baseline - .01)} step="0.005" value={Math.min(reduction, baseline - .01)} onChange={(event) => setReductionOverride(Number(event.target.value))} /><small>Diferença absoluta em pontos percentuais.</small></label>
                <label className="range-control"><div><span>Poder estatístico</span><strong>{formatPercent(power, 0)}</strong></div><input aria-label="Poder estatístico" type="range" min="0.7" max="0.95" step="0.01" value={power} onChange={(event) => setPowerOverride(Number(event.target.value))} /></label>
                <label className="range-control"><div><span>Nível de significância</span><strong>{formatPercent(alpha, 0)}</strong></div><input aria-label="Nível de significância" type="range" min="0.01" max="0.1" step="0.01" value={alpha} onChange={(event) => setAlphaOverride(Number(event.target.value))} /></label>
                <label className="range-control"><div><span>Perdas esperadas</span><strong>{formatPercent(attrition, 0)}</strong></div><input aria-label="Perdas esperadas" type="range" min="0" max="0.3" step="0.01" value={attrition} onChange={(event) => setAttritionOverride(Number(event.target.value))} /></label>
                <label className="control"><span>Clientes elegíveis</span><input type="number" min="100" max="100000" step="10" value={eligible} onChange={(event) => setEligibleOverride(Math.max(0, Number(event.target.value)))} /></label>
              </div>
            </article>

            <div className="experiment-results">
              <section className={`feasibility-card ${feasible ? "feasible" : "unfeasible"}`}>
                <span>{feasible ? "DESENHO VIÁVEL" : "CAPACIDADE INSUFICIENTE"}</span>
                <strong>{total === null ? "—" : formatInteger(total)}</strong><p>clientes necessários no total</p>
                <div><span>Disponíveis</span><b>{formatInteger(eligible)}</b></div>
                <div><span>{feasible ? "Reserva fora do teste" : "Déficit"}</span><b>{total === null ? "—" : formatInteger(Math.abs(eligible - total))}</b></div>
              </section>
              <section className="metric-grid two compact">
                <Kpi label="Tratamento" value={perGroup === null ? "—" : formatInteger(perGroup)} detail="Recebem a ação de retenção" tone="coral" />
                <Kpi label="Controle" value={perGroup === null ? "—" : formatInteger(perGroup)} detail="Operação atual, sem ação" />
                <Kpi label="Churn-alvo" value={baseline > reduction ? formatPercent(baseline - reduction) : "—"} detail={`Partindo de ${formatPercent(baseline)}`} tone="green" />
                <Kpi label="Métrica primária" value="90 dias" detail="Taxa de churn por grupo" tone="dark" />
              </section>
            </div>
          </section>

          <section className="panel experiment-protocol">
            <div className="panel-head"><div><p className="section-kicker">PROTOCOLO RECOMENDADO</p><h2>Do ranking à evidência causal</h2></div><span>Intention to treat</span></div>
            <div className="protocol-grid">
              <article><span>01</span><h3>Elegibilidade</h3><p>Congele a fila de médio e alto risco antes de iniciar contatos. Exclua clientes já em negociação.</p></article>
              <article><span>02</span><h3>Randomização</h3><p>Sorteie por customer_id, estratificando segmento de risco e faixa de cobrança mensal.</p></article>
              <article><span>03</span><h3>Tratamento</h3><p>Documente oferta, canal, tentativas, custo e aceite. Evite contaminação do controle.</p></article>
              <article><span>04</span><h3>Leitura</h3><p>Compare churn em 90 dias por intention to treat e reporte intervalo de confiança e uplift.</p></article>
            </div>
          </section>
          <InfoNote>O cálculo usa aproximação normal para duas proporções independentes. A redução mínima detectável é uma escolha de negócio, não uma previsão do efeito.</InfoNote>
        </>
      )}
    </main>
  );
}

"use client";

import { useRef, useState } from "react";
import { useDashboardData } from "../components/DashboardProvider";
import { InfoNote, Kpi, LoadingState, PageHeader } from "../components/Ui";
import { analyzeDrift, downloadCsv, formatDecimal, formatInteger, parseCsv } from "../lib/analytics";
import type { DriftResult } from "../lib/types";

export default function MonitoringPage() {
  const { data, loading, error } = useDashboardData();
  const [results, setResults] = useState<DriftResult[]>([]);
  const [filename, setFilename] = useState<string | null>(null);
  const [rowCount, setRowCount] = useState(0);
  const [uploadError, setUploadError] = useState<string | null>(null);
  const inputRef = useRef<HTMLInputElement>(null);
  const inspect = async (file?: File) => {
    if (!file || !data) return;
    try {
      const rows = parseCsv(await file.text());
      const analysis = analyzeDrift(rows, data.monitoring_baseline);
      setResults(analysis); setFilename(file.name); setRowCount(rows.length); setUploadError(null);
    } catch (reason) {
      setResults([]); setFilename(file.name); setRowCount(0);
      setUploadError(reason instanceof Error ? reason.message : "Não foi possível analisar o arquivo.");
    }
  };
  const counts = {
    stable: results.filter((row) => row.status === "Estável").length,
    attention: results.filter((row) => row.status === "Atenção").length,
    critical: results.filter((row) => row.status === "Crítico").length,
  };
  const exportReport = () => downloadCsv("churnguard_drift_report.csv", results.map((row) => ({ feature: row.feature, feature_type: row.featureType, psi: row.psi, status: row.status })));

  return (
    <main className="content-page">
      <PageHeader eyebrow="MLOPS · QUALIDADE DO MODELO" title="Monitor de drift de dados" description="Compare um lote feature-engineered com a referência de treino. O cálculo é executado no navegador; o arquivo não é enviado." action={<div className="action-row"><button className="secondary-button" onClick={() => inputRef.current?.click()}>Carregar CSV</button><button className="primary-button" disabled={!results.length} onClick={exportReport}>Exportar relatório</button><input ref={inputRef} hidden type="file" accept=".csv,text/csv" onChange={(event) => inspect(event.target.files?.[0])} /></div>} />
      {loading || error || !data ? <LoadingState error={error} /> : (
        <>
          {!results.length && !uploadError && <section className="upload-zone" onClick={() => inputRef.current?.click()}><div className="upload-icon">CSV</div><h2>Carregue uma nova safra de clientes</h2><p>O arquivo deve conter as {formatInteger(data.monitoring_baseline.feature_order.length)} features usadas pelo pipeline, com os mesmos nomes de coluna.</p><button className="primary-button">Selecionar arquivo</button><small>Referência atual: {formatInteger(data.monitoring_baseline.reference_rows)} registros de treino</small></section>}
          {uploadError && <div className="error-banner"><strong>Arquivo incompatível.</strong> {uploadError}</div>}
          {filename && <div className="file-banner"><div><span>ARQUIVO ANALISADO</span><strong>{filename}</strong><small>{rowCount ? `${formatInteger(rowCount)} linhas` : "Análise não concluída"}</small></div><button onClick={() => inputRef.current?.click()}>Trocar arquivo</button></div>}

          {results.length > 0 && <>
            <section className="metric-grid four compact">
              <Kpi label="Features estáveis" value={formatInteger(counts.stable)} detail="PSI abaixo de 0,10" tone="green" />
              <Kpi label="Em atenção" value={formatInteger(counts.attention)} detail="PSI entre 0,10 e 0,25" />
              <Kpi label="Críticas" value={formatInteger(counts.critical)} detail="PSI igual ou acima de 0,25" tone="coral" />
              <Kpi label="Maior PSI" value={formatDecimal(results[0].psi, 3)} detail={results[0].feature} tone="dark" />
            </section>
            <section className="panel drift-panel">
              <div className="panel-head"><div><p className="section-kicker">POPULATION STABILITY INDEX</p><h2>Drift por feature</h2></div><span>{formatInteger(results.length)} variáveis avaliadas</span></div>
              <div className="drift-scale"><span>0,00</span><div><i /><i /></div><span>0,10</span><span>0,25+</span></div>
              <div className="data-table-shell"><table className="data-table"><thead><tr><th>Prioridade</th><th>Feature</th><th>Tipo</th><th>PSI</th><th>Sinal</th><th>Leitura</th></tr></thead><tbody>{results.map((row, index) => <tr key={row.feature}><td><span className="rank-chip">{index + 1}</span></td><td><strong>{row.feature}</strong></td><td>{row.featureType}</td><td><div className="psi-cell"><strong>{formatDecimal(row.psi, 4)}</strong><span><i className={row.status === "Crítico" ? "critical" : row.status === "Atenção" ? "attention" : "stable"} style={{ width: `${Math.min(100, row.psi / .4 * 100)}%` }} /></span></div></td><td><span className={`status-badge ${row.status === "Crítico" ? "critical" : row.status === "Atenção" ? "attention" : "stable"}`}>{row.status}</span></td><td>{row.status === "Crítico" ? "Investigar antes de pontuar" : row.status === "Atenção" ? "Acompanhar tendência" : "Distribuição consistente"}</td></tr>)}</tbody></table></div>
            </section>
          </>}

          <section className="monitoring-guide">
            <article><span>01</span><div><h3>Gerar features</h3><p>Use o mesmo contrato de transformação de <code>src/features.py</code>.</p></div></article>
            <article><span>02</span><div><h3>Verificar drift</h3><p>Investigue PSI crítico por origem, período, canal e mudança de cadastro.</p></div></article>
            <article><span>03</span><div><h3>Medir performance</h3><p>Quando o rótulo maturar, acompanhe recall, precisão, ROC-AUC e calibração.</p></div></article>
            <article><span>04</span><div><h3>Decidir retreino</h3><p>Retreine por evidência conjunta; drift isolado não determina degradação.</p></div></article>
          </section>
          <InfoNote>PSI mede mudança de distribuição, não perda de performance por si só. O baseline usa bins e categorias definidos nos dados de referência.</InfoNote>
        </>
      )}
    </main>
  );
}

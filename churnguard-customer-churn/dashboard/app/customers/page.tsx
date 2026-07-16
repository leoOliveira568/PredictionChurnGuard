"use client";

import { useMemo, useRef, useState } from "react";
import { useDashboardData } from "../components/DashboardProvider";
import { LoadingState, PageHeader } from "../components/Ui";
import { downloadCsv, formatInteger, formatMoney, formatPercent, parseCsv } from "../lib/analytics";
import type { PriorityCustomer, RiskSegment } from "../lib/types";

const PAGE_SIZE = 25;
const risks = ["Todos", "Alto risco", "Médio risco", "Baixo risco"];

function readNumber(row: Record<string, string>, index: number, key: string, fallback = 0): number {
  const raw = row[key]?.trim();
  if (!raw) return fallback;
  const value = Number(raw);
  if (!Number.isFinite(value)) throw new Error(`Linha ${index + 2}: ${key} deve ser numérico.`);
  return value;
}

function toPriorityCustomer(row: Record<string, string>, index: number): PriorityCustomer {
  const customerId = row.customer_id?.trim();
  const probability = Number(row.churn_probability);
  const risk = row.risk_segment?.trim() as RiskSegment;
  if (!customerId || !Number.isFinite(probability) || probability < 0 || probability > 1 || !["Alto risco", "Médio risco", "Baixo risco"].includes(risk)) {
    throw new Error(`Linha ${index + 2}: customer_id, churn_probability ou risk_segment inválido.`);
  }
  const rank = readNumber(row, index, "retention_priority_rank", index + 1);
  const tenure = readNumber(row, index, "tenure");
  const monthlyCharges = readNumber(row, index, "monthly_charges");
  const totalCharges = readNumber(row, index, "total_charges");
  const totalServices = readNumber(row, index, "total_services");
  const indicators = ["is_new_customer", "is_month_to_month", "uses_electronic_check"] as const;
  const indicatorValues = Object.fromEntries(indicators.map((key) => [key, readNumber(row, index, key)])) as Record<typeof indicators[number], number>;
  if (!Number.isInteger(rank) || rank < 1) throw new Error(`Linha ${index + 2}: retention_priority_rank deve ser um inteiro positivo.`);
  if (!Number.isInteger(tenure) || tenure < 0) throw new Error(`Linha ${index + 2}: tenure deve ser um inteiro não negativo.`);
  if (monthlyCharges < 0 || totalCharges < 0) throw new Error(`Linha ${index + 2}: cobranças não podem ser negativas.`);
  if (!Number.isInteger(totalServices) || totalServices < 0) throw new Error(`Linha ${index + 2}: total_services deve ser um inteiro não negativo.`);
  if (Object.values(indicatorValues).some((value) => value !== 0 && value !== 1)) throw new Error(`Linha ${index + 2}: indicadores devem conter apenas 0 ou 1.`);
  return {
    retention_priority_rank: rank,
    customer_id: customerId,
    risk_segment: risk,
    churn_probability: probability,
    campaign_tier: row.campaign_tier || "Fila importada",
    recommended_action: row.recommended_action || "Revisar próxima melhor ação",
    contract: row.contract || "Não informado",
    tenure,
    monthly_charges: monthlyCharges,
    total_charges: totalCharges,
    payment_method: row.payment_method || "Não informado",
    internet_service: row.internet_service || "Não informado",
    tech_support: row.tech_support || "Não informado",
    online_security: row.online_security || "Não informado",
    total_services: totalServices,
    is_new_customer: indicatorValues.is_new_customer,
    is_month_to_month: indicatorValues.is_month_to_month,
    uses_electronic_check: indicatorValues.uses_electronic_check,
  };
}

export default function CustomersPage() {
  const { data, loading, error } = useDashboardData();
  const [imported, setImported] = useState<PriorityCustomer[] | null>(null);
  const [query, setQuery] = useState("");
  const [risk, setRisk] = useState("Todos");
  const [contract, setContract] = useState("Todos");
  const [payment, setPayment] = useState("Todos");
  const [sort, setSort] = useState("rank");
  const [page, setPage] = useState(1);
  const [importError, setImportError] = useState<string | null>(null);
  const fileInput = useRef<HTMLInputElement>(null);
  const queue = useMemo(() => imported ?? data?.priority_customers ?? [], [data, imported]);

  const contracts = useMemo(() => ["Todos", ...new Set(queue.map((row) => row.contract))], [queue]);
  const payments = useMemo(() => ["Todos", ...new Set(queue.map((row) => row.payment_method))], [queue]);
  const filtered = useMemo(() => {
    const normalized = query.trim().toLowerCase();
    return queue.filter((customer) =>
      (!normalized || customer.customer_id.toLowerCase().includes(normalized)) &&
      (risk === "Todos" || customer.risk_segment === risk) &&
      (contract === "Todos" || customer.contract === contract) &&
      (payment === "Todos" || customer.payment_method === payment)
    ).sort((a, b) => {
      if (sort === "risk_desc") return b.churn_probability - a.churn_probability;
      if (sort === "monthly_desc") return b.monthly_charges - a.monthly_charges;
      if (sort === "tenure_asc") return a.tenure - b.tenure;
      return a.retention_priority_rank - b.retention_priority_rank;
    });
  }, [contract, payment, query, queue, risk, sort]);
  const pages = Math.max(1, Math.ceil(filtered.length / PAGE_SIZE));
  const currentPage = Math.min(page, pages);
  const visible = filtered.slice((currentPage - 1) * PAGE_SIZE, currentPage * PAGE_SIZE);

  const updateFilter = (setter: (value: string) => void, value: string) => { setter(value); setPage(1); };
  const handleImport = async (file?: File) => {
    if (!file) return;
    try {
      const rows = parseCsv(await file.text());
      if (!rows.length) throw new Error("O CSV não possui registros.");
      const customers = rows.map(toPriorityCustomer);
      const ids = customers.map((customer) => customer.customer_id);
      if (new Set(ids).size !== ids.length) throw new Error("O CSV possui customer_id duplicado.");
      setImported(customers);
      setImportError(null); setPage(1);
    } catch (reason) { setImportError(reason instanceof Error ? reason.message : "Falha ao importar CSV."); }
  };
  const exportRows = () => downloadCsv("churnguard_fila_filtrada.csv", filtered.map((customer) => ({
    retention_priority_rank: customer.retention_priority_rank,
    customer_id: customer.customer_id,
    risk_segment: customer.risk_segment,
    churn_probability: customer.churn_probability,
    campaign_tier: customer.campaign_tier,
    recommended_action: customer.recommended_action,
    contract: customer.contract,
    tenure: customer.tenure,
    monthly_charges: customer.monthly_charges,
    payment_method: customer.payment_method,
    internet_service: customer.internet_service,
    tech_support: customer.tech_support,
    online_security: customer.online_security,
  })));

  return (
    <main className="content-page">
      <PageHeader eyebrow="OPERAÇÃO · CLIENTES EM RISCO" title="Fila prioritária de retenção" description="Pesquise, filtre e exporte a carteira. Também é possível carregar a saída do scoring batch sem enviar dados para um servidor." action={<div className="action-row"><button className="secondary-button" onClick={() => fileInput.current?.click()}>Importar scoring</button><button className="primary-button" onClick={exportRows} disabled={!filtered.length}>Exportar CSV</button><input ref={fileInput} hidden type="file" accept=".csv,text/csv" onChange={(event) => { const file = event.target.files?.[0]; event.target.value = ""; void handleImport(file); }} /></div>} />
      {loading || error || !data ? <LoadingState error={error} /> : (
        <>
          <section className="metric-grid three compact">
            <article className="metric-card"><span>Base em uso</span><strong>{formatInteger(queue.length)}</strong><small>{imported ? "Arquivo importado localmente" : "Fila gerada pelo pipeline"}</small></article>
            <article className="metric-card coral"><span>Resultado filtrado</span><strong>{formatInteger(filtered.length)}</strong><small>{formatPercent(filtered.length / Math.max(1, queue.length))} da base em uso</small></article>
            <article className="metric-card dark"><span>Risco médio filtrado</span><strong>{formatPercent(filtered.reduce((sum, row) => sum + row.churn_probability, 0) / Math.max(1, filtered.length))}</strong><small>Probabilidade média prevista</small></article>
          </section>
          {importError && <div className="error-banner">{importError}</div>}
          {imported && <div className="success-banner"><span>Arquivo importado: {formatInteger(imported.length)} clientes.</span><button onClick={() => { setImported(null); setImportError(null); }}>Voltar à fila oficial</button></div>}

          <section className="panel data-panel">
            <div className="filter-grid">
              <label className="control wide"><span>Buscar cliente</span><input value={query} onChange={(event) => updateFilter(setQuery, event.target.value)} placeholder="Ex.: 6734-GMPVK" /></label>
              <label className="control"><span>Risco</span><select value={risk} onChange={(event) => updateFilter(setRisk, event.target.value)}>{risks.map((option) => <option key={option}>{option}</option>)}</select></label>
              <label className="control"><span>Contrato</span><select value={contract} onChange={(event) => updateFilter(setContract, event.target.value)}>{contracts.map((option) => <option key={option}>{option}</option>)}</select></label>
              <label className="control"><span>Pagamento</span><select value={payment} onChange={(event) => updateFilter(setPayment, event.target.value)}>{payments.map((option) => <option key={option}>{option}</option>)}</select></label>
              <label className="control"><span>Ordenar por</span><select value={sort} onChange={(event) => setSort(event.target.value)}><option value="rank">Prioridade</option><option value="risk_desc">Maior risco</option><option value="monthly_desc">Maior cobrança</option><option value="tenure_asc">Menor tenure</option></select></label>
            </div>
            <div className="table-meta"><span>{formatInteger(filtered.length)} clientes encontrados</span><button className="text-button" onClick={() => { setQuery(""); setRisk("Todos"); setContract("Todos"); setPayment("Todos"); setSort("rank"); setPage(1); }}>Limpar filtros</button></div>
            <div className="data-table-shell">
              <table className="data-table">
                <thead><tr><th>#</th><th>Cliente</th><th>Risco previsto</th><th>Segmento</th><th>Contrato</th><th>Tenure</th><th>Mensalidade</th><th>Pagamento</th><th>Próxima ação</th></tr></thead>
                <tbody>{visible.map((customer) => <tr key={`${customer.customer_id}-${customer.retention_priority_rank}`}><td><span className="rank-chip">{customer.retention_priority_rank}</span></td><td><strong>{customer.customer_id}</strong><small>{customer.total_services} serviços</small></td><td><div className="probability-cell"><strong>{formatPercent(customer.churn_probability)}</strong><span><i style={{ width: `${customer.churn_probability * 100}%` }} /></span></div></td><td><span className={`risk-badge ${customer.risk_segment === "Alto risco" ? "high" : customer.risk_segment === "Médio risco" ? "medium" : "low"}`}>{customer.risk_segment}</span></td><td>{customer.contract}</td><td>{customer.tenure} meses</td><td>R$ {formatMoney(customer.monthly_charges)}</td><td>{customer.payment_method}</td><td className="action-cell">{customer.recommended_action}</td></tr>)}</tbody>
              </table>
              {!visible.length && <div className="empty-state">Nenhum cliente corresponde aos filtros atuais.</div>}
            </div>
            <div className="pagination"><span>Página {currentPage} de {pages}</span><div><button disabled={currentPage === 1} onClick={() => setPage(1)}>«</button><button disabled={currentPage === 1} onClick={() => setPage(currentPage - 1)}>Anterior</button><button disabled={currentPage === pages} onClick={() => setPage(currentPage + 1)}>Próxima</button><button disabled={currentPage === pages} onClick={() => setPage(pages)}>»</button></div></div>
          </section>
        </>
      )}
    </main>
  );
}

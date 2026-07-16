import type { DriftResult, HoldoutPrediction, MonitoringBaseline, PriorityCustomer, ThresholdMetrics } from "./types";

export const formatInteger = (value: number) => new Intl.NumberFormat("pt-BR", { maximumFractionDigits: 0 }).format(value);
export const formatDecimal = (value: number, digits = 2) => new Intl.NumberFormat("pt-BR", { minimumFractionDigits: digits, maximumFractionDigits: digits }).format(value);
export const formatPercent = (value: number, digits = 1) => `${formatDecimal(value * 100, digits)}%`;
export const formatMoney = (value: number) => new Intl.NumberFormat("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 2 }).format(value);

export function thresholdMetrics(rows: HoldoutPrediction[], threshold: number): ThresholdMetrics {
  let tp = 0, tn = 0, fp = 0, fn = 0;
  rows.forEach((row) => {
    const predicted = row.probability >= threshold ? 1 : 0;
    if (row.actual === 1 && predicted === 1) tp += 1;
    else if (row.actual === 0 && predicted === 0) tn += 1;
    else if (row.actual === 0 && predicted === 1) fp += 1;
    else fn += 1;
  });
  const precision = tp + fp ? tp / (tp + fp) : 0;
  const recall = tp + fn ? tp / (tp + fn) : 0;
  const specificity = tn + fp ? tn / (tn + fp) : 0;
  return {
    threshold,
    accuracy: rows.length ? (tp + tn) / rows.length : 0,
    precision,
    recall,
    f1: precision + recall ? 2 * precision * recall / (precision + recall) : 0,
    specificity,
    flagged: tp + fp,
    flaggedRate: rows.length ? (tp + fp) / rows.length : 0,
    truePositives: tp,
    trueNegatives: tn,
    falsePositives: fp,
    falseNegatives: fn,
  };
}

export type ScenarioAssumptions = { retentionRate: number; marginRate: number; months: number; contactCost: number; capacity: number };
export type ScenarioCustomer = PriorityCustomer & { riskValue: number; preservedMargin: number; netValue: number; scenarioRank: number };

export function calculateScenario(queue: PriorityCustomer[], assumptions: ScenarioAssumptions) {
  const values = Object.values(assumptions);
  if (values.some((value) => !Number.isFinite(value))) throw new Error("As premissas do cenário devem ser numéricas.");
  if (!(assumptions.retentionRate > 0 && assumptions.retentionRate <= 1)) throw new Error("A taxa de retenção deve estar entre 0 e 1.");
  if (!(assumptions.marginRate > 0 && assumptions.marginRate <= 1)) throw new Error("A margem deve estar entre 0 e 1.");
  if (!Number.isInteger(assumptions.months) || assumptions.months < 1) throw new Error("O horizonte deve ser um número inteiro positivo.");
  if (assumptions.contactCost < 0) throw new Error("O custo de contato não pode ser negativo.");
  if (!Number.isInteger(assumptions.capacity) || assumptions.capacity < 0) throw new Error("A capacidade deve ser um número inteiro não negativo.");

  const ranked: ScenarioCustomer[] = queue.map((customer) => {
    if (!Number.isFinite(customer.churn_probability) || customer.churn_probability < 0 || customer.churn_probability > 1) {
      throw new Error(`Probabilidade inválida para o cliente ${customer.customer_id}.`);
    }
    if (!Number.isFinite(customer.monthly_charges) || customer.monthly_charges < 0) {
      throw new Error(`Mensalidade inválida para o cliente ${customer.customer_id}.`);
    }
    const riskValue = customer.churn_probability * customer.monthly_charges;
    const preservedMargin = riskValue * assumptions.months * assumptions.marginRate * assumptions.retentionRate;
    return { ...customer, riskValue, preservedMargin, netValue: preservedMargin - assumptions.contactCost, scenarioRank: 0 };
  }).sort((a, b) => b.netValue - a.netValue || b.churn_probability - a.churn_probability)
    .map((customer, index) => ({ ...customer, scenarioRank: index + 1 }));
  const economicallyEligible = ranked.filter((customer) => customer.netValue > 0);
  const selected = economicallyEligible.slice(0, Math.min(assumptions.capacity, economicallyEligible.length));
  const cost = selected.length * assumptions.contactCost;
  const preserved = selected.reduce((sum, customer) => sum + customer.preservedMargin, 0);
  const net = preserved - cost;
  return { ranked, selected, cost, preserved, net, roi: cost ? net / cost : null };
}

export function parseCsv(text: string): Record<string, string>[] {
  const rows: string[][] = [];
  let row: string[] = [], field = "", quoted = false;
  const normalized = text.replace(/^\uFEFF/, "");
  for (let index = 0; index < normalized.length; index += 1) {
    const char = normalized[index];
    if (quoted) {
      if (char === '"' && normalized[index + 1] === '"') { field += '"'; index += 1; }
      else if (char === '"') quoted = false;
      else field += char;
    } else if (char === '"') quoted = true;
    else if (char === ",") { row.push(field); field = ""; }
    else if (char === "\n") { row.push(field.replace(/\r$/, "")); rows.push(row); row = []; field = ""; }
    else field += char;
  }
  if (quoted) throw new Error("O CSV possui uma coluna entre aspas que não foi fechada.");
  if (field || row.length) { row.push(field.replace(/\r$/, "")); rows.push(row); }
  const [headers, ...values] = rows.filter((candidate) => candidate.some((value) => value.trim() !== ""));
  if (!headers) return [];
  const normalizedHeaders = headers.map((header) => header.trim());
  if (normalizedHeaders.some((header) => !header)) throw new Error("O CSV possui nome de coluna vazio.");
  if (new Set(normalizedHeaders).size !== normalizedHeaders.length) throw new Error("O CSV possui nomes de coluna duplicados.");
  return values.map((valuesRow, rowIndex) => {
    if (valuesRow.length !== normalizedHeaders.length) {
      throw new Error(`Linha ${rowIndex + 2}: esperadas ${normalizedHeaders.length} colunas, recebidas ${valuesRow.length}.`);
    }
    return Object.fromEntries(normalizedHeaders.map((header, index) => [header, valuesRow[index].trim()]));
  });
}

export function downloadCsv(filename: string, rows: Array<Record<string, unknown>>) {
  if (!rows.length) return;
  const headers = Object.keys(rows[0]);
  const escape = (value: unknown) => `"${String(value ?? "").replaceAll('"', '""')}"`;
  const csv = [headers.map(escape).join(","), ...rows.map((row) => headers.map((header) => escape(row[header])).join(","))].join("\n");
  const url = URL.createObjectURL(new Blob([`\uFEFF${csv}`], { type: "text/csv;charset=utf-8" }));
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = filename;
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  window.setTimeout(() => URL.revokeObjectURL(url), 0);
}

const EPSILON = 1e-6;
function psi(expected: Record<string, number>, actual: Record<string, number>) {
  return [...new Set([...Object.keys(expected), ...Object.keys(actual)])].reduce((sum, key) => {
    const exp = Math.max(expected[key] ?? 0, EPSILON), act = Math.max(actual[key] ?? 0, EPSILON);
    return sum + (act - exp) * Math.log(act / exp);
  }, 0);
}

function statusForPsi(value: number): DriftResult["status"] { return value < .1 ? "Estável" : value < .25 ? "Atenção" : "Crítico"; }

export function analyzeDrift(rows: Record<string, string>[], baseline: MonitoringBaseline): DriftResult[] {
  if (!rows.length) throw new Error("O arquivo não possui linhas de dados.");
  const missing = baseline.feature_order.filter((feature) => !(feature in rows[0]));
  if (missing.length) throw new Error(`Features ausentes: ${missing.slice(0, 6).join(", ")}${missing.length > 6 ? "…" : ""}`);
  const results: DriftResult[] = [];
  baseline.numeric_features.forEach((feature) => {
    const profile = baseline.numeric_profiles[feature], counts: Record<string, number> = {};
    rows.forEach((row) => {
      const raw = row[feature], parsed = Number(raw);
      const key = raw === "" || !Number.isFinite(parsed) ? "__MISSING__" : `bin_${profile.cut_points.filter((cut) => parsed >= cut).length}`;
      counts[key] = (counts[key] ?? 0) + 1;
    });
    const actual = Object.fromEntries(Object.entries(counts).map(([key, value]) => [key, value / rows.length]));
    const value = psi(profile.proportions, actual);
    results.push({ feature, featureType: "Numérica", psi: value, status: statusForPsi(value) });
  });
  baseline.categorical_features.forEach((feature) => {
    const profile = baseline.categorical_profiles[feature], counts: Record<string, number> = {};
    rows.forEach((row) => {
      const raw = row[feature]; const key = raw === "" ? "__MISSING__" : profile.categories.includes(raw) ? raw : "__OTHER__";
      counts[key] = (counts[key] ?? 0) + 1;
    });
    const actual = Object.fromEntries(Object.entries(counts).map(([key, value]) => [key, value / rows.length]));
    const value = psi(profile.proportions, actual);
    results.push({ feature, featureType: "Categórica", psi: value, status: statusForPsi(value) });
  });
  return results.sort((a, b) => b.psi - a.psi);
}

export function inverseNormal(probability: number) {
  const a = [-39.6968302866538, 220.946098424521, -275.928510446969, 138.357751867269, -30.6647980661472, 2.50662827745924];
  const b = [-54.4760987982241, 161.585836858041, -155.698979859887, 66.8013118877197, -13.2806815528857];
  const c = [-0.00778489400243029, -0.322396458041136, -2.40075827716184, -2.54973253934373, 4.37466414146497, 2.93816398269878];
  const d = [0.00778469570904146, 0.32246712907004, 2.445134137143, 3.75440866190742];
  const low = .02425, high = 1 - low;
  if (probability < low) { const q = Math.sqrt(-2 * Math.log(probability)); return (((((c[0]*q+c[1])*q+c[2])*q+c[3])*q+c[4])*q+c[5]) / ((((d[0]*q+d[1])*q+d[2])*q+d[3])*q+1); }
  if (probability > high) { const q = Math.sqrt(-2 * Math.log(1-probability)); return -(((((c[0]*q+c[1])*q+c[2])*q+c[3])*q+c[4])*q+c[5]) / ((((d[0]*q+d[1])*q+d[2])*q+d[3])*q+1); }
  const q = probability - .5, r = q*q;
  return (((((a[0]*r+a[1])*r+a[2])*r+a[3])*r+a[4])*r+a[5])*q / (((((b[0]*r+b[1])*r+b[2])*r+b[3])*r+b[4])*r+1);
}

export function experimentSampleSize(baseline: number, reduction: number, alpha: number, power: number, attrition: number) {
  const treatment = baseline - reduction;
  if (![baseline, reduction, alpha, power, attrition].every(Number.isFinite)) return null;
  if (!(baseline > 0 && baseline < 1 && reduction > 0 && treatment > 0 && alpha > 0 && alpha < 1 && power > 0 && power < 1 && attrition >= 0 && attrition < 1)) return null;
  const pooled = (baseline + treatment) / 2, zAlpha = inverseNormal(1 - alpha/2), zPower = inverseNormal(power);
  const numerator = Math.pow(zAlpha*Math.sqrt(2*pooled*(1-pooled)) + zPower*Math.sqrt(baseline*(1-baseline)+treatment*(1-treatment)), 2);
  return Math.ceil(numerator / Math.pow(reduction, 2) / (1-attrition));
}

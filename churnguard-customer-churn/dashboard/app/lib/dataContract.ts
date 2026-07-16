import type { DashboardData } from "./types";

type JsonRecord = Record<string, unknown>;

function record(value: unknown, label: string): JsonRecord {
  if (!value || typeof value !== "object" || Array.isArray(value)) {
    throw new Error(`Contrato de dados inválido: ${label}.`);
  }
  return value as JsonRecord;
}

function array(value: unknown, label: string): unknown[] {
  if (!Array.isArray(value)) throw new Error(`Contrato de dados inválido: ${label}.`);
  return value;
}

function finiteNumber(value: unknown, label: string, minimum?: number, maximum?: number): number {
  if (typeof value !== "number" || !Number.isFinite(value)) {
    throw new Error(`Contrato de dados inválido: ${label} deve ser numérico.`);
  }
  if ((minimum !== undefined && value < minimum) || (maximum !== undefined && value > maximum)) {
    throw new Error(`Contrato de dados inválido: ${label} fora do intervalo esperado.`);
  }
  return value;
}

function validateUniqueCustomers(rows: unknown[], label: string): void {
  const ids = rows.map((row, index) => {
    const customer = record(row, `${label}[${index}]`);
    if (typeof customer.customer_id !== "string" || !customer.customer_id.trim()) {
      throw new Error(`Contrato de dados inválido: customer_id ausente em ${label}.`);
    }
    finiteNumber(customer.churn_probability, `${label}.churn_probability`, 0, 1);
    return customer.customer_id;
  });
  if (new Set(ids).size !== ids.length) throw new Error(`Contrato de dados inválido: customer_id duplicado em ${label}.`);
}

export function validateDashboardData(payload: unknown): DashboardData {
  const root = record(payload, "raiz");
  const project = record(root.project, "project");
  const risk = record(root.risk, "risk");
  const thresholds = record(risk.thresholds, "risk.thresholds");
  const contract = record(root.data_contract, "data_contract");
  const priorityCustomers = array(root.priority_customers, "priority_customers");
  const cohortCustomers = array(root.cohort_customers, "cohort_customers");
  const predictions = array(root.holdout_predictions, "holdout_predictions");
  const calibration = array(root.calibration, "calibration");
  const importance = array(root.feature_importance, "feature_importance");

  const totalCustomers = finiteNumber(project.customers_total, "project.customers_total", 1);
  finiteNumber(project.active_customers, "project.active_customers", 0, totalCustomers);
  const medium = finiteNumber(thresholds.medium_risk_minimum, "risk.thresholds.medium_risk_minimum", 0, 1);
  const high = finiteNumber(thresholds.high_risk_minimum, "risk.thresholds.high_risk_minimum", 0, 1);
  if (medium >= high) throw new Error("Contrato de dados inválido: os limiares de risco estão invertidos.");

  const expectedPriority = finiteNumber(contract.priority_rows, "data_contract.priority_rows", 0);
  const expectedCohort = finiteNumber(contract.cohort_rows, "data_contract.cohort_rows", 0);
  const expectedHoldout = finiteNumber(contract.holdout_rows, "data_contract.holdout_rows", 0);
  if (priorityCustomers.length !== expectedPriority || cohortCustomers.length !== expectedCohort || predictions.length !== expectedHoldout) {
    throw new Error("Contrato de dados inválido: contagens declaradas não correspondem aos arrays publicados.");
  }

  validateUniqueCustomers(priorityCustomers, "priority_customers");
  validateUniqueCustomers(cohortCustomers, "cohort_customers");
  predictions.forEach((row, index) => {
    const prediction = record(row, `holdout_predictions[${index}]`);
    finiteNumber(prediction.probability, "holdout_predictions.probability", 0, 1);
    if (prediction.actual !== 0 && prediction.actual !== 1) throw new Error("Contrato de dados inválido: actual deve conter apenas 0 ou 1.");
  });
  calibration.forEach((row, index) => {
    const bin = record(row, `calibration[${index}]`);
    finiteNumber(bin.average_probability, "calibration.average_probability", 0, 1);
    finiteNumber(bin.observed_churn_rate, "calibration.observed_churn_rate", 0, 1);
  });
  if (!importance.length) throw new Error("Contrato de dados inválido: feature_importance está vazio.");
  importance.forEach((row, index) => finiteNumber(record(row, `feature_importance[${index}]`).importance_mean, "feature_importance.importance_mean"));

  return payload as DashboardData;
}

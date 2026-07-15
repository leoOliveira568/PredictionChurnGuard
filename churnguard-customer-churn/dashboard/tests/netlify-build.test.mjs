import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import test from "node:test";

const dashboardRoot = new URL("../", import.meta.url);

test("gera páginas HTML estáticas para todas as rotas", async () => {
  for (const [path, expected] of [
    ["out/index.html", "Antecipe o churn"],
    ["out/customers/index.html", "Fila prioritária de retenção"],
    ["out/simulator/index.html", "Simulador de perfil de risco"],
    ["out/strategy/index.html", "Simulador de valor e capacidade"],
    ["out/model/index.html", "Entenda e ajuste o modelo"],
    ["out/experiments/index.html", "Planejador de experimento A/B"],
    ["out/monitoring/index.html", "Monitor de drift de dados"],
  ]) {
    const html = await readFile(new URL(path, dashboardRoot), "utf8");
    assert.match(html, new RegExp(expected), `Conteúdo ausente em ${path}`);
  }
});

test("mantém configurações coerentes na aplicação e na raiz do repositório", async () => {
  const config = await readFile(new URL("netlify.toml", dashboardRoot), "utf8");
  const rootConfig = await readFile(new URL("../../netlify.toml", dashboardRoot), "utf8");
  assert.match(config, /command\s*=\s*"npm run build"/);
  assert.match(config, /publish\s*=\s*"out"/);
  assert.match(config, /NODE_VERSION\s*=\s*"22\.13\.0"/);
  assert.match(rootConfig, /base\s*=\s*"churnguard-customer-churn\/dashboard"/);
  assert.match(rootConfig, /publish\s*=\s*"out"/);
});

test("publica o contrato de dados consumido pelo dashboard", async () => {
  const payload = JSON.parse(
    await readFile(new URL("out/data/churnguard-dashboard.json", dashboardRoot), "utf8"),
  );
  assert.equal(payload.data_contract.priority_rows, 2021);
  assert.equal(payload.priority_customers.length, payload.data_contract.priority_rows);
  assert.equal(payload.cohort_customers.length, payload.data_contract.cohort_rows);
  assert.equal(payload.holdout_predictions.length, payload.data_contract.holdout_rows);
  assert.equal(payload.data_contract.historical_scoring, "out_of_fold");
});

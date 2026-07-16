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
  assert.equal(
    new Set(payload.priority_customers.map((customer) => customer.customer_id)).size,
    payload.priority_customers.length,
  );
  assert.equal(
    new Set(payload.cohort_customers.map((customer) => customer.customer_id)).size,
    payload.cohort_customers.length,
  );
  assert.ok(payload.priority_customers.every((customer) =>
    Number.isFinite(customer.churn_probability)
    && customer.churn_probability >= 0
    && customer.churn_probability <= 1
    && Number.isFinite(customer.monthly_charges)
    && customer.monthly_charges >= 0
  ));
  assert.ok(payload.holdout_predictions.every((row) =>
    (row.actual === 0 || row.actual === 1)
    && Number.isFinite(row.probability)
    && row.probability >= 0
    && row.probability <= 1
  ));
  assert.ok(payload.calibration.every((bin) =>
    bin.average_probability >= 0
    && bin.average_probability <= 1
    && bin.observed_churn_rate >= 0
    && bin.observed_churn_rate <= 1
  ));
});

test("normaliza rotas exportadas antes de marcar a aba ativa", async () => {
  const shell = await readFile(new URL("app/components/AppShell.tsx", dashboardRoot), "utf8");
  assert.match(shell, /normalizePathname\(pathname\)/);
  assert.match(shell, /currentPath === item\.href/);
  assert.match(shell, /aria-current=\{active \? "page"/);
});

test("mantém a diagonal de calibração dentro da área do gráfico", async () => {
  const page = await readFile(new URL("app/model/page.tsx", dashboardRoot), "utf8");
  const styles = await readFile(new URL("app/globals.css", dashboardRoot), "utf8");
  assert.match(page, /<svg[^>]+className="perfect-line"[^>]+preserveAspectRatio="none"/);
  assert.match(styles, /\.perfect-line \{[^}]*inset: 0;[^}]*width: 100%;[^}]*height: 100%;/);
  assert.doesNotMatch(styles, /\.perfect-line \{[^}]*rotate\(/);
});

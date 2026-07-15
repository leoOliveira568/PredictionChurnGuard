import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import test from "node:test";

const dashboardRoot = new URL("../", import.meta.url);

test("gera a saída Next.js esperada pelo adaptador do Netlify", async () => {
  const buildId = (await readFile(new URL(".next/BUILD_ID", dashboardRoot), "utf8")).trim();
  assert.ok(buildId.length > 0);

  const manifest = JSON.parse(
    await readFile(new URL(".next/server/app-paths-manifest.json", dashboardRoot), "utf8"),
  );
  const appPaths = Object.keys(manifest);
  for (const route of [
    "/page",
    "/customers/page",
    "/simulator/page",
    "/strategy/page",
    "/model/page",
    "/experiments/page",
    "/monitoring/page",
  ]) {
    assert.ok(appPaths.includes(route), `Rota ausente do build: ${route}`);
  }
});

test("mantém uma configuração de deploy explícita para o Netlify", async () => {
  const config = await readFile(new URL("netlify.toml", dashboardRoot), "utf8");
  assert.match(config, /command\s*=\s*"npm run build"/);
  assert.match(config, /publish\s*=\s*"\.next"/);
  assert.match(config, /NODE_VERSION\s*=\s*"22\.13\.0"/);
  assert.doesNotMatch(config, /@netlify\/plugin-nextjs/);
});

test("publica o contrato de dados consumido pelo dashboard", async () => {
  const payload = JSON.parse(
    await readFile(new URL("public/data/churnguard-dashboard.json", dashboardRoot), "utf8"),
  );
  assert.equal(payload.data_contract.priority_rows, 2021);
  assert.equal(payload.priority_customers.length, payload.data_contract.priority_rows);
  assert.equal(payload.cohort_customers.length, payload.data_contract.cohort_rows);
  assert.equal(payload.holdout_predictions.length, payload.data_contract.holdout_rows);
  assert.equal(payload.data_contract.historical_scoring, "out_of_fold");
});

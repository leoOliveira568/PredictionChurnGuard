import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import test from "node:test";

async function render(pathname = "/") {
  const workerUrl = new URL("../dist/server/index.js", import.meta.url);
  workerUrl.searchParams.set("test", `${process.pid}-${Date.now()}-${pathname}`);
  const { default: worker } = await import(workerUrl.href);
  return worker.fetch(new Request(`http://localhost${pathname}`, { headers: { accept: "text/html" } }), {
    ASSETS: { fetch: async () => new Response("Not found", { status: 404 }) },
  }, { waitUntil() {}, passThroughOnException() {} });
}

test("renderiza a visão executiva do ChurnGuard", async () => {
  const response = await render();
  assert.equal(response.status, 200);
  assert.match(response.headers.get("content-type") ?? "", /^text\/html\b/i);
  const html = await response.text();
  assert.match(html, /<title>ChurnGuard — Retention Intelligence<\/title>/i);
  assert.match(html, /Antecipe o churn/);
  assert.match(html, /fila prioritária/i);
  assert.doesNotMatch(html, /codex-preview|react-loading-skeleton/);
});

for (const [pathname, expected] of [
  ["/customers", "Fila prioritária de retenção"],
  ["/simulator", "Simulador de perfil de risco"],
  ["/strategy", "Simulador de valor e capacidade"],
  ["/model", "Entenda e ajuste o modelo"],
  ["/experiments", "Planejador de experimento A/B"],
  ["/monitoring", "Monitor de drift de dados"],
]) {
  test(`renderiza a rota ${pathname}`, async () => {
    const response = await render(pathname);
    assert.equal(response.status, 200);
    assert.match(await response.text(), new RegExp(expected));
  });
}

test("publica um contrato de dados completo e reproduzível", async () => {
  const payload = JSON.parse(await readFile(new URL("../public/data/churnguard-dashboard.json", import.meta.url), "utf8"));
  assert.equal(payload.data_contract.priority_rows, 2021);
  assert.equal(payload.priority_customers.length, payload.data_contract.priority_rows);
  assert.equal(payload.cohort_customers.length, payload.data_contract.cohort_rows);
  assert.equal(payload.holdout_predictions.length, payload.data_contract.holdout_rows);
  assert.equal(payload.data_contract.historical_scoring, "out_of_fold");
});

/* Pruebas de la analítica de cartera. Sin red y con datos sintéticos:
   comprueban las cuentas, no la calidad de las cotizaciones. */

import test from "node:test";
import assert from "node:assert/strict";

import {
  pearson, buildPortfolioSeries, buildAssetSeries, riskMetrics,
  correlationMatrix, dcaSimulation, rebalanceRows,
} from "../web/js/analytics.js";

function history(start, days, base, drift = 0) {
  const out = [];
  const date = new Date(`${start}T00:00:00Z`);
  for (let index = 0; index < days; index += 1) {
    const day = new Date(date.getTime() + index * 86_400_000).toISOString().slice(0, 10);
    out.push({ d: day, c: base * (1 + drift * index) });
  }
  return out;
}

const rows = () => [
  { ticker: "AAA", value: 600, asset: { history: history("2024-01-01", 400, 100, 0.0005) } },
  { ticker: "BBB", value: 400, asset: { history: history("2024-01-01", 400, 50, 0.0002) } },
];

test("pearson detecta correlación perfecta y opuesta", () => {
  assert.equal(pearson([1, 2, 3], [2, 4, 6]), 1);
  assert.equal(pearson([1, 2, 3], [6, 4, 2]), -1);
  assert.equal(pearson([1, 2], [1]), null);
});

test("la cartera empieza en 100 y respeta los pesos", () => {
  const series = buildPortfolioSeries(rows(), { years: 2 });
  assert.ok(series);
  assert.equal(series.values[0], 100);
  assert.equal(series.observations, series.dates.length);
  assert.deepEqual(series.weights.map((weight) => Number(weight.toFixed(2))), [0.6, 0.4]);
  assert.equal(series.values.length, series.dates.length);
});

test("la cartera no usa precios futuros para el nivel base", () => {
  const delayed = [
    { ticker: "AAA", value: 500, asset: { history: history("2024-01-01", 400, 100, 0.0005) } },
    { ticker: "BBB", value: 500, asset: { history: history("2024-01-20", 380, 50, 0.0002) } },
  ];
  const series = buildPortfolioSeries(delayed, { years: 2 });
  assert.ok(series);
  // El inicio es la primera fecha común utilizable, no una fecha con un
  // precio que todavía no existía para BBB.
  assert.ok(series.start >= "2024-01-20");
  assert.equal(series.values[0], 100);
});

test("las métricas de riesgo tienen rangos razonables", () => {
  const series = buildPortfolioSeries(rows(), { years: 2 });
  const benchmark = buildAssetSeries(
    { history: history("2024-01-01", 400, 100, 0.0003) },
    series.dates,
  );
  const risk = riskMetrics(series, benchmark);
  assert.ok(risk);
  assert.ok(risk.annualVolatility > 0);
  assert.ok(risk.maxDrawdown <= 0);
  assert.ok(risk.correlation >= -1 && risk.correlation <= 1);
  assert.equal(risk.observations, series.dates.length - 1);
});

test("la matriz de correlación es simétrica y con diagonal 1", () => {
  const series = buildPortfolioSeries(rows(), { years: 2 });
  const correlation = correlationMatrix(rows(), series.dates);
  assert.ok(correlation);
  assert.equal(correlation.tickers.length, 2);
  assert.equal(correlation.matrix[0][0], 1);
  assert.equal(correlation.matrix[1][1], 1);
  assert.ok(Math.abs(correlation.matrix[0][1] - correlation.matrix[1][0]) < 1e-12);
});

test("la aportación periódica invierte exactamente lo aportado", () => {
  const series = buildPortfolioSeries(rows(), { years: 2 });
  const result = dcaSimulation(series, { monthly: 200, years: 2 });
  assert.ok(result);
  assert.equal(result.invested, result.monthly * result.contributions);
  assert.ok(result.finalValue > 0);
  assert.ok(result.contributions >= 12);
});

test("el rebalanceo reparte el valor a partes iguales", () => {
  const rebalance = rebalanceRows(rows(), 1000);
  assert.ok(rebalance);
  assert.equal(rebalance.length, 2);
  for (const row of rebalance) {
    assert.ok(Math.abs(row.targetValue - 500) < 1e-9);
    assert.ok(Math.abs(row.weight + row.delta / 1000 - row.targetWeight) < 1e-9);
  }
  assert.ok(Math.abs(rebalance.reduce((sum, row) => sum + row.delta, 0)) < 1e-9);
});

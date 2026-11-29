import assert from "node:assert/strict";
import { test } from "node:test";
import {
  beginnerMetrics,
  concentrationScenario,
  quoteAgeState,
} from "../src/features/overview/beginnerMetrics.js";
import { portfolioMetrics } from "../src/features/overview/portfolioMetrics.js";

const now = Date.parse("2026-11-28T15:00:00Z");
function position(id, value, cost = 10) {
  return {
    id,
    ticker: `TEST${id}`,
    quantity: 10,
    average_price: cost,
    value,
    quote: {
      currency: "BRL",
      change_pct: 0,
      quoted_at: "2026-11-28T14:55:00Z",
    },
  };
}

test("recuperar perda de 20% exige alta de 25%; custo ausente não altera a base", () => {
  const metrics = portfolioMetrics([position(1, 80), position(2, 320, 0)]);
  const insight = beginnerMetrics(metrics, now);
  assert.equal(insight.recoveryPct, 25);
  assert.equal(insight.costCoverage, 20);
  assert.equal(insight.needsRecovery, true);
});

test("simulação afeta apenas a maior posição e preserva o total", () => {
  const metrics = portfolioMetrics([position(1, 200), position(2, 800)]);
  assert.deepEqual(concentrationScenario(metrics, 10), {
    loss: 80,
    total: 920,
    impactPct: 8,
  });
  assert.deepEqual(concentrationScenario(metrics, 100), {
    loss: 800,
    total: 200,
    impactPct: 80,
  });
  assert.equal(concentrationScenario(metrics, -1), null);
  assert.equal(concentrationScenario(metrics, NaN), null);
  assert.equal(concentrationScenario(metrics, 101), null);
});

test("carteira vazia ou perda total não produzem retorno fictício ou infinito", () => {
  assert.equal(beginnerMetrics(portfolioMetrics(), now).costCoverage, null);
  assert.equal(concentrationScenario(portfolioMetrics(), 10), null);
  const loss = beginnerMetrics(portfolioMetrics([position(1, 0)]), now);
  assert.equal(loss.needsRecovery, true);
  assert.equal(loss.recoveryPct, null);
  assert.equal(
    beginnerMetrics(portfolioMetrics([position(1, 120)]), now).needsRecovery,
    false,
  );
});

test("horários ausentes, atrasados e no futuro são diferenciados com tolerâncias", () => {
  assert.equal(quoteAgeState(null, now), "invalid");
  assert.equal(quoteAgeState("inválido", now), "invalid");
  assert.equal(quoteAgeState("2026-11-28T14:45:00Z", now), "recent");
  assert.equal(quoteAgeState("2026-11-28T14:44:59Z", now), "stale");
  assert.equal(quoteAgeState("2026-11-28T15:03:00Z", now), "invalid");
  const recent = position(1, 100);
  const stale = position(2, 100);
  stale.quote.quoted_at = "2026-11-28T10:00:00Z";
  const invalid = position(3, 100);
  invalid.quote.quoted_at = null;
  const insight = beginnerMetrics(
    portfolioMetrics([recent, stale, invalid]),
    now,
  );
  assert.equal(insight.staleCount, 1);
  assert.equal(insight.invalidTimeCount, 1);
});

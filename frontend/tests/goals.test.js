import assert from "node:assert/strict";
import { after, test } from "node:test";
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { createServer } from "vite";
import { goalDuration } from "../src/features/goals/goalDuration.js";

const server = await createServer({
  server: { middlewareMode: true, watch: null, hmr: false, ws: false },
  appType: "custom",
});
after(() => server.close());
const { default: GoalForm } = await server.ssrLoadModule(
  "/src/features/goals/GoalForm.jsx",
);
const { default: GoalResults } = await server.ssrLoadModule(
  "/src/features/goals/GoalResults.jsx",
);
const { default: GoalContributions } = await server.ssrLoadModule(
  "/src/features/goals/GoalContributions.jsx",
);

test("prazo em anos, meses e dias com calendário e meta atingida", () => {
  assert.equal(
    goalDuration("2026-01-01", "2036-06-04"),
    "10 anos, 5 meses e 3 dias",
  );
  assert.equal(
    goalDuration("2028-01-31", "2028-02-29"),
    "0 anos, 1 meses e 0 dias",
  );
  assert.equal(goalDuration("2026-01-01", "2026-01-01"), "Meta atingida");
  assert.equal(
    goalDuration("2026-01-01", null),
    "Meta não alcançada em até 100 anos",
  );
});

test("formulário expõe os saldos adicionais, CDI e proventos sem duplicação", () => {
  const html = renderToStaticMarkup(
    createElement(GoalForm, {
      config: { rate_mode: "cdi" },
      setConfig: () => {},
      run: () => {},
    }),
  );
  for (const text of [
    "CDI anual",
    "Percentual do CDI",
    "fora da carteira",
    "Proventos líquidos",
    "elegibilidade",
    "Salvar plano",
  ])
    assert.ok(html.includes(text), text);
});

test("resultado mostra prazo, cenários e premissas mesmo sem cotação", () => {
  const result = {
    config: { target: 10000 },
    capital: 0,
    portfolio: 0,
    projection: { date: null, rows: [{ date: "2026-01-01", value: 0 }] },
    as_of: "2026-01-01",
    missing_quotes: 2,
    net_monthly_return: -1,
    anticipated_months: null,
    scenarios: [{ label: "Sem aportes", monthly_contribution: 0, date: null }],
  };
  const html = renderToStaticMarkup(createElement(GoalResults, { result }));
  for (const text of [
    "100 anos",
    "Progresso",
    "Restante",
    "Projeção parcial",
    "IOF",
    "sem inflação",
    "Cenários",
  ])
    assert.ok(html.includes(text), text);
  assert.ok(!html.includes("NaN"));
  assert.ok(!html.includes("Infinity"));
});

test("histórico informa que o aporte já está incluído no patrimônio", () => {
  const html = renderToStaticMarkup(
    createElement(GoalContributions, {
      history: [
        {
          id: 1,
          reference: "aporte-novembro",
          paid_on: "2026-11-29",
          amount: 4000,
          capital: 10000,
        },
      ],
      record: () => {},
    }),
  );
  assert.ok(html.includes("aporte-novembro"));
  assert.ok(html.includes("nunca é somado"));
  assert.ok(html.includes("Referência única"));
});

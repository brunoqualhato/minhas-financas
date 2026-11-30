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
const { default: GoalSummary } = await server.ssrLoadModule(
  "/src/features/goals/GoalSummary.jsx",
);
const { default: ImportComparison } = await server.ssrLoadModule(
  "/src/features/assets/ImportComparison.jsx",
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
    "0 anos, 1 mês e 0 dias",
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
  const html = renderToStaticMarkup(
    createElement(
      "div",
      null,
      createElement(GoalSummary, { result }),
      createElement(GoalResults, { result }),
    ),
  );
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

test("comparativo de importação exibe entradas e prazo sem afirmar depósito comprovado", () => {
  const comparison = {
    id: 1,
    created_at: "2026-11-30T12:00:00Z",
    initial_position: false,
    estimated_incoming: 4000,
    estimated_outgoing: 0,
    unpriced_changes: 0,
    changes: [
      {
        ticker: "TEST3",
        previous_quantity: 10,
        quantity: 20,
        estimated_value: 4000,
        valuation_source: "cotacao",
      },
    ],
    goal_impact: {
      previous_date: "2030-01-01",
      date: "2029-01-01",
      anticipated_months: 12,
    },
  };
  const html = renderToStaticMarkup(
    createElement(ImportComparison, { comparison }),
  );
  for (const text of [
    "Entradas estimadas",
    "4.000,00",
    "12 meses",
    "TEST3",
    "mesmo preço",
    "Não comprovam depósitos",
    "antes e depois",
  ])
    assert.ok(html.includes(text), text);
});

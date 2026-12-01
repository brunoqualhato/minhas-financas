import assert from "node:assert/strict";
import { after, test } from "node:test";
import { createElement, useState } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { createServer } from "vite";

const server = await createServer({
  server: { middlewareMode: true, watch: null, hmr: false, ws: false },
  appType: "custom",
});
after(() => server.close());
const { usePagination } = await server.ssrLoadModule(
  "/src/lib/usePagination.js",
);
const { default: Pagination } = await server.ssrLoadModule(
  "/src/components/ui/Pagination.jsx",
);

const rows = Array.from({ length: 21 }, (_, i) => ({
  id: i + 1,
  reference: `aporte-${i + 1}`,
  paid_on: "2026-11-01",
  amount: 1,
  capital: 100,
  ticker: `TEST${i + 1}`,
  previous_quantity: 1,
  quantity: 2,
  estimated_value: 10,
  valuation_source: "cotacao",
  cost: 10,
  gain: 1,
  gainPct: 10,
  name: `fonte-${i + 1}`,
  last_success: "2026-11-01T12:00:00Z",
}));
const cases = [
  ["goals/GoalContributions", { history: rows }, "aporte-10", "aporte-11"],
  [
    "assets/ImportComparison",
    { comparison: { changes: rows } },
    "TEST10",
    "TEST11",
  ],
  [
    "settings/SourcesSettings",
    { integrations: { sources: rows } },
    "fonte-5",
    "fonte-6",
  ],
  [
    "overview/ProfitLossChart",
    { metrics: { positions: rows, gain: 21 } },
    "TEST5",
    "TEST6",
  ],
];
const components = await Promise.all(
  cases.map(async ([path]) => {
    const module = await server.ssrLoadModule(`/src/features/${path}.jsx`);
    return module.default;
  }),
);

function Probe({ actions = [] }) {
  const [items, setItems] = useState(
    Array.from({ length: 21 }, (_, i) => i + 1),
  );
  const [step, setStep] = useState(0);
  const pagination = usePagination(items);
  if (step < actions.length) {
    setStep(step + 1);
    actions[step]({ pagination, setItems });
  }
  return createElement(
    "output",
    null,
    JSON.stringify({
      page: pagination.page,
      size: pagination.pageSize,
      items: pagination.pagedItems,
    }),
  );
}

function readProbe(actions) {
  const html = renderToStaticMarkup(createElement(Probe, { actions }));
  return JSON.parse(html.replace(/<[^>]+>/g, "").replaceAll("&quot;", '"'));
}

test("paginação alcança a última linha e volta à primeira ao mudar tamanho", () => {
  const goLast = ({ pagination }) => pagination.setPage(3);
  assert.deepEqual(readProbe([goLast]).items, [21]);
  const result = readProbe([
    goLast,
    ({ pagination }) => pagination.setPageSize(20),
  ]);
  assert.equal(result.page, 1);
  assert.equal(result.size, 20);
  assert.equal(result.items.length, 20);
});

test("reduzir ou esvaziar a lista nunca deixa página fora do intervalo", () => {
  const actions = [
    ({ pagination }) => pagination.setPage(3),
    ({ setItems }) => setItems([1, 2]),
  ];
  assert.deepEqual(readProbe(actions), { page: 1, size: 10, items: [1, 2] });
  assert.deepEqual(
    readProbe([...actions, ({ setItems }) => setItems([])]).items,
    [],
  );
});

test("controles acessíveis oferecem 5 itens e bloqueiam navegação nos limites", () => {
  const html = renderToStaticMarkup(
    createElement(Pagination, {
      page: 1,
      pageSize: 5,
      totalItems: 3,
    }),
  );
  assert.match(html, /<nav[^>]*aria-label="Paginação"/);
  assert.match(html, /value="5" selected=""/);
  assert.equal((html.match(/disabled=""/g) || []).length, 2);
  assert.equal(renderToStaticMarkup(createElement(Pagination)), "");
});

for (const [index, [path, props, first, hidden]] of cases.entries()) {
  test(`${path} limita os registros iniciais e mantém navegação`, () => {
    const html = renderToStaticMarkup(createElement(components[index], props));
    assert.ok(html.includes(first));
    assert.ok(!html.includes(hidden));
    assert.match(html, /aria-label="Próxima página"/);
  });
}

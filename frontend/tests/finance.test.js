import assert from "node:assert/strict";
import { after, test } from "node:test";
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { createServer } from "vite";

const server = await createServer({
  optimizeDeps: { noDiscovery: true, include: [] },
  server: { middlewareMode: true, watch: null, hmr: false, ws: false },
  appType: "custom",
});
after(() => server.close());
const { default: FinanceSummary } = await server.ssrLoadModule(
  "/src/features/finance/FinanceSummary.jsx",
);
const { default: FinanceTable } = await server.ssrLoadModule(
  "/src/features/finance/FinanceTable.jsx",
);
const { default: FinanceForm } = await server.ssrLoadModule(
  "/src/features/finance/FinanceForm.jsx",
);
const { default: Sidebar } = await server.ssrLoadModule(
  "/src/components/layout/Sidebar.jsx",
);
const entry = {
  id: 3,
  kind: "saida",
  amount: 42.9,
  category: "Alimentação",
  description: "Almoço",
  occurred_on: "2026-12-01",
  source: "telegram",
};

test("resumo mantém saldo negativo e categorias com medidor acessível", () => {
  const html = renderToStaticMarkup(
    createElement(FinanceSummary, {
      result: {
        income: 10,
        expenses: 42.9,
        balance: -32.9,
        categories: { Alimentação: 42.9 },
      },
    }),
  );
  assert.match(html, /-R\$\s*32,90/);
  assert.match(html, /<meter[^>]+aria-label="Alimentação/);
});

test("tabela mostra origem, tipo, ID e ações; vazio orienta registro pelo Telegram", () => {
  const html = renderToStaticMarkup(
    createElement(FinanceTable, { entries: [entry] }),
  );
  for (const text of [
    "telegram",
    "Saída",
    "#3",
    "42,90",
    "Editar Almoço",
    "Excluir Almoço",
  ])
    assert.ok(html.includes(text));
  const empty = renderToStaticMarkup(
    createElement(FinanceTable, { entries: [] }),
  );
  assert.match(empty, /Registre pelo Telegram/);
});

test("edição preenche valor brasileiro, data e permite categoria própria", () => {
  const html = renderToStaticMarkup(
    createElement(FinanceForm, {
      entry,
      categories: ["Alimentação"],
      timezone: "America/Sao_Paulo",
    }),
  );
  assert.match(html, /value="42,90"/);
  assert.match(html, /value="2026-12-01"/);
  assert.match(html, /list="finance-categories"/);
});

test("seletor alterna espaços e navegação financeira identifica página ativa", () => {
  const html = renderToStaticMarkup(
    createElement(Sidebar, {
      page: "finance",
      data: {},
      me: { email: "teste@example.com" },
    }),
  );
  assert.match(html, /aria-label="Espaço pessoal"/);
  assert.match(html, /<option value="finance" selected="">Minhas finanças/);
  assert.match(html, /href="\/financas" aria-current="page"/);
  assert.ok(!html.includes('href="/ativos"'));
});

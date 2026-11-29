import assert from "node:assert/strict";
import { test } from "node:test";
import { filterReports } from "../src/lib/reportFilters.js";

const items = [
  {
    id: 1,
    kind: "daily",
    status: "sent",
    body: "PETR4",
    created_at: "2026-11-01T14:00:00Z",
  },
  {
    id: 2,
    kind: "weekly",
    status: "failed",
    body: "PETR4",
    created_at: "2026-11-03T10:00:00Z",
  },
  {
    id: 3,
    kind: "daily",
    status: "failed",
    body: "VALE3",
    created_at: "2026-11-03T09:00:00-03:00",
  },
  { id: 4, kind: "daily", body: null, created_at: "2026-11-03T12:00:00Z" },
];
const filters = { search: "", kind: "all", status: "all", order: "newest" };

test("relatórios ordenam por instante e ID sem alterar a lista original", () => {
  assert.deepEqual(
    filterReports(items, filters).map((item) => item.id),
    [4, 3, 2, 1],
  );
  assert.deepEqual(
    filterReports(items, { ...filters, order: "oldest" }).map(
      (item) => item.id,
    ),
    [1, 2, 3, 4],
  );
  assert.deepEqual(
    items.map((item) => item.id),
    [1, 2, 3, 4],
  );
});

test("tipo, status e busca combinam, ignorando espaços, caixa e acentos", () => {
  const result = filterReports(items, {
    ...filters,
    kind: "daily",
    status: "failed",
    search: "  FECHAMENTO DIARIO  ",
  });
  assert.deepEqual(
    result.map((item) => item.id),
    [3],
  );
  assert.deepEqual(
    filterReports(items, { ...filters, search: "petr4", status: "sent" }).map(
      (item) => item.id,
    ),
    [1],
  );
  assert.deepEqual(filterReports(items, { ...filters, kind: "monthly" }), []);
});

test("ausência de registro de envio não vira status enviado ou pendente", () => {
  assert.deepEqual(
    filterReports(items, { ...filters, status: "unavailable" }).map(
      (item) => item.id,
    ),
    [4],
  );
  assert.deepEqual(filterReports(items, { ...filters, status: "pending" }), []);
});

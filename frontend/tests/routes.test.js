import assert from "node:assert/strict";
import { test } from "node:test";
import { NAV } from "../src/lib/constants.js";
import {
  PAGE_PATHS,
  followPage,
  navigatePage,
  observeRoute,
  pageFromPath,
} from "../src/lib/routes.js";

function browserAt(path) {
  const browser = new EventTarget();
  browser.location = new URL(path, "http://localhost:8000");
  const history = [browser.location.pathname];
  let index = 0;
  browser.history = {
    pushState(_state, _unused, pathname) {
      history.splice(++index, history.length, pathname);
      browser.location.pathname = pathname;
    },
    back() {
      index = Math.max(0, index - 1);
      browser.location.pathname = history[index];
      browser.dispatchEvent(new Event("popstate"));
    },
    forward() {
      index = Math.min(history.length - 1, index + 1);
      browser.location.pathname = history[index];
      browser.dispatchEvent(new Event("popstate"));
    },
  };
  return browser;
}

test("todas as telas têm rotas únicas e aceitam entrada direta ou barra final", () => {
  const pages = [...NAV.map(([page]) => page), "settings", "treasury"];
  assert.equal(new Set(Object.values(PAGE_PATHS)).size, pages.length);
  for (const page of pages) {
    assert.equal(pageFromPath(PAGE_PATHS[page]), page);
    assert.equal(pageFromPath(`${PAGE_PATHS[page]}/`), page);
  }
  assert.equal(pageFromPath("/nao-existe"), "notFound");
  assert.equal(pageFromPath("/api/goals"), "notFound");
  assert.equal(pageFromPath("/objetivos/qualquer"), "notFound");
});

test("navegação atualiza a URL, recarga mantém tela e voltar/avançar notificam", () => {
  const browser = browserAt("/objetivos");
  const seen = [];
  const cleanup = observeRoute((page) => seen.push(page), browser);
  assert.equal(navigatePage("assets", browser), "assets");
  assert.equal(browser.location.pathname, "/ativos");
  assert.equal(pageFromPath(browser.location.pathname), "assets");
  navigatePage("assets", browser);
  browser.history.back();
  assert.equal(browser.location.pathname, "/objetivos");
  browser.history.forward();
  assert.deepEqual(seen, ["goals", "assets"]);
  cleanup();
  browser.history.back();
  assert.deepEqual(seen, ["goals", "assets"]);
  assert.equal(navigatePage("invalido", browser), "goals");
});

test("links preservam abrir em nova aba, teclas modificadoras e botão do meio", () => {
  const seen = [];
  const event = {
    button: 0,
    preventDefault() {
      seen.push("prevented");
    },
  };
  const navigate = (page) => seen.push(page);
  for (const modifier of ["ctrlKey", "metaKey", "shiftKey", "altKey"])
    followPage({ ...event, [modifier]: true }, "goals", navigate);
  followPage({ ...event, button: 1 }, "goals", navigate);
  assert.deepEqual(seen, []);
  followPage(event, "goals", navigate);
  assert.deepEqual(seen, ["prevented", "goals"]);
});

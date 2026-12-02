export const PAGE_PATHS = {
  overview: "/",
  finance: "/financas",
  goals: "/objetivos",
  assets: "/ativos",
  alerts: "/alertas",
  events: "/proventos",
  documents: "/documentos",
  queue: "/fila",
  reports: "/relatorios",
  history: "/historico",
  treasury: "/tesouro",
  settings: "/configuracoes",
};

export function pageFromPath(pathname) {
  const path = pathname.replace(/\/+$/, "") || "/";
  return (
    Object.keys(PAGE_PATHS).find((page) => PAGE_PATHS[page] === path) ||
    "notFound"
  );
}

export function navigatePage(page, browser = window) {
  const path = PAGE_PATHS[page];
  if (!path) return pageFromPath(browser.location.pathname);
  if (browser.location.pathname !== path)
    browser.history.pushState(null, "", path);
  return page;
}

export function observeRoute(onChange, browser = window) {
  const update = () => onChange(pageFromPath(browser.location.pathname));
  browser.addEventListener("popstate", update);
  return () => browser.removeEventListener("popstate", update);
}

export function followPage(event, page, navigate) {
  if (
    event.button !== 0 ||
    event.metaKey ||
    event.ctrlKey ||
    event.shiftKey ||
    event.altKey
  )
    return;
  event.preventDefault();
  navigate(page);
}

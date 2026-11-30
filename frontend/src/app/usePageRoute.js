import { useCallback, useEffect, useState } from "react";
import { navigatePage, observeRoute, pageFromPath } from "../lib/routes.js";

export default function usePageRoute() {
  const [page, setPage] = useState(() =>
    pageFromPath(window.location.pathname),
  );
  useEffect(() => observeRoute(setPage), []);
  const navigate = useCallback((next) => setPage(navigatePage(next)), []);
  return { page, navigate };
}

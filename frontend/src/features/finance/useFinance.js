import { useCallback, useEffect, useState } from "react";
import { api } from "../../services/api.js";

export function localDate(timezone) {
  return new Intl.DateTimeFormat("en-CA", {
    timeZone: timezone,
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  }).format(new Date());
}

export default function useFinance(timezone) {
  const [month, setMonth] = useState(() => localDate(timezone).slice(0, 7));
  const [result, setResult] = useState(null);
  const [error, setError] = useState("");
  const [version, setVersion] = useState(0);
  const refresh = useCallback(() => setVersion((v) => v + 1), []);
  useEffect(() => {
    const controller = new AbortController();
    if (!month) return;
    api(`/finance?month=${encodeURIComponent(month)}`, {
      signal: controller.signal,
    })
      .then((response) => {
        setResult(response);
        setError("");
      })
      .catch((e) => {
        if (e.name !== "AbortError") setError(e.message);
      });
    return () => controller.abort();
  }, [month, version]);
  useEffect(() => {
    const id = setInterval(refresh, 30000);
    return () => clearInterval(id);
  }, [refresh]);
  async function remove(entry) {
    try {
      await api(`/finance/entries/${entry.id}`, { method: "DELETE" });
      refresh();
    } catch (e) {
      setError(e.message);
      throw e;
    }
  }
  return { month, setMonth, result, error, refresh, remove };
}

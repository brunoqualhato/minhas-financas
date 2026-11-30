import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "../../services/api.js";
import { initialGoal } from "./goalDuration.js";

function validateConfig(config) {
  return Object.entries(config).every(([key, value]) => {
    if (["rate_mode", "receivable_date"].includes(key)) return Boolean(value);
    return typeof value === "number" && Number.isFinite(value);
  });
}

export default function useGoal(data) {
  const simulation = useRef(null);
  const [attempt, setAttempt] = useState(0);
  const [loading, setLoading] = useState(true);
  const [config, setConfig] = useState(null);
  const [result, setResult] = useState(null);
  const [history, setHistory] = useState([]);
  const [saved, setSaved] = useState(false);
  const [preview, setPreview] = useState(false);
  const [extra, setExtra] = useState(0);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const load = useCallback((response) => {
    if (response) {
      setResult(response);
      setHistory(response.history);
      setSaved(true);
    }
    setConfig((current) => current || response?.config || initialGoal());
  }, []);
  useEffect(() => {
    const controller = new AbortController();
    const draft = simulation.current;
    const request = draft
      ? api("/goals/simulate", {
          method: "POST",
          body: draft,
          signal: controller.signal,
        })
      : api("/goals", { signal: controller.signal });
    request
      .then((response) => {
        if (controller.signal.aborted) return;
        setError("");
        if (draft) setResult(response);
        else load(response);
        setPreview(Boolean(draft));
      })
      .catch((err) => {
        if (err.name !== "AbortError") setError(err.message);
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });
    return () => controller.abort();
  }, [data, load, attempt]);

  async function run(action) {
    setBusy(true);
    setError("");
    try {
      if (!validateConfig(config))
        throw new Error("Preencha todos os valores numéricos.");
      const saving = action === "save";
      const response = await api(saving ? "/goals" : "/goals/simulate", {
        method: saving ? "PUT" : "POST",
        body: saving ? config : { config, extra },
      });
      if (saving) {
        simulation.current = null;
        load(response);
        setExtra(0);
      } else {
        simulation.current = { config, extra };
        setResult(response);
      }
      setPreview(!saving);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function record(body) {
    setBusy(true);
    setError("");
    try {
      await api("/goals/contributions", { method: "POST", body });
      simulation.current = null;
      load(await api("/goals"));
      setPreview(false);
      return true;
    } catch (err) {
      setError(err.message);
      return false;
    } finally {
      setBusy(false);
    }
  }
  return {
    loading,
    retry: () => {
      setLoading(true);
      setAttempt((value) => value + 1);
    },
    config,
    setConfig,
    result,
    history,
    saved,
    preview,
    extra,
    setExtra,
    busy,
    error,
    run,
    record,
  };
}

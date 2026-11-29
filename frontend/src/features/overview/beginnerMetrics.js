export function quoteAgeState(timestamp, now) {
  const time = timestamp ? Date.parse(timestamp) : NaN;
  if (!Number.isFinite(time) || time > now + 120_000) return "invalid";
  return now - time > 900_000 ? "stale" : "recent";
}

export function beginnerMetrics(metrics, now = Date.now()) {
  const known = metrics.positions.filter((asset) => asset.cost !== null);
  const knownValue = known.reduce((sum, asset) => sum + asset.value, 0);
  const needsRecovery = metrics.gain !== null && metrics.gain < 0;
  return {
    largest: metrics.positions[0] || null,
    costCoverage: metrics.total > 0 ? (knownValue / metrics.total) * 100 : null,
    needsRecovery,
    recoveryPct:
      needsRecovery && knownValue > 0
        ? ((metrics.cost - knownValue) / knownValue) * 100
        : null,
    staleCount: metrics.positions.filter(
      (asset) => quoteAgeState(asset.quote.quoted_at, now) === "stale",
    ).length,
    invalidTimeCount: metrics.positions.filter(
      (asset) => quoteAgeState(asset.quote.quoted_at, now) === "invalid",
    ).length,
  };
}

export function concentrationScenario(metrics, dropPct) {
  if (!Number.isFinite(dropPct) || dropPct < 0 || dropPct > 100) return null;
  const largest = metrics.positions[0];
  if (!largest || metrics.total <= 0) return null;
  const loss = (largest.value * dropPct) / 100;
  return {
    loss,
    total: metrics.total - loss,
    impactPct: (loss / metrics.total) * 100,
  };
}

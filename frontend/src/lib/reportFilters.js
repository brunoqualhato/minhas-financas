export const REPORT_KINDS = {
  demand: "Resumo sob demanda",
  daily: "Fechamento diário",
  weekly: "Resumo semanal",
  monthly: "Resumo mensal",
};

export const REPORT_STATUSES = {
  pending: "Na fila",
  sending: "Enviando",
  sent: "Enviado",
  retry: "Nova tentativa",
  failed: "Falhou",
  uncertain: "Entrega incerta",
  expired: "Expirado",
  demo: "Exemplo",
  unavailable: "Sem registro de envio",
};

function normalize(value) {
  return value
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .toLowerCase()
    .trim();
}

function timestamp(item) {
  return Date.parse(item.created_at) || 0;
}

export function filterReports(items, { search, kind, status, order }) {
  const term = normalize(search);
  const filtered = items.filter((item) => {
    if (kind !== "all" && item.kind !== kind) return false;
    if (status !== "all" && (item.status || "unavailable") !== status)
      return false;
    return normalize(
      `${REPORT_KINDS[item.kind] || item.kind} ${item.body || ""}`,
    ).includes(term);
  });
  const direction = order === "oldest" ? 1 : -1;
  return filtered.sort(
    (a, b) => direction * (timestamp(a) - timestamp(b) || a.id - b.id),
  );
}

function shiftMonths(day, months) {
  const result = new Date(
    Date.UTC(day.getUTCFullYear(), day.getUTCMonth() + months, 1),
  );
  const last = new Date(
    Date.UTC(result.getUTCFullYear(), result.getUTCMonth() + 1, 0),
  ).getUTCDate();
  result.setUTCDate(Math.min(day.getUTCDate(), last));
  return result;
}

export function goalDuration(start, end) {
  if (!end) return "Meta não alcançada em até 100 anos";
  const from = new Date(`${start}T00:00:00Z`);
  const to = new Date(`${end}T00:00:00Z`);
  if (to <= from) return "Meta atingida";
  let months =
    (to.getUTCFullYear() - from.getUTCFullYear()) * 12 +
    to.getUTCMonth() -
    from.getUTCMonth();
  if (shiftMonths(from, months) > to) months -= 1;
  const days = Math.round((to - shiftMonths(from, months)) / 86400000);
  const years = Math.floor(months / 12);
  const rest = months % 12;
  return `${years} ${years === 1 ? "ano" : "anos"}, ${rest} ${rest === 1 ? "mês" : "meses"} e ${days} ${days === 1 ? "dia" : "dias"}`;
}

export function initialGoal() {
  return {
    target: 1000000,
    monthly_contribution: 200,
    rate_mode: "monthly",
    monthly_return: 0,
    cdi_annual: 0,
    cdi_percent: 100,
    tax_percent: 0,
    fixed_income: 0,
    other_funds: 0,
    cash: 0,
    receivables: 0,
    receivable_date: new Date().toLocaleDateString("en-CA", {
      timeZone: "America/Sao_Paulo",
    }),
  };
}

export function goalDate(value) {
  if (!value) return "Sem data estimada";
  return new Date(`${value}T12:00:00`).toLocaleDateString("pt-BR", {
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
  });
}

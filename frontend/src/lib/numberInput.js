export function parseBrazilianNumber(text) {
  const value = text.replace(/R\$|%|\s/g, "");
  if (!value) return "";
  if (!/^-?(?:\d+|\d{1,3}(?:\.\d{3})+)(?:,\d{0,8})?$/.test(value)) return NaN;
  return Number(value.replace(/\./g, "").replace(",", "."));
}

export function formatInputNumber(value, digits = 2) {
  if (value === "" || !Number.isFinite(value)) return "";
  return value.toLocaleString("pt-BR", {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  });
}

export function numberInputError(value, { min, max }) {
  if (value === "") return "";
  if (!Number.isFinite(value))
    return "Informe um número válido, com vírgula para os centavos.";
  if (min !== undefined && value < min)
    return `Informe um valor a partir de ${formatInputNumber(min)}.`;
  if (max !== undefined && value > max)
    return `Informe um valor até ${formatInputNumber(max)}.`;
  return "";
}

import Field from "../../components/ui/Field.jsx";
import Button from "../../components/ui/Button.jsx";

const FIELDS = [
  ["target", "Meta em reais", 0.01, 1000000000000],
  ["monthly_contribution", "Aporte mensal planejado (R$)", 0, 1000000000],
  ["monthly_return", "Retorno mensal bruto (%)", -99.99, 100],
  ["cdi_annual", "CDI anual informado (%)", 0, 100],
  ["cdi_percent", "Percentual do CDI (%)", 0, 500],
  ["tax_percent", "Desconto estimado sobre juros positivos (%)", 0, 100],
  [
    "fixed_income",
    "Saldo atual de renda fixa fora da carteira (R$)",
    0,
    1000000000000,
  ],
  ["other_funds", "Saldo de fundos fora da carteira (R$)", 0, 1000000000000],
  ["cash", "Caixa disponível fora da carteira (R$)", 0, 1000000000000],
  [
    "receivables",
    "Proventos líquidos confirmados a receber (R$)",
    0,
    1000000000,
  ],
];

export default function GoalForm({ config, setConfig, busy, run }) {
  function update(key, value) {
    setConfig((current) => ({ ...current, [key]: value }));
  }
  return (
    <form
      onSubmit={(event) => {
        event.preventDefault();
        run("save");
      }}
    >
      <h3>Objetivo e premissas</h3>
      <p>
        Os saldos manuais devem excluir tudo que já está nos ativos da carteira.
        Atualize-os após cada aporte ou resgate.
      </p>
      <div className="form-grid">
        <Field label="Rentabilidade utilizada">
          <select
            value={config.rate_mode}
            onChange={(e) => update("rate_mode", e.target.value)}
          >
            <option value="monthly">Taxa mensal</option>
            <option value="cdi">CDI informado manualmente</option>
          </select>
        </Field>
        {FIELDS.map(([key, label, min, max]) => (
          <Field key={key} label={label}>
            <input
              type="number"
              required
              min={min}
              max={max}
              step="0.01"
              value={config[key]}
              disabled={
                (key === "monthly_return" && config.rate_mode === "cdi") ||
                (key.startsWith("cdi_") && config.rate_mode !== "cdi")
              }
              onChange={(e) =>
                update(key, e.target.value === "" ? "" : Number(e.target.value))
              }
            />
          </Field>
        ))}
        <Field label="Data de recebimento dos proventos confirmados">
          <input
            type="date"
            required
            value={config.receivable_date}
            onChange={(e) => update("receivable_date", e.target.value)}
          />
        </Field>
      </div>
      <p>
        Confirme elegibilidade, valor líquido e data no calendário de Proventos.
        Eventos não são somados automaticamente. Recebimentos anteriores a hoje
        são excluídos: reconcilie-os no caixa ou na carteira.
      </p>
      <div className="button-row">
        <Button disabled={busy}>Salvar plano</Button>
        <Button
          secondary
          type="button"
          disabled={busy}
          onClick={() => run("preview")}
        >
          Simular alterações
        </Button>
      </div>
    </form>
  );
}

import Field from "../../components/ui/Field.jsx";
import Button from "../../components/ui/Button.jsx";
import NumberInput from "../../components/ui/NumberInput.jsx";

const FIELDS = {
  target: ["Meta em reais", 0.01, 1e12],
  monthly_contribution: ["Aporte mensal planejado (R$)", 0, 1e9],
  monthly_return: ["Retorno mensal bruto (%)", -99.99, 100, "%"],
  cdi_annual: ["CDI anual informado (%)", 0, 100, "%"],
  cdi_percent: ["Percentual do CDI (%)", 0, 500, "%"],
  tax_percent: ["Desconto estimado sobre juros positivos (%)", 0, 100, "%"],
  fixed_income: ["Renda fixa fora da carteira (R$)", 0, 1e12],
  other_funds: ["Fundos fora da carteira (R$)", 0, 1e12],
  cash: ["Caixa fora da carteira (R$)", 0, 1e12],
  receivables: ["Proventos líquidos confirmados a receber (R$)", 0, 1e9],
};

function NumberFields({ keys, config, update }) {
  return (
    <div className="form-grid">
      {keys.map((key) => {
        const [label, min, max, unit] = FIELDS[key];
        return (
          <Field key={key} label={label}>
            <NumberInput
              required
              value={config[key]}
              min={min}
              max={max}
              unit={unit}
              onValueChange={(value) => update(key, value)}
            />
          </Field>
        );
      })}
    </div>
  );
}

export default function GoalForm({
  config,
  setConfig,
  busy,
  run,
  extra,
  setExtra,
}) {
  function update(key, value) {
    setConfig((current) => ({ ...current, [key]: value }));
  }
  return (
    <form
      className="goal-form"
      onSubmit={(event) => {
        event.preventDefault();
        run("save");
      }}
    >
      <div className="goal-section-heading">
        <div>
          <span className="eyebrow">SEU PLANO</span>
          <h3>Objetivo e premissas</h3>
          <p>
            Defina seu destino. A carteira entra no cálculo automaticamente.
          </p>
        </div>
      </div>
      <NumberFields
        keys={["target", "monthly_contribution"]}
        config={config}
        update={update}
      />
      <Field label="Rentabilidade utilizada">
        <select
          value={config.rate_mode}
          onChange={(e) => update("rate_mode", e.target.value)}
        >
          <option value="monthly">Taxa mensal da carteira</option>
          <option value="cdi">CDI informado manualmente</option>
        </select>
      </Field>
      <NumberFields
        keys={
          config.rate_mode === "cdi"
            ? ["cdi_annual", "cdi_percent"]
            : ["monthly_return"]
        }
        config={config}
        update={update}
      />
      <details className="goal-advanced">
        <summary>Saldos complementares, proventos e impostos</summary>
        <p className="goal-note">
          Os saldos manuais devem excluir tudo que já está nos ativos da
          carteira. Atualize-os após cada aporte ou resgate.
        </p>
        <NumberFields
          keys={[
            "fixed_income",
            "other_funds",
            "cash",
            "receivables",
            "tax_percent",
          ]}
          config={config}
          update={update}
        />
        <Field label="Data de recebimento dos proventos confirmados">
          <input
            type="date"
            required
            value={config.receivable_date}
            onChange={(e) => update("receivable_date", e.target.value)}
          />
        </Field>
        <p className="goal-note">
          Confirme elegibilidade, valor líquido e data no calendário de
          Proventos. Eventos não são somados automaticamente. Recebimentos
          anteriores a hoje são excluídos: reconcilie-os no caixa ou na
          carteira.
        </p>
      </details>
      <div className="goal-extra">
        <Field
          label="Simular aporte extra agora (R$)"
          note="Teste quanto tempo você pode antecipar. Este valor não altera sua carteira."
        >
          <NumberInput
            value={extra ?? 0}
            min={0}
            max={1e9}
            onValueChange={setExtra}
          />
        </Field>
      </div>
      <div className="button-row">
        <Button disabled={busy}>{busy ? "Calculando…" : "Salvar plano"}</Button>
        <Button
          secondary
          type="button"
          disabled={busy}
          onClick={(event) => {
            if (event.currentTarget.form.reportValidity()) run("preview");
          }}
        >
          Simular alterações
        </Button>
      </div>
      <p className="goal-note">
        Simule ou salve para atualizar o resultado. O plano original é
        preservado para comparação.
      </p>
    </form>
  );
}

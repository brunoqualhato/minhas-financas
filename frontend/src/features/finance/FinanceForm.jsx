import { useState } from "react";
import Button from "../../components/ui/Button.jsx";
import Field from "../../components/ui/Field.jsx";
import Modal from "../../components/ui/Modal.jsx";
import NumberInput from "../../components/ui/NumberInput.jsx";
import ErrorBox from "../../components/ui/ErrorBox.jsx";
import { api } from "../../services/api.js";
import { localDate } from "./useFinance.js";

function initialForm(entry, timezone) {
  const values = entry || {
    kind: "saida",
    amount: 0,
    category: "Alimentação",
    description: "",
    occurred_on: localDate(timezone),
  };
  const form = Object.fromEntries(
    ["kind", "amount", "category", "description", "occurred_on"].map((key) => [
      key,
      values[key],
    ]),
  );
  return { ...form, amount: Number(form.amount) };
}

export default function FinanceForm({
  entry,
  categories,
  timezone,
  onClose,
  onSaved,
}) {
  const [form, setForm] = useState(() => initialForm(entry, timezone));
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const change = (key, value) =>
    setForm((current) => ({ ...current, [key]: value }));
  async function save(event) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      const path = entry ? `/finance/entries/${entry.id}` : "/finance/entries";
      await api(path, { method: entry ? "PUT" : "POST", body: form });
      onSaved();
      onClose();
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }
  return (
    <Modal
      title={entry ? "Editar lançamento" : "Novo lançamento"}
      onClose={() => {
        if (!busy) onClose();
      }}
    >
      <form onSubmit={save}>
        <ErrorBox error={error} />
        <div className="form-grid">
          <Field label="Tipo">
            <select
              value={form.kind}
              onChange={(e) => change("kind", e.target.value)}
            >
              <option value="saida">Saída</option>
              <option value="entrada">Entrada</option>
            </select>
          </Field>
          <Field label="Valor em reais">
            <NumberInput
              required
              min={0.01}
              max={999999999}
              value={form.amount}
              onValueChange={(v) => change("amount", v)}
            />
          </Field>
          <Field label="Categoria">
            <input
              required
              maxLength={60}
              list="finance-categories"
              value={form.category}
              onChange={(e) => change("category", e.target.value)}
            />
            <datalist id="finance-categories">
              {categories.map((c) => (
                <option key={c} value={c} />
              ))}
            </datalist>
          </Field>
          <Field label="Data">
            <input
              required
              type="date"
              value={form.occurred_on}
              onChange={(e) => change("occurred_on", e.target.value)}
            />
          </Field>
          <Field label="Descrição">
            <input
              required
              maxLength={200}
              value={form.description}
              onChange={(e) => change("description", e.target.value)}
            />
          </Field>
        </div>
        <div className="modal-footer">
          <Button type="button" secondary disabled={busy} onClick={onClose}>
            Cancelar
          </Button>
          <Button type="submit" disabled={busy}>
            {busy ? "Salvando…" : "Salvar lançamento"}
          </Button>
        </div>
      </form>
    </Modal>
  );
}

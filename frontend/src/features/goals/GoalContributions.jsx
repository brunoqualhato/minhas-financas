import Pagination from "../../components/ui/Pagination.jsx";
import { usePagination } from "../../lib/usePagination.js";
import NumberInput from "../../components/ui/NumberInput.jsx";
import { useState } from "react";
import Field from "../../components/ui/Field.jsx";
import Button from "../../components/ui/Button.jsx";
import { money } from "../../lib/formatters.js";
import { initialGoal, goalDate as date } from "./goalDuration.js";

export default function GoalContributions({ history, record, busy }) {
  const pagination = usePagination(history);
  const [amount, setAmount] = useState(0);
  const [reference, setReference] = useState("");
  return (
    <section className="panel goal-panel">
      <h3>Aportes efetivamente realizados</h3>
      <p>
        Primeiro atualize as quantidades em Meus ativos ou os saldos manuais e
        salve o plano. Este histórico é informativo e nunca é somado ao
        patrimônio novamente. Não registra valorização como aporte.
      </p>
      <form
        onSubmit={async (event) => {
          event.preventDefault();
          const form = event.currentTarget;
          const fields = Object.fromEntries(new FormData(form));
          if (await record({ ...fields, amount })) {
            form.reset();
            setReference("");
            setAmount(0);
          }
        }}
      >
        <div className="form-grid">
          <Field label="Referência única do aporte">
            <input
              name="reference"
              required
              maxLength="80"
              value={reference}
              onChange={(e) => setReference(e.target.value)}
              placeholder="Ex.: transferência de novembro"
            />
          </Field>
          <Field label="Valor realizado (R$)">
            <NumberInput
              name="amount"
              required
              min={0.01}
              max={1e9}
              value={amount}
              onValueChange={setAmount}
            />
          </Field>
          <Field label="Data do aporte">
            <input
              name="paid_on"
              type="date"
              required
              max={initialGoal().receivable_date}
              defaultValue={initialGoal().receivable_date}
            />
          </Field>
        </div>
        <Button disabled={busy}>
          Registrar aporte já incluído no patrimônio
        </Button>
      </form>
      <div className="table-scroll">
        <table>
          <thead>
            <tr>
              <th>Data</th>
              <th>Referência</th>
              <th>Aporte</th>
              <th>Patrimônio ao registrar</th>
            </tr>
          </thead>
          <tbody>
            {pagination.pagedItems.map((entry) => (
              <tr key={entry.id}>
                <td>{date(entry.paid_on)}</td>
                <td>{entry.reference}</td>
                <td>{money(entry.amount)}</td>
                <td>{money(entry.capital)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <Pagination
        page={pagination.page}
        pageSize={pagination.pageSize}
        totalItems={pagination.totalItems}
        onPageChange={pagination.setPage}
        onPageSizeChange={pagination.setPageSize}
      />
      {!history.length && <p>Nenhum aporte registrado.</p>}
    </section>
  );
}

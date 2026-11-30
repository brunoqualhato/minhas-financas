import Button from "../../components/ui/Button.jsx";
import Field from "../../components/ui/Field.jsx";
import useGoal from "./useGoal.js";
import GoalForm from "./GoalForm.jsx";
import GoalResults from "./GoalResults.jsx";
import GoalContributions from "./GoalContributions.jsx";

export default function GoalsPage({ data }) {
  const goal = useGoal(data);
  return (
    <>
      {goal.error && (
        <div className="error-box" role="alert">
          {goal.error}
        </div>
      )}
      {!goal.config ? (
        goal.loading ? (
          <p>Carregando objetivo financeiro…</p>
        ) : (
          <Button onClick={goal.retry}>Tentar carregar novamente</Button>
        )
      ) : (
        <section className="panel">
          <GoalForm {...goal} />
          <Field
            label="Simular aporte extra agora (R$)"
            note="Só na simulação; para um aporte realizado, atualize a carteira e registre no histórico."
          >
            <input
              type="number"
              min="0"
              max="1000000000"
              step="0.01"
              value={goal.extra}
              onChange={(e) => goal.setExtra(Number(e.target.value))}
            />
          </Field>
          <p>
            Alterações nos campos só entram no resultado ao simular ou salvar.
            Salvar mantém a referência original. Uma meta diferente suspende a
            comparação de antecipação.
          </p>
        </section>
      )}
      {goal.result && (
        <GoalResults result={goal.result} preview={goal.preview} />
      )}
      {goal.saved && (
        <GoalContributions
          history={goal.history}
          record={goal.record}
          busy={goal.busy}
        />
      )}
    </>
  );
}

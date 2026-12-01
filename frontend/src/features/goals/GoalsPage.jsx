import Pagination from "../../components/ui/Pagination.jsx";
import { usePagination } from "../../lib/usePagination.js";
import { Upload, Wallet } from "lucide-react";
import Button from "../../components/ui/Button.jsx";
import ImportComparison from "../assets/ImportComparison.jsx";
import { money } from "../../lib/formatters.js";
import useGoal from "./useGoal.js";
import GoalForm from "./GoalForm.jsx";
import GoalSummary from "./GoalSummary.jsx";
import GoalResults from "./GoalResults.jsx";
import GoalContributions from "./GoalContributions.jsx";
import "../../styles/goals.css";

function GoalEditor({ goal }) {
  if (goal.config) return <GoalForm {...goal} />;
  if (goal.loading) return <p>Carregando objetivo financeiro…</p>;
  return <Button onClick={goal.retry}>Tentar carregar novamente</Button>;
}

function ImportHistory({ imports }) {
  const pagination = usePagination(imports.slice(1), 5);
  if (imports.length < 2) return null;
  return (
    <details className="panel goal-panel goal-advanced">
      <summary>Histórico das últimas importações ({imports.length})</summary>
      {pagination.pagedItems.map((comparison) => (
        <ImportComparison key={comparison.id} comparison={comparison} compact />
      ))}
      <Pagination
        page={pagination.page}
        pageSize={pagination.pageSize}
        totalItems={pagination.totalItems}
        onPageChange={pagination.setPage}
        onPageSizeChange={pagination.setPageSize}
      />
    </details>
  );
}

export default function GoalsPage({ data, setModal }) {
  const goal = useGoal(data);
  const imports = goal.result?.imports || [];
  const latest = data.latest_import || imports[0];
  return (
    <div className="goals-page">
      <div className="goal-toolbar">
        <p>Seu plano acompanha as posições da carteira após cada importação.</p>
        <Button
          secondary
          icon={Upload}
          onClick={() => setModal({ type: "import-b3" })}
        >
          Atualizar carteira B3
        </Button>
      </div>
      {goal.error && (
        <div className="error-box" role="alert">
          {goal.error}
        </div>
      )}
      {goal.result ? (
        <GoalSummary result={goal.result} preview={goal.preview} />
      ) : (
        <section className="goal-summary goal-intro">
          <Wallet size={28} />
          <div>
            <span className="eyebrow">SUA CARTEIRA JÁ ESTÁ AQUI</span>
            <h2>{money(data.total)} em investimentos</h2>
            <p>
              Defina sua meta abaixo para descobrir quanto tempo falta. Ações e
              fundos cotados em BRL entram automaticamente.
            </p>
          </div>
        </section>
      )}
      {latest && <ImportComparison comparison={latest} />}
      <div className="goal-workspace">
        <section className="panel goal-panel">
          <GoalEditor goal={goal} />
        </section>
        <div className="goal-analysis">
          {goal.result ? (
            <GoalResults result={goal.result} />
          ) : (
            <section className="panel goal-panel goal-empty">
              <span className="eyebrow">O PRÓXIMO PASSO É SEU</span>
              <h3>Transforme sua carteira em um plano</h3>
              <p>
                Informe a meta e o aporte mensal. Ao salvar, você verá o prazo,
                cenários e a evolução mês a mês.
              </p>
              <p>
                As próximas importações comparam quantidades e mostram o impacto
                na meta automaticamente, sem somar o mesmo dinheiro duas vezes.
              </p>
            </section>
          )}
        </div>
      </div>
      <ImportHistory imports={imports} />
      {goal.saved && (
        <GoalContributions
          history={goal.history}
          record={goal.record}
          busy={goal.busy}
        />
      )}
    </div>
  );
}

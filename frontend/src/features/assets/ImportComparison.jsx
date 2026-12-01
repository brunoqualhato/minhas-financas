import Pagination from "../../components/ui/Pagination.jsx";
import { usePagination } from "../../lib/usePagination.js";
import { ArrowDownLeft, ArrowUpRight, Clock3 } from "lucide-react";
import { money, date, percentage } from "../../lib/formatters.js";
import { goalDate } from "../goals/goalDuration.js";

const quantity = (value) =>
  value.toLocaleString("pt-BR", { maximumFractionDigits: 8 });

function ImportHeading({ comparison }) {
  return (
    <div className="goal-section-heading">
      <div>
        <span className="eyebrow">CARTEIRA ATUALIZADA</span>
        <h3>
          {comparison.initial_position
            ? "Primeira posição importada"
            : "O que mudou na última importação"}
        </h3>
        <p>
          {date(comparison.created_at)} · Comparação com a posição anterior ao
          envio
        </p>
      </div>
      <span className="goal-tag">
        {comparison.changes.length}{" "}
        {comparison.changes.length === 1
          ? "posição alterada"
          : "posições alteradas"}
      </span>
    </div>
  );
}

function ImportChanges({ changes }) {
  const pagination = usePagination(changes);
  return (
    <details>
      <summary>Ver quantidades antes e depois</summary>
      <div className="table-scroll">
        <table>
          <thead>
            <tr>
              <th>Ativo</th>
              <th>Antes</th>
              <th>Depois</th>
              <th>Diferença estimada</th>
              <th>Base de avaliação</th>
            </tr>
          </thead>
          <tbody>
            {pagination.pagedItems.map((row) => (
              <tr key={row.ticker}>
                <td>
                  <strong>{row.ticker}</strong>
                </td>
                <td>{quantity(row.previous_quantity)}</td>
                <td>{quantity(row.quantity)}</td>
                <td>
                  {row.estimated_value === null
                    ? "Não disponível"
                    : money(row.estimated_value)}
                </td>
                <td>
                  {
                    {
                      cotacao: "Cotação em BRL",
                      custo: "Custo informado · fora da projeção",
                      ausente: "Sem preço",
                    }[row.valuation_source]
                  }
                </td>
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
    </details>
  );
}

export default function ImportComparison({ comparison, compact = false }) {
  if (!comparison) return null;
  const impact = comparison.goal_impact;
  return (
    <section
      className="import-comparison"
      aria-label="Comparativo da importação"
    >
      <ImportHeading comparison={comparison} />
      <div className="import-metrics">
        <div>
          <ArrowDownLeft size={17} />
          <span>Entradas estimadas</span>
          <strong>{money(comparison.estimated_incoming)}</strong>
        </div>
        <div>
          <ArrowUpRight size={17} />
          <span>Saídas estimadas</span>
          <strong>{money(comparison.estimated_outgoing)}</strong>
        </div>
        <div>
          <Clock3 size={17} />
          <span>Efeito no prazo da meta</span>
          <strong>
            {impact?.anticipated_months == null
              ? "Sem comparação"
              : `${percentage(impact.anticipated_months).replace("%", "")} meses`}
          </strong>
        </div>
      </div>
      {impact && (
        <p>
          Chegada antes: {goalDate(impact.previous_date)} → após importar:{" "}
          <strong>{goalDate(impact.date)}</strong>. Meses positivos indicam
          antecipação; negativos, atraso. Premissas da meta mantidas no instante
          da importação.
        </p>
      )}
      {!comparison.changes.length && (
        <p>
          Nenhuma mudança de quantidade. Reimportar a mesma posição não gera um
          novo aporte.
        </p>
      )}
      <p className="goal-note">
        Estimativas pela diferença de quantidade ao mesmo preço, sem tratar
        oscilação de mercado como aporte. Compras, vendas, transferências e
        eventos societários podem alterar as posições. Não comprovam depósitos e
        nunca são somadas novamente ao patrimônio.
      </p>
      {comparison.unpriced_changes > 0 && (
        <p role="status">
          {comparison.unpriced_changes} alterações sem preço ou custo: valores
          estimados parciais.
        </p>
      )}
      {!compact && <ImportChanges changes={comparison.changes} />}
    </section>
  );
}

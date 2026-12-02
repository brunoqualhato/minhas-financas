import { Pencil, Trash2 } from "lucide-react";
import IconButton from "../../components/ui/IconButton.jsx";
import Empty from "../../components/ui/Empty.jsx";
import Pagination from "../../components/ui/Pagination.jsx";
import { usePagination } from "../../lib/usePagination.js";
import { date, money } from "../../lib/formatters.js";

export default function FinanceTable({ entries, edit, remove }) {
  const paging = usePagination(entries);
  if (!entries.length)
    return (
      <Empty title="Nenhum lançamento encontrado">
        Registre pelo Telegram ou adicione seu primeiro lançamento aqui.
      </Empty>
    );
  return (
    <>
      <div className="finance-table-scroll">
        <table className="finance-table">
          <caption>Lançamentos financeiros do período</caption>
          <thead>
            <tr>
              <th>Data</th>
              <th>Descrição</th>
              <th>Categoria</th>
              <th>Origem</th>
              <th>Valor</th>
              <th>Ações</th>
            </tr>
          </thead>
          <tbody>
            {paging.pagedItems.map((entry) => (
              <tr key={entry.id}>
                <td>{date(entry.occurred_on)}</td>
                <td>
                  <strong>{entry.description}</strong>
                  <small>
                    #{entry.id} ·{" "}
                    {entry.kind === "entrada" ? "Entrada" : "Saída"}
                  </small>
                </td>
                <td>{entry.category}</td>
                <td>{entry.source}</td>
                <td
                  className={
                    entry.kind === "entrada"
                      ? "finance-income"
                      : "finance-expense"
                  }
                >
                  {entry.kind === "entrada" ? "+" : "−"} {money(entry.amount)}
                </td>
                <td>
                  <IconButton
                    label={`Editar ${entry.description}`}
                    onClick={() => edit(entry)}
                  >
                    <Pencil size={16} />
                  </IconButton>
                  <IconButton
                    label={`Excluir ${entry.description}`}
                    onClick={() => remove(entry)}
                  >
                    <Trash2 size={16} />
                  </IconButton>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <Pagination
        {...paging}
        onPageChange={paging.setPage}
        onPageSizeChange={paging.setPageSize}
      />
    </>
  );
}

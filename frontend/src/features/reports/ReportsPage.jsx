import { useState, useMemo } from "react";
import { ChevronDown, FileText, Plus, Download } from "lucide-react";
import ReportFilters from "./ReportFilters.jsx";
import Badge from "../../components/ui/Badge.jsx";
import {
  filterReports,
  REPORT_KINDS,
  REPORT_STATUSES,
} from "../../lib/reportFilters.js";
import Empty from "../../components/ui/Empty.jsx";
import Button from "../../components/ui/Button.jsx";
import Pagination from "../../components/ui/Pagination.jsx";
import { usePagination } from "../../lib/usePagination.js";
import { date } from "../../lib/formatters.js";

function downloadReport(item) {
  const blob = new Blob([item.body], { type: "text/plain;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = `relatorio-${item.id}.txt`;
  a.click();
  URL.revokeObjectURL(url);
}

function ReportItem({ item }) {
  const kindLabel = REPORT_KINDS[item.kind] || item.kind;

  return (
    <details className="report-row">
      <summary>
        <span className="document-icon">
          <FileText size={20} />
        </span>
        <span>
          <strong>{kindLabel}</strong>
          <small>{date(item.created_at)}</small>
          <Badge
            tone={
              { sent: "green", failed: "red", uncertain: "red" }[item.status] ||
              ""
            }
          >
            Telegram:{" "}
            {REPORT_STATUSES[item.status || "unavailable"] || item.status}
          </Badge>
        </span>
        <ChevronDown size={17} />
      </summary>
      <pre>{item.body}</pre>
      <Button
        secondary
        small
        icon={Download}
        onClick={() => downloadReport(item)}
      >
        Baixar relatório
      </Button>
    </details>
  );
}

export default function ReportsPage({ items, report }) {
  const [filters, setFilters] = useState({
    search: "",
    kind: "all",
    status: "all",
    order: "newest",
  });
  const filtered = useMemo(
    () => filterReports(items, filters),
    [items, filters],
  );
  const pagination = usePagination(filtered, 10);

  function changeFilters(changes) {
    setFilters((current) => ({ ...current, ...changes }));
    pagination.setPage(1);
  }

  return (
    <section className="panel">
      <div className="panel-heading">
        <div>
          <h3>Relatórios da carteira</h3>
          <p>Diários, semanais, mensais e sob demanda.</p>
        </div>
        <Button icon={Plus} onClick={report}>
          Gerar agora
        </Button>
      </div>

      <ReportFilters
        filters={filters}
        onChange={changeFilters}
        total={filtered.length}
      />
      <p className="report-scope">
        Filtros aplicados aos últimos 60 relatórios disponíveis.
      </p>

      {filtered.length ? (
        pagination.pagedItems.map((item) => (
          <ReportItem key={item.id} item={item} />
        ))
      ) : (
        <Empty icon={FileText} title="Nenhum relatório encontrado">
          Limpe os filtros, ajuste a busca ou gere um novo relatório.
        </Empty>
      )}

      <Pagination
        page={pagination.page}
        pageSize={pagination.pageSize}
        totalItems={pagination.totalItems}
        onPageChange={pagination.setPage}
        onPageSizeChange={pagination.setPageSize}
      />
    </section>
  );
}

import { Search } from "lucide-react";
import Button from "../../components/ui/Button.jsx";
import { REPORT_KINDS, REPORT_STATUSES } from "../../lib/reportFilters.js";

export default function ReportFilters({ filters, onChange, total }) {
  return (
    <div className="table-toolbar report-filters">
      <div className="search">
        <Search size={16} />
        <input
          value={filters.search}
          onChange={(event) => onChange({ search: event.target.value })}
          placeholder="Buscar por tipo ou conteúdo"
          aria-label="Buscar relatórios"
        />
      </div>
      <label>
        Tipo
        <select
          value={filters.kind}
          onChange={(event) => onChange({ kind: event.target.value })}
        >
          <option value="all">Todos os tipos</option>
          {Object.entries(REPORT_KINDS).map(([value, label]) => (
            <option key={value} value={value}>
              {label}
            </option>
          ))}
        </select>
      </label>
      <label>
        Status de envio ao Telegram
        <select
          value={filters.status}
          onChange={(event) => onChange({ status: event.target.value })}
        >
          <option value="all">Todos os status</option>
          {Object.entries(REPORT_STATUSES).map(([value, label]) => (
            <option key={value} value={value}>
              {label}
            </option>
          ))}
        </select>
      </label>
      <label>
        Ordenar por data
        <select
          value={filters.order}
          onChange={(event) => onChange({ order: event.target.value })}
        >
          <option value="newest">Mais recentes primeiro</option>
          <option value="oldest">Mais antigos primeiro</option>
        </select>
      </label>
      <Button
        secondary
        small
        onClick={() =>
          onChange({ search: "", kind: "all", status: "all", order: "newest" })
        }
      >
        Limpar filtros
      </Button>
      <small role="status">{total} relatórios encontrados</small>
    </div>
  );
}

import { useState } from "react";
import LineChart from "../../components/ui/LineChart.jsx";
import Pagination from "../../components/ui/Pagination.jsx";
import { usePagination } from "../../lib/usePagination.js";
import { money } from "../../lib/formatters.js";
import { goalDuration, goalDate as date } from "./goalDuration.js";

function Evolution({ rows }) {
  const pagination = usePagination(rows, 10);
  return (
    <>
      <h3>Evolução mensal projetada</h3>
      <LineChart rows={rows} label="Evolução mensal projetada" />
      <div className="table-scroll">
        <table>
          <thead>
            <tr>
              <th>Data</th>
              <th>Saldo</th>
              <th>Aporte</th>
              <th>Juros líquidos estimados</th>
              <th>Proventos</th>
            </tr>
          </thead>
          <tbody>
            {pagination.pagedItems.map((row) => (
              <tr key={row.date}>
                <td>{date(row.date)}</td>
                <td>{money(row.value)}</td>
                <td>{money(row.contribution)}</td>
                <td>{money(row.interest)}</td>
                <td>{money(row.receivable || 0)}</td>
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
    </>
  );
}

export default function GoalResults({ result, preview }) {
  const [expanded, setExpanded] = useState(false);
  const { config, projection, as_of: asOf, baseline } = result;
  const simulatedCapital = projection.rows[0].value;
  const progress = Math.min(100, (simulatedCapital / config.target) * 100);
  return (
    <section className="panel">
      <h3>{preview ? "Simulação não salva" : "Projeção atual"}</h3>
      <p aria-live="polite">
        <strong>{goalDuration(asOf, projection.date)}</strong> · Data estimada:{" "}
        {date(projection.date)}
      </p>
      <p>
        Patrimônio atual: {money(result.capital)} · Carteira:{" "}
        {money(result.portfolio)} · Restante:{" "}
        {money(Math.max(0, config.target - simulatedCapital))}
      </p>
      {preview && (
        <p>
          Saldo inicial simulado com aporte extra: {money(simulatedCapital)}.
        </p>
      )}
      <label className="field">
        Progresso: {progress.toFixed(2)}%<progress max="100" value={progress} />
      </label>
      <p>
        {result.missing_quotes} posições sem cotação em BRL excluídas.{" "}
        {result.missing_quotes > 0 &&
          "Projeção parcial: complete os dados da carteira."}
      </p>
      <p>
        Taxa mensal líquida estimada: {result.net_monthly_return.toFixed(4)}% ·
        Posição em {date(asOf)}. Usa a última cotação disponível, que pode estar
        atrasada; a taxa configurada é uma média uniforme para todo o
        patrimônio.
      </p>
      {baseline && (
        <p>
          Plano original: meta {money(baseline.config.target)}, aporte{" "}
          {money(baseline.config.monthly_contribution)}, patrimônio{" "}
          {money(baseline.capital)} em {date(baseline.date)}, chegada{" "}
          {date(baseline.projection.date)}.
        </p>
      )}
      {result.anticipated_months !== null ? (
        <p>
          Antecipação versus plano original: {result.anticipated_months} meses
          (valor negativo indica atraso). Variações da carteira e das premissas
          também afetam a comparação.
        </p>
      ) : (
        <p>
          Comparação indisponível sem prazo finito nos dois planos ou com metas
          diferentes.
        </p>
      )}
      <h3>Cenários de aporte</h3>
      <ul>
        {result.scenarios.map((scenario) => (
          <li key={scenario.label}>
            {scenario.label}: {money(scenario.monthly_contribution)}/mês ·{" "}
            {goalDuration(asOf, scenario.date)} · {date(scenario.date)}
          </li>
        ))}
      </ul>
      <p>
        Simulação nominal, sem inflação. Juros constantes antes dos aportes ao
        fim do mês. Os dias interpolam apenas os juros da evolução mensal e não
        representam uma data garantida. Aportes e proventos só contam no
        fechamento mensal.
      </p>
      <p>
        CDI: taxa anual efetiva convertida para mensal e multiplicada pelo
        percentual contratado. Desconto de imposto é uma aproximação sobre juros
        positivos, sem tabela regressiva, IOF, taxas de resgate ou cálculo
        fiscal por ativo. Use saldos e proventos já líquidos. O retorno
        informado deve excluir os proventos explicitamente adicionados.
      </p>
      <button
        className="text-button"
        onClick={() => setExpanded(!expanded)}
        aria-expanded={expanded}
      >
        Consultar evolução mensal
      </button>
      {expanded && <Evolution rows={projection.rows} />}
    </section>
  );
}

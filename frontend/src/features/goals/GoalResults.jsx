import LineChart from "../../components/ui/LineChart.jsx";
import Pagination from "../../components/ui/Pagination.jsx";
import { usePagination } from "../../lib/usePagination.js";
import { money } from "../../lib/formatters.js";
import { goalDuration, goalDate as date } from "./goalDuration.js";

function Evolution({ rows }) {
  const pagination = usePagination(rows, 10);
  return (
    <section className="panel goal-panel">
      <div className="goal-section-heading">
        <div>
          <span className="eyebrow">MÊS A MÊS</span>
          <h3>Evolução mensal projetada</h3>
          <p>Como aportes e rendimentos aproximam você da meta.</p>
        </div>
      </div>
      <LineChart rows={rows} label="Evolução mensal projetada" />
      <details className="goal-advanced">
        <summary>Consultar evolução mensal em tabela</summary>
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
      </details>
    </section>
  );
}

function GoalAssumptions({ result }) {
  const { baseline } = result;
  return (
    <details className="panel goal-panel goal-advanced">
      <summary>Plano original e premissas da simulação</summary>
      {baseline && (
        <p>
          Plano original: meta {money(baseline.config.target)}, aporte{" "}
          {money(baseline.config.monthly_contribution)}, patrimônio{" "}
          {money(baseline.capital)} em {date(baseline.date)}, chegada{" "}
          {date(baseline.projection.date)}.
        </p>
      )}
      <p>
        {result.anticipated_months !== null
          ? `Antecipação versus plano original: ${result.anticipated_months.toLocaleString("pt-BR")} meses aproximados (valor negativo indica atraso). Variações da carteira e das premissas também afetam a comparação.`
          : "Comparação indisponível sem prazo finito nos dois planos ou com metas diferentes."}
      </p>
      <p>
        Taxa mensal líquida estimada:{" "}
        {`${result.net_monthly_return.toLocaleString("pt-BR", { maximumFractionDigits: 4 })}%`}
        . Posição em {date(result.as_of)}. Usa a última cotação disponível, que
        pode estar atrasada; a taxa configurada é uma média uniforme para todo o
        patrimônio.
      </p>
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
    </details>
  );
}

export default function GoalResults({ result }) {
  return (
    <>
      <section className="panel goal-panel">
        <div className="goal-section-heading">
          <div>
            <span className="eyebrow">CADA APORTE CONTA</span>
            <h3>Cenários de aporte</h3>
            <p>Compare quanto tempo falta com diferentes valores mensais.</p>
          </div>
        </div>
        <div className="goal-scenarios">
          {result.scenarios.map((scenario) => (
            <article key={scenario.label}>
              <span>{scenario.label}</span>
              <strong>
                {money(scenario.monthly_contribution)}
                <small>/mês</small>
              </strong>
              <p>{goalDuration(result.as_of, scenario.date)}</p>
              <small>{date(scenario.date)}</small>
            </article>
          ))}
        </div>
      </section>
      <Evolution rows={result.projection.rows} />
      <GoalAssumptions result={result} />
    </>
  );
}

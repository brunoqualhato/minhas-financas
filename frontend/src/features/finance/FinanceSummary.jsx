import { money } from "../../lib/formatters.js";

export default function FinanceSummary({ result }) {
  return (
    <>
      <div className="finance-summary">
        {[
          ["Entradas do mês", result.income, "finance-income"],
          ["Saídas do mês", result.expenses, "finance-expense"],
          ["Saldo do mês", result.balance, ""],
        ].map(([label, value, className]) => (
          <section className="panel" key={label}>
            <small>{label}</small>
            <strong className={className}>{money(value)}</strong>
          </section>
        ))}
      </div>
      <section className="panel finance-panel">
        <h2>Para onde foi seu dinheiro</h2>
        <p>Despesas por categoria · valores registrados no mês selecionado.</p>
        {!Object.keys(result.categories).length && (
          <p>Nenhuma saída registrada neste mês.</p>
        )}
        <div className="finance-categories">
          {Object.entries(result.categories).map(([category, amount]) => (
            <div key={category}>
              <span>{category}</span>
              <strong>{money(amount)}</strong>
              <meter
                min="0"
                max={Number(result.expenses)}
                value={Number(amount)}
                aria-label={`${category}: ${money(amount)}`}
              />
            </div>
          ))}
        </div>
      </section>
    </>
  );
}

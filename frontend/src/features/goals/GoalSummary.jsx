import { Target, Wallet, TrendingUp } from "lucide-react";
import { money, percentage } from "../../lib/formatters.js";
import { goalDuration, goalDate } from "./goalDuration.js";

export default function GoalSummary({ result, preview }) {
  const { config, projection, as_of: asOf } = result;
  const capital = projection.rows[0].value;
  const progress = Math.min(100, (capital / config.target) * 100);
  return (
    <section className="goal-summary" aria-label="Resumo do objetivo">
      <div className="goal-section-heading">
        <div>
          <span className="eyebrow">
            {preview ? "SIMULAÇÃO NÃO SALVA" : "PROJEÇÃO ATUAL"}
          </span>
          <h2>Mais perto do seu objetivo</h2>
        </div>
        <Target size={28} />
      </div>
      <div className="goal-countdown" aria-live="polite">
        <span>Tempo estimado para chegar lá</span>
        <strong>{goalDuration(asOf, projection.date)}</strong>
        <small>Data estimada: {goalDate(projection.date)}</small>
      </div>
      <div className="goal-progress">
        <label htmlFor="goal-progress">
          Progresso da meta <strong>{percentage(progress)}</strong>
        </label>
        <progress id="goal-progress" max="100" value={progress} />
        <div>
          <span>{money(capital)}</span>
          <span>Meta {money(config.target)}</span>
        </div>
      </div>
      <div className="goal-metrics">
        <div>
          <Wallet size={18} />
          <span>Patrimônio atual</span>
          <strong>{money(result.capital)}</strong>
          <small>Carteira: {money(result.portfolio)}</small>
        </div>
        <div>
          <Target size={18} />
          <span>Restante para a meta</span>
          <strong>{money(Math.max(0, config.target - capital))}</strong>
          <small>
            {preview
              ? "Considerando o aporte simulado"
              : "Com base no patrimônio atualizado"}
          </small>
        </div>
        <div>
          <TrendingUp size={18} />
          <span>Aporte mensal planejado</span>
          <strong>{money(config.monthly_contribution)}</strong>
          <small>
            Rentabilidade líquida:{" "}
            {`${result.net_monthly_return.toLocaleString("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 4 })}%`}{" "}
            a.m.
          </small>
        </div>
      </div>
      {preview && (
        <p className="goal-note">
          Saldo inicial simulado com aporte extra: {money(capital)}. Sua
          carteira permanece com {money(result.capital)}.
        </p>
      )}
      {result.missing_quotes > 0 && (
        <p className="goal-alert">
          Projeção parcial: {result.missing_quotes} posições sem cotação em BRL
          excluídas. Complete os dados da carteira.
        </p>
      )}
    </section>
  );
}

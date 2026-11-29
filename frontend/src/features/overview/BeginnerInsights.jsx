import { useState } from "react";
import { GraduationCap } from "lucide-react";
import { money, percentage } from "../../lib/formatters.js";
import { beginnerMetrics, concentrationScenario } from "./beginnerMetrics.js";

function LearningNotes() {
  return (
    <details className="beginner-glossary">
      <summary>Como interpretar esses números?</summary>
      <p>
        Patrimônio é o valor estimado das posições. Resultado sobre custo
        compara o preço atual ao preço médio informado; não é retorno total e
        não inclui taxas, impostos ou proventos.
      </p>
      <p>
        Uma queda de 20% exige alta de 25% para recuperar o mesmo valor. O
        percentual para recuperar uma perda usa uma base menor.
      </p>
      <p>
        Diversificação também depende dos emissores, setores e correlações. Ter
        vários tickers ou classes não garante proteção. Esta tela não avalia
        liquidez nem adequação ao seu perfil.
      </p>
      <a
        href="https://www.gov.br/investidor/pt-br/investir/antes-de-investir/entenda-as-caracteristicas-dos-investimentos/risco-e-a-relacao-risco-x-retorno"
        target="_blank"
        rel="noreferrer"
      >
        Entenda risco e retorno no Portal do Investidor (CVM)
      </a>
    </details>
  );
}

function RecoveryMetric({ insight }) {
  if (!insight.needsRecovery)
    return (
      <p>
        Não há perda sobre o custo conhecido, ou faltam dados para calcular.
      </p>
    );
  if (insight.recoveryPct === null)
    return (
      <p>
        O valor cotado com custo conhecido é zero; não há percentual finito de
        recuperação.
      </p>
    );
  return (
    <p>
      <strong>{percentage(insight.recoveryPct)}</strong> de alta sobre o valor
      atual da parcela com custo conhecido para voltar ao custo informado. Não é
      previsão.
    </p>
  );
}

function ConcentrationScenario({ metrics, insight }) {
  const [drop, setDrop] = useState(10);
  const scenario = concentrationScenario(metrics, drop);
  if (!scenario)
    return <p>Adicione posições cotadas em BRL para simular o impacto.</p>;
  return (
    <div className="beginner-scenario">
      <label htmlFor="largest-drop">
        Se {insight.largest.ticker} cair <strong>{drop}%</strong>
      </label>
      <input
        id="largest-drop"
        type="range"
        min="0"
        max="100"
        step="1"
        value={drop}
        onChange={(event) => setDrop(Number(event.target.value))}
      />
      <output htmlFor="largest-drop" aria-live="polite">
        Impacto: −{money(scenario.loss)} (−{percentage(scenario.impactPct)} da
        parcela em BRL). Patrimônio simulado: {money(scenario.total)}.
      </output>
      <p className="panel-note">
        Só o maior ativo muda; os demais preços e quantidades ficam constantes.
        Cenário hipotético, sem probabilidade atribuída e sem custos de
        negociação. Posições sem cotação em BRL ficam fora.
      </p>
    </div>
  );
}

export default function BeginnerInsights({ metrics, navigate }) {
  const insight = beginnerMetrics(metrics);
  return (
    <section className="panel beginner-insights">
      <div className="panel-heading">
        <div>
          <h3>Entenda sua carteira</h3>
          <p>Concentração, qualidade dos dados e recuperação de perdas</p>
        </div>
        <GraduationCap size={22} />
      </div>
      <div className="beginner-content">
        <div className="beginner-metrics">
          <article>
            <h4>Custo conhecido por valor</h4>
            <strong>
              {insight.costCoverage === null
                ? "—"
                : percentage(insight.costCoverage)}
            </strong>
            <p>
              Da parcela cotada em BRL tem preço médio informado. O restante não
              entra no resultado.
            </p>
          </article>
          <article>
            <h4>Horário das cotações</h4>
            <strong>{insight.staleCount} atrasadas</strong>
            <p>
              Mais de 15 minutos. {insight.invalidTimeCount} sem horário válido
              ou no futuro. Uma cotação antiga pode ser o último fechamento, sem
              indicar falha de coleta.
            </p>
          </article>
          <article>
            <h4>Alta para voltar ao custo</h4>
            <RecoveryMetric insight={insight} />
          </article>
        </div>
        <h4>Teste o peso do maior ativo</h4>
        <ConcentrationScenario metrics={metrics} insight={insight} />
        <button
          type="button"
          className="text-button"
          onClick={() => navigate("assets")}
        >
          Conferir quantidades e preços médios
        </button>
        <LearningNotes />
      </div>
    </section>
  );
}

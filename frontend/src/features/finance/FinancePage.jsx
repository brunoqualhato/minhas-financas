import { useState } from "react";
import { MessageCircle, Plus, RefreshCw } from "lucide-react";
import Button from "../../components/ui/Button.jsx";
import Field from "../../components/ui/Field.jsx";
import ErrorBox from "../../components/ui/ErrorBox.jsx";
import ConfirmDialog from "../../components/ui/ConfirmDialog.jsx";
import useFinance from "./useFinance.js";
import FinanceForm from "./FinanceForm.jsx";
import FinanceSummary from "./FinanceSummary.jsx";
import FinanceTable from "./FinanceTable.jsx";
import "../../styles/finance.css";

function filteredEntries(result, { kind, category, search }) {
  return (result?.entries || []).filter(
    (entry) =>
      (!kind || entry.kind === kind) &&
      (!category || entry.category === category) &&
      `${entry.description} ${entry.category}`
        .toLocaleLowerCase("pt-BR")
        .includes(search.toLocaleLowerCase("pt-BR")),
  );
}

function FinanceDialogs({
  editor,
  deleting,
  categories,
  me,
  finance,
  closeEditor,
  closeDeleting,
}) {
  return (
    <>
      {editor && (
        <FinanceForm
          entry={editor.id ? editor : null}
          categories={categories}
          timezone={me.timezone}
          onClose={closeEditor}
          onSaved={finance.refresh}
        />
      )}
      {deleting && (
        <ConfirmDialog
          title="Excluir lançamento?"
          onClose={closeDeleting}
          onConfirm={() => finance.remove(deleting).catch(() => {})}
        >
          O lançamento “{deleting.description}” será removido permanentemente.
        </ConfirmDialog>
      )}
    </>
  );
}

export default function FinancePage({ me, connect }) {
  const finance = useFinance(me.timezone);
  const [editor, setEditor] = useState(null);
  const [deleting, setDeleting] = useState(null);
  const [kind, setKind] = useState("");
  const [category, setCategory] = useState("");
  const [search, setSearch] = useState("");
  const result =
    finance.result?.month === finance.month ? finance.result : null;
  const entries = filteredEntries(result, { kind, category, search });
  const availableCategories = result?.available_categories || [];
  return (
    <div className="finance-page">
      <section className="finance-telegram">
        <MessageCircle size={30} />
        <div>
          <h2>Suas finanças começam em uma mensagem</h2>
          <p>
            Envie gastos, receitas, áudios ou comprovantes ao Telegram. A IA
            local prepara os lançamentos e você confirma antes de salvar.
          </p>
          <code>/saida 42,90 | Alimentação | Almoço</code>
          <p>
            Use /financas para consultar o mês e /extrato para editar ou excluir
            pelo bot.
          </p>
        </div>
        {!me.telegram_connected && (
          <Button onClick={connect}>Conectar Telegram</Button>
        )}
      </section>
      <div className="finance-toolbar">
        <Field label="Mês de referência">
          <input
            type="month"
            required
            value={finance.month}
            onChange={(e) => {
              if (e.target.value) finance.setMonth(e.target.value);
            }}
          />
        </Field>
        <Button secondary icon={RefreshCw} onClick={finance.refresh}>
          Atualizar
        </Button>
        <Button icon={Plus} onClick={() => setEditor({})}>
          Novo lançamento
        </Button>
      </div>
      <ErrorBox error={finance.error} />
      {result ? (
        <FinanceSummary result={result} />
      ) : (
        <p role="status">Carregando finanças…</p>
      )}
      <section className="panel finance-panel">
        <h2>Lançamentos</h2>
        <p>
          Entradas e saídas manuais em BRL. O saldo do mês não inclui sua
          carteira de investimentos. Atualização automática a cada 30 segundos.
        </p>
        <div className="finance-filters">
          <Field label="Buscar">
            <input
              type="search"
              placeholder="Descrição ou categoria"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
          </Field>
          <Field label="Tipo">
            <select value={kind} onChange={(e) => setKind(e.target.value)}>
              <option value="">Todos</option>
              <option value="entrada">Entradas</option>
              <option value="saida">Saídas</option>
            </select>
          </Field>
          <Field label="Categoria">
            <select
              value={category}
              onChange={(e) => setCategory(e.target.value)}
            >
              <option value="">Todas</option>
              {availableCategories.map((c) => (
                <option key={c}>{c}</option>
              ))}
            </select>
          </Field>
        </div>
        {result && (
          <FinanceTable
            entries={entries}
            edit={setEditor}
            remove={setDeleting}
          />
        )}
      </section>
      <FinanceDialogs
        editor={editor}
        deleting={deleting}
        categories={availableCategories}
        me={me}
        finance={finance}
        closeEditor={() => setEditor(null)}
        closeDeleting={() => setDeleting(null)}
      />
    </div>
  );
}

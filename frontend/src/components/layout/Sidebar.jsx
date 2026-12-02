import { LogOut, Settings, ShieldCheck, Wallet, Landmark } from "lucide-react";
import Logo from "../Logo.jsx";
import IconButton from "../ui/IconButton.jsx";
import { PAGE_PATHS, followPage } from "../../lib/routes.js";
import { NAV } from "../../lib/constants.js";
import { api } from "../../services/api.js";

export default function Sidebar({
  mobile,
  page,
  navigate,
  data,
  me,
  setMe,
  setError,
}) {
  const finances = page === "finance";
  const navigation = NAV.filter(([key]) => (key === "finance") === finances);
  return (
    <aside className={`sidebar ${mobile ? "open" : ""}`}>
      <Logo />
      <div className="workspace">
        <span className="workspace-icon">
          <Wallet size={18} />
        </span>
        <div>
          <select
            aria-label="Espaço pessoal"
            value={finances ? "finance" : "overview"}
            onChange={(event) => navigate(event.target.value)}
          >
            <option value="overview">Minha carteira</option>
            <option value="finance">Minhas finanças</option>
          </select>
          <small>Espaço pessoal</small>
        </div>
      </div>
      <div className="nav-label">ACOMPANHAMENTO</div>
      <nav aria-label="Menu principal">
        {navigation.map(([key, label, Icon]) => (
          <a
            key={key}
            href={PAGE_PATHS[key]}
            aria-current={page === key ? "page" : undefined}
            className={page === key ? "selected" : ""}
            onClick={(event) => followPage(event, key, navigate)}
          >
            <Icon size={19} />
            {label}
            {key === "alerts" && (
              <span className="nav-count">{data.active_rules || 0}</span>
            )}
          </a>
        ))}
        {!finances && (
          <a
            href={PAGE_PATHS.treasury}
            aria-current={page === "treasury" ? "page" : undefined}
            className={page === "treasury" ? "selected" : ""}
            onClick={(event) => followPage(event, "treasury", navigate)}
          >
            <Landmark size={19} />
            Tesouro Direto
          </a>
        )}
      </nav>
      <div className="sidebar-bottom">
        <div className="private-note">
          <ShieldCheck size={18} />
          <div>
            <strong>Um espaço só seu</strong>
            <small>Monitoramento pessoal e privado.</small>
          </div>
        </div>
        <a
          href={PAGE_PATHS.settings}
          aria-current={page === "settings" ? "page" : undefined}
          className={`settings-link ${page === "settings" ? "selected" : ""}`}
          onClick={(event) => followPage(event, "settings", navigate)}
        >
          <Settings size={19} />
          Configurações
        </a>
        <div className="profile">
          <span className="avatar">{me.email[0].toUpperCase()}</span>
          <div>
            <strong>Meu acesso</strong>
            <small>{me.email}</small>
          </div>
          <IconButton
            label="Sair do painel"
            onClick={async () => {
              try {
                await api("/auth/logout", { method: "POST" });
                setMe(null);
              } catch (e) {
                setError(e.message);
              }
            }}
          >
            <LogOut size={17} />
          </IconButton>
        </div>
      </div>
    </aside>
  );
}

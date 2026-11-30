import { TrendingUp } from "lucide-react";

export default function Logo() {
  return (
    <div className="logo">
      <span className="logo-mark">
        <TrendingUp size={22} />
      </span>
      <span>
        Minhas <span className="logo-light">Finanças</span>
        <small>SEU RADAR DE INVESTIMENTOS</small>
      </span>
    </div>
  );
}

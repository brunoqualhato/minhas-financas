import {
  Bell,
  Clock3,
  Cpu,
  FileText,
  LayoutDashboard,
  Sparkles,
  Wallet,
  Landmark,
  Target,
} from "lucide-react";

export const CLASSES = {
  acao: "Ação",
  fii: "FII",
  etf: "ETF",
  bdr: "BDR",
  indice: "Índice",
  cripto: "Cripto",
  moeda: "Moeda",
};
export const RULES = {
  automatic: "Perfil automático · preço e notícias",
  price_above: "Preço acima de",
  price_below: "Preço abaixo de",
  change_up: "Alta no dia acima de",
  change_down: "Queda no dia acima de",
  high_52w: "Máxima de 52 semanas",
  low_52w: "Mínima de 52 semanas",
  abnormal: "Oscilação absoluta no dia",
};
export const STATUS = {
  pending: "Na fila",
  sent: "Enviado",
  retry: "Nova tentativa",
  failed: "Falhou",
  uncertain: "Entrega incerta",
  sending: "Enviando",
  demo: "Exemplo",
  expired: "Expirado",
  running: "Processando",
  completed: "Concluído",
  cancelled: "Cancelado",
};
export const NAV = [
  ["finance", "Minhas finanças", Wallet],
  ["overview", "Visão geral", LayoutDashboard],
  ["goals", "Objetivos financeiros", Target],
  ["assets", "Meus ativos", Wallet],
  ["alerts", "Meus alertas", Bell],
  ["events", "Proventos", Landmark],
  ["documents", "Documentos e IA", Sparkles],
  ["queue", "Fila & Recursos", Cpu],
  ["reports", "Relatórios", FileText],
  ["history", "Histórico de alertas", Clock3],
];

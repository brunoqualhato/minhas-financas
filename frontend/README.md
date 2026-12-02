# Frontend · Minhas Finanças

Painel em React 19, JavaScript e Vite. A integração React do Vite oferece transformação JSX automática e Fast Refresh. A interface existente está organizada por funcionalidade, com componentes compartilhados e lógica de coordenação em hooks.

## Desenvolvimento

Requisitos: Node.js 22.13+ e npm. Dentro de `frontend/`:

```bash
npm ci
npm run dev
```

O Vite escuta em `127.0.0.1:5173` e encaminha `/api` e `/health` para `127.0.0.1:8000`. Configure `APP_ORIGIN` no backend com a origem exata usada no navegador, conforme o README principal.

| Comando                | Finalidade                                    |
| ---------------------- | --------------------------------------------- |
| `npm run dev`          | Servidor local com Fast Refresh               |
| `npm run lint`         | ESLint sem avisos permitidos                  |
| `npm run lint:fix`     | Correções automáticas disponíveis no ESLint   |
| `npm run format`       | Formatar fontes e configuração                |
| `npm run format:check` | Verificar formatação                          |
| `npm test`             | Testes de API, renderização e limites do lint |
| `npm run build`        | Lint obrigatório e compilação para `dist/`    |
| `npm run check`        | Formatação, testes, lint e build              |
| `npm run preview`      | Servir o build localmente                     |

## Estrutura e padrão de projeto

A arquitetura usa organização por funcionalidades, composição de componentes e separação da coordenação de estado em hooks.

```text
src/
├── main.jsx                 # Montagem do React e importação dos estilos
├── app/
│   ├── App.jsx              # Estrutura principal
│   ├── PageContent.jsx      # Composição das telas
│   ├── AppDialogs.jsx       # Seleção dos formulários e confirmações
│   ├── useApp.js            # Estado da interface e ações
│   ├── usePageRoute.js      # Sincronização da tela ativa com a URL
│   ├── usePanelData.js      # Sessão, consultas e atualização periódica
│   └── getPageInfo.js       # Busca, filtro e dados derivados
├── components/
│   ├── Logo.jsx
│   ├── layout/              # Sidebar e Header
│   └── ui/                  # Button, IconButton, Field, Badge, Empty,
│                            # Modal, ConfirmDialog, ErrorBox, NumberInput,
│                            # gráficos e paginação
├── features/
│   ├── auth/
│   ├── assets/
│   ├── alerts/
│   ├── documents/
│   ├── events/
│   ├── finance/             # Livro caixa em BRL e categorias
│   ├── goals/               # Objetivos financeiros, cenários e aportes
│   ├── notifications/
│   ├── overview/            # Dashboard e cálculos da carteira
│   ├── queue/               # Fila de IA e limites de recursos
│   ├── reports/
│   ├── settings/
│   └── treasury/
├── lib/                     # Constantes, rotas, paginação, filtros e formatadores
├── services/api.js          # Cliente HTTP compartilhado
└── styles/
    ├── global.css           # Layout e componentes do painel
    ├── dashboard.css        # Composição visual da dashboard
    ├── finance.css          # Livro caixa e categorias de finanças pessoais
    └── goals.css            # Calculadora e projeção de objetivos
```

O fluxo é `app → features → components/ui, lib, services`. A visão geral compõe componentes de ativos e notificações. As camadas compartilhadas não dependem das telas; essa fronteira é verificada pelo ESLint. Componentes recebem props e callbacks; os hooks da aplicação coordenam chamadas ao cliente HTTP. A navegação usa URLs e a History API do navegador, sem dependência adicional de roteador.

Para acrescentar uma funcionalidade, crie seus componentes no domínio correspondente e faça a composição em `PageContent.jsx`. Extraia para `components/ui/` apenas o que já tem uso compartilhado e não depende do domínio. Coloque funções puras em `lib/` e chamadas HTTP no cliente compartilhado.

## Qualidade obrigatória

O arquivo `eslint.config.js` usa flat config e aplica as regras abaixo a JavaScript e JSX, incluindo configuração e testes:

| Regra                    | Limite                                           |
| ------------------------ | ------------------------------------------------ |
| `complexity`             | 10                                               |
| `max-lines-per-function` | 150 linhas, contando comentários e linhas vazias |
| `max-params`             | 5 parâmetros                                     |

Também são verificados hooks, dependências dos efeitos, imports e variáveis não utilizados. Comentários inline não podem desativar regras. `npm run build` executa lint antes de compilar, inclusive no Docker. Os testes exercitam os valores aceitos e rejeitados de cada limite.

As instruções para manutenção por agentes ficam em [AGENTS.md](AGENTS.md) e no [AGENTS.md da raiz](../AGENTS.md).

## Indicadores da dashboard

A visão geral combina evolução patrimonial, alocação por classe, concentração nos maiores ativos, contribuição diária e resultado por posição. Os cálculos ficam em `features/overview/portfolioMetrics.js`, sem bibliotecas de gráficos adicionais. Posições zeradas e valores sem cotação em BRL não entram nos totais; preços médios ausentes são excluídos do resultado e identificados na cobertura dos dados.

A variação diária consolidada usa o patrimônio anterior implícito na variação de cada cotação, em vez de uma média simples de percentuais. Os históricos têm eixos temporais, referência de custo e consulta por mouse ou pelo controle de teclado. São estimativas com as quantidades atuais, sem reconstruir operações, proventos ou taxas. O estilo da dashboard está em `styles/dashboard.css`.

O painel `BeginnerInsights.jsx` apresenta cobertura de custo por valor, atualidade das cotações e recuperação até o custo conhecido. `beginnerMetrics.js` calcula esses indicadores e a simulação de queda no maior ativo (0–100%), com testes de perda total, base parcial, carteira vazia e limites de horário. A simulação mantém as demais posições constantes; não representa previsão nem avaliação de perfil. O controle de faixa usa teclado nativo e saída textual anunciada por leitores de tela.

## Componentes e dados da dashboard

| Área               | Implementação                                                                                   |
| ------------------ | ----------------------------------------------------------------------------------------------- |
| Composição         | `Overview.jsx` organiza indicadores, gráficos, maiores posições, últimos sinais e cobertura     |
| Indicadores        | `OverviewStats.jsx`: patrimônio, custo, resultado, variação diária e contagens                  |
| Evolução           | `PortfolioHistoryChart.jsx`: períodos de 7/30/60/90 dias e alternância patrimônio/resultado     |
| Alocação           | `AllocationChart.jsx`: rosca por classe, legenda com valor e participação                       |
| Impacto diário     | `DailyMovers.jsx`: cinco maiores contribuições em módulo e contagens de alta/estabilidade/queda |
| Ganhos e perdas    | `ProfitLossChart.jsx`: posições com custo, filtros e expansão da lista                          |
| Cotação individual | `PortfolioChart.jsx`: seleção de ativo e histórico somente na moeda corrente da cotação         |
| Concentração       | `ConcentrationChart.jsx`: três maiores pesos e ranking das cinco maiores posições               |
| Cobertura e ações  | `OverviewAside.jsx`: dados disponíveis, acesso aos ativos, Telegram e resumo                    |
| Compartilhados     | `components/ui/LineChart.jsx`, `DivergingBars.jsx`, `lib/chartGeometry.js` e formatadores       |

Os percentuais de resultado usam o custo das posições efetivamente incluídas. Um preço médio zero ou ausente é tratado como custo desconhecido na dashboard; a posição continua no patrimônio quando tem valor em BRL, mas fica fora do ganho. Variação ausente ou menor ou igual a -100% não entra no cálculo diário, pois não permite recuperar um patrimônio anterior válido. Sem denominador válido, os indicadores exibem indisponibilidade.

A rosca mantém cores por classe. As barras de resultado/impacto partem de um eixo central; não impõem largura mínima fictícia a valores zero. O eixo horizontal dos históricos usa datas, preservando intervalos irregulares. A linha de referência usa custo/preço médio quando disponível; no resultado histórico, usa zero. O resultado consolidado histórico é bloqueado enquanto houver posição cotada sem custo.

## Consultas, estados e atualização

- `usePanelData.js` carrega sessão/overview e listas mapeadas para a página ativa, com atualização nominal de 30 segundos. Configurações começam indisponíveis e seus formulários só montam após a resposta; salvar recarrega os valores da página.
- `useChartHistory.js` consulta os endpoints de histórico, aborta requisições substituídas e separa carregamento, erro e dados insuficientes. Não reutiliza visualmente o histórico de outro ativo/período enquanto aguarda a nova resposta. Na dashboard, novas posições/cotações recebidas pelo overview também revalidam os históricos.
- `QueuePage.jsx` consulta sua própria API ao montar, após ações e pelo botão de atualização; seus jobs não fazem parte do polling de listas de `usePanelData`.
- `services/api.js` serializa objetos JSON uma vez e preserva FormData/AbortSignal. Mutações recebem objetos, não `JSON.stringify(...)`. Respostas com `ok: false` apresentam o erro mesmo quando o HTTP é 200.
- `usePagination` pagina o conjunto recebido. O frontend não presume que endpoints limitados entregam o histórico inteiro; ampliar o lote/consultar páginas do servidor requer integração explícita.

Em **Relatórios**, busca por tipo/conteúdo, tipo e status de envio ao Telegram podem ser combinados. A busca ignora acentos, caixa e espaços nas extremidades. A ordenação por data permite recentes ou antigos primeiro; alterar ou limpar filtros retorna à primeira página. Os controles operam sobre os últimos 60 relatórios retornados pela API. O status corresponde à notificação vinculada ao relatório; ausência dessa notificação aparece como **Sem registro de envio**.

A proteção de origem é aplicada pela API. O navegador envia cookies na mesma origem e o backend compara `Origin` a `APP_ORIGIN`; o cliente não gera token CSRF próprio.

## Acessibilidade e verificação visual

Os controles de gráfico usam labels, botões com `aria-pressed`, selects nativos e um controle de intervalo acessível por teclado. Eixos, valores textuais e sinais acompanham as cores. A dashboard reorganiza cartões e painéis em telas estreitas; tabelas preservam rolagem horizontal interna quando necessário. Mantenha estados vazios, mensagens de falha e a identificação da demonstração.

Para conferir o visual, compile o painel e use a demonstração em banco isolado conforme o [README principal](../README.md#desenvolvimento-e-demonstração). Não use scripts de captura que se conectem ao banco pessoal apenas para gerar imagens de documentação. As capturas antigas em `docs/screenshots/` não comprovam o layout atual.

Os testes de cálculo estão em `tests/portfolio.test.js` e `tests/goals.test.js`; renderização e estados, em `tests/views.test.js` e `tests/finance.test.js`; serialização/erros, em `tests/api.test.js`; rotas, paginação e campos numéricos, em `tests/routes.test.js`, `tests/pagination.test.js` e `tests/numberInput.test.js`; limites obrigatórios, em `tests/lint.test.js`. Testes de renderização não substituem inspeção no navegador. A validação registrada em [situação da implementação](../docs/implementacao.md) documenta o que foi observado, sem afirmar cobertura de código de 100%.

### Objetivos financeiros

A tela `features/goals/` usa `/api/goals` para salvar o objetivo e consultar a
projeção calculada no backend. `POST /api/goals/simulate` permite testar premissas
ou um aporte extra sem alterar saldos. Os dias apresentados interpolam somente
os juros dentro de cada período mensal; aportes são creditados no fim do período.
O prazo aparece em anos, meses e dias, com data completa e limite de 1.200 meses.

O patrimônio vem das posições cotadas em BRL mais os saldos manuais exclusivos de
renda fixa, fundos externos e caixa. Os registros de aportes são informativos:
primeiro atualize a carteira/saldos e depois registre o aporte. Nunca se adiciona
o histórico novamente ao patrimônio. Os saldos manuais devem ser reconciliados
pelo usuário; a calculadora não importa transações de corretoras.

O primeiro salvamento congela patrimônio, meta e premissas do plano original.
Salvamentos posteriores preservam essa referência. A antecipação compara datas
absolutas (meses aproximados de 30,4375 dias); inclui efeitos de mercado e de
mudanças nas premissas. Metas diferentes não permitem essa comparação.

Proventos usam um montante líquido e uma data informados após conferir a
eligibilidade no calendário existente. Não há inferência pela posição atual.
São recebidos uma única vez no fechamento mensal que contém a data. Datas
anteriores à posição atual não entram na projeção e precisam ser reconciliadas
no patrimônio. A rentabilidade deve excluir esses proventos para evitar dupla
contagem. Não se supõe recorrência de distribuições futuras.

### Rotas do painel

`app/usePageRoute.js` coordena a tela com a URL usando o mapa em `lib/routes.js`.
Links no menu preservam abertura em outra aba e indicam a tela ativa com
`aria-current`. Voltar/avançar atualiza a tela por `popstate`, fechando o menu
móvel e diálogos da tela anterior. Repetir a tela atual não duplica o histórico.

Rotas: `/` (visão geral), `/financas`, `/objetivos`, `/ativos`, `/alertas`, `/proventos`,
`/documentos`, `/fila`, `/relatorios`, `/historico`, `/tesouro` e `/configuracoes`.
A API serve o HTML do painel nessas rotas para permitir acesso direto e recarga.
URLs desconhecidas continuam retornando 404; endpoints `/api` e arquivos estáticos
não usam fallback genérico. Sem sessão, a tela de login preserva o destino da URL.
O seletor no topo de `Sidebar.jsx` (`aria-label="Espaço pessoal"`) alterna entre
**Minha carteira** (`/`) e **Minhas finanças** (`/financas`), mantendo o item ativo
com `aria-current="page"` e atualizando o cabeçalho em `Header.jsx`.

O cliente HTTP preserva JSON `null` em respostas bem-sucedidas, inclusive no
primeiro acesso a `/api/goals`. A tela cria o formulário inicial nesse caso;
falhas de carregamento exibem erro e uma opção de tentar novamente.

### Campos e comparativo das importações

A tela de Objetivos apresenta resumo, prazo e progresso antes dos formulários,
com cenários e gráfico sempre visíveis. Campos de dinheiro e taxas usam
`NumberInput`: vírgula decimal, separadores de milhar e unidades visíveis. O valor
salvo na API continua numérico; limites e entradas inválidas são validados.

Cada importação B3, pelo painel ou CLI, grava um comparativo persistido de
quantidades anteriores/atuais. A modal exibe o resultado e a tela de Objetivos
mostra a última importação imediatamente, inclusive sem objetivo salvo. As dez
últimas comparações ficam disponíveis junto à meta; registros anteriores
permanecem no banco. Não se reconstrói retrospectivamente importações antigas.

Entradas/saídas são **estimativas de mudança de posição**, avaliadas ao mesmo
preço antes e depois, e não confirmação de dinheiro novo. Usam cotação BRL ou,
na falta dela, custo conhecido identificado como estimativa. Itens sem ambos
ficam sem valor estimado. Somente posições cotadas entram na projeção da meta.
O comparativo de prazo congela as premissas no momento da importação. Não altera
a referência do plano original nem cria aportes manuais; reimportação idêntica
produz diferença zero. Ativos ausentes do arquivo continuam preservados.

### Paginação e linhas compactas

Listas e tabelas de dados usam `usePagination` e `Pagination`, inclusive aportes,
comparativos e histórico de importações, saúde das fontes e resultado por ativo.
Tabelas iniciam com 10 itens; listas de cartões, notificações, relatórios,
fontes, resultado por ativo e histórico de importações iniciam com 5. O seletor oferece 5/10/20/50/100 itens; mudar o tamanho retorna à
primeira página, e listas reduzidas não exibem uma página vazia. Os resumos da
visão geral continuam limitados às cinco posições e cinco notificações recentes.

Células não quebram linha e usam a rolagem horizontal de `.table-scroll`,
inclusive na fila. Títulos de documentos, notificações e fontes usam reticências
e tooltip com o texto completo. Mensagens do histórico ficam recolhidas em
**Ver mensagem**; mensagens e relatórios expandidos preservam as quebras originais
e permitem rolagem horizontal, sem quebrar linhas automaticamente.

### Finanças pessoais

A tela `features/finance/` (`FinancePage.jsx`, `useFinance.js`,
`FinanceSummary.jsx`, `FinanceTable.jsx` e `FinanceForm.jsx`) consulta
`GET /api/finance?month=AAAA-MM` com atualização automática a cada 30 segundos e
mutações em `/api/finance/entries`. Apresenta totais mensais de entradas, saídas
e saldo, medidores por categoria (`<meter>`), filtros por busca, tipo e categoria,
paginação e formulário com `NumberInput` em BRL e sugestões em `<datalist>` a partir
das categorias padrão e já utilizadas. O livro caixa não soma valores à carteira de
investimentos.

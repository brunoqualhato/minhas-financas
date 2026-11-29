from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from sqlalchemy import select
from ..db import aware, utcnow
from ..models import Asset, CorporateAction, MarketReport, Owner, Quote
from .alerts import enqueue
from .portfolio import portfolio_snapshot
from .notification_messages import date_label, local_time, money, number, unit_amount


def build_report(db, kind="demand", start=None, end=None, *, compact=False):
    snapshot = portfolio_snapshot(db)
    labels = {
        "daily": "Fechamento diário",
        "weekly": "Resumo semanal",
        "monthly": "Resumo mensal",
        "demand": "Resumo da carteira",
    }
    now = utcnow()
    if compact:
        return compact_report(db, snapshot, labels[kind], now, start, end)
    lines = [f"📊 {labels[kind]}", f"Gerado em {now:%d/%m/%Y %H:%M} UTC", ""]
    if start:
        lines.append(f"Janela histórica: {start.isoformat()} até {(end or now).isoformat()}")
        lines.append(
            "Posições e custos abaixo são os atuais informados, não uma reconstrução histórica da carteira."
        )
    total_label = f"R$ {snapshot['total']:.2f}"
    if not snapshot["quoted_positions"] and snapshot["missing_positions"]:
        total_label = "indisponível; faltam cotações"
    lines += [
        f"Patrimônio observado (BRL): {total_label}",
        f"Cobertura: {snapshot['quoted_positions']} posições em BRL; "
        f"{snapshot['missing_positions']} sem avaliação em BRL.",
        f"Custo conhecido: {snapshot['cost_positions']} posições; "
        f"{snapshot['missing_cost']} cotadas sem preço médio.",
    ]
    if snapshot["cost"]:
        lines += [
            f"Variação contra custo: R$ {snapshot['gain']:+.2f} ({snapshot['gain_pct']:+.2f}%)",
        ]
    else:
        lines.append("Resultado indisponível: informe o preço médio das posições cotadas.")
    if snapshot["day_change_pct"] is not None:
        lines.append(f"Variação diária da parcela com dados: {snapshot['day_change_pct']:+.2f}%")
    for asset in snapshot["assets"]:
        quote = asset["quote"]
        if not quote:
            lines.append(f"{asset['ticker']}: sem cotação")
            continue
        text = (
            f"{asset['ticker']}: {quote['currency']} {quote['price']:.2f} · dia {quote['change_pct']:+.2f}%"
        )
        timestamp = aware(datetime.fromisoformat(quote["quoted_at"]))
        text += f" · fonte {quote['source']} · {timestamp:%d/%m %H:%M} UTC"
        if now - timestamp > timedelta(minutes=15):
            text += " [cotação atrasada]"
        if start:
            baseline = db.scalar(
                select(Quote)
                .where(
                    Quote.asset_id == asset["id"], Quote.quoted_at >= start, Quote.quoted_at < (end or now)
                )
                .order_by(Quote.quoted_at)
                .limit(1)
            )
            closing = db.scalar(
                select(Quote)
                .where(
                    Quote.asset_id == asset["id"], Quote.quoted_at >= start, Quote.quoted_at < (end or now)
                )
                .order_by(Quote.quoted_at.desc())
                .limit(1)
            )
            if (
                baseline
                and closing
                and baseline.price
                and aware(closing.quoted_at) > aware(baseline.quoted_at)
            ):
                change = (closing.price / baseline.price - 1) * 100
                text += f" · preço no período {aware(baseline.quoted_at):%d/%m} a {aware(closing.quoted_at):%d/%m}: {change:+.2f}%"
            else:
                text += " · sem histórico suficiente no período"
        lines.append(text)
    events = db.scalars(
        select(CorporateAction)
        .where(
            CorporateAction.payment_date >= now.date(), CorporateAction.status == "confirmed",
            CorporateAction.ticker.in_(select(Asset.ticker).where(Asset.quantity > 0)),
        )
        .order_by(CorporateAction.payment_date)
        .limit(8)
    ).all()
    if events:
        lines += ["", "Próximos pagamentos (elegibilidade não verificada):"]
        lines += [f"{e.ticker} · {e.payment_date} · {e.amount} por unidade" for e in events]
    lines += ["", snapshot["performance_note"], "Conteúdo informativo; não é recomendação de investimento."]
    return "\n".join(lines)


def compact_report(db, snapshot, label, now, start=None, end=None):
    total = money(snapshot["total"])
    count = snapshot["quoted_positions"]
    if not count and snapshot["missing_positions"]:
        total = "indisponível; faltam cotações"
    lines = [f"📊 {label}", local_time(db, now), "", f"💼 Patrimônio em BRL: {total}"]
    if snapshot["day_change_pct"] is not None:
        lines.append(f"Dia (parcela com dados): {number(snapshot['day_change_pct'], signed=True)}%")
    else:
        lines.append("Dia: indisponível")
    if snapshot["gain"] is not None:
        lines.append(f"Resultado sobre custo: {money(snapshot['gain'], signed=True)} "
                     f"({number(snapshot['gain_pct'], signed=True)}%)")
    else:
        lines.append("Resultado indisponível: informe o preço médio.")
    lines.append(f"Cobertura: {count} posições em BRL · {snapshot['cost_positions']} com custo conhecido")
    for key, message in [("missing_positions", "sem avaliação em BRL; patrimônio parcial"),
                         ("missing_cost", "sem preço médio; fora do resultado"),
                         ("missing_daily", "sem variação diária válida")]:
        if snapshot[key]:
            lines.append(f"⚠ {snapshot[key]} posições {message}.")
    positions = [a for a in snapshot["assets"] if a["quantity"] > 0]
    quoted = [a for a in positions if a["quote"] and a["quote"]["currency"] == "BRL"]
    delayed = sum(now - aware(datetime.fromisoformat(a["quote"]["quoted_at"])) > timedelta(minutes=15)
                  for a in quoted)
    if delayed:
        lines.append(f"⚠ {delayed} cotações com mais de 15 min; dados podem ser do último fechamento.")
    movers = sorted((a for a in quoted if a["quote"]["change_pct"] > -100),
                    key=lambda a: abs(a["quote"]["change_pct"]), reverse=True)[:3]
    if movers:
        lines += ["", "Maiores oscilações do dia:"]
        lines += [f"• {a['ticker']}: {number(a['quote']['change_pct'], signed=True)}% · "
                  f"{money(a['quote']['price'])}" for a in movers]
    owner = db.scalar(select(Owner))
    today = now.astimezone(ZoneInfo(owner.timezone if owner else "America/Sao_Paulo")).date()
    events = db.scalars(select(CorporateAction).where(
        CorporateAction.payment_date >= today, CorporateAction.status == "confirmed",
        CorporateAction.ticker.in_([a["ticker"] for a in positions]),
    ).order_by(CorporateAction.payment_date, CorporateAction.ticker, CorporateAction.id).limit(4)).all()
    if events:
        lines += ["", "💰 Próximos pagamentos:"]
        lines += [f"• {e.ticker} · {date_label(e.payment_date)} · {e.kind} · {unit_amount(e.amount)}"
                  for e in events[:3]]
        if len(events) > 3:
            lines.append("Mais pagamentos em /proventos.")
        lines.append("Elegibilidade não verificada.")
    if start:
        lines += ["", f"Período: {date_label(start)} a {date_label(end or now)}.",
                  "Posições atuais; histórico de preços no relatório do painel."]
    if not positions:
        lines += ["", "Nenhuma posição na carteira. Cadastre seus ativos no painel."]
    lines += ["", "Resultado sobre custo conhecido, sem proventos, taxas ou movimentações.",
              "Informativo; não é recomendação. Detalhes no painel · /cotacao TICKER"]
    return "\n".join(lines)


def create_report(db, kind, key, start=None, end=None):
    existing = db.scalar(select(MarketReport).where(MarketReport.period_key == key))
    if existing:
        return existing
    body = build_report(db, kind, start, end)
    report = MarketReport(kind=kind, period_key=key, body=body)
    db.add(report)
    enqueue(db, f"report:{key}", "report", body.splitlines()[0],
            build_report(db, kind, start, end, compact=True))
    db.commit()
    return report


def scheduled_reports(db, owner, now=None):
    local = (now or utcnow()).astimezone(ZoneInfo(owner.timezone))
    if local.hour < 18 or local.weekday() >= 5:
        return
    if owner.daily_report:
        create_report(db, "daily", f"daily:{local.date()}")
    if owner.weekly_report and local.weekday() == 4:
        week_start = (local - timedelta(days=4)).replace(hour=0, minute=0, second=0, microsecond=0)
        create_report(db, "weekly", f"weekly:{local:%G-%V}", week_start)
    # O mensal fecha no primeiro dia útil do mês seguinte.
    first = local.date().replace(day=1)
    first_business = first + timedelta(days=2 if first.weekday() == 5 else 1 if first.weekday() == 6 else 0)
    if owner.monthly_report and local.date() == first_business:
        previous_end = first - timedelta(days=1)
        start = local.replace(
            year=previous_end.year, month=previous_end.month, day=1, hour=0, minute=0, second=0, microsecond=0
        )
        end = local.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        create_report(db, "monthly", f"monthly:{previous_end:%Y-%m}", start, end)

from datetime import timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo
from sqlalchemy import select
from ..db import aware, utcnow
from ..models import AlertRule, Notification, Owner, Quote

KINDS = {
    "automatic": "🔔 Perfil automático",
    "price_above": "🎯 Preço-alvo atingido",
    "price_below": "🎯 Preço abaixo do alvo",
    "change_up": "🟢 Alerta de alta",
    "change_down": "🔴 Alerta de queda",
    "high_52w": "📈 Máxima de 52 semanas",
    "low_52w": "📉 Mínima de 52 semanas",
    "abnormal": "⚡ Oscilação acima do limite",
}


def latest_quote(db, asset_id):
    return db.scalar(
        select(Quote).where(Quote.asset_id == asset_id).order_by(Quote.quoted_at.desc()).limit(1)
    )


def is_quiet(owner, now=None):
    hour = (now or utcnow()).astimezone(ZoneInfo(owner.timezone)).hour
    start, end = owner.quiet_start, owner.quiet_end
    if start == end:
        return False
    return start <= hour < end if start < end else hour >= start or hour < end


def enqueue(db, event_key, category, title, body, ticker=None, source="sistema"):
    if db.scalar(select(Notification.id).where(Notification.event_key == event_key)):
        return None
    notification = Notification(
        event_key=event_key, category=category, ticker=ticker, title=title, body=body, source=source
    )
    db.add(notification)
    db.flush()
    return notification


def matches(rule, quote):
    threshold = Decimal(rule.threshold)
    conditions = {
        "price_above": lambda: quote.price >= threshold,
        "price_below": lambda: quote.price <= threshold,
        "change_up": lambda: quote.change_pct >= threshold,
        "change_down": lambda: quote.change_pct <= -threshold,
        "abnormal": lambda: abs(quote.change_pct) >= threshold,
        "high_52w": lambda: quote.high_52w is not None and quote.price >= quote.high_52w,
        "low_52w": lambda: quote.low_52w is not None and quote.price <= quote.low_52w,
    }
    return conditions[rule.kind]()


def evaluate_rules(db, asset, quote, now=None):
    now = now or utcnow()
    # Cotações atrasadas são exibidas, mas não disparam novos alertas.
    if now - aware(quote.quoted_at) > timedelta(minutes=15) or aware(quote.quoted_at) > now + timedelta(
        minutes=2
    ):
        return 0
    count = 0
    rules = db.scalars(
        select(AlertRule).where(AlertRule.asset_id == asset.id, AlertRule.enabled.is_(True)).with_for_update()
    ).all()
    for rule in rules:
        if rule.kind == "automatic":
            count += evaluate_automatic(db, asset, quote, rule, now)
            continue
        condition = matches(rule, quote)
        if not condition:
            rule.triggered = False
            continue
        if rule.triggered:
            continue
        rule.cycle += 1
        rule.triggered = True
        rule.last_triggered = now
        title = f"{KINDS[rule.kind]} · {asset.ticker}"
        context, _ = price_context(db, asset, quote)
        body = (
            f"{title}\n{context}\nLimite: {rule.threshold:g}\n"
            f"Fonte: {quote.source} · {aware(quote.quoted_at).isoformat()}\nConteúdo informativo."
        )
        if enqueue(db, f"rule:{rule.id}:{rule.cycle}", "price", title, body, asset.ticker, quote.source):
            count += 1
    return count


def add_default_rule(db, asset):
    db.flush()
    db.add(AlertRule(asset_id=asset.id, kind="automatic", threshold=3))


def price_context(db, asset, quote):
    previous = db.scalar(select(Quote).where(
        Quote.asset_id == asset.id, Quote.quoted_at < quote.quoted_at,
        Quote.currency == quote.currency,
    ).order_by(Quote.quoted_at.desc()).limit(1))
    lines = [f"Preço de mercado: {quote.currency} {quote.price:.2f}"]
    movement = None
    if previous and previous.price > 0:
        movement = (quote.price / previous.price - 1) * 100
        lines.append(
            f"Cotação anterior: {previous.currency} {previous.price:.2f} "
            f"({aware(previous.quoted_at).isoformat()})\nDesde a cotação anterior: {movement:+.2f}%"
        )
    if quote.change_pct > -100:
        closing = quote.price / (1 + quote.change_pct / 100)
        lines.append(f"Fechamento anterior estimado: {quote.currency} {closing:.2f}")
    lines.append(f"Variação do dia: {quote.change_pct:+.2f}%")
    return "\n".join(lines), movement


def evaluate_automatic(db, asset, quote, rule, now):
    context, movement = price_context(db, asset, quote)
    reasons = []
    if abs(quote.change_pct) >= rule.threshold:
        reasons.append(f"variação diária de {quote.change_pct:+.2f}%")
    if movement is not None and abs(movement) >= rule.threshold:
        reasons.append(f"variação de {movement:+.2f}% desde a cotação anterior")
    if not reasons:
        return 0
    owner = db.scalar(select(Owner))
    day = aware(quote.quoted_at).astimezone(ZoneInfo(owner.timezone if owner else "America/Sao_Paulo")).date()
    title = f"🔔 Perfil automático · {asset.ticker}"
    body = (
        f"{title}\nMotivo: {'; '.join(reasons)}\n{context}\n"
        f"Limite do perfil: {rule.threshold:g}%\n"
        f"Fonte: {quote.source} · {aware(quote.quoted_at).isoformat()}\nConteúdo informativo."
    )
    if not enqueue(db, f"automatic:{asset.id}:price:{day}", "price", title, body, asset.ticker, quote.source):
        return 0
    rule.last_triggered = now
    rule.cycle += 1
    return 1

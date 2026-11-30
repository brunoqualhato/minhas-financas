"""Mudanças de posição não são prova de entrada de dinheiro externo."""
from datetime import date
from decimal import Decimal
from sqlalchemy import select
from ..db import aware
from ..models import Asset, FinancialGoal, PortfolioImport
from .alerts import latest_quote
from .goals import simulate, today


def position_state(db):
    state = {}
    for asset in db.scalars(select(Asset)).all():
        quote = latest_quote(db, asset.id)
        price = quote.price if quote and quote.currency == "BRL" else None
        state[asset.ticker] = {"quantity": asset.quantity, "cost": asset.average_price, "price": price}
    return state


def changed_position(ticker, old, new):
    delta = new["quantity"] - old["quantity"]
    # O mesmo preço avalia as duas quantidades; valorização nunca vira entrada.
    price = old["price"] if old["price"] is not None else new["price"]
    source = "cotacao" if price is not None else "custo"
    if price is None:
        price = new["cost"] if new["cost"] > 0 else old["cost"]
    value = float(delta * price) if price is not None and (source == "cotacao" or price > 0) else None
    return {"ticker": ticker, "previous_quantity": float(old["quantity"]),
            "quantity": float(new["quantity"]), "quantity_delta": float(delta),
            "estimated_value": value, "valuation_source": source if value is not None else "ausente"}


def compare_positions(before, after):
    empty = {"quantity": Decimal(0), "cost": Decimal(0), "price": None}
    changes = []
    previous_total = current_total = Decimal(0)
    for ticker in sorted(before.keys() | after.keys()):
        old, new = before.get(ticker, empty), after.get(ticker, empty)
        price = old["price"] if old["price"] is not None else new["price"]
        if price is not None:
            previous_total += old["quantity"] * price
            current_total += new["quantity"] * price
        if old["quantity"] != new["quantity"]:
            changes.append(changed_position(ticker, old, new))
    valued = [row for row in changes if row["estimated_value"] is not None]
    incoming = sum(max(0, row["estimated_value"]) for row in valued)
    outgoing = sum(max(0, -row["estimated_value"]) for row in valued)
    return {"changes": changes, "estimated_incoming": round(incoming, 2),
            "estimated_outgoing": round(outgoing, 2), "estimated_net": round(incoming - outgoing, 2),
            "unpriced_changes": len(changes) - len(valued),
            "previous_portfolio": round(float(previous_total), 2),
            "current_portfolio": round(float(current_total), 2),
            "initial_position": not any(row["quantity"] > 0 for row in before.values())}


def goal_impact(db, summary, owner):
    goal = db.get(FinancialGoal, 1)
    if not goal or not owner:
        return None
    config = goal.config
    manual = config["fixed_income"] + config["other_funds"] + config["cash"]
    start = today(owner)
    before = simulate(config, summary["previous_portfolio"] + manual, start)
    after = simulate(config, summary["current_portfolio"] + manual, start)
    months = None
    if before["date"] and after["date"]:
        months = round((date.fromisoformat(before["date"]) - date.fromisoformat(after["date"])).days / 30.4375, 1)
    return {"previous_date": before["date"], "date": after["date"], "anticipated_months": months,
            "target": config["target"], "monthly_contribution": config["monthly_contribution"]}


def record_import(db, before, owner):
    db.flush()
    summary = compare_positions(before, position_state(db))
    summary["goal_impact"] = goal_impact(db, summary, owner)
    entry = PortfolioImport(summary=summary)
    db.add(entry)
    db.flush()
    return serialize_import(entry)


def serialize_import(entry):
    return {"id": entry.id, "created_at": aware(entry.created_at).isoformat(), **entry.summary}


def import_history(db, limit=10):
    return [serialize_import(row) for row in db.scalars(
        select(PortfolioImport).order_by(PortfolioImport.id.desc()).limit(limit)
    ).all()]

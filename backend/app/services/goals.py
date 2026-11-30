"""Projeções nominais mensais; nunca reconstroem operações da carteira."""
from calendar import monthrange
from datetime import date, timedelta
from math import ceil

from zoneinfo import ZoneInfo
from ..db import utcnow
from .portfolio import portfolio_snapshot

HORIZON = 1200


def today(owner):
    return utcnow().astimezone(ZoneInfo(owner.timezone)).date()


def add_months(day, months):
    year, month = divmod(day.year * 12 + day.month - 1 + months, 12)
    return date(year, month + 1, min(day.day, monthrange(year, month + 1)[1]))


def monthly_rate(config):
    gross = config["monthly_return"] / 100
    if config["rate_mode"] == "cdi":
        gross = ((1 + config["cdi_annual"] / 100) ** (1 / 12) - 1) * config["cdi_percent"] / 100
    return gross * (1 - config["tax_percent"] / 100) if gross > 0 else gross


def simulate(config, capital, start, extra=0, contribution=None):
    rate = monthly_rate(config)
    payment = config["monthly_contribution"] if contribution is None else contribution
    target = config["target"]
    balance = capital + extra
    rows = [{"date": start.isoformat(), "value": round(balance, 2), "contribution": 0, "interest": 0}]
    reached = start if balance >= target else None
    due = date.fromisoformat(config["receivable_date"])
    for month in range(1, HORIZON + 1):
        if reached:
            break
        previous_day, day = add_months(start, month - 1), add_months(start, month)
        receipt = config["receivables"] if previous_day <= due <= day and (month == 1 or due > previous_day) else 0
        # Juros antes do aporte e do recebimento: não remunera capital ainda não recebido.
        interest = balance * rate
        previous = balance
        balance = max(0, balance + interest + payment + receipt)
        rows.append({"date": day.isoformat(), "value": round(balance, 2),
                     "contribution": payment, "interest": round(interest, 2), "receivable": receipt})
        if balance >= target:
            if previous + interest >= target:
                fraction = (target - previous) / interest
                reached = previous_day + timedelta(days=ceil((day - previous_day).days * fraction))
            else:
                reached = day
    return {"rows": rows, "date": reached.isoformat() if reached else None,
            "months": len(rows) - 1 if reached else None}


def capital_snapshot(db, config):
    snapshot = portfolio_snapshot(db)
    capital = snapshot["total"] + config["fixed_income"] + config["other_funds"] + config["cash"]
    return {"capital": capital, "portfolio": snapshot["total"],
            "missing_quotes": snapshot["missing_positions"]}


def projection(db, goal, config, start, extra=0):
    coverage = capital_snapshot(db, config)
    current = simulate(config, coverage["capital"], start, extra)
    baseline = goal.baseline if goal else None
    anticipated = None
    if baseline and baseline["config"]["target"] == config["target"] and baseline["projection"]["date"] and current["date"]:
        anticipated = round((date.fromisoformat(baseline["projection"]["date"]) - date.fromisoformat(current["date"])).days / 30.4375, 1)
    scenarios = [
        {"label": label, "monthly_contribution": amount,
         **{k: v for k, v in simulate(config, coverage["capital"], start, extra, amount).items() if k != "rows"}}
        for label, amount in [("Sem aportes", 0), ("Plano atual", config["monthly_contribution"]),
                              ("Aporte +50%", config["monthly_contribution"] * 1.5)]
    ]
    return {**coverage, "projection": current, "baseline": baseline, "anticipated_months": anticipated,
            "net_monthly_return": monthly_rate(config) * 100, "scenarios": scenarios,
            "as_of": start.isoformat(), "config": config}

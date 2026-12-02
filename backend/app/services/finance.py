"""Livro caixa em BRL, separado das posições de investimento."""
from datetime import date
from decimal import Decimal
from zoneinfo import ZoneInfo
from sqlalchemy import select
from ..db import utcnow
from ..models import FinanceEntry

CATEGORIES = ["Alimentação", "Moradia", "Transporte", "Saúde", "Educação", "Lazer",
              "Compras", "Assinaturas", "Salário", "Serviços", "Outros"]


def today(owner):
    return utcnow().astimezone(ZoneInfo(owner.timezone)).date()


def month_window(month):
    start = date.fromisoformat(month + "-01")
    end = date(start.year + (start.month == 12), start.month % 12 + 1, 1)
    return start, end


def monthly(db, month):
    start, end = month_window(month)
    entries = db.scalars(select(FinanceEntry).where(
        FinanceEntry.occurred_on >= start, FinanceEntry.occurred_on < end,
    ).order_by(FinanceEntry.occurred_on.desc(), FinanceEntry.id.desc())).all()
    income = sum((e.amount for e in entries if e.kind == "entrada"), Decimal(0))
    expenses = sum((e.amount for e in entries if e.kind == "saida"), Decimal(0))
    categories = {}
    for entry in entries:
        if entry.kind == "saida":
            categories[entry.category] = categories.get(entry.category, Decimal(0)) + entry.amount
    return {"month": month, "income": income, "expenses": expenses, "balance": income - expenses,
            "categories": dict(sorted(categories.items(), key=lambda item: item[1], reverse=True)),
            "entries": entries}


def categories(db):
    return sorted(set(CATEGORIES) | set(db.scalars(select(FinanceEntry.category).distinct()).all()))

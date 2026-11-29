from datetime import timedelta
from decimal import Decimal

from sqlalchemy import select

from app.db import utcnow
from app.models import Asset, CorporateAction, Quote
from app.services.portfolio import portfolio_history, portfolio_snapshot
from app.services.reports import build_report


def add_position(db, ticker, cost, *, price=12, quantity=10, change=0):
    asset = Asset(ticker=ticker, average_price=Decimal(cost), quantity=Decimal(quantity))
    db.add(asset)
    db.flush()
    db.add(Quote(asset_id=asset.id, price=Decimal(price), change_pct=Decimal(change),
                 currency="BRL", quoted_at=utcnow() - timedelta(days=1)))
    db.commit()
    return asset


def test_snapshot_excludes_missing_cost_from_gain_and_zero_positions(db):
    add_position(db, "KNOWN3", 10)
    add_position(db, "UNKNOWN3", 0)
    add_position(db, "WATCH3", 0, quantity=0)
    snapshot = portfolio_snapshot(db)
    assert snapshot["total"] == 240
    assert snapshot["cost"] == 100
    assert snapshot["gain"] == 20  # A posição de custo desconhecido não vira lucro.
    assert snapshot["gain_pct"] == 20
    assert snapshot["missing_cost"] == 1
    assert snapshot["cost_positions"] == 1
    assert snapshot["quoted_positions"] == 2
    assert snapshot["assets"][0]["quote"]["quoted_at"].endswith("+00:00")


def test_missing_cost_has_no_gain_or_historical_return(db):
    add_position(db, "UNKNOWN3", 0)
    snapshot = portfolio_snapshot(db)
    assert snapshot["gain"] is None
    assert snapshot["gain_pct"] is None
    historical = portfolio_history(db)[0]
    assert historical["total"] == 120
    assert historical["missing_cost"] == 1
    assert historical["gain"] is None
    assert historical["gain_pct"] is None
    text = build_report(db)
    assert "Patrimônio observado (BRL): R$ 120.00" in text
    assert "Resultado indisponível" in text


def test_daily_percentage_uses_previous_value_and_excludes_invalid_changes(db):
    add_position(db, "UP3", 10, price=11, change=10)
    add_position(db, "DOWN3", 10, price=9, change=-10)
    add_position(db, "INVALID3", 10, price=5, change=-100)
    snapshot = portfolio_snapshot(db)
    assert snapshot["day_change"] == 0
    assert snapshot["day_change_pct"] == 0
    assert snapshot["missing_daily"] == 1
    db.query(Quote).update({Quote.change_pct: Decimal(-100)})
    db.commit()
    assert portfolio_snapshot(db)["day_change"] is None


def test_upcoming_report_only_contains_currently_held_assets(db):
    add_position(db, "HELD3", 10)
    add_position(db, "WATCH3", 0, quantity=0)
    for ticker in ["HELD3", "WATCH3", "UNTRACKED3"]:
        db.add(CorporateAction(source_id=ticker, ticker=ticker, kind="dividendo", amount=1,
                               payment_date=utcnow().date() + timedelta(days=1), source_url="https://example.com/event"))
    db.commit()
    payments = build_report(db).split("Próximos pagamentos")[1]
    assert "HELD3" in payments
    assert "WATCH3" not in payments and "UNTRACKED3" not in payments
    assert db.scalar(select(Asset).where(Asset.ticker == "WATCH3")).quantity == 0


def test_missing_quotes_are_unavailable_instead_of_zero_portfolio(db):
    db.add(Asset(ticker="UNPRICED3", quantity=10, average_price=10))
    db.commit()
    report = build_report(db)
    assert "Patrimônio observado (BRL): indisponível" in report
    assert "Patrimônio observado (BRL): R$ 0.00" not in report

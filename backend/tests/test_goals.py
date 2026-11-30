from datetime import date, timedelta
from decimal import Decimal

import pytest
from app.db import utcnow
from app.models import Asset, Quote
from app.services.goals import add_months, monthly_rate, simulate


def config(**changes):
    return {"target": 10000, "monthly_contribution": 200, "rate_mode": "monthly",
            "monthly_return": 0, "cdi_annual": 12, "cdi_percent": 100, "tax_percent": 0,
            "fixed_income": 0, "other_funds": 0, "cash": 0, "receivables": 0,
            "receivable_date": "2026-12-01", **changes}


def test_extra_and_larger_contributions_reduce_time():
    start = date(2026, 11, 29)
    original = simulate(config(), 0, start)
    extra = simulate(config(), 4000, start)
    assert original["months"] == 50
    assert extra["months"] == 30
    assert simulate(config(), 0, start, extra=4000)["date"] == extra["date"]
    assert simulate(config(monthly_contribution=4000), 0, start)["months"] == 3


@pytest.mark.parametrize("rate,payment", [(0, 0), (-1, 0), (-10, 200)])
def test_unreachable_has_no_infinity(rate, payment):
    result = simulate(config(monthly_return=rate, monthly_contribution=payment), 1000, date(2026, 1, 1))
    assert result["date"] is None
    assert result["months"] is None
    assert len(result["rows"]) == 1201
    assert all(row["value"] >= 0 for row in result["rows"])


def test_achieved_zero_capital_and_zero_return():
    start = date(2026, 1, 1)
    assert simulate(config(), 10000, start)["months"] == 0
    assert simulate(config(monthly_contribution=0), 10000, start)["date"] == start.isoformat()
    assert simulate(config(), 0, start)["rows"][1]["value"] == 200


def test_cdi_tax_and_negative_returns():
    net = monthly_rate(config(rate_mode="cdi", tax_percent=15, cdi_percent=110))
    assert net == pytest.approx((1.12 ** (1 / 12) - 1) * 1.1 * .85)
    assert monthly_rate(config(monthly_return=-2, tax_percent=100)) == -.02
    assert monthly_rate(config(monthly_return=1, tax_percent=100)) == 0


def test_receipt_only_once_not_before_due_and_not_after_reconciliation():
    cfg = config(receivables=500, receivable_date="2026-02-01", monthly_contribution=0)
    result = simulate(cfg, 100, date(2026, 1, 1))
    assert result["rows"][1]["value"] == 600
    assert result["rows"][2]["value"] == 600
    assert simulate(cfg, 600, date(2026, 2, 2))["rows"][1]["value"] == 600
    assert sum(row.get("receivable", 0) for row in result["rows"]) == 500


def test_calendar_and_days_only_interpolate_interest():
    assert add_months(date(2028, 1, 31), 1) == date(2028, 2, 29)
    assert add_months(date(2028, 1, 31), 2) == date(2028, 3, 31)
    result = simulate(config(target=1005, monthly_return=1, monthly_contribution=0), 1000, date(2026, 1, 1))
    assert result["date"] == "2026-01-17"
    assert simulate(config(target=1005), 1000, date(2026, 1, 1))["date"] == "2026-02-01"


def test_persistence_live_portfolio_and_no_double_counting(client, db):
    asset = Asset(ticker="TEST3", quantity=10, average_price=50)
    db.add(asset)
    db.flush()
    db.add(Quote(asset_id=asset.id, price=100, currency="BRL", quoted_at=utcnow()))
    db.add(Asset(ticker="MISS3", quantity=1))
    db.commit()
    assert client.get("/api/goals").json() is None
    payload = config(fixed_income=1000)
    first = client.put("/api/goals", json=payload)
    assert first.status_code == 200, first.text
    assert first.json()["capital"] == 2000
    assert first.json()["missing_quotes"] == 1
    baseline = first.json()["baseline"]
    asset.quantity = Decimal(50)
    db.commit()
    body = {"reference": "aporte-1", "amount": 4000, "paid_on": first.json()["as_of"]}
    assert client.post("/api/goals/contributions", json=body).status_code == 201
    assert client.post("/api/goals/contributions", json=body).status_code == 409
    updated = client.get("/api/goals").json()
    assert updated["capital"] == 6000
    assert updated["baseline"] == baseline
    assert updated["anticipated_months"] > 0
    assert len(updated["history"]) == 1
    assert float(updated["history"][0]["capital"]) == 6000
    preview = client.post("/api/goals/simulate", json={"config": payload, "extra": 4000}).json()
    assert preview["projection"]["months"] == 0
    assert client.get("/api/goals").json()["capital"] == 6000
    changed = client.put("/api/goals", json={**payload, "target": 20000}).json()
    assert changed["anticipated_months"] is None
    assert changed["baseline"] == baseline


def test_security_and_validation(client):
    assert client.put("/api/goals", json=config(), headers={"Origin": "https://invalid.example"}).status_code == 403
    for changes in [{"target": 0}, {"monthly_return": -100}, {"cash": -1}, {"tax_percent": 101}, {"rate_mode": "invalid"}]:
        assert client.put("/api/goals", json=config(**changes)).status_code == 422
    assert client.post("/api/goals/contributions", json={"reference": "x", "amount": 1, "paid_on": "2026-01-01"}).status_code == 409
    client.put("/api/goals", json=config())
    future = (date.today() + timedelta(days=100)).isoformat()
    assert client.post("/api/goals/contributions", json={"reference": "x", "amount": 1, "paid_on": future}).status_code == 422
    client.cookies.clear()
    assert client.get("/api/goals").status_code == 401


def test_growth_without_contributions_and_negative_rate_with_sufficient_contribution():
    start = date(2026, 1, 1)
    assert simulate(config(target=1100, monthly_return=1, monthly_contribution=0), 1000, start)["months"] == 10
    assert simulate(config(target=1100, monthly_return=-1, monthly_contribution=200), 1000, start)["months"] == 1


def test_goal_migration_roundtrip(tmp_path):
    import os
    from pathlib import Path
    import sqlite3
    import subprocess
    import sys

    database = tmp_path / "goals.db"
    env = {**os.environ, "DATABASE_URL": f"sqlite:///{database}"}
    backend = Path(__file__).resolve().parents[1]
    for command in [("upgrade", "head"), ("downgrade", "e4f5a6b7c8d9"), ("upgrade", "head")]:
        result = subprocess.run([sys.executable, "-m", "alembic", *command], cwd=backend,
                                env=env, capture_output=True, text=True, timeout=30)
        assert result.returncode == 0, result.stderr
    with sqlite3.connect(database) as connection:
        assert connection.execute("SELECT COUNT(*) FROM financial_goals").fetchone() == (0,)
        assert connection.execute("SELECT COUNT(*) FROM goal_contributions").fetchone() == (0,)
        assert connection.execute("SELECT COUNT(*) FROM portfolio_imports").fetchone() == (0,)

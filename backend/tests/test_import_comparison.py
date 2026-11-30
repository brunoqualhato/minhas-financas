from datetime import date
from decimal import Decimal
from sqlalchemy import select
from app.db import utcnow
from app.models import Asset, PortfolioImport, Quote
from app.services.import_comparison import compare_positions
from b3_fixtures import b3_xlsx
from test_goals import config


def custody(quantity, ticker="TEST3"):
    return b3_xlsx("Ações", [["Código de Negociação", "Produto", "Quantidade", "Preço de Fechamento"],
                             [ticker, f"{ticker} - EMPRESA FICTÍCIA S/A", str(quantity), "9999.00"]])


def upload(client, quantity, **options):
    return client.post("/api/assets/import-b3", data=options,
                       files={"file": ("carteira.xlsx", custody(quantity))})


def test_import_comparison_recalculates_goal_and_never_adds_cash_twice(client, db):
    asset = Asset(ticker="TEST3", quantity=10, average_price=20)
    db.add(asset)
    db.flush()
    db.add(Quote(asset_id=asset.id, price=40, currency="BRL", quoted_at=utcnow()))
    db.commit()
    original = client.put("/api/goals", json=config(receivable_date=date.today().isoformat())).json()
    result = upload(client, 20)
    assert result.status_code == 200, result.text
    comparison = result.json()["comparison"]
    assert comparison["estimated_incoming"] == 400
    assert comparison["estimated_outgoing"] == 0
    assert comparison["previous_portfolio"] == 400
    assert comparison["current_portfolio"] == 800
    assert comparison["goal_impact"]["anticipated_months"] > 0
    assert comparison["changes"][0]["previous_quantity"] == 10
    goal = client.get("/api/goals").json()
    assert goal["capital"] == 800
    assert goal["history"] == []
    assert goal["baseline"] == original["baseline"]
    assert goal["imports"][0] == comparison
    assert client.get("/api/overview").json()["latest_import"] == comparison
    repeated = upload(client, 20).json()["comparison"]
    assert repeated["changes"] == []
    assert repeated["estimated_incoming"] == 0
    assert repeated["goal_impact"]["anticipated_months"] == 0
    assert len(client.get("/api/goals").json()["imports"]) == 2
    assert len(db.scalars(select(PortfolioImport)).all()) == 2
    assert client.get("/api/goals").json()["capital"] == 800
    reduced = upload(client, 15).json()["comparison"]
    assert reduced["estimated_outgoing"] == 200
    assert reduced["estimated_net"] == -200
    assert reduced["goal_impact"]["anticipated_months"] < 0


def test_import_does_not_treat_market_prices_as_new_contributions(client, db):
    asset = Asset(ticker="TEST3", quantity=10, average_price=10)
    db.add(asset)
    db.flush()
    db.add(Quote(asset_id=asset.id, price=900, currency="BRL", quoted_at=utcnow()))
    db.commit()
    comparison = upload(client, 10).json()["comparison"]
    assert comparison["changes"] == []
    assert comparison["estimated_net"] == 0
    unchanged = upload(client, 50, update_existing="false").json()["comparison"]
    assert unchanged["changes"] == []
    assert unchanged["current_portfolio"] == 9000


def test_first_import_unknown_quotes_and_existing_missing_assets(client, db):
    comparison = upload(client, 10).json()["comparison"]
    assert comparison["initial_position"]
    assert comparison["unpriced_changes"] == 1
    assert comparison["changes"][0]["estimated_value"] is None
    assert comparison["goal_impact"] is None
    assert comparison["current_portfolio"] == 0
    result = client.post("/api/assets/import-b3", files={"file": ("another.xlsx", custody(5, "OTHR3"))})
    assert result.status_code == 200
    assert db.scalar(select(Asset).where(Asset.ticker == "TEST3")).quantity == 10
    assert [row["ticker"] for row in result.json()["comparison"]["changes"]] == ["OTHR3"]


def test_same_quote_valuation_and_cost_fallback_are_separate_from_projection():
    before = {"TEST3": {"quantity": Decimal(10), "cost": Decimal(10), "price": Decimal(20)}}
    after = {"TEST3": {"quantity": Decimal(11), "cost": Decimal(12), "price": Decimal(900)},
             "NEW3": {"quantity": Decimal(5), "cost": Decimal(30), "price": None}}
    result = compare_positions(before, after)
    assert result["estimated_incoming"] == 170
    assert result["previous_portfolio"] == 200
    assert result["current_portfolio"] == 220
    assert result["changes"][0]["valuation_source"] == "custo"
    assert result["changes"][1]["estimated_value"] == 20
    after["TEST3"]["price"] = None
    assert compare_positions(before, after)["current_portfolio"] == 220


def test_cli_import_also_records_comparison(db, owner, tmp_path, monkeypatch):
    import sys
    from app import cli
    source = tmp_path / "ficticia.xlsx"
    source.write_bytes(custody(10))
    monkeypatch.setattr(cli, "SessionLocal", lambda: db)
    monkeypatch.setattr(sys, "argv", ["cli", "import-b3", str(source)])
    cli.main()
    entry = db.scalar(select(PortfolioImport))
    assert entry.summary["initial_position"]
    assert entry.summary["changes"][0]["ticker"] == "TEST3"

"""Apresentação do bot com banco isolado, sem chamadas externas."""
from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest
from sqlalchemy import select

import app.bot as bot
from app.db import utcnow
from app.models import AlertRule, Asset, CorporateAction, Notification, Quote
from app.services.notification_messages import local_time, short_text, unit_amount
from app.services.reports import build_report, create_report


def add_position(db, ticker, change=0, cost=10, quantity=10):
    asset = Asset(ticker=ticker, quantity=quantity, average_price=cost)
    db.add(asset)
    db.flush()
    db.add(Quote(asset_id=asset.id, price=12, currency="BRL", change_pct=change, quoted_at=utcnow()))
    db.flush()
    return asset


@pytest.fixture
def command(db, owner, monkeypatch):
    class Context:
        def __enter__(self):
            return db

        def __exit__(self, *_):
            pass

    monkeypatch.setattr(bot, "SessionLocal", Context)
    return lambda text: bot.command_response(owner.chat_id, text)


def test_large_portfolio_is_concise_and_full_report_remains_available(db, owner, command):
    for index in range(27):
        add_position(db, f"TEST{index}", change=index - 13)
    add_position(db, "WATCH3", change=99, quantity=0)
    text = command("/resumo")
    assert "R$ 3.240,00" in text
    assert "Cobertura: 27 posições em BRL" in text
    movers = text.split("Maiores oscilações do dia:")[1].split("\n\n")[0]
    assert movers.count("•") == 3
    assert "TEST0: -13,00%" in movers and "TEST26: +13,00%" in movers
    assert "WATCH3" not in text
    assert len(text) < 1200
    assert "TEST14:" in build_report(db)
    assert "TEST14:" not in text
    assert command("/carteira") == text


def test_partial_summary_does_not_treat_missing_cost_as_profit(db, owner):
    add_position(db, "KNOWN3")
    add_position(db, "UNKNOWN3", cost=0)
    db.add(Asset(ticker="MISSING3", quantity=1))
    text = build_report(db, compact=True)
    assert "Patrimônio em BRL: R$ 240,00" in text
    assert "Resultado sobre custo: R$ +20,00 (+20,00%)" in text
    assert "sem preço médio; fora do resultado" in text
    assert "sem avaliação em BRL; patrimônio parcial" in text


def test_scheduled_notification_is_short_and_saved_report_is_complete(db, owner):
    for index in range(8):
        add_position(db, f"TEST{index}", change=index)
    report = create_report(db, "weekly", "weekly:test", utcnow() - timedelta(days=7))
    notification = db.scalar(select(Notification))
    assert "TEST0:" in report.body
    assert "TEST0:" not in notification.body
    assert "Período:" in notification.body
    assert "histórico de preços no relatório do painel" in notification.body


def test_payments_are_future_first_and_only_for_held_positions(db, owner, command):
    add_position(db, "HELD3")
    add_position(db, "WATCH3", quantity=0)
    today = utcnow().date()
    for key, ticker, days in [("past", "HELD3", -2), ("later", "HELD3", 20),
                               ("next", "HELD3", 2), ("watch", "WATCH3", 2)]:
        db.add(CorporateAction(source_id=key, ticker=ticker, kind="dividendo", amount=Decimal("0.47156696"),
                               payment_date=today + timedelta(days=days), source_url="https://example.com"))
    db.flush()
    text = command("/proventos")
    assert text.index((today + timedelta(days=2)).strftime("%d/%m/%Y")) < text.index(
        (today + timedelta(days=20)).strftime("%d/%m/%Y"))
    assert "WATCH3" not in text
    assert (today - timedelta(days=2)).strftime("%d/%m/%Y") not in text
    assert "0,47156696 por unidade" in text
    assert "Elegibilidade não verificada" in text


def test_quote_rules_and_local_time_use_readable_labels(db, owner, command):
    asset = add_position(db, "TEST3", change=3)
    db.add(AlertRule(asset_id=asset.id, kind="automatic", threshold=3))
    db.flush()
    assert "R$ 12,00 · dia +3,00%" in command("/cotacao TEST3")
    assert "Perfil automático 3,00%" in command("/alertas")
    assert "automatic" not in command("/alertas")
    moment = datetime(2026, 11, 29, 1, 9, tzinfo=timezone.utc)
    assert local_time(db, moment) == "28/11/2026 22:09 (UTC-03:00)"
    owner.timezone = "UTC"
    assert local_time(db, moment) == "29/11/2026 01:09 (UTC+00:00)"


def test_truncation_preserves_complete_lines_and_unicode():
    text = short_text("Título\n" + "📈" * 5000)
    assert text == "Título\n… Conteúdo completo no painel."
    assert len(short_text("📈" * 5000).encode("utf-16-le")) // 2 < 4096
    assert unit_amount(None) == "valor não informado"
    assert unit_amount(Decimal("0.00000001")) == "R$ 0,00000001 por unidade"


@pytest.mark.parametrize("source,age", [("mock", 60), ("mock", -5), ("open-b3", 0)])
def test_quote_command_omits_unreliable_prices(db, command, source, age):
    asset = add_position(db, "TEST3")
    quote = db.scalar(select(Quote).where(Quote.asset_id == asset.id))
    quote.source = source
    quote.quoted_at = utcnow() - timedelta(minutes=age)
    db.commit()
    text = command("/cotacao TEST3")
    assert "Cotação atual indisponível" in text
    assert "12,00" not in text

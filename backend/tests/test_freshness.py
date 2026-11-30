"""Regressões de atualidade com datas controladas e rede simulada."""
from datetime import timedelta
from decimal import Decimal
from email.utils import format_datetime

import httpx
import pytest
from sqlalchemy import select

from app.db import utcnow
from app.models import Asset, Document, Notification, ProcessingJob, Quote
from app.schemas import EventInput
from app.services.alerts import enqueue
from app.services.delivery import send_pending
from app.services.documents import summarize_document
from app.services.events import upsert_event
from app.services.notification_messages import asset_context, news_is_current, recent_summary
from app.services.providers import collect_quotes, fetch_open_quote
from app.services.settings import save_settings


@pytest.mark.parametrize("age,expected", [(1, True), (25, False), (-1, False)])
def test_publication_time_controls_freshness(age, expected):
    now = utcnow()
    text = f"Notícia\nData: {format_datetime(now - timedelta(hours=age))}\nLink original: https://example.com"
    assert news_is_current(text, now) is expected
    assert not news_is_current("Notícia sem data", now)
    assert not news_is_current("Data: inválida", now)


def test_historical_event_revisions_stay_in_history_without_notifications(db, owner):
    db.add(Asset(ticker="XPML11"))
    db.flush()
    event = EventInput(source_id="test:old", ticker="XPML11", kind="rendimento", amount=1,
                       com_date="2018-03-16", payment_date="2018-03-23",
                       source_url="https://example.com")
    row, _ = upsert_event(db, event)
    upsert_event(db, event.model_copy(update={"amount": Decimal("1.1")}))
    assert row.revision == 2
    assert not db.scalar(select(Notification))
    future = utcnow().date() + timedelta(days=10)
    upsert_event(db, event.model_copy(update={"source_id": "test:future", "payment_date": future}))
    assert db.scalar(select(Notification)) is not None


@pytest.mark.parametrize("source,age", [("mock", 60), ("mock", -5), ("open-b3", 0)])
def test_unreliable_quotes_do_not_show_prices_or_position_values(db, source, age):
    asset = Asset(ticker="TEST3", quantity=10, average_price=1)
    db.add(asset)
    db.flush()
    quote = Quote(asset_id=asset.id, price=50, change_pct=3, source=source,
                  quoted_at=utcnow() - timedelta(minutes=age))
    text = asset_context(db, asset, quote)
    assert "valores omitidos" in text
    assert "50,00" not in text
    assert "Sua posição" not in text


def test_open_quote_preserves_provider_timestamp_and_deduplicates(db, monkeypatch):
    db.add(Asset(ticker="TEST3"))
    db.commit()
    timestamp = int((utcnow() - timedelta(days=3)).timestamp())
    payload = {"chart": {"result": [{"meta": {
        "symbol": "TEST3.SA", "currency": "BRL", "regularMarketPrice": 11,
        "chartPreviousClose": 10, "regularMarketTime": timestamp,
    }}]}}
    client = httpx.Client(transport=httpx.MockTransport(lambda _: httpx.Response(200, json=payload)))
    values = fetch_open_quote("TEST3", client=client)
    assert values["quoted_at"].timestamp() == timestamp
    assert values["change_pct"] == 10
    client.close()
    save_settings(db, {"brapi_token": ""})
    monkeypatch.setattr("app.services.providers.open_http_client", lambda: httpx.Client(
        transport=httpx.MockTransport(lambda _: httpx.Response(200, json=payload))))
    assert collect_quotes(db) == 1
    assert collect_quotes(db) == 0
    assert not db.scalar(select(Notification))
    del payload["chart"]["result"][0]["meta"]["regularMarketTime"]
    with httpx.Client(transport=httpx.MockTransport(lambda _: httpx.Response(200, json=payload))) as client:
        with pytest.raises(KeyError):
            fetch_open_quote("TEST3", client=client)


def test_delivery_discards_old_news_followups_events_and_prices_but_sends_current(db, owner):
    doc = Document(ticker="TEST3", title="Notícia antiga", kind="noticia", content_hash="old",
                   text=f"Data: {format_datetime(utcnow() - timedelta(days=30))}",
                   source_url="https://example.com", status="ready", summary={"facts": []})
    db.add(doc)
    db.flush()
    for prefix in ("document", "summary"):
        enqueue(db, f"{prefix}:{doc.id}", "document", "Antigo", "Antigo")
    event = EventInput(source_id="old", ticker="TEST3", kind="rendimento", amount=1,
                       payment_date="2018-03-23", source_url="https://example.com")
    row, _ = upsert_event(db, event, notify=False)
    enqueue(db, f"event:{row.id}:v{row.revision}", "event", "Antigo", "Antigo")
    price = enqueue(db, "price:old", "price", "Antigo", "Antigo")
    price.created_at = utcnow() - timedelta(hours=1)
    enqueue(db, "test:current", "test", "Atual", "Atual")
    db.commit()
    calls = []
    def transport(request):
        calls.append(request)
        return httpx.Response(200, json={"ok": True, "result": {"message_id": 1}})
    with httpx.Client(transport=httpx.MockTransport(transport)) as client:
        assert send_pending(db, client) == 1
    assert len(calls) == 1
    assert len(db.scalars(select(Notification).where(Notification.status == "cancelled")).all()) == 4
    assert recent_summary(db, "TEST3") == ""


def test_old_news_jobs_never_call_ai_or_generate_followups(db, monkeypatch):
    doc = Document(ticker="TEST3", title="Notícia antiga", kind="noticia", content_hash="old",
                   text=f"Data: {format_datetime(utcnow() - timedelta(days=30))}",
                   source_url="https://example.com")
    db.add(doc)
    db.commit()
    monkeypatch.setattr("app.services.documents.complete_json", lambda *a, **k: pytest.fail("IA indevida"))
    summarize_document(db, doc.id)
    assert doc.status == "collected"
    assert not db.scalar(select(Notification))
    assert not db.scalar(select(ProcessingJob))


def test_news_summary_does_not_use_previous_article_as_evidence(db, monkeypatch):
    from app.schemas import DocumentInput
    from app.services.documents import save_document

    save_settings(db, {"lm_studio_model": "mock", "ai_provider": "lmstudio"})
    old_fact = "Outra empresa anunciou pagamento de dividendos no passado."
    db.add(Document(ticker="TEST3", title="Anterior", kind="noticia", text=old_fact,
                    content_hash="previous", source_url="https://example.com/previous", status="collected"))
    db.commit()
    text = f"TEST3 informa aumento de receita no trimestre, conforme dados divulgados pela companhia.\nData: {format_datetime(utcnow())}"
    current = save_document(db, DocumentInput(ticker="TEST3", title="Atual", kind="noticia", text=text,
                                            source_url="https://example.com/current"))
    def summary(messages, **kwargs):
        assert old_fact not in messages[1]["content"]
        return {"facts": [{"fact": "Receita cresceu.", "evidence": "TEST3 informa aumento de receita"}]}
    monkeypatch.setattr("app.services.documents.complete_json", summary)
    summarize_document(db, current.id)
    assert current.status == "ready"
    assert current.summary["sources"] == [current.source_url]


def test_queued_price_revalidates_original_quote_age(db, owner):
    from app.services.delivery import notification_is_current

    asset = Asset(ticker="TEST3")
    db.add(asset)
    db.flush()
    quote = Quote(asset_id=asset.id, price=50, source="mock", quoted_at=utcnow() - timedelta(minutes=14))
    db.add(quote)
    db.flush()
    item = enqueue(db, "price:recent", "price", "Atual", "Atual", asset.ticker, "mock")
    assert notification_is_current(db, item, owner)
    quote.quoted_at = utcnow() - timedelta(minutes=16)
    db.flush()
    assert not notification_is_current(db, item, owner)

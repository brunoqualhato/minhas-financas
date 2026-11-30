"""Alertas enriquecidos com carteira fictícia, IA e Telegram simulados."""
from datetime import timedelta
from decimal import Decimal
from email.utils import format_datetime
import json

import httpx
import pytest
from sqlalchemy import select

from app.db import utcnow
from app.models import AlertRule, Asset, Document, Notification, Quote
from app.schemas import DocumentInput
from app.services.alerts import evaluate_rules
from app.services.delivery import send_pending
from app.services.documents import save_document, summarize_document
from app.services.notification_messages import asset_context, telegram_content
from app.services.settings import save_settings

FACT = "A companhia fictícia informou aumento de receita no trimestre."


def position(db, ticker="TEST3", currency="BRL", cost=30):
    asset = Asset(ticker=ticker, name="Companhia fictícia", quantity=10, average_price=cost)
    db.add(asset)
    db.flush()
    quote = Quote(asset_id=asset.id, price=Decimal(40), change_pct=Decimal(5), currency=currency,
                  quoted_at=utcnow(), source="mock")
    db.add(quote)
    db.commit()
    return asset, quote


def news(db):
    return save_document(db, DocumentInput(
        ticker="TEST3", title="TEST3 divulga resultados trimestrais",
        kind="noticia", source_url="https://example.com/noticia?origem=rss&artigo=123",
        text=f"{FACT * 3}\nData: {format_datetime(utcnow())}", incomplete=True,
    ))


def mock_summary(db, monkeypatch):
    save_settings(db, {"ai_provider": "lmstudio", "lm_studio_model": "mock-model"})
    monkeypatch.setattr("app.services.documents.complete_json", lambda *args, **kwargs: {
        "facts": [{"fact": "Receita cresceu no trimestre.", "evidence": FACT}],
        "interpretations": ["Crescimento pode apoiar a operação."],
        "risks": [{"fact": "Resultado ainda depende da receita.", "evidence": FACT}],
        "missing": ["Margem não informada."],
    })


def telegram_mock(payloads):
    def transport(request):
        payloads.append(json.loads(request.content))
        return httpx.Response(200, json={"ok": True, "result": {"message_id": 123}})
    return httpx.Client(transport=httpx.MockTransport(transport))


def test_news_combines_ai_position_and_short_link_in_one_delivery(db, owner, monkeypatch):
    position(db)
    mock_summary(db, monkeypatch)
    document = news(db)
    payloads = []
    with telegram_mock(payloads) as client:
        assert send_pending(db, client) == 0  # Aguarda IA sem bloquear outras notificações.
        summarize_document(db, document.id)
        assert send_pending(db, client) == 1
        assert send_pending(db, client) == 0
    assert len(db.scalars(select(Notification)).all()) == 1
    text = payloads[0]["text"]
    for expected in ["📰 Notícia", "Receita cresceu", "Interpretação da IA", "Ponto de atenção",
                     "Valor do ativo: R$ 40,00", "Sua posição", "R$ 400,00", "R$ +100,00",
                     "100,00%", "Contexto incompleto"]:
        assert expected in text
    assert document.source_url not in text
    assert payloads[0]["reply_markup"]["inline_keyboard"][0][0] == {
        "text": "📰 Ler notícia", "url": document.source_url,
    }
    assert "parse_mode" not in payloads[0]
    item = db.scalar(select(Notification))
    assert document.source_url in item.body  # Histórico preserva fonte completa.
    assert item.status == "sent"


def test_late_summary_follows_up_without_resending_original(db, owner, monkeypatch):
    mock_summary(db, monkeypatch)
    document = news(db)
    original = db.scalar(select(Notification))
    original.next_attempt = utcnow() - timedelta(seconds=1)
    db.commit()
    payloads = []
    with telegram_mock(payloads) as client:
        assert send_pending(db, client) == 1
        assert "em processamento" in payloads[0]["text"]
        summarize_document(db, document.id)
        assert send_pending(db, client) == 1
        summarize_document(db, document.id)
        assert send_pending(db, client) == 0
    assert len(payloads) == 2
    assert "Complemento com IA" in payloads[1]["text"]
    assert "Receita cresceu" in payloads[1]["text"]


def test_no_ai_still_delivers_news_after_wait(db, owner):
    document = news(db)
    summarize_document(db, document.id)
    assert document.status == "unconfigured"
    item = db.scalar(select(Notification))
    item.next_attempt = utcnow() - timedelta(seconds=1)
    db.commit()
    payloads = []
    with telegram_mock(payloads) as client:
        assert send_pending(db, client) == 1
    assert "modelo não configurado" in payloads[0]["text"]
    assert "fatos com evidências" not in payloads[0]["text"]


def test_position_reports_known_cost_and_partial_brl_coverage(db):
    asset, quote = position(db)
    position(db, ticker="OTHER", currency="USD")
    text = asset_context(db, asset, quote)
    assert "Carteira cotada em BRL: R$ 400,00" in text
    assert "1 posição(ões) sem avaliação em BRL" in text
    assert "R$ +100,00" in text
    assert "+33,33%" in text
    assert "Impacto diário estimado na posição: R$ +19,05" in text
    asset.average_price = Decimal(0)
    assert "resultado sobre custo indisponível" in asset_context(db, asset, quote)
    asset.quantity = Decimal(0)
    assert "Apenas acompanhado" in asset_context(db, asset, quote)
    quote.quoted_at = utcnow() - timedelta(hours=2)
    assert "Cotação atrasada" in asset_context(db, asset, quote)


def test_automatic_allows_reversal_and_adds_recent_ai_context(db, owner):
    asset, quote = position(db)
    db.add(AlertRule(asset_id=asset.id, kind="automatic", threshold=3))
    db.add(Document(ticker=asset.ticker, title="Resultados fictícios", text=FACT, content_hash="test",
                    source_url="https://example.com/news", status="ready",
                    summary={"facts": [{"fact": "Receita cresceu.", "evidence": FACT}]}))
    db.commit()
    assert evaluate_rules(db, asset, quote) == 1
    quote.change_pct = Decimal(-5)
    assert evaluate_rules(db, asset, quote) == 1
    assert evaluate_rules(db, asset, quote) == 0
    messages = db.scalars(select(Notification).order_by(Notification.id)).all()
    assert "Alta detectada" in messages[0].title
    assert "Queda detectada" in messages[1].title
    assert "Receita cresceu" in messages[1].body
    assert "Sua posição" in messages[1].body
    assert "example.com/news" not in telegram_content(messages[1])["text"]
    assert telegram_content(messages[1])["reply_markup"]["inline_keyboard"][0][0]["url"] == "https://example.com/news"


@pytest.mark.parametrize("source", ["javascript:alert(1)", "https://user:secret@example.com", "https://[broken"])
def test_untrusted_markup_and_invalid_links_are_not_interpreted(source):
    item = Notification(body='<b>notícia</b> & "texto"', source=source, title="Notícia", category="document")
    payload = telegram_content(item)
    assert "reply_markup" not in payload
    assert "parse_mode" not in payload
    assert payload["text"] == item.body


def test_long_message_preserves_emojis_and_original_link():
    item = Notification(body="📈" * 5000, source="https://example.com/article?long=123",
                        title="Alta", category="price")
    payload = telegram_content(item)
    assert len(payload["text"].encode("utf-16-le")) // 2 < 4096
    assert "Conteúdo completo no painel" in payload["text"]
    assert payload["reply_markup"]["inline_keyboard"][0][0]["url"] == item.source

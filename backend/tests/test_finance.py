"""Livro caixa e Telegram com banco temporário e IA/ferramentas mockadas."""
import json
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock
import httpx
import pytest
from sqlalchemy import select
import app.bot as bot
from app.db import utcnow
from app.models import FinanceDraft, FinanceEntry, Owner
from app.services import finance_bot, finance_media
from app.services.ai import complete_json
from app.services.finance import monthly
from app.services.finance_bot import Extraction, resolve_draft, save_draft

ENTRY = {"kind": "saida", "amount": "42.90", "category": "Alimentação", "description": "Almoço", "occurred_on": "2026-12-01"}


def test_api_crud_month_boundaries_and_categories(client, db):
    for data in [ENTRY, {**ENTRY, "kind": "entrada", "amount": "5000"},
                 {**ENTRY, "occurred_on": "2026-11-30", "amount": "15"}]:
        assert client.post("/api/finance/entries", json=data).status_code == 201
    result = client.get("/api/finance?month=2026-12").json()
    assert Decimal(str(result["balance"])) == Decimal("4957.10")
    assert len(result["entries"]) == 2
    assert result["categories"] == {"Alimentação": 42.9}
    assert monthly(db, "2026-11")["expenses"] == 15
    assert monthly(db, "2027-01")["balance"] == 0
    entry_id = result["entries"][-1]["id"]
    assert client.put(f"/api/finance/entries/{entry_id}", json={**ENTRY, "category": "Café", "amount": "20.10"}).status_code == 200
    assert "Café" in client.get("/api/finance?month=2026-12").json()["available_categories"]
    assert client.delete(f"/api/finance/entries/{entry_id}").status_code == 200
    assert client.delete(f"/api/finance/entries/{entry_id}").status_code == 404


@pytest.mark.parametrize("patch", [{"amount": 0}, {"amount": -1}, {"amount": "NaN"}, {"amount": "0.001"},
                                  {"amount": 1000000000}, {"category": " "}, {"description": ""},
                                  {"kind": "transferencia"}, {"occurred_on": "2026-02-30"}, {"source": "telegram"}])
def test_api_rejects_invalid_finances(client, patch):
    assert client.post("/api/finance/entries", json={**ENTRY, **patch}).status_code == 422


def test_finance_auth_origin_and_month_validation(client):
    assert client.get("/api/finance?month=2026-13").status_code == 422
    assert client.post("/api/finance/entries", json=ENTRY, headers={"Origin": "https://evil.example"}).status_code == 403
    client.cookies.clear()
    assert client.get("/api/finance").status_code == 401
    assert client.post("/api/finance/entries", json=ENTRY).status_code == 401


@pytest.fixture
def command(db, owner, monkeypatch):
    class Context:
        def __enter__(self): return db
        def __exit__(self, *_): pass
    monkeypatch.setattr(bot, "SessionLocal", Context)
    return lambda text, message_id=1, chat_id=owner.chat_id: bot.command_response(chat_id, text, message_id)


def test_telegram_confirm_and_repeated_message_are_idempotent(command, db, owner):
    text = "/saida 1.234,56 | Moradia | Aluguel | 2026-12-01"
    response = command(text)
    assert "Nada foi salvo" in response
    assert not db.scalar(select(FinanceEntry))
    assert command(text) == response
    draft = db.scalar(select(FinanceDraft))
    assert "confirmada" in command(f"/confirmar {draft.id}", 2)
    assert "já processada" in command(f"/confirmar {draft.id}", 3)
    row = db.scalar(select(FinanceEntry))
    assert row.amount == Decimal("1234.56") and row.source == "telegram"
    assert "1.234,56" in command("/financas 2026-12", 4)
    assert f"#{row.id}" in command("/extrato 2026-12", 5)


def test_telegram_cancel_expire_and_unlinked_chat(command, db, owner):
    assert "não está vinculado" in command("/saida 10 | Lazer | Café", chat_id="other")
    assert not db.scalar(select(FinanceDraft))
    command("/entrada 10 | Serviços | Serviço")
    row = db.scalar(select(FinanceDraft))
    assert "cancelada" in command(f"/cancelar {row.id}", 2)
    assert "já processada" in command(f"/confirmar {row.id}", 3)
    command("/entrada 20 | Serviços | Serviço", 4)
    row = db.scalars(select(FinanceDraft).order_by(FinanceDraft.id.desc())).first()
    row.expires_at = utcnow() - timedelta(seconds=1)
    db.commit()
    assert "expirada" in command(f"/confirmar {row.id}", 5)
    assert not db.scalar(select(FinanceEntry))


def test_telegram_edit_delete_and_stale_confirmation(command, db, owner):
    row = FinanceEntry(**{**ENTRY, "amount": Decimal("42.90"), "occurred_on": date(2026, 12, 1)})
    db.add(row)
    db.commit()
    command(f"/editar {row.id} | saida | 50,10 | Lazer | Café | 2026-12-02")
    draft = db.scalar(select(FinanceDraft))
    command(f"/confirmar {draft.id}", 2)
    db.refresh(row)
    assert row.amount == Decimal("50.10") and row.category == "Lazer"
    command(f"/excluir {row.id}", 3)
    draft = db.scalars(select(FinanceDraft).order_by(FinanceDraft.id.desc())).first()
    row.description = "Atualizado no painel"
    db.commit()
    assert "alterado" in command(f"/confirmar {draft.id}", 4)
    assert db.get(FinanceEntry, row.id)
    command(f"/excluir {row.id}", 5)
    draft = db.scalars(select(FinanceDraft).order_by(FinanceDraft.id.desc())).first()
    command(f"/confirmar {draft.id}", 6)
    assert not db.scalar(select(FinanceEntry))


def test_owner_cannot_confirm_another_draft(db, owner):
    save_draft(db, owner, "test", {"operation": "create", "entries": [ENTRY]})
    other = Owner(email="other@test.com", password_hash="unused")
    db.add(other)
    db.commit()
    draft = db.scalar(select(FinanceDraft))
    assert "inexistente" in resolve_draft(db, other, draft.id, True)
    assert not db.scalar(select(FinanceEntry))


def test_natural_language_ai_is_confirmed_and_checks_evidence(command, db, monkeypatch):
    def complete(messages, **kwargs):
        assert kwargs["payload_model"] is Extraction
        return {"entries": [{**ENTRY, "evidence": "42,90 no almoço"}], "note": "Confira a categoria."}
    monkeypatch.setattr(finance_bot, "complete_json", complete)
    assert "Sugestão" in command("gastei 42,90 no almoço")
    assert not db.scalar(select(FinanceEntry))
    assert "Não foi possível" in command("texto sem evidência", 2)
    assert len(db.scalars(select(FinanceDraft)).all()) == 1


def test_custom_schema_reaches_gateway_and_is_validated(db, monkeypatch):
    from app.config import settings
    config = settings()
    monkeypatch.setattr(config, "ai_provider", "lmstudio")
    monkeypatch.setattr(config, "lm_studio_base_url", "http://localhost:1235/v1")
    def respond(request):
        body = json.loads(request.content)
        schema = body["response_format"]["json_schema"]["schema"]
        assert "entries" in schema["properties"]
        amount = schema["$defs"]["SuggestedEntry"]["properties"]["amount"]["anyOf"]
        assert amount == [{"type": "number", "exclusiveMinimum": 0, "maximum": 999_999_999}]
        return httpx.Response(200, json={"choices": [{"finish_reason": "stop", "message": {"content": json.dumps({"entries": [{**ENTRY, "evidence": "42,90"}], "note": ""})}}]})
    payload = complete_json([], client=httpx.Client(transport=httpx.MockTransport(respond)), db=db, payload_model=Extraction)
    assert payload["entries"][0]["amount"] == Decimal("42.90")


def test_text_pdf_ocr_and_audio_are_local(db, monkeypatch):
    import pymupdf
    pdf = pymupdf.open()
    page = pdf.new_page()
    page.insert_text((72, 72), "Almoco R$ 42,90")
    assert "42,90" in finance_media.extract_file(db, pdf.tobytes(), "document", "gasto.pdf")
    pdf.close()
    assert finance_media.extract_file(db, b"almoco,42.90", "document", "gasto.csv") == "almoco,42.90"
    commands = []
    def run(arguments, timeout=180):
        commands.append(arguments)
        if arguments[0] == "tesseract":
            Path(arguments[2] + ".txt").write_text("Almoço 42,90")
        elif arguments[0] == "ffmpeg":
            import wave
            with wave.open(arguments[-1], "wb") as wav:
                wav.setnchannels(1)
                wav.setsampwidth(2)
                wav.setframerate(16000)
                wav.writeframes(b"\0" * 32000)
        else:
            Path(arguments[-1] + ".txt").write_text("Gastei 42,90")
    monkeypatch.setattr(finance_media, "run_local", run)
    monkeypatch.setattr(finance_media.settings(), "whisper_model", "/tmp/fake-model.bin")
    assert "42,90" in finance_media.extract_file(db, b"fake image", "photo")
    assert "42,90" in finance_media.extract_file(db, b"fake audio", "audio")
    assert len(commands) == 3
    assert not Path(commands[0][1]).exists()  # Temporários removidos após extração.


@pytest.mark.parametrize("raw,kind,name", [(b"", "audio", ""), (b"x" * 10_000_001, "photo", ""),
                                         (b"x", "document", "file.exe"), (b"x" * 35001, "document", "long.txt")])
def test_media_rejects_invalid_inputs(db, raw, kind, name):
    with pytest.raises(ValueError):
        finance_media.extract_file(db, raw, kind, name)


def test_unlinked_or_group_media_never_downloaded(monkeypatch):
    import asyncio
    monkeypatch.setattr(bot, "linked_chat", lambda _: False)
    message = SimpleNamespace(chat=SimpleNamespace(type="private", id=999), answer=AsyncMock(), bot=SimpleNamespace(download=AsyncMock()))
    asyncio.run(bot.financial_media(message))
    message.bot.download.assert_not_called()
    message.chat.type = "group"
    asyncio.run(bot.financial_media(message))
    message.bot.download.assert_not_called()


def test_finance_buttons_and_query_never_create_records(command, db, monkeypatch):
    monkeypatch.setattr(finance_bot, "complete_json", lambda *args, **kwargs: {"entries": [], "note": "Nenhum gasto registrado neste mês."})
    assert "Nenhum gasto" in command("Quanto gastei este mês?")
    assert not db.scalar(select(FinanceDraft))
    command("/saida 10 | Lazer | Café", 2)
    draft = db.scalar(select(FinanceDraft))
    keyboard = bot.finance_keyboard(finance_bot.draft_preview(draft))
    assert keyboard.inline_keyboard[0][0].callback_data == f"finance:confirmar:{draft.id}"
    assert keyboard.inline_keyboard[0][1].callback_data == f"finance:cancelar:{draft.id}"
    draft.expires_at = utcnow() - timedelta(seconds=1)
    db.commit()
    assert "expirada" in command("/saida 10 | Lazer | Café", 2)


def test_audio_without_model_is_actionable_and_demo_never_extracts(db, monkeypatch):
    monkeypatch.setattr(finance_media.settings(), "whisper_model", "")
    with pytest.raises(ValueError, match="WHISPER_MODEL"):
        finance_media.extract_file(db, b"fake audio", "audio")
    monkeypatch.setattr(finance_media.settings(), "demo_mode", True)
    with pytest.raises(ValueError, match="Demonstração"):
        finance_media.extract_file(db, b"personal text", "document", "file.txt")


def test_ai_retries_invalid_evidence_once_without_weakening_validation(db, owner, monkeypatch):
    calls = []
    def complete(messages, **kwargs):
        calls.append(messages)
        return {"entries": [{**ENTRY, "evidence": "Almoço" if len(calls) == 1 else "42,90"}], "note": ""}
    monkeypatch.setattr(finance_bot, "complete_json", complete)
    result = finance_bot.extract_entries(db, owner, "Almoco: R$ 42,90")
    assert result["entries"][0]["amount"] == "42.90"
    assert len(calls) == 2
    assert "EXATAMENTE" in calls[1][-1]["content"]
    assert not db.scalar(select(FinanceEntry))


def test_scanned_pdf_uses_local_ocr_and_limits_scan_count(db, monkeypatch):
    import pymupdf
    def run(arguments, timeout=180):
        assert arguments[0] == "tesseract" and 0 < timeout <= 180
        Path(arguments[2] + ".txt").write_text("Almoco R$ 42,90")
    monkeypatch.setattr(finance_media, "run_local", run)
    with pymupdf.open() as source:
        page = source.new_page()
        page.insert_text((72, 72), "Almoco R$ 42,90")
        image = page.get_pixmap().tobytes("png")
    with pymupdf.open() as scanned:
        page = scanned.new_page()
        page.insert_image(page.rect, stream=image)
        assert not page.get_text().strip()
        assert "42,90" in finance_media.extract_file(db, scanned.tobytes(), "document", "scan.pdf")
    monkeypatch.setattr(finance_media, "ocr_pdf_page", lambda page, timeout: "texto OCR")
    with pymupdf.open() as many:
        for _ in range(11):
            many.new_page()
        with pytest.raises(ValueError, match="10 páginas"):
            finance_media.extract_file(db, many.tobytes(), "document", "long.pdf")

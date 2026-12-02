"""Verificação opt-in de IA/mídia reais, com dados fictícios em SQLite isolado.

Envie por stdin a um container da aplicação. No host, defina PYTHONPATH=backend.
--telegram envia os testes ao chat do proprietário já vinculado.
"""
import argparse
import asyncio
import io
import json
import time
from decimal import Decimal
from pathlib import Path

from aiogram.exceptions import TelegramAPIError
from app.db import Base, SessionLocal
from app.models import FinanceDraft, FinanceEntry, Owner, SystemSetting
from app.services.finance import today
from app.services.finance_bot import extract_entries, resolve_draft, save_draft
from app.services.finance_media import extract_file
from app.services.settings import get_app_setting
from httpx import HTTPError
from pydantic import ValidationError
from sqlalchemy import create_engine, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

KEYS = ["ai_provider", "ollama_url", "ollama_model", "lm_studio_base_url", "lm_studio_model",
        "lm_studio_api_key", "ai_timeout_seconds"]
TEXT = "Hoje gastei R$ 42,90 no almoço, categoria Alimentação. Lançamento fictício de teste."


def emit(phase, **values):
    print(json.dumps({"phase": phase, **values}, ensure_ascii=False), flush=True)


def live_config():
    with SessionLocal() as db:
        config = {key: get_app_setting(key, db=db) for key in KEYS}
        owner = db.scalar(select(Owner))
        connection = {"chat_id": owner.chat_id if owner else None,
                      "token": get_app_setting("telegram_bot_token", db=db)}
    return config, connection


def fixture_files(audio_path):
    import pymupdf
    with pymupdf.open() as pdf:
        page = pdf.new_page(width=720, height=400)
        page.insert_text((40, 60), "TESTE FICTICIO - DESPESA PESSOAL\n\nAlmoco: R$ 42,90\nCategoria: Alimentacao\nPagamento efetuado por mim hoje.", fontsize=22)
        files = [("document", "comprovante.pdf", pdf.tobytes()),
                 ("photo", "comprovante.png", page.get_pixmap(matrix=pymupdf.Matrix(2, 2)).tobytes("png"))]
    with pymupdf.open() as scanned:
        page = scanned.new_page(width=720, height=400)
        page.insert_image(page.rect, stream=files[1][2])
        files.append(("document", "digitalizado.pdf", scanned.tobytes()))
    if audio_path:
        files.append(("audio", "audio.ogg", Path(audio_path).read_bytes()))
    return files


async def telegram_roundtrip(connection, files):
    from aiogram import Bot
    from aiogram.types import BufferedInputFile
    if not connection["chat_id"] or not connection["token"]:
        raise ValueError("Telegram sem token ou chat vinculado")
    result = []
    async with Bot(connection["token"]) as bot:
        identity = await bot.get_me()
        await bot.get_webhook_info()  # Não altera webhook nem consome atualizações do bot ativo.
        await bot.send_message(connection["chat_id"],
            "🧪 Teste autorizado de finanças: Telegram, IA local, PDF, foto e áudio. "
            "Os próximos arquivos são fictícios. Nenhum lançamento será salvo na sua conta.")
        emit("telegram_connected", username=identity.username)
        for kind, name, raw in files:
            upload = BufferedInputFile(raw, filename=name)
            caption = "🧪 Arquivo fictício de teste — não registrar."
            if kind == "photo":
                sent = await bot.send_photo(connection["chat_id"], upload, caption=caption)
                attachment = sent.photo[-1]
            elif kind == "audio":
                sent = await bot.send_voice(connection["chat_id"], upload, caption=caption)
                attachment = sent.voice
            else:
                sent = await bot.send_document(connection["chat_id"], upload, caption=caption)
                attachment = sent.document
            buffer = io.BytesIO()
            await bot.download(attachment, destination=buffer)
            result.append((kind, name, buffer.getvalue()))
            emit("telegram_file_downloaded", kind=kind, bytes=len(buffer.getvalue()))
            buffer.close()
    return result


def verify_text(db, owner, text, source):
    started = time.monotonic()
    emit("model_started", source=source)
    payload = extract_entries(db, owner, text)
    assert len(payload["entries"]) == 1, "Esperado exatamente um lançamento fictício"
    entry = payload["entries"][0]
    assert Decimal(str(entry["amount"])) == Decimal("42.90"), "Valor diferente de 42,90"
    assert entry["kind"] == "saida", "Tipo diferente de saída"
    assert entry["occurred_on"] == today(owner).isoformat(), "Data diferente de hoje no fuso do proprietário"
    before = len(db.scalars(select(FinanceEntry)).all())
    save_draft(db, owner, source, payload)
    assert len(db.scalars(select(FinanceEntry)).all()) == before, "Gravou sem confirmar"
    draft = db.scalar(select(FinanceDraft).where(FinanceDraft.source_key == source))
    assert "confirmada" in resolve_draft(db, owner, draft.id, True)
    assert "já processada" in resolve_draft(db, owner, draft.id, True)
    assert len(db.scalars(select(FinanceEntry)).all()) == before + 1, "Duplicação de lançamento"
    emit("model_passed", source=source, amount="42.90", seconds=round(time.monotonic() - started, 1))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", help="Modelo alternativo somente neste teste isolado")
    parser.add_argument("--source", choices=["text", "document", "photo", "audio"], help="Executa somente a etapa indicada")
    parser.add_argument("--media", action="store_true", help="Testa PDF e foto sintéticos com ferramentas reais")
    parser.add_argument("--audio", help="Áudio sintético OGG em português: hoje gastei 42,90 no almoço")
    parser.add_argument("--telegram", action="store_true", help="Envia mensagem/arquivos fictícios ao chat já vinculado")
    args = parser.parse_args()
    config, connection = live_config()
    if args.model:
        config["ollama_model" if config["ai_provider"] == "ollama" else "lm_studio_model"] = args.model
    emit("configured", provider=config["ai_provider"], model=config["ollama_model"] if config["ai_provider"] == "ollama" else config["lm_studio_model"])
    files = fixture_files(args.audio) if args.media or args.audio else []
    if args.source:
        files = [file for file in files if file[0] == args.source]
    if args.telegram:
        files = asyncio.run(telegram_roundtrip(connection, files))
    engine = create_engine("sqlite://", poolclass=StaticPool)
    Base.metadata.create_all(engine)
    with Session(engine, expire_on_commit=False) as db:
        db.add_all(SystemSetting(key=key, value=value) for key, value in config.items())
        owner = Owner(email="live-check@example.invalid", password_hash="unused", timezone="America/Sao_Paulo")
        db.add(owner)
        db.commit()
        if args.source in (None, "text"):
            verify_text(db, owner, TEXT, "live:text")
        for kind, name, raw in files:
            started = time.monotonic()
            text = extract_file(db, raw, kind, name)
            emit("media_extracted", kind=kind, characters=len(text), seconds=round(time.monotonic() - started, 1))
            verify_text(db, owner, text, "live:" + name)
    engine.dispose()
    emit("passed", production_entries_written=0)


if __name__ == "__main__":
    try:
        main()
    except (AssertionError, ValueError, OSError, HTTPError, SQLAlchemyError, TelegramAPIError) as error:
        details = [{"field": ".".join(map(str, e["loc"])), "type": e["type"]} for e in error.errors()] if isinstance(error, ValidationError) else []
        reason = str(error)[:240] if isinstance(error, (AssertionError, ValueError)) and not isinstance(error, ValidationError) else ""
        emit("failed", error_type=type(error).__name__, fields=details, reason=reason)
        raise SystemExit(1) from None

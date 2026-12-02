import asyncio
import io
import logging
import re
import uuid
import httpx
from zoneinfo import ZoneInfo
from aiogram import Bot, Dispatcher, F
from aiogram.filters import CommandStart
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message
from sqlalchemy import delete, select
from .auth import digest
from .config import settings
from .db import SessionLocal, utcnow
from .models import FinanceDraft, AlertRule, Asset, AuditLog, CorporateAction, Owner, TelegramLink, TreasuryRate
from .services.finance_bot import finance_command, extract_entries, save_draft
from .services.finance_media import extract_file, MAX_BYTES
from .services.ai import GatewayError
from .services.alerts import latest_quote
from .services.notification_messages import date_label, local_time, money, number, quote_is_current, short_text, unit_amount
from .services.reports import build_report
from .services.settings import get_app_setting

dispatcher = Dispatcher()
MENU = InlineKeyboardMarkup(
    inline_keyboard=[
        [
            InlineKeyboardButton(text="📊 Carteira", callback_data="carteira"),
            InlineKeyboardButton(text="🔔 Alertas", callback_data="alertas"),
        ],
        [
            InlineKeyboardButton(text="💰 Proventos", callback_data="proventos"),
            InlineKeyboardButton(text="🏛 Tesouro", callback_data="tesouro"),
        ],
        [InlineKeyboardButton(text="📝 Resumo", callback_data="resumo"),
         InlineKeyboardButton(text="💸 Finanças", callback_data="financas")],
    ]
)


def finance_keyboard(text):
    match = re.match(r"📋 Sugestão #(\d+)", text)
    if not match:
        return MENU
    draft_id = match[1]
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="✅ Confirmar", callback_data=f"finance:confirmar:{draft_id}"),
        InlineKeyboardButton(text="Cancelar", callback_data=f"finance:cancelar:{draft_id}"),
    ], *MENU.inline_keyboard])


@dispatcher.callback_query(F.data.startswith("finance:"))
async def confirm_finance(query: CallbackQuery):
    await query.answer()
    if query.message and query.message.chat.type == "private":
        parts = (query.data or "").split(":")
        if len(parts) != 3 or parts[1] not in {"confirmar", "cancelar"} or not parts[2].isdigit():
            return
        response = await asyncio.to_thread(command_response, query.message.chat.id, f"/{parts[1]} {parts[2]}")
        await query.message.answer(short_text(response), reply_markup=MENU)


def link_account(token, chat_id, username):
    with SessionLocal() as db:
        # DELETE RETURNING consome o código atomicamente inclusive no SQLite.
        owner_id = db.scalar(
            delete(TelegramLink)
            .where(TelegramLink.token_hash == digest(token), TelegramLink.expires_at > utcnow())
            .returning(TelegramLink.owner_id)
        )
        if not owner_id:
            return False
        owner = db.get(Owner, owner_id)
        owner.chat_id, owner.telegram_name = str(chat_id), username
        db.add(AuditLog(action="telegram.link", detail="Conta pessoal vinculada por código temporário"))
        db.commit()
        return True


def rule_label(rule):
    labels = {"automatic": "Perfil automático", "price_above": "Preço acima de",
              "price_below": "Preço abaixo de", "change_up": "Alta diária de",
              "change_down": "Queda diária de", "abnormal": "Oscilação de",
              "high_52w": "Máxima de 52 semanas", "low_52w": "Mínima de 52 semanas"}
    label = labels.get(rule.kind, "Regra")
    if rule.kind in ("high_52w", "low_52w"):
        return label
    suffix = "" if rule.kind.startswith("price") else "%"
    return f"{label} {number(rule.threshold)}{suffix}"


def command_response(chat_id, text, message_id=None):
    with SessionLocal() as db:
        owner = db.scalar(select(Owner).where(Owner.chat_id == str(chat_id)))
        if not owner:
            return "Este chat não está vinculado. Abra Configurações no painel e gere um link de conexão."
        source_key = f"{chat_id}:{message_id}" if message_id is not None else uuid.uuid4().hex
        try:
            response = finance_command(db, owner, text, source_key)
            if response is not None:
                return response
            if text.strip() and not text.strip().startswith("/"):
                existing = db.scalar(select(FinanceDraft).where(FinanceDraft.source_key == source_key))
                if existing:
                    from .services.finance_bot import draft_preview
                    return draft_preview(existing)
                return save_draft(db, owner, source_key, extract_entries(db, owner, text))
        except GatewayError as error:
            db.rollback()
            return str(error)
        except (ValueError, httpx.HTTPError, KeyError, TypeError, IndexError):
            db.rollback()
            return "Não foi possível interpretar. Confira valor, data e formato (/financas), ou a configuração da IA local. Nenhum lançamento foi salvo."
        parts = text.strip().split()
        command = parts[0].split("@")[0].lower().lstrip("/") if parts else "ajuda"
        if command in ("carteira", "resumo", "atualizacao"):
            return build_report(db, compact=True)
        if command == "cotacao":
            if len(parts) != 2:
                return "Use /cotacao PETR4. Cadastre o ativo no painel primeiro."
            asset = db.scalar(select(Asset).where(Asset.ticker == parts[1].upper()))
            quote = latest_quote(db, asset.id) if asset else None
            if not quote:
                return "Ativo não acompanhado ou ainda sem cotação. Confira o painel e o status da fonte de dados."
            if not quote_is_current(quote):
                return f"📈 {asset.ticker}\n\nCotação atual indisponível; preço antigo ou sem horário confiável omitido."
            return (
                f"📈 {asset.ticker}\n\n{money(quote.price, quote.currency)} · dia {number(quote.change_pct, signed=True)}%\n"
                f"{local_time(db, quote.quoted_at)} · {quote.source}"
            )
        if command == "proventos":
            rows = db.scalars(
                select(CorporateAction)
                .where(
                    CorporateAction.status == "confirmed",
                    CorporateAction.payment_date >= utcnow().astimezone(ZoneInfo(owner.timezone)).date(),
                    CorporateAction.ticker.in_(select(Asset.ticker).where(Asset.quantity > 0))
                )
                .order_by(CorporateAction.payment_date, CorporateAction.ticker)
                .limit(12)
            ).all()
            return "💰 Próximos proventos\n\n" + (
                "\n".join(f"• {r.ticker} · {date_label(r.payment_date)}\n  {r.kind} · {unit_amount(r.amount)}" for r in rows)
                or "Nenhum pagamento futuro coletado para suas posições."
            ) + "\n\nElegibilidade não verificada. Todos os eventos no painel."
        if command == "tesouro":
            rows = db.scalars(
                select(TreasuryRate).order_by(TreasuryRate.observed_on.desc(), TreasuryRate.title).limit(15)
            ).all()
            return "🏛 Tesouro Direto\nTaxas diárias; sem atualização em tempo real.\n\n" + (
                "\n".join(f"• {r.title}: {number(r.rate)}%\n  Data-base: {date_label(r.observed_on)}" for r in rows)
                or "Taxas ainda não coletadas."
            )
        if command == "alertas":
            rows = db.execute(
                select(AlertRule, Asset.ticker).join(Asset).where(AlertRule.enabled.is_(True))
            ).all()
            return "🔔 Alertas ativos\n\n" + (
                "\n".join(f"• {ticker}: {rule_label(r)}" for r, ticker in rows)
                or "Configure sua primeira regra no painel."
            )
        if command in ("pausar", "retomar", "sair"):
            if command == "sair":
                owner.chat_id, owner.telegram_name = None, None
            else:
                owner.notifications_enabled = command == "retomar"
            db.add(AuditLog(action=f"telegram.{command}", detail="Comando do proprietário"))
            db.commit()
            return {
                "pausar": "Alertas pausados. Use /retomar para reativar.",
                "retomar": "Alertas reativados.",
                "sair": "Telegram desvinculado. Seus ativos continuam salvos no painel.",
            }[command]
        return ("🤖 Menu\n\n/resumo — visão geral da carteira\n/carteira — resumo da carteira"
                "\n/cotacao PETR4 — preço de um ativo\n/proventos — próximos pagamentos"
                "\n/financas — entradas, saídas, categorias, áudio e documentos com IA local\n/tesouro — taxas diárias\n/alertas — regras ativas\n\n/pausar — pausar avisos"
                "\n/retomar — reativar avisos\n/sair — desvincular Telegram")


@dispatcher.message(CommandStart())
async def start(message: Message):
    if message.chat.type != "private":
        return
    parts = (message.text or "").split(maxsplit=1)
    if len(parts) == 2:
        linked = await asyncio.to_thread(
            link_account, parts[1], message.chat.id, message.from_user.username if message.from_user else None
        )
        await message.answer(
            "✅ Telegram conectado. Configure seus alertas no painel."
            if linked
            else "Código inválido ou expirado. Gere outro link no painel.",
            reply_markup=MENU if linked else None,
        )
    else:
        await message.answer(await asyncio.to_thread(command_response, message.chat.id, "/ajuda"))


@dispatcher.callback_query(F.data.in_({"carteira", "alertas", "proventos", "tesouro", "resumo", "financas"}))
async def callback(query: CallbackQuery):
    await query.answer()
    if query.message and query.message.chat.type == "private":
        text = await asyncio.to_thread(command_response, query.message.chat.id, f"/{query.data}")
        await query.message.answer(short_text(text), reply_markup=MENU)


@dispatcher.message(F.text)
async def commands(message: Message):
    if message.chat.type != "private":
        return
    text = await asyncio.to_thread(command_response, message.chat.id, message.text, message.message_id)
    await message.answer(short_text(text), reply_markup=finance_keyboard(text))


def linked_chat(chat_id):
    with SessionLocal() as db:
        return db.scalar(select(Owner.id).where(Owner.chat_id == str(chat_id))) is not None


def media_response(chat_id, message_id, raw, kind, filename, caption):
    with SessionLocal() as db:
        owner = db.scalar(select(Owner).where(Owner.chat_id == str(chat_id)))
        if not owner:
            return "Chat não vinculado. Conecte o Telegram nas Configurações do painel."
        try:
            text = extract_file(db, raw, kind, filename)
            if caption:
                text += "\nLegenda: " + caption
            return save_draft(db, owner, f"{chat_id}:{message_id}", extract_entries(db, owner, text))
        except GatewayError as error:
            db.rollback()
            return str(error)
        except ValueError as error:
            db.rollback()
            # Erros de validação da IA podem conter dados privados; não reproduza o payload.
            from pydantic import ValidationError
            return "A IA não retornou lançamentos válidos. Tente texto ou comandos /financas." if isinstance(error, ValidationError) else str(error)
        except (httpx.HTTPError, KeyError, TypeError, IndexError):
            db.rollback()
            return "Falha na IA local. Confira o gateway e o modelo. Nenhum lançamento salvo."


@dispatcher.message(F.voice | F.audio | F.document | F.photo)
async def financial_media(message: Message):
    if message.chat.type != "private":
        return
    if not await asyncio.to_thread(linked_chat, message.chat.id):
        await message.answer("Conecte este chat nas Configurações do painel antes de enviar arquivos.")
        return
    attachment = message.voice or message.audio or message.document or message.photo[-1]
    if not attachment.file_size or attachment.file_size > MAX_BYTES:
        await message.answer("Envie um arquivo de até 10 MB.")
        return
    if (message.voice or message.audio) and attachment.duration > 300:
        await message.answer("Envie áudios de até 5 minutos.")
        return
    kind = "document" if message.document else "photo" if message.photo else "audio"
    await message.answer("Analisando localmente… Vou pedir sua confirmação antes de salvar.")
    buffer = io.BytesIO()
    try:
        await message.bot.download(attachment, destination=buffer, timeout=60)
        response = await asyncio.to_thread(media_response, message.chat.id, message.message_id,
            buffer.getvalue(), kind, getattr(attachment, "file_name", "") or "", message.caption or "")
    except Exception:
        logging.getLogger(__name__).warning("Falha no processamento de mídia financeira")
        response = "Não foi possível analisar o arquivo. Tente novamente; /pendentes mostra sugestões já criadas."
    finally:
        buffer.close()
    await message.answer(short_text(response), reply_markup=finance_keyboard(response))


async def main():
    with SessionLocal() as db:
        token = get_app_setting("telegram_bot_token", settings().telegram_bot_token, db=db)
    if not token or settings().demo_mode:
        raise SystemExit("Configure o token do Telegram no painel e desative DEMO_MODE para iniciar o bot.")
    bot = Bot(token)
    # Long polling não precisa de URL pública; não removemos webhooks existentes silenciosamente.
    info = await bot.get_webhook_info()
    if info.url:
        await bot.session.close()
        raise SystemExit(
            "Este bot tem webhook ativo. Use um bot dedicado ou remova o webhook conscientemente."
        )
    await dispatcher.start_polling(bot, allowed_updates=["message", "callback_query"])


if __name__ == "__main__":
    asyncio.run(main())

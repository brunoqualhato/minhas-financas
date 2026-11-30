"""Conteúdo dos alertas e apresentação segura no Telegram."""
from datetime import timedelta
from decimal import Decimal
from email.utils import parsedate_to_datetime
import re
from urllib.parse import urlparse
from zoneinfo import ZoneInfo

from sqlalchemy import select

from ..db import aware, utcnow
from ..models import Asset, Document, Owner, Quote


ASSET_LABELS = {"acao": "Ação", "fii": "FII", "etf": "ETF", "bdr": "BDR", "cripto": "Cripto",
                "moeda": "Moeda", "indice": "Índice"}


def number(value, places=2, signed=False):
    formatted = format(value, f"{'+' if signed else ''},.{places}f")
    return formatted.translate(str.maketrans({",": ".", ".": ","}))


def money(value, currency="BRL", signed=False):
    return f"{'R$' if currency == 'BRL' else currency} {number(value, signed=signed)}"


def local_time(db, value):
    owner = db.scalar(select(Owner))
    zone = ZoneInfo(owner.timezone if owner else "America/Sao_Paulo")
    local = aware(value).astimezone(zone)
    offset = local.strftime("%z")
    return f"{local:%d/%m/%Y %H:%M} (UTC{offset[:3]}:{offset[3:]})"


def date_label(value):
    return value.strftime("%d/%m/%Y") if value else "não informada"


def unit_amount(value):
    if value is None:
        return "valor não informado"
    return f"R$ {number(value, 8).rstrip('0').rstrip(',')} por unidade"


def short_text(text, limit=3800):
    clipped = text.encode("utf-16-le")[:limit * 2].decode("utf-16-le", errors="ignore")
    if clipped != text:
        clipped = clipped.rsplit("\n", 1)[0] + "\n… Conteúdo completo no painel."
    return clipped


def quote_is_current(quote, now=None):
    return bool(quote and quote.source != "open-b3" and quote.quoted_at and
                -timedelta(minutes=2) <= (now or utcnow()) - aware(quote.quoted_at) <= timedelta(minutes=15))


def news_is_current(text, now=None):
    match = re.search(r"^Data: (.+)$", text, re.M)
    try:
        published = parsedate_to_datetime(match[1]) if match else None
        return bool(published and published.tzinfo and
                    -timedelta(minutes=5) <= (now or utcnow()) - published <= timedelta(hours=24))
    except (ValueError, TypeError, OverflowError):
        return False


def asset_context(db, asset, quote=None):
    from .portfolio import portfolio_snapshot

    quote = quote or db.scalar(select(Quote).where(Quote.asset_id == asset.id)
                              .order_by(Quote.quoted_at.desc()).limit(1))
    lines = [f"{ASSET_LABELS.get(asset.asset_class, 'Ativo')} · {asset.name or asset.ticker}"]
    if not quote:
        return "\n".join(lines + ["Cotação indisponível; posição não avaliada."])
    if not quote_is_current(quote):
        return "\n".join(lines + ["⚠ Cotação atrasada ou sem horário confiável; valores omitidos."])
    lines += [f"💵 Valor do ativo: {money(quote.price, quote.currency)} · dia {number(quote.change_pct, signed=True)}%",
              f"{local_time(db, quote.quoted_at)} · Fonte: {quote.source}"]
    if asset.quantity <= 0:
        lines.append("👀 Apenas acompanhado; sem posição na carteira.")
        return "\n".join(lines)
    value = asset.quantity * quote.price
    lines.append(f"💼 Sua posição: {number(asset.quantity, 4).rstrip('0').rstrip(',')} un. · {money(value, quote.currency)}")
    if asset.average_price > 0:
        cost = asset.quantity * asset.average_price
        lines += [f"Resultado sobre custo: {money(value - cost, quote.currency, signed=True)} "
                  f"({number((value / cost - 1) * 100, signed=True)}%)"]
    else:
        lines.append("Preço médio não informado; resultado sobre custo indisponível.")
    if quote.change_pct > -100:
        impact = asset.quantity * (quote.price - quote.price / (1 + quote.change_pct / 100))
        lines.append(f"Impacto diário estimado na posição: {money(impact, quote.currency, signed=True)}")
    snapshot = portfolio_snapshot(db)
    total = Decimal(str(snapshot["total"]))
    lines.append(f"📊 Carteira cotada em BRL: {money(total)}")
    if quote.currency == "BRL" and total > 0:
        lines[-1] += f" · peso {number(value / total * 100)}%"
    if snapshot["missing_positions"]:
        lines.append(f"⚠ {snapshot['missing_positions']} posição(ões) sem avaliação em BRL; total parcial.")
    lines.append("Resultado e impacto estimados; não incluem proventos, taxas ou movimentações.")
    return "\n".join(lines)


def summary_lines(document):
    summary = document.summary or {}
    if not summary.get("facts"):
        states = {"pending": "em processamento", "failed": "indisponível nesta tentativa",
                  "unconfigured": "modelo não configurado", "cancelled": "processamento cancelado"}
        return f"🤖 Resumo IA: {states.get(document.status, 'ainda indisponível')}."
    lines = ["🤖 Resumo IA:"]
    lines += [f"• {item['fact'][:240]}" for item in summary["facts"][:2]]
    if summary.get("risks"):
        lines.append(f"⚠ Ponto de atenção: {summary['risks'][0]['fact'][:180]}")
    if summary.get("interpretations"):
        lines.append(f"💡 Interpretação da IA: {summary['interpretations'][0][:180]}")
    if summary.get("missing"):
        lines.append(f"Não informado: {summary['missing'][0][:180]}")
    if document.incomplete or summary.get("incomplete"):
        lines.append("⚠ Contexto incompleto.")
    lines.append("Evidências no painel. A notícia não comprova a causa da oscilação.")
    return "\n".join(lines)


def document_message(db, document, *, followup=False):
    label = "📰 Notícia" if document.kind == "noticia" else "📄 Documento"
    title = f"{'🤖 Complemento com IA' if followup else label} · {document.ticker}"
    sections = [title, document.title, summary_lines(document)]
    asset = db.scalar(select(Asset).where(Asset.ticker == document.ticker))
    if asset:
        sections.append(asset_context(db, asset))
    sections += [f"🔗 Fonte: {document.source_url}", "Conteúdo informativo; não é recomendação de investimento."]
    return title, "\n\n".join(sections)


def recent_summary(db, ticker):
    document = db.scalar(select(Document).where(
        Document.ticker == ticker, Document.status == "ready", Document.summary.is_not(None),
        Document.created_at >= utcnow() - timedelta(hours=24),
    ).order_by(Document.created_at.desc()).limit(1))
    if not document or (document.kind == "noticia" and not news_is_current(document.text)):
        return ""
    return f"\n\n🗞 Contexto recente · {document.title}\n{summary_lines(document)}\nFonte: {document.source_url}"


def valid_link(value):
    try:
        url = urlparse(value)
        return bool(url.scheme in ("https", "http") and url.hostname and not url.username
                    and not url.password and not any(char.isspace() for char in value))
    except ValueError:
        return False


def telegram_content(item):
    """Botão mantém a URL original; nenhum HTML vindo de notícias é interpretado."""
    links = [item.source] + re.findall(r"https?://[^\s<>]+", item.body)
    source = next((link for link in links if valid_link(link)), None)
    body = item.body
    if source:
        body = body.replace(f"🔗 Fonte: {source}", "").replace(f"Fonte: {source}", "").replace(source, "")
        body = re.sub(r"\n{3,}", "\n\n", body).strip()
    text = short_text(body)
    content = {"text": text, "link_preview_options": {"is_disabled": True}}
    if source:
        label = "📰 Ler notícia" if item.category == "document" and "Notícia" in item.title else "🔗 Abrir fonte"
        content["reply_markup"] = {"inline_keyboard": [[{"text": label, "url": source}]]}
    return content

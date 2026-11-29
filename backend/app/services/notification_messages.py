"""Conteúdo dos alertas e apresentação segura no Telegram."""
from datetime import timedelta
from decimal import Decimal
import re
from urllib.parse import urlparse

from sqlalchemy import select

from ..db import aware, utcnow
from ..models import Asset, Document, Quote


ASSET_LABELS = {"acao": "Ação", "fii": "FII", "etf": "ETF", "bdr": "BDR", "cripto": "Cripto",
                "moeda": "Moeda", "indice": "Índice"}


def number(value, places=2, signed=False):
    formatted = format(value, f"{'+' if signed else ''},.{places}f")
    return formatted.translate(str.maketrans({",": ".", ".": ","}))


def money(value, currency="BRL", signed=False):
    return f"{'R$' if currency == 'BRL' else currency} {number(value, signed=signed)}"


def asset_context(db, asset, quote=None):
    from .portfolio import portfolio_snapshot

    quote = quote or db.scalar(select(Quote).where(Quote.asset_id == asset.id)
                              .order_by(Quote.quoted_at.desc()).limit(1))
    lines = [f"{ASSET_LABELS.get(asset.asset_class, 'Ativo')} · {asset.name or asset.ticker}"]
    if not quote:
        return "\n".join(lines + ["Cotação indisponível; posição não avaliada."])
    lines += [f"💵 Valor do ativo: {money(quote.price, quote.currency)} · dia {number(quote.change_pct, signed=True)}%",
              f"Cotação de {aware(quote.quoted_at):%d/%m/%Y %H:%M} UTC · Fonte: {quote.source}"]
    if utcnow() - aware(quote.quoted_at) > timedelta(minutes=15):
        lines.append("⚠ Cotação atrasada; valores abaixo usam a última observação.")
    if asset.quantity <= 0:
        lines.append("👀 Apenas acompanhado; sem posição na carteira.")
        return "\n".join(lines)
    value = asset.quantity * quote.price
    lines.append(f"💼 Sua posição: {number(asset.quantity, 4)} unidades · {money(value, quote.currency)}")
    if asset.average_price > 0:
        cost = asset.quantity * asset.average_price
        lines += [f"Preço médio: {money(asset.average_price, quote.currency)} · custo informado: {money(cost, quote.currency)}",
                  f"Resultado sobre custo: {money(value - cost, quote.currency, signed=True)} "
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
        lines.append(f"Peso deste ativo: {number(value / total * 100)}% da parcela cotada em BRL")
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
    lines = ["🤖 Resumo com IA — fatos com evidências:"]
    lines += [f"• {item['fact'][:420]}" for item in summary["facts"][:3]]
    if summary.get("risks"):
        lines.append(f"⚠ Ponto de atenção: {summary['risks'][0]['fact'][:300]}")
    if summary.get("interpretations"):
        lines.append(f"💡 Interpretação da IA: {summary['interpretations'][0][:300]}")
    if summary.get("missing"):
        lines.append(f"Não informado: {summary['missing'][0][:180]}")
    if document.incomplete or summary.get("incomplete"):
        lines.append("⚠ Contexto incompleto: o resumo usa somente o conteúdo disponível.")
    lines.append("Confira as evidências no painel; a notícia não comprova a causa da oscilação.")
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
    if not document:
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
        body = body.replace(source, "abrir fonte no botão abaixo")
    # O limite do Telegram conta caracteres UTF-16; preserva emojis sem cortar pares.
    text = body.encode("utf-16-le")[:7600].decode("utf-16-le", errors="ignore")
    if text != body:
        text += "\n… Conteúdo completo no painel."
    content = {"text": text, "link_preview_options": {"is_disabled": True}}
    if source:
        label = "📰 Ler notícia" if item.category == "document" and "Notícia" in item.title else "🔗 Abrir fonte"
        content["reply_markup"] = {"inline_keyboard": [[{"text": label, "url": source}]]}
    return content

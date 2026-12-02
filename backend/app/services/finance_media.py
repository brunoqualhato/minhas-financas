"""Extração local efêmera: PDF/texto, OCR com Tesseract e áudio com whisper.cpp."""
import subprocess
import tempfile
import time
from pathlib import Path
from ..config import settings
from .resources import resource_slot

MAX_BYTES = 10_000_000


def run_local(arguments, timeout=180):
    try:
        subprocess.run(arguments, check=True, timeout=timeout, capture_output=True)
    except FileNotFoundError:
        raise ValueError("Ferramenta local ausente. Configure FFmpeg/whisper.cpp para áudio ou Tesseract para fotos; veja docs/financas.md.") from None
    except (subprocess.SubprocessError, OSError):
        raise ValueError("Não foi possível processar o arquivo localmente. Confira o formato, modelo e ferramentas instaladas.") from None


def extract_file(db, raw, kind, filename=""):
    if settings().demo_mode:
        raise ValueError("Demonstração não processa arquivos pessoais com IA.")
    if not raw or len(raw) > MAX_BYTES:
        raise ValueError("Arquivo vazio ou maior que 10 MB.")
    with resource_slot(db, "ai", 660) as token:
        if not token:
            raise ValueError("IA local ocupada. Aguarde e envie novamente.")
        text = _extract(raw, kind, filename)
    if not text.strip():
        raise ValueError("Nenhum texto reconhecido. Envie uma imagem legível ou um PDF com texto selecionável.")
    if len(text) > 35000:
        raise ValueError("Documento maior que 35 mil caracteres. Divida em partes menores.")
    return text


def _extract(raw, kind, filename, ocr_timeout=180):
    if kind == "document":
        suffix = Path(filename).suffix.lower()
        if suffix in (".txt", ".csv"):
            try:
                return raw.decode("utf-8-sig")
            except UnicodeDecodeError:
                raise ValueError("Envie texto/CSV codificado em UTF-8.") from None
        if suffix != ".pdf":
            raise ValueError("Envie PDF, TXT, CSV, foto, áudio ou mensagem de voz.")
        return extract_pdf(raw)
    with tempfile.TemporaryDirectory(prefix="finance-media-") as directory:
        base = Path(directory)
        source = base / "input"
        source.write_bytes(raw)
        output = base / "result"
        if kind == "photo":
            run_local(["tesseract", str(source), str(output), "-l", "por+eng"], timeout=ocr_timeout)
        else:
            if not settings().whisper_model:
                raise ValueError("Configure WHISPER_MODEL com o modelo local do whisper.cpp para transcrever áudios.")
            wav = base / "audio.wav"
            run_local(["ffmpeg", "-nostdin", "-v", "error", "-protocol_whitelist", "file,pipe",
                       "-format_whitelist", "ogg,mp3,wav,flac,aac,mov,matroska,webm",
                       "-i", str(source), "-t", "301",
                       "-ar", "16000", "-ac", "1", "-c:a", "pcm_s16le", str(wav)])
            # WAV acima de cinco minutos é recusado, sem transcrição silenciosamente parcial.
            import wave
            with wave.open(str(wav)) as audio:
                if audio.getnframes() / audio.getframerate() > 300:
                    raise ValueError("Áudio maior que 5 minutos. Divida em mensagens menores.")
            run_local([settings().whisper_cli, "-m", settings().whisper_model, "-f", str(wav),
                       "-l", "pt", "-otxt", "-of", str(output)], timeout=420)
        result = output.with_suffix(".txt")
        if not result.exists() or result.stat().st_size > 200000:
            raise ValueError("Extração local inválida ou texto muito longo.")
        return result.read_text(encoding="utf-8")


def ocr_pdf_page(page, timeout):
    import pymupdf
    # Limita o raster a 2000 px por lado, inclusive em PDFs com dimensões anormais.
    scale = min(2, 2000 / max(page.rect.width, page.rect.height, 1))
    image = page.get_pixmap(matrix=pymupdf.Matrix(scale, scale)).tobytes("png")
    return _extract(image, "photo", "", ocr_timeout=timeout)


def extract_pdf(raw):
    import pymupdf
    deadline = time.monotonic() + 180
    try:
        with pymupdf.open(stream=raw, filetype="pdf") as pdf:
            if pdf.needs_pass or len(pdf) > 80:
                raise ValueError("PDF protegido ou maior que 80 páginas.")
            parts, scanned = [], 0
            for page in pdf:
                text = page.get_text()
                if not text.strip():
                    scanned += 1
                    remaining = int(deadline - time.monotonic())
                    if scanned > 10 or remaining <= 0:
                        raise ValueError("OCR limitado a 10 páginas digitalizadas e 180 segundos por PDF. Divida o documento.")
                    text = ocr_pdf_page(page, remaining)
                parts.append(text)
            return "\n".join(parts)
    except RuntimeError:
        raise ValueError("PDF inválido. Envie outro PDF ou uma foto legível.") from None

import base64
import io
import os
import zipfile
from dataclasses import dataclass

from PIL import Image, ImageOps, UnidentifiedImageError
try:
    from docx import Document
except ImportError:
    Document = None

try:
    from pypdf import PdfReader
except ImportError:
    PdfReader = None

MAX_UPLOAD_BYTES = 10 * 1024 * 1024
MAX_DOCUMENT_CHARS = 120000
MAX_PDF_PAGES = 200
MAX_OCR_PAGES = 8
MAX_IMAGE_PIXELS = 40_000_000
MAX_IMAGE_EDGE = 2048
MAX_DOCX_UNCOMPRESSED_BYTES = 40 * 1024 * 1024
MAX_DOCX_MEMBERS = 1000
ALLOWED_DOCUMENT_EXTENSIONS = {".pdf", ".docx", ".txt", ".md"}
ALLOWED_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".gif"}


class AttachmentError(ValueError):
    pass


@dataclass(frozen=True)
class ProcessedAttachment:
    filename: str
    kind: str
    text: str = ""
    image_data_url: str = ""


def _safe_display_filename(filename):
    name = os.path.basename((filename or "").replace("\\", "/")).strip()
    name = "".join(character for character in name if character.isprintable())
    if not name or name in {".", ".."}:
        raise AttachmentError("The uploaded file needs a valid filename.")
    return name[:180]


def _ocr_image_bytes(raw_img_bytes, filename="page.png"):
    """Extract text from an image using local pytesseract if installed, else Vision AI fallback."""
    try:
        import pytesseract
        with Image.open(io.BytesIO(raw_img_bytes)) as img:
            text = (pytesseract.image_to_string(img) or "").strip()
            if text:
                return text
    except Exception:
        pass

    try:
        from ai_engine.provider_router import execute_with_fallback, get_configured_providers
        configured = get_configured_providers()
        if configured.get("gemini"):
            data_url = _prepare_image(raw_img_bytes)
            res = execute_with_fallback(
                primary="gemini",
                messages=[
                    {
                        "role": "system",
                        "content": "Extract all visible text, headings, tables, and diagram labels accurately from this page image. Do not invent missing text.",
                    },
                    {
                        "role": "user",
                        "content": [
                            {"type": "text", "text": f"Transcribe and describe visual content in {filename}:"},
                        ],
                    },
                ],
                callers={},
                image_attachments=[data_url],
                max_tokens=1500,
            )
            return res.text
    except Exception:
        pass
    return ""


def _extract_pdf(raw):
    if PdfReader is None:
        raise AttachmentError("PDF extraction requires pypdf. Please install it.")
    if not raw.startswith(b"%PDF-"):
        raise AttachmentError("That file does not appear to be a valid PDF.")
    try:
        reader = PdfReader(io.BytesIO(raw), strict=False)
        if reader.is_encrypted:
            raise AttachmentError("Password-protected PDFs are not supported yet.")
        if len(reader.pages) > MAX_PDF_PAGES:
            raise AttachmentError(f"PDFs are limited to {MAX_PDF_PAGES} pages.")
        pages = []
        total_chars = 0
        ocr_pages_used = 0
        for page_number, page in enumerate(reader.pages, start=1):
            text = (page.extract_text() or "").strip()
            page_images = []
            try:
                page_images = list(getattr(page, "images", []) or [])
            except Exception:
                page_images = []

            if not text and page_images and ocr_pages_used < MAX_OCR_PAGES:
                ocr_parts = []
                for img_file in page_images[:2]:
                    ocr_text = _ocr_image_bytes(img_file.data, getattr(img_file, "name", f"page_{page_number}.png"))
                    if ocr_text:
                        ocr_parts.append(ocr_text)
                if ocr_parts:
                    ocr_pages_used += 1
                    text = "[OCR Extracted]\n" + "\n".join(ocr_parts)
            elif text and page_images:
                text = f"{text}\n[Embedded images on page {page_number}: {len(page_images)}]"

            if not text:
                continue
            remaining = MAX_DOCUMENT_CHARS - total_chars
            if remaining <= 0:
                break
            text = text[:remaining]
            pages.append(f"[Page {page_number}]\n{text}")
            total_chars += len(text)
        if not pages:
            raise AttachmentError(
                "No selectable text was found in this PDF. Scanned PDFs need OCR (install pytesseract or configure OpenAI/Gemini Vision)."
            )
        return "\n\n".join(pages)
    except AttachmentError:
        raise
    except Exception as exc:
        raise AttachmentError("The PDF could not be read. Check that it is not damaged.") from exc


def _validate_docx_archive(raw):
    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            members = archive.infolist()
            if len(members) > MAX_DOCX_MEMBERS:
                raise AttachmentError("This DOCX contains too many internal files to process safely.")
            total_size = sum(member.file_size for member in members)
            if total_size > MAX_DOCX_UNCOMPRESSED_BYTES:
                raise AttachmentError("This DOCX expands beyond the safe processing limit.")
            if "word/document.xml" not in archive.namelist():
                raise AttachmentError("That file is not a valid DOCX document.")
    except AttachmentError:
        raise
    except (zipfile.BadZipFile, OSError) as exc:
        raise AttachmentError("That file is not a valid DOCX document.") from exc


def _extract_docx(raw):
    if Document is None:
        raise AttachmentError("DOCX extraction requires python-docx. Please install it.")
    _validate_docx_archive(raw)
    try:
        document = Document(io.BytesIO(raw))
        parts = []
        for paragraph in document.paragraphs:
            text = paragraph.text.strip()
            if text:
                parts.append(text)
        for table in document.tables:
            for row in table.rows:
                cells = [cell.text.strip() for cell in row.cells]
                if any(cells):
                    parts.append(" | ".join(cells))
        return "\n".join(parts)[:MAX_DOCUMENT_CHARS]
    except Exception as exc:
        raise AttachmentError("The DOCX could not be read. Check that it is not damaged.") from exc


def _extract_text(raw):
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise AttachmentError("Text files must use UTF-8 encoding.") from exc
    return text.strip()[:MAX_DOCUMENT_CHARS]


def _prepare_image(raw):
    try:
        with Image.open(io.BytesIO(raw)) as source:
            if source.format not in {"JPEG", "PNG", "WEBP", "GIF"}:
                raise AttachmentError("Use a JPEG, PNG, WebP, or GIF image.")
            if source.width * source.height > MAX_IMAGE_PIXELS:
                raise AttachmentError("This image is too large to process safely.")
            source.seek(0)
            image = ImageOps.exif_transpose(source).convert("RGB")
            image.thumbnail((MAX_IMAGE_EDGE, MAX_IMAGE_EDGE))
            output = io.BytesIO()
            image.save(output, format="JPEG", quality=85, optimize=True)
    except AttachmentError:
        raise
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as exc:
        raise AttachmentError("The image could not be read. Try a valid JPEG, PNG, WebP, or GIF file.") from exc

    encoded = base64.b64encode(output.getvalue()).decode("ascii")
    return f"data:image/jpeg;base64,{encoded}"


def process_attachment(filename, raw):
    display_name = _safe_display_filename(filename)
    if not raw:
        raise AttachmentError("The selected file is empty.")
    if len(raw) > MAX_UPLOAD_BYTES:
        raise AttachmentError("Files must be 10 MB or smaller.")

    extension = os.path.splitext(display_name)[1].lower()
    if extension in ALLOWED_IMAGE_EXTENSIONS:
        return ProcessedAttachment(
            filename=display_name,
            kind="image",
            image_data_url=_prepare_image(raw),
        )
    if extension not in ALLOWED_DOCUMENT_EXTENSIONS:
        raise AttachmentError("Supported uploads: PDF, DOCX, TXT, MD, JPEG, PNG, WebP, and GIF.")

    if extension == ".pdf":
        text = _extract_pdf(raw)
    elif extension == ".docx":
        text = _extract_docx(raw)
    else:
        text = _extract_text(raw)
    if not text:
        raise AttachmentError("No readable text was found in this file.")

    return ProcessedAttachment(filename=display_name, kind="document", text=text)

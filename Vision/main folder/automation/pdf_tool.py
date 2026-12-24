import os
import re
import textwrap
import unicodedata
import uuid
from datetime import datetime

from core.config import OUTPUT_DIR
from ai_engine.llm_service import ask_gemini, ask_groq_model
from PIL import Image, ImageDraw, ImageFont

SUMMARY_CHUNK_CHARS = 7_000
SUMMARY_MERGE_CHARS = 14_000
SUMMARY_MAX_COMPLETION_TOKENS = 1_200
MAX_PDF_SOURCE_CHARS = 1_000_000

PDF_INTENT_PATTERN = re.compile(
    r"^\s*(?:please\s+)?(?:summari[sz]e\b|summary\b|"
    r"(?:make|create|generate|build|write|export)\b.+\bpdf\b|"
    r"pdf\s+(?:summary|report|notes|invoice|document)\b|"
    r"(?:isko|is|iss|ye)\s+(?:text\s+)?(?:summari[sz]e|summary)\b)",
    re.IGNORECASE,
)
PDF_TOPIC_CREATE_PATTERN = re.compile(
    r"^\s*(?:please\s+)?(?:make|create|generate|build|write|export)\b.+\bpdf\b",
    re.IGNORECASE,
)
PDF_DELIMITER_PREFIX_PATTERN = re.compile(
    r"^\s*(?:please\s+)?(?:(?:(?:isko|is|iss|ye)\s+)?(?:summari[sz]e|summary)"
    r"(?:\s+(?:this|that|the following|the given)(?:\s+(?:text|content|passage))?)?"
    r"(?:\s+(?:and|aur)\s+(?:make|create|generate)\s+(?:me\s+)?(?:a\s+)?pdf)?"
    r"|(?:make|create|generate)\s+(?:me\s+)?(?:a\s+)?pdf(?:\s+(?:summary|of))?"
    r"|pdf\s+summary)\s*$",
    re.IGNORECASE,
)


def extract_pdf_text(text):
    """Extract text from a summary/PDF request, or return None if unrelated."""
    if not PDF_INTENT_PATTERN.match(text or ""):
        return None

    source = (text or "").strip()
    colon = source.find(":")
    if colon >= 0 and PDF_DELIMITER_PREFIX_PATTERN.fullmatch(source[:colon]):
        source = source[colon + 1:]
    else:
        source = re.sub(
            r"^\s*(?:please\s+)?(?:(?:isko|is|iss|ye)\s+)?(?:summari[sz]e|summary)\b",
            "",
            source,
            flags=re.IGNORECASE,
        )
        source = re.sub(
            r"^\s*(?:(?:this|that|it|the following|the given|ye|is|iss|isko)\s+)?(?:text|content|passage)\b",
            "",
            source,
            flags=re.IGNORECASE,
        )
        source = re.sub(
            r"^\s*(?:this|that|it|the following|the given|ye|is|iss|isko)\b\s*",
            "",
            source,
            flags=re.IGNORECASE,
        )
        source = re.sub(
            r"^\s*(?:(?:and|aur)\s+)?(?:make|create|generate)\s+(?:me\s+)?(?:a\s+)?pdf\b",
            "",
            source,
            flags=re.IGNORECASE,
        )
        source = re.sub(
            r"^\s*(?:(?:karke|kar\s+ke)\s+)?(?:(?:acha|achha|accha|good|nice)\s+sa\s+)?"
            r"pdf\s+bana(?:o|iye|do|ne)?(?:\s+ke)?(?:\s+(?:de|do|dena))?\b",
            "",
            source,
            flags=re.IGNORECASE,
        )
        source = re.sub(r"\s+(?:and\s+)?(?:make|create|generate)\s+(?:me\s+)?(?:a\s+)?pdf\s*$", "", source, flags=re.IGNORECASE)

    source = re.sub(r"^\s*(?:(?:and|aur)\s+)?(?:into|as)\s+(?:a\s+)?pdf\b", "", source, flags=re.IGNORECASE)
    source = re.sub(r"^\s*(?:this|the following|the given|ye|is|iss)\s+(?:text|content|passage)\b", "", source, flags=re.IGNORECASE)
    source = source.strip(" \t\r\n:,-")
    return source or ""


def _pdf_ascii(text):
    replacements = {
        "\u2018": "'", "\u2019": "'", "\u201c": '"', "\u201d": '"',
        "\u2013": "-", "\u2014": "-", "\u2022": "-", "\u2026": "...",
    }
    for source, replacement in replacements.items():
        text = text.replace(source, replacement)
    return unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")


def _pdf_text(text, font, size, x, y, color):
    safe_text = _pdf_ascii(text).replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    red, green, blue = color
    return f"BT /{font} {size} Tf {red:.3f} {green:.3f} {blue:.3f} rg 1 0 0 1 {x} {y} Tm ({safe_text}) Tj ET\n"


def _has_non_ascii(text):
    return any(ord(ch) > 127 for ch in (text or ""))


def _load_unicode_font(size=18, bold=False):
    candidates = (
        [
            r"C:\Windows\Fonts\NirmalaB.ttf",
            r"C:\Windows\Fonts\seguisb.ttf",
            r"C:\Windows\Fonts\arialbd.ttf",
        ]
        if bold
        else [
            r"C:\Windows\Fonts\Nirmala.ttf",
            r"C:\Windows\Fonts\segoeui.ttf",
            r"C:\Windows\Fonts\arial.ttf",
        ]
    )
    for path in candidates:
        if os.path.isfile(path):
            try:
                return ImageFont.truetype(path, size=size)
            except Exception:
                continue
    return ImageFont.load_default()


def _write_unicode_pdf(summary, title):
    """Render Unicode/Hindi + tables/headings cleanly to multi-page PDF via Pillow."""
    page_w, page_h = 1240, 1754  # ~150 DPI A4
    margin = 100
    body_font = _load_unicode_font(22, bold=False)
    bold_font = _load_unicode_font(22, bold=True)
    h2_font = _load_unicode_font(28, bold=True)
    title_font = _load_unicode_font(40, bold=True)
    small_font = _load_unicode_font(17, bold=False)

    pages = []

    def new_page(page_num):
        img = Image.new("RGB", (page_w, page_h), (249, 251, 254))
        draw = ImageDraw.Draw(img)
        if page_num == 1:
            draw.rectangle([0, 0, page_w, 240], fill=(9, 19, 41))
            draw.rectangle([0, 240, page_w, 248], fill=(33, 184, 191))
            draw.text((margin, 44), "AI VISION  /  DOCUMENT", font=small_font, fill=(140, 224, 232))
            draw.text((margin, 92), title[:54], font=title_font, fill=(255, 255, 255))
            draw.text((margin, 176), datetime.now().strftime("PREPARED  %d %b %Y"), font=small_font, fill=(194, 214, 237))
            y_start = 290
        else:
            draw.rectangle([0, 0, page_w, 105], fill=(9, 19, 41))
            draw.rectangle([0, 105, page_w, 111], fill=(33, 184, 191))
            draw.text((margin, 36), title[:68], font=h2_font, fill=(255, 255, 255))
            y_start = 150
        pages.append((img, draw))
        return draw, y_start

    draw, y = new_page(1)
    bottom_limit = page_h - 110

    def ensure_space(needed=40):
        nonlocal draw, y
        if y + needed > bottom_limit:
            draw, y = new_page(len(pages) + 1)

    for raw_line in summary.splitlines():
        line = raw_line.strip()
        if not line:
            y += 14
            continue
        if line.startswith("|") and line.endswith("|"):
            cells = [c.strip() for c in line.strip("|").split("|")]
            if all(re.fullmatch(r":?-{2,}:?", c) for c in cells if c):
                continue
            ensure_space(46)
            col_w = (page_w - 2 * margin) // max(1, len(cells))
            draw.rectangle([margin, y, page_w - margin, y + 38], outline=(180, 200, 222), fill=(238, 245, 252))
            for idx, cell in enumerate(cells):
                draw.text((margin + idx * col_w + 10, y + 7), cell[:28], font=small_font, fill=(24, 38, 58))
            y += 42
            continue
        heading_level = len(line) - len(line.lstrip("#")) if line.startswith("#") else 0
        if heading_level:
            line = line.lstrip("# ").strip()
            ensure_space(56)
            y += 8
            draw.rectangle([margin, y + 4, margin + 6, y + 34], fill=(33, 184, 191))
            draw.text((margin + 18, y), line[:72], font=h2_font if heading_level <= 2 else bold_font, fill=(18, 56, 97))
            y += 46
            continue
        line = re.sub(r"\*\*(.*?)\*\*|__(.*?)__|[*_`]", lambda m: m.group(1) or m.group(2) or "", line)
        is_bullet = line.startswith(("- ", "* "))
        if is_bullet:
            line = "• " + line[2:].strip()
        wrapped = textwrap.wrap(line, width=74, break_long_words=True) or [""]
        for wline in wrapped:
            ensure_space(34)
            draw.text((margin + (20 if is_bullet else 0), y), wline, font=body_font, fill=(38, 48, 68))
            y += 32

    total_pages = len(pages)
    rendered = []
    for idx, (img, d) in enumerate(pages, start=1):
        d.line([(margin, page_h - 75), (page_w - margin, page_h - 75)], fill=(198, 210, 226), width=2)
        d.text((margin, page_h - 56), "VISION AI  /  GENERATED DOCUMENT", font=small_font, fill=(90, 108, 134))
        d.text((page_w - margin - 140, page_h - 56), f"PAGE {idx} OF {total_pages}", font=small_font, fill=(90, 108, 134))
        rendered.append(img)

    filename = f"vision_summary_{uuid.uuid4().hex[:12]}.pdf"
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    out_path = os.path.join(OUTPUT_DIR, filename)
    rendered[0].save(out_path, "PDF", resolution=150.0, save_all=True, append_images=rendered[1:])
    return filename


def _write_summary_pdf(summary):
    page_width, page_height = 595, 842
    margin = 52
    source_lines = summary.splitlines()
    title_index = next(
        (index for index, line in enumerate(source_lines) if line.strip().startswith("#")),
        None,
    )
    title = (
        source_lines[title_index].lstrip("# ").strip()
        if title_index is not None
        else next((line.strip() for line in source_lines if line.strip()), "Vision Summary")
    )
    title = re.sub(r"[*_`]", "", title)[:110]
    if _has_non_ascii(summary):
        return _write_unicode_pdf(summary, title)
    if title_index is not None:
        source_lines.pop(title_index)

    pages = [[]]
    y = 660

    def add_block(text, kind="paragraph", gap=15):
        nonlocal y
        if kind == "section" and y < 92:
            pages.append([])
            y = 748
        elif y < 62:
            pages.append([])
            y = 748
        pages[-1].append((text, kind, y))
        y -= gap

    for raw_line in source_lines:
        line = raw_line.strip()
        if not line:
            y -= 6
            continue
        if line.startswith("|") and line.endswith("|"):
            cells = [c.strip() for c in line.strip("|").split("|")]
            if not all(re.fullmatch(r":?-{2,}:?", c) for c in cells if c):
                add_block("  |  ".join(cells)[:92], "bullet", 14)
            continue
        heading_level = len(line) - len(line.lstrip("#")) if line.startswith("#") else 0
        if heading_level:
            line = line.lstrip("# ").strip()
        line = re.sub(r"\*\*(.*?)\*\*|__(.*?)__|[*_`]", lambda match: match.group(1) or match.group(2) or "", line)
        if not line:
            continue
        kind = (
            "section" if heading_level == 2
            else "subsection" if heading_level >= 3
            else "bullet" if line.startswith(("- ", "* "))
            else "paragraph"
        )
        if kind == "bullet":
            line = line[2:].strip()
        width = 78 if kind == "section" else 84 if kind == "subsection" else 88 if kind == "bullet" else 96
        wrapped = textwrap.wrap(line, width=width, break_long_words=True, break_on_hyphens=False) or [""]
        if kind in ("section", "subsection"):
            y -= 5
        for wrapped_line in wrapped:
            gap = 19 if kind == "section" else 17 if kind == "subsection" else 15 if kind == "paragraph" else 14
            add_block(wrapped_line, kind, gap)

    page_count = len(pages)
    objects = [b""] * (2 + page_count * 2 + 2)
    page_ids = [3 + index * 2 for index in range(page_count)]
    font_regular_id = 3 + page_count * 2
    font_bold_id = font_regular_id + 1
    objects[0] = b"<< /Type /Catalog /Pages 2 0 R >>"
    objects[1] = f"<< /Type /Pages /Kids [{' '.join(f'{page_id} 0 R' for page_id in page_ids)}] /Count {page_count} >>".encode("ascii")

    for index, page_lines in enumerate(pages):
        page_id = page_ids[index]
        content_id = page_id + 1
        commands = [
            "0.976 0.984 0.996 rg 0 0 595 842 re f\n",
        ]
        if index == 0:
            commands.extend([
                "0.035 0.075 0.16 rg 0 690 595 152 re f\n",
                "0.13 0.72 0.75 rg 0 686 595 4 re f\n",
                _pdf_text("VISION  /  EXECUTIVE BRIEF", "F2", 9, margin, 813, (0.55, 0.88, 0.91)),
            ])
            title_lines = textwrap.wrap(title, width=48, break_long_words=True)[:2] or ["Vision Summary"]
            if len(title_lines) == 2:
                title_lines[1] = title_lines[1][:45].rstrip() + "..."
            for title_line_index, title_line in enumerate(title_lines):
                commands.append(_pdf_text(title_line, "F2", 20, margin, 779 - title_line_index * 27, (1, 1, 1)))
            commands.extend([
                _pdf_text(datetime.now().strftime("PREPARED  %d %b %Y"), "F1", 9, margin, 718, (0.76, 0.84, 0.93)),
                "0.82 0.87 0.93 RG 0.65 w 52 700 m 543 700 l S\n",
            ])
        else:
            commands.extend([
                "0.035 0.075 0.16 rg 0 786 595 56 re f\n",
                "0.13 0.72 0.75 rg 0 782 595 4 re f\n",
                _pdf_text("VISION  /  EXECUTIVE BRIEF", "F2", 9, margin, 816, (0.55, 0.88, 0.91)),
                _pdf_text(title[:68], "F2", 12, margin, 796, (1, 1, 1)),
            ])
        for text, kind, line_y in page_lines:
            if kind == "section":
                commands.append(f"0.13 0.72 0.75 rg 52 {line_y - 3} 3 13 re f\n")
                commands.append(_pdf_text(text, "F2", 11, 63, line_y, (0.07, 0.22, 0.38)))
            elif kind == "subsection":
                commands.append(_pdf_text(text, "F2", 10, 57, line_y, (0.16, 0.37, 0.52)))
            elif kind == "bullet":
                commands.append(f"0.13 0.55 0.7 rg 56 {line_y + 3} 3 3 re f\n")
                commands.append(_pdf_text(text, "F1", 9.5, 68, line_y, (0.16, 0.2, 0.29)))
            else:
                commands.append(_pdf_text(text, "F1", 9.5, margin, line_y, (0.16, 0.2, 0.29)))
        commands.extend([
            "0.78 0.83 0.9 RG 0.65 w 52 48 m 543 48 l S\n",
            _pdf_text("VISION AI  /  CONFIDENTIAL SUMMARY", "F2", 7.5, margin, 31, (0.35, 0.42, 0.53)),
            _pdf_text(f"PAGE  {index + 1}  OF  {page_count}", "F1", 7.5, 480, 31, (0.35, 0.42, 0.53)),
        ])
        stream = "".join(commands).encode("ascii")
        objects[page_id - 1] = (
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {page_width} {page_height}] "
            f"/Resources << /Font << /F1 {font_regular_id} 0 R /F2 {font_bold_id} 0 R >> >> "
            f"/Contents {content_id} 0 R >>"
        ).encode("ascii")
        objects[content_id - 1] = b"<< /Length " + str(len(stream)).encode("ascii") + b" >>\nstream\n" + stream + b"endstream"

    objects[font_regular_id - 1] = b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>"
    objects[font_bold_id - 1] = b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>"

    pdf = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets = [0]
    for object_id, body in enumerate(objects, start=1):
        offsets.append(len(pdf))
        pdf.extend(f"{object_id} 0 obj\n".encode("ascii"))
        pdf.extend(body)
        pdf.extend(b"\nendobj\n")
    xref_offset = len(pdf)
    pdf.extend(f"xref\n0 {len(offsets)}\n".encode("ascii"))
    pdf.extend(b"0000000000 65535 f \n")
    for offset in offsets[1:]:
        pdf.extend(f"{offset:010d} 00000 n \n".encode("ascii"))
    pdf.extend(
        f"trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref_offset}\n%%EOF".encode("ascii")
    )

    filename = f"vision_summary_{uuid.uuid4().hex[:12]}.pdf"
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    with open(os.path.join(OUTPUT_DIR, filename), "wb") as pdf_file:
        pdf_file.write(pdf)
    return filename


def _extractive_summary(source, max_sentences=18):
    stop_words = {
        "about", "after", "again", "also", "among", "because", "been", "being",
        "before", "between", "both", "could", "does", "each", "from", "have",
        "into", "more", "most", "other", "over", "same", "some", "such", "than",
        "that", "their", "them", "then", "there", "these", "they", "this", "those",
        "through", "under", "very", "what", "when", "where", "which", "while",
        "with", "would", "your", "and", "are", "for", "not", "the", "was", "were",
        "will", "you", "but", "can", "has", "had", "her", "his", "its", "our",
        "she", "who", "why", "how", "all", "any", "per", "use", "used",
    }
    cleaned = re.sub(r"(?m)^\s{0,3}#{1,6}\s*", "", source)
    cleaned = re.sub(r"(?m)^\s*[-*+]\s+", "", cleaned)
    sentences = [
        re.sub(r"\s+", " ", sentence).strip()
        for sentence in re.split(r"(?<=[.!?])\s+|\n+", cleaned)
    ]
    sentences = [sentence for sentence in sentences if len(sentence) >= 35]
    if not sentences:
        return "# Summary\n\n" + textwrap.fill(cleaned.strip()[:5000], width=90)

    frequencies = {}
    sentence_words = []
    for sentence in sentences:
        words = [word.lower() for word in re.findall(r"[A-Za-z0-9][A-Za-z0-9'-]*", sentence)]
        meaningful = [word for word in words if len(word) > 2 and word not in stop_words]
        sentence_words.append(meaningful)
        for word in set(meaningful):
            frequencies[word] = frequencies.get(word, 0) + 1

    scores = []
    for index, (sentence, words) in enumerate(zip(sentences, sentence_words)):
        if words:
            score = sum(frequencies[word] for word in words) / (len(words) ** 0.5)
            if index == 0:
                score *= 1.2
        else:
            score = 0
        scores.append((score, index, sentence))

    ranked = sorted(scores, reverse=True)[:max_sentences]
    selected = sorted((index, sentence) for _, index, sentence in ranked)
    return "# Key points\n\n" + "\n".join(f"- {sentence}" for _, sentence in selected)


def _split_summary_source(source, max_chars=SUMMARY_CHUNK_CHARS):
    chunks = []
    current = ""
    segments = re.split(r"(?<=[.!?])\s+|\n+", source)
    for segment in segments:
        segment = segment.strip()
        while len(segment) > max_chars:
            cut = segment.rfind(" ", 0, max_chars + 1)
            if cut < max_chars // 2:
                cut = max_chars
            piece, segment = segment[:cut].strip(), segment[cut:].strip()
            if current:
                chunks.append(current)
                current = ""
            if piece:
                chunks.append(piece)
        if not segment:
            continue
        if current and len(current) + len(segment) + 1 > max_chars:
            chunks.append(current)
            current = segment
        else:
            current = f"{current}\n{segment}" if current else segment
    if current:
        chunks.append(current)
    return chunks


def _request_summary(messages):
    providers = (
        ("Groq", lambda: ask_groq_model(messages, max_completion_tokens=SUMMARY_MAX_COMPLETION_TOKENS)),
        ("Gemini", lambda: ask_gemini(messages, max_tokens=SUMMARY_MAX_COMPLETION_TOKENS)),
    )
    for provider_name, request in providers:
        try:
            result = request()
        except Exception as exc:
            print("PDF Summary Provider Error:", repr(exc))
            result = ""
        if result:
            return result, provider_name
    return "", None


def _group_summaries(summaries, max_chars=SUMMARY_MERGE_CHARS):
    groups = []
    current = []
    current_length = 0
    for summary in summaries:
        if current and current_length + len(summary) + 2 > max_chars:
            groups.append("\n\n".join(current))
            current = []
            current_length = 0
        current.append(summary)
        current_length += len(summary) + 2
    if current:
        groups.append("\n\n".join(current))
    return groups


def create_structured_pdf(content, title=None):
    """Generate a downloadable PDF directly from structured Markdown content."""
    text = str(content or "").strip()
    if title and not text.lstrip().startswith("#"):
        text = f"# {title}\n\n{text}"
    filename = _write_summary_pdf(text)
    return {
        "filename": filename,
        "pdf_url": f"/generated/{filename}",
    }


def _verify_generated_pdf(filename):
    path = os.path.join(OUTPUT_DIR, filename)
    if not os.path.isfile(path) or os.path.getsize(path) == 0:
        raise RuntimeError(f"Generated PDF '{filename}' could not be verified on disk.")
    return path


def handle_pdf_command(text):
    """Summarize supplied text or author a requested PDF and return a verified download."""
    raw_text = (text or "").strip()
    if any(k in raw_text.lower() for k in ("python code", "write code for", "how to create a pdf in python")):
        return None
    source = extract_pdf_text(raw_text)
    if source is None:
        if PDF_INTENT_PATTERN.match(raw_text):
            source = raw_text
        else:
            return None
    if not source:
        return {"reply": "Sir, jis topic ya text ka PDF banana hai woh batayein. Example: Create a PDF report on AI"}
    if len(source) > MAX_PDF_SOURCE_CHARS:
        return {"reply": "Sir, ek baar mein 10 lakh characters tak summarize kar sakta hoon. Is text ko chhote parts mein bhej dein."}

    is_topic_authoring = bool(PDF_TOPIC_CREATE_PATTERN.match(raw_text)) and len(source) < 600 and ":" not in raw_text
    if is_topic_authoring:
        author_prompt = (
            "Create a clean, well-structured document in Markdown for this user request. "
            "Include a clear title (#), section headings (##), concise paragraphs, bullet points, "
            "and a Markdown comparison table if relevant. If the user asked for Hindi, include Hindi Devanagari text.\n\n"
            f"User request: {raw_text}"
        )
        authored, _ = _request_summary([
            {"role": "system", "content": "You write clean, factual Markdown documents ready for PDF export."},
            {"role": "user", "content": author_prompt},
        ])
        if not authored:
            authored = (
                f"# {source[:80]}\n\n"
                "## Overview\n\n"
                f"Document prepared for: {source}.\n\n"
                "## Key Details\n\n"
                "- Generated locally by AI Vision PDF Engine\n"
                "- Supports headings, paragraphs, tables, and page numbers\n\n"
                "| Section | Status |\n"
                "| --- | --- |\n"
                "| Content | Structured |\n"
                "| Output | Verified PDF |\n"
            )
        filename = _write_summary_pdf(authored)
        _verify_generated_pdf(filename)
        pdf_url = f"/generated/{filename}"
        return {
            "reply": (
                "**Direct Answer**\n\n"
                "Your PDF has been generated successfully.\n\n"
                f"**File:** {filename}\n\n"
                f"**Download:** [Download PDF]({pdf_url})\n\n"
                "**Included:**\n"
                "- Headings and paragraphs\n"
                "- Structured tables / bullet points\n"
                "- Page numbers and verified output"
            ),
            "summary": authored,
            "pdf_url": pdf_url,
            "filename": filename,
        }

    chunks = _split_summary_source(source)
    partial_summaries = []
    used_local_fallback = False
    used_secondary_provider = False
    for chunk in chunks:
        prompt = (
            "Summarize this part of a larger source accurately. Preserve important facts, names, "
            "numbers, definitions, examples, and conclusions. Remove repetition and distinguish "
            "facts from recommendations. Use a concise title and clear Markdown headings/bullets. "
            "Keep the source language; for Hindi, use Roman Hinglish. Do not invent facts.\n\n"
            f"Source part:\n{chunk}"
        )
        part_summary, provider_name = _request_summary([
            {"role": "system", "content": "You create accurate, well-structured summaries."},
            {"role": "user", "content": prompt},
        ])
        if not part_summary:
            part_summary = _extractive_summary(chunk, max_sentences=10)
            used_local_fallback = True
        used_secondary_provider |= provider_name == "Gemini"
        partial_summaries.append(part_summary)

    summary_groups = partial_summaries
    while len(summary_groups) > 1:
        merge_groups = _group_summaries(summary_groups)
        if len(merge_groups) >= len(summary_groups):
            summary = _extractive_summary("\n\n".join(summary_groups), max_sentences=24)
            used_local_fallback = True
            break

        reduced_summaries = []
        for merge_source in merge_groups:
            merge_prompt = (
                "Combine these summaries of consecutive parts of one source into a cohesive, "
                "professional report. Remove repetition, retain important facts, figures and "
                "conclusions from all parts, and organize with a descriptive title, executive "
                "summary, clear sections, and concise takeaways. Do not invent facts. "
                "Return concise Markdown.\n\n"
                f"Part summaries:\n{merge_source}"
            )
            merged, provider_name = _request_summary([
                {"role": "system", "content": "You combine partial notes into a complete, polished report."},
                {"role": "user", "content": merge_prompt},
            ])
            if not merged:
                merged = _extractive_summary(merge_source, max_sentences=14)
                used_local_fallback = True
            used_secondary_provider |= provider_name == "Gemini"
            reduced_summaries.append(merged)

        summary_groups = reduced_summaries
    else:
        summary = summary_groups[0]

    if used_local_fallback:
        fallback_note = " Kuch sections par AI limit aayi, isliye unke key points local summary se include kiye gaye hain."
    elif used_secondary_provider:
        fallback_note = " Summary AI provider fallback ke through tayyar ki hai."
    elif len(chunks) > 1:
        fallback_note = f" Pura text {len(chunks)} parts mein process karke combine kiya hai."
    else:
        fallback_note = ""

    filename = _write_summary_pdf(summary)
    _verify_generated_pdf(filename)
    pdf_url = f"/generated/{filename}"
    return {
        "reply": (
            "**Direct Answer**\n\n"
            "Your PDF has been generated successfully.\n\n"
            f"**File:** {filename}\n\n"
            f"**Download:** [Download PDF]({pdf_url})\n\n"
            "**Included:**\n"
            "- Structured summary with headings and bullet points\n"
            "- Page numbers and verified local PDF output"
            + (f"\n- Note: {fallback_note.strip()}" if fallback_note else "")
        ),
        "summary": summary,
        "pdf_url": pdf_url,
        "filename": filename,
    }


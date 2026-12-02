import os
import re
import textwrap
import unicodedata
import uuid
import webbrowser
from datetime import datetime
from urllib.parse import quote_plus, urlsplit

from config import OUTPUT_DIR

SUMMARY_CHUNK_CHARS = 7_000
SUMMARY_MERGE_CHARS = 14_000
SUMMARY_MAX_COMPLETION_TOKENS = 1_200
MAX_PDF_SOURCE_CHARS = 1_000_000


SITES = {
    "youtube": ("https://www.youtube.com", "https://www.youtube.com/results?search_query={query}"),
    "google": ("https://www.google.com", "https://www.google.com/search?q={query}"),
    "bing": ("https://www.bing.com", "https://www.bing.com/search?q={query}"),
    "duckduckgo": ("https://duckduckgo.com", "https://duckduckgo.com/?q={query}"),
    "github": ("https://github.com", "https://github.com/search?q={query}"),
    "instagram": ("https://www.instagram.com", "https://www.instagram.com/explore/search/keyword/?q={query}"),
    "facebook": ("https://www.facebook.com", "https://www.facebook.com/search/top/?q={query}"),
    "wikipedia": ("https://www.wikipedia.org", "https://en.wikipedia.org/w/index.php?search={query}"),
    "whatsapp": ("https://web.whatsapp.com", None),
    "amazon": ("https://www.amazon.com", "https://www.amazon.com/s?k={query}"),
    "netflix": ("https://www.netflix.com", None),
    "reddit": ("https://www.reddit.com", "https://www.reddit.com/search/?q={query}"),
    "linkedin": ("https://www.linkedin.com", "https://www.linkedin.com/search/results/all/?keywords={query}"),
    "twitter": ("https://x.com", "https://x.com/search?q={query}"),
    "x": ("https://x.com", "https://x.com/search?q={query}"),
    "gmail": ("https://mail.google.com", None),
    "maps": ("https://www.google.com/maps", "https://www.google.com/maps/search/?api=1&query={query}"),
    "spotify": ("https://open.spotify.com", "https://open.spotify.com/search/{query}"),
    "stackoverflow": ("https://stackoverflow.com", "https://stackoverflow.com/search?q={query}"),
}

OPEN_PATTERN = re.compile(r"^\s*open\s+(.+?)\s*$", re.IGNORECASE)
SEARCH_PATTERN = re.compile(
    r"\s+(?:and\s+)?search(?:\s+(?:for|this)(?:\s+for)?)?\s+(.+?)\s*$",
    re.IGNORECASE,
)
PDF_INTENT_PATTERN = re.compile(
    r"^\s*(?:please\s+)?(?:summari[sz]e\b|summary\b|"
    r"(?:make|create|generate)\s+(?:me\s+)?(?:a\s+)?pdf\b|"
    r"pdf\s+summary\b|(?:isko|is|iss|ye)\s+(?:text\s+)?"
    r"(?:summari[sz]e|summary)\b)",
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
    from ai_service import ask_groq_model, ask_openai

    providers = (
        ("Groq", lambda: ask_groq_model(messages, max_completion_tokens=SUMMARY_MAX_COMPLETION_TOKENS)),
        ("OpenAI", lambda: ask_openai(messages, max_tokens=SUMMARY_MAX_COMPLETION_TOKENS)),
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


def handle_pdf_command(text):
    """Summarize supplied text and return a downloadable PDF response."""
    source = extract_pdf_text(text)
    if source is None:
        return None
    if not source:
        return {"reply": "Sir, jis text ka summary chahiye woh message mein paste kar dein. Example: summarize this and make PDF: [your text]"}
    if len(source) > MAX_PDF_SOURCE_CHARS:
        return {"reply": "Sir, ek baar mein 10 lakh characters tak summarize kar sakta hoon. Is text ko chhote parts mein bhej dein."}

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
        used_secondary_provider |= provider_name == "OpenAI"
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
            used_secondary_provider |= provider_name == "OpenAI"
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
    return {
        "reply": "Sir, aapka summary PDF tayyar hai. Neeche button se download karke share kar sakte hain." + fallback_note,
        "summary": summary,
        "pdf_url": f"/generated/{filename}",
        "filename": filename,
    }


def parse_open_command(text):
    """Return a safe destination URL for an open command, or None."""
    match = OPEN_PATTERN.match(text or "")
    if not match:
        return None

    target = match.group(1).strip()
    query = None
    search_match = SEARCH_PATTERN.search(target)
    if search_match:
        query = search_match.group(1).strip()
        target = target[:search_match.start()].strip()

    target = re.sub(r"\s+website$", "", target, flags=re.IGNORECASE).strip()
    key = target.casefold().strip().rstrip(".,!?/")

    if key in SITES:
        base_url, search_url = SITES[key]
        if query and search_url:
            return search_url.format(query=quote_plus(query))
        if query:
            return f"https://www.google.com/search?q={quote_plus(target + ' ' + query)}"
        return base_url

    # Accept an explicit hostname, but never pass arbitrary schemes to the browser.
    host = key.removeprefix("https://").removeprefix("http://").split("/", 1)[0]
    parsed = urlsplit(f"https://{host}")
    if "." in host and parsed.hostname and " " not in host:
        base_url = f"https://{host}"
        if query:
            return f"https://www.google.com/search?q={quote_plus('site:' + host + ' ' + query)}"
        return base_url

    search_text = f"{target} {query}" if query else target
    return f"https://www.google.com/search?q={quote_plus(search_text)}"


def handle_open_command(text):
    """Open a requested website and return response details, or None."""
    url = parse_open_command(text)
    if url is None:
        return None

    opened = webbrowser.open(url, new=2, autoraise=True)
    if opened:
        reply = f"Opening {urlsplit(url).hostname}."
    else:
        reply = "Browser ko automatically open nahi kar paya. Neeche diya link use karo."
    return {"reply": reply, "url": url, "opened": opened}

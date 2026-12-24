import csv
import os
import re
import uuid

from core.config import OUTPUT_DIR

try:
    from docx import Document
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.shared import Inches
except ImportError:
    Document = None


FILE_CREATE_PATTERN = re.compile(
    r"^\s*(?:please\s+)?(?:create|generate|make|build|save|export|banao)\s+"
    r"(?:me\s+)?(?:a\s+)?(?P<kind>docx|word\s+doc(?:ument)?|csv)\b",
    re.IGNORECASE,
)


def _add_word_page_number(run) -> None:
    fld_begin = OxmlElement("w:fldChar")
    fld_begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = "PAGE"
    fld_sep = OxmlElement("w:fldChar")
    fld_sep.set(qn("w:fldCharType"), "separate")
    fld_end = OxmlElement("w:fldChar")
    fld_end.set(qn("w:fldCharType"), "end")
    run._r.append(fld_begin)
    run._r.append(instr)
    run._r.append(fld_sep)
    run._r.append(fld_end)


def create_docx_file(content: str, title: str = "AI Vision Document") -> dict:
    if Document is None:
        raise RuntimeError("DOCX generation requires python-docx, which is not installed.")
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    filename = f"vision_doc_{uuid.uuid4().hex[:10]}.docx"
    out_path = os.path.join(OUTPUT_DIR, filename)

    doc = Document()
    section = doc.sections[0]
    section.top_margin = Inches(0.85)
    section.bottom_margin = Inches(0.85)
    section.left_margin = Inches(0.9)
    section.right_margin = Inches(0.9)

    normal_style = doc.styles["Normal"]
    normal_style.font.name = "Nirmala UI"
    section.header.paragraphs[0].text = f"AI Vision  |  {title[:60]}"
    footer_p = section.footer.paragraphs[0]
    footer_p.text = "AI Vision Document  ·  Page "
    _add_word_page_number(footer_p.add_run())

    lines = str(content or "").splitlines()
    has_h1 = any(l.strip().startswith("# ") for l in lines)
    if not has_h1:
        doc.add_heading(title[:120], level=1)

    table_rows = []

    def flush_table():
        nonlocal table_rows
        if not table_rows:
            return
        filtered = [
            r for idx, r in enumerate(table_rows)
            if not (idx == 1 and all(re.fullmatch(r":?-{2,}:?", c.strip()) for c in r if c.strip()))
        ]
        if filtered:
            cols = max(len(r) for r in filtered)
            tbl = doc.add_table(rows=len(filtered), cols=cols)
            tbl.style = "Table Grid"
            for r_idx, row in enumerate(filtered):
                for c_idx in range(cols):
                    cell_text = row[c_idx].strip() if c_idx < len(row) else ""
                    p = tbl.cell(r_idx, c_idx).paragraphs[0]
                    run = p.add_run(cell_text)
                    if r_idx == 0:
                        run.bold = True
        table_rows = []

    for raw_line in lines:
        line = raw_line.strip()
        if line.startswith("|") and line.endswith("|"):
            table_rows.append(line.strip("|").split("|"))
            continue
        if table_rows:
            flush_table()
        if not line:
            continue
        if line in ("---pagebreak---", "\\pagebreak", "\f"):
            doc.add_page_break()
            continue
        if line.startswith("# "):
            doc.add_heading(line[2:].strip(), level=1)
        elif line.startswith("## "):
            doc.add_heading(line[3:].strip(), level=2)
        elif line.startswith("### "):
            doc.add_heading(line[4:].strip(), level=3)
        elif line.startswith(("- ", "* ")):
            doc.add_paragraph(re.sub(r"[*_`]", "", line[2:].strip()), style="List Bullet")
        elif re.match(r"^\d+[.)]\s+", line):
            item_text = re.sub(r"^\d+[.)]\s+", "", line)
            doc.add_paragraph(re.sub(r"[*_`]", "", item_text), style="List Number")
        else:
            clean = re.sub(r"\*\*(.*?)\*\*|__(.*?)__|[*_`]", lambda m: m.group(1) or m.group(2) or "", line)
            doc.add_paragraph(clean)

    flush_table()
    doc.save(out_path)
    if not os.path.isfile(out_path) or os.path.getsize(out_path) == 0:
        raise RuntimeError("DOCX file verification failed: file was not created.")
    return {"filename": filename, "download_url": f"/generated/{filename}"}


def create_csv_file(rows: list, headers: list = None) -> dict:
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    filename = f"vision_data_{uuid.uuid4().hex[:10]}.csv"
    out_path = os.path.join(OUTPUT_DIR, filename)

    with open(out_path, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)
        if headers:
            writer.writerow(headers)
        for row in rows:
            writer.writerow(row)

    if not os.path.isfile(out_path) or os.path.getsize(out_path) == 0:
        raise RuntimeError("CSV file verification failed: file was not created.")
    return {"filename": filename, "download_url": f"/generated/{filename}"}


def handle_file_generation_command(text: str) -> dict | None:
    """Handle real local DOCX and CSV creation requests, or return None."""
    raw = str(text or "").strip()
    if not raw:
        return None
    lower = raw.lower()
    if any(k in lower for k in ("python code", "write code", "explain how", "tutorial")):
        return None

    match = FILE_CREATE_PATTERN.match(raw)
    if not match:
        return None

    kind = match.group("kind").lower()
    topic = FILE_CREATE_PATTERN.sub("", raw, count=1).strip(" \t\r\n:,-")
    topic = re.sub(r"^(?:about|on|for|of)\s+", "", topic, flags=re.IGNORECASE).strip() or "AI Vision Document"

    if "csv" in kind:
        info = create_csv_file(
            headers=["Item", "Category", "Status", "Notes"],
            rows=[
                [topic[:60], "Primary", "Active", "Generated by AI Vision"],
                ["Verification", "Quality", "Verified", "Saved locally as UTF-8 CSV"],
            ],
        )
        return {
            "reply": (
                "**Direct Answer**\n\n"
                "Your CSV file has been generated successfully.\n\n"
                f"**File:** {info['filename']}\n\n"
                f"**Download:** [Download CSV]({info['download_url']})\n\n"
                "**Included:**\n- UTF-8 CSV headers and structured rows\n- Verified local file output"
            ),
            "download_url": info["download_url"],
            "filename": info["filename"],
        }

    try:
        info = create_docx_file(
            content=(
                f"# {topic[:80]}\n\n"
                f"## Overview\n\nDocument prepared for: {topic}.\n\n"
                "## Key Points\n- Created locally by AI Vision\n- Supports headings, lists, tables, headers/footers, and Hindi/English Unicode\n\n"
                "| Section | Status |\n| --- | --- |\n| Structure | Verified |\n| Format | Microsoft Word (.docx) |\n"
            ),
            title=topic[:80],
        )
    except RuntimeError as exc:
        return {"reply": f"DOCX generation failed: {exc}"}

    return {
        "reply": (
            "**Direct Answer**\n\n"
            "Your DOCX document has been generated successfully.\n\n"
            f"**File:** {info['filename']}\n\n"
            f"**Download:** [Download DOCX]({info['download_url']})\n\n"
            "**Included:**\n- Headings, paragraphs, bullet points, and comparison table\n- Header, footer, and page numbering"
        ),
        "download_url": info["download_url"],
        "filename": info["filename"],
    }

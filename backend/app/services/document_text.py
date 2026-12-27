"""What an uploaded PDF or Word file says. NEVER CALL THIS IN A REQUEST OR A TASK.

It runs in the process that `projects.reading` starts and can kill, because a
stranger sent the file. Call `projects.reading.read_document` instead.

A file that is unsafe or damaged raises. A file that is read and holds no text,
such as a scanned page, gives an empty text.
"""
from __future__ import annotations

import csv
import html
import io
from dataclasses import asdict
from typing import Any, Callable

from app.services.projects import invisible_text
from app.services.projects.parsers import TextParts, Unreadable, open_word, pdf_page_text


def _pdf_text(data: bytes) -> str:
    from pypdf import PdfReader  # noqa: PLC0415 -- heavy import, parse path only

    pages = TextParts()
    for page in PdfReader(io.BytesIO(data)).pages:
        pages.add(pdf_page_text(page))
    return "\n".join(pages).strip()


def _word_text(data: bytes) -> str:
    document = open_word(data)
    parts = TextParts()
    for paragraph in document.paragraphs:
        if text := paragraph.text:
            parts.add(text)
    for table in document.tables:
        for row in table.rows:
            for cell in filter(None, invisible_text.word_cells(row)):
                if text := cell.text:
                    parts.add(text)
    return "\n".join(parts).strip()


def _text(data: bytes, filename: str) -> dict[str, Any]:
    """The text, and the scan for content a person reading it cannot see."""
    lowered = filename.lower()
    # A stored file may have lost its extension, so its first bytes decide.
    if lowered.endswith(".pdf") or (not lowered.endswith(".docx") and data[:4] == b"%PDF"):
        text = _pdf_text(data)
    elif lowered.endswith(".docx") or data[:2] == b"PK":
        text = _word_text(data)
    else:
        raise Unreadable("the file is neither a PDF nor a Word document")
    return {"text": text, "scan": asdict(invisible_text.scan_document(filename, data, text))}


def _word_html(data: bytes, _filename: str) -> list[str]:
    """The paragraphs and tables of a Word file as escaped HTML."""
    document = open_word(data)
    blocks = TextParts()
    for paragraph in document.paragraphs:
        text_value = paragraph.text.strip()
        if not text_value:
            continue
        safe = html.escape(text_value)
        style_name = (paragraph.style.name if paragraph.style else "").lower()
        if style_name.startswith("heading"):
            blocks.add(f"<h2>{safe}</h2>")
        else:
            blocks.add(f"<p>{safe}</p>")
    for table in document.tables:
        rows = TextParts()
        for row in table.rows:
            rows.add("<tr>")
            for cell in invisible_text.word_cells(row):
                span = min(cell._tc.grid_span, 63) if cell else 1  # Word's own limit
                opening = f'<td colspan="{span}">' if span > 1 else "<td>"
                rows.add(f"{opening}{html.escape(cell.text.strip()) if cell else ''}</td>")
            rows.add("</tr>")
        if rows:
            blocks.add(f"<table>{''.join(rows)}</table>")
    return blocks


def _sheet_text(data: bytes, filename: str) -> dict[str, Any]:
    """The text of a KPI, KRA or appraisal file for `vhint.job_settings.
    clean_sheet_text`: each Word table row is ONE tab-delimited line, cells
    quoted as needed, with a blank line before and after each table, so the
    sanitizer's column allowlist always applies to it. A PDF reads as text."""
    lowered = filename.lower()
    if lowered.endswith(".pdf") or (not lowered.endswith(".docx") and data[:4] == b"%PDF"):
        return {"text": _pdf_text(data)}
    if not (lowered.endswith(".docx") or data[:2] == b"PK"):
        raise Unreadable("the file is neither a PDF nor a Word document")
    document = open_word(data)
    lines = [paragraph.text for paragraph in document.paragraphs if paragraph.text.strip()]
    for table in document.tables:
        lines.append("")
        for row in table.rows:
            out = io.StringIO()
            cells = [" ".join((cell.text if cell else "").split()) for cell in invisible_text.word_cells(row)]
            csv.writer(out, delimiter="\t", lineterminator="").writerow(cells)
            lines.append(out.getvalue())
        lines.append("")
    return {"text": "\n".join(lines).strip()}


#: What the reading process can be asked for.
PARTS: dict[str, Callable[[bytes, str], Any]] = {
    "text": _text, "html": _word_html, "sheet": _sheet_text,
}

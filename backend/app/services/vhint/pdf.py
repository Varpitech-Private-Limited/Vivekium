"""The two V-HINT downloads (docs/spec/V_HINT_ANALYSIS.md sections 3, 8 and
11): the Analysis with its BGV section, and the Q and A report.

Pure rendering of the stored `content_json` and of `bgv_runs.section`: no
database, no model, and nothing is reworded, so the file and the screen
cannot state different grades. The text was validated when the row was
written (`text_rules.assert_writable`). The evidence counts are internal and
are never read here. Who may download is decided by the caller
(`services/report_access`).
"""
from __future__ import annotations

import io
from datetime import datetime
from typing import Any
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Image, Paragraph, SimpleDocTemplate, Table, TableStyle

from app.services import rating
from app.services.report_pdf import INK, MUTED, PURPLE, radar_png
from app.services.vhint import join_stay, spec

#: The tick the candidate gave is for this job only (section 11).
FOOTER = "Confidential. For this job only."
_EMPTY_CELL = colors.HexColor("#E2E8F0")

_BASE = getSampleStyleSheet()
_STYLES = {
    "title": ParagraphStyle("VTitle", parent=_BASE["Title"], fontSize=20, textColor=INK),
    "meta": ParagraphStyle(
        "VMeta", parent=_BASE["BodyText"], fontSize=9.5, leading=14, textColor=MUTED
    ),
    "section": ParagraphStyle(
        "VSection", parent=_BASE["Heading2"], fontSize=14, textColor=PURPLE, spaceBefore=6 * mm
    ),
    "sub": ParagraphStyle(
        "VSub", parent=_BASE["Heading3"], fontName="Helvetica-Bold", fontSize=10.5,
        textColor=INK, spaceBefore=3 * mm,
    ),
    "body": ParagraphStyle(
        "VBody", parent=_BASE["BodyText"], fontSize=9.5, leading=14, textColor=INK
    ),
}


def _p(value: Any, style: str = "body") -> Paragraph:
    return Paragraph(escape(str(value or "")).replace("\n", "<br/>"), _STYLES[style])


def _bullets(title: str, items: list[str]) -> list[Any]:
    if not items:
        return []
    return [_p(title, "sub"), *(Paragraph(escape(item), _STYLES["body"], bulletText="-") for item in items)]


def _day(value: str) -> str:
    return datetime.fromisoformat(value).strftime("%d %B %Y")


def _level(grade: str) -> int:
    """Blocks to fill, 4 for the best word. 0 for "Not assessed"."""
    words = rating.PARAMETER_GRADES
    return len(words) - words.index(grade) if grade in words else 0


def _meter(grade: str) -> list[Any]:
    """Section 8: the grade word and its four-block meter."""
    level = _level(grade)
    cells = Table([[""] * 4], colWidths=[12 * mm] * 4, rowHeights=2.5 * mm, hAlign="LEFT")
    style = [
        ("BACKGROUND", (0, 0), (3, 0), _EMPTY_CELL),
        ("LINEAFTER", (0, 0), (2, 0), 2, colors.white),
    ]
    if level:
        style.append(("BACKGROUND", (0, 0), (level - 1, 0), PURPLE))
    cells.setStyle(TableStyle(style))
    return [_p(grade), cells]


def _header(report: dict, title: str, tenant_name: str, generated_at: datetime) -> list[Any]:
    job = report["job"]
    return [
        _p("Vivekium", "meta"),
        _p(title, "title"),
        _p(report["candidate"].get("name") or "Candidate", "sub"),
        _p(f"{job['title']}, {job['grade']}. {tenant_name}.", "meta"),
        _p(
            f"Analysis dated {_day(report['date'])}, {report['lock_status']}. "
            f"Downloaded {generated_at.strftime('%d %B %Y')}.",
            "meta",
        ),
    ]


def _overall(report: dict) -> list[Any]:
    overall, parameters = report["overall"], report["parameters"]
    kite = radar_png(
        {
            "axes": [
                {
                    "axis": parameters[key]["label"],
                    "candidate_index": _level(parameters[key]["grade"]),
                }
                for key in spec.PARAMETER_KEYS
            ]
        }
    )
    story: list[Any] = [
        _p("Overall analysis", "section"),
        Image(io.BytesIO(kite), width=80 * mm, height=80 * mm),
        _p(f"{overall['phrase']}. {overall['recommendation']}."),
        _p(overall["summary"]),
    ]
    if overall["must_have_cap_applied"]:
        story.append(_p("A must-have skill was not shown, which limits the overall phrase."))
    story += _bullets("Where to focus", overall["focus"])
    story += _bullets("First questions", overall["first_questions"])
    return story


def _parameter(parameter: dict) -> list[Any]:
    story: list[Any] = [
        _p(parameter["label"], "section"),
        *_meter(parameter["grade"]),
        _p(parameter["summary"]),
    ]
    for sub in parameter.get("sub", []):
        story += [_p(sub["label"], "sub"), *_meter(sub["grade"]), _p(sub["text"])]
        if sub["key"] == "capabilities_at_grade" and parameter.get("expected_at_grade"):
            story.append(_p(f"Expected at this grade: {parameter['expected_at_grade']}", "meta"))
    for outcome in parameter.get("outcomes", []):
        story += [
            _p(outcome["text"], "sub"),
            _p(f"{outcome['status']}. {outcome['description']}"),
        ]
    return story + _bullets("Questions you may ask", parameter["probes"])


def _facts(facts: dict) -> list[Any]:
    wanted = facts["requirements"]
    story: list[Any] = [_p("Facts for the decision", "section"), _p("Facts are not graded.", "meta")]
    for label, key, requirement in (
        ("Expected pay", "expected_pay", "pay_range"),
        ("Notice period", "notice", "joining_window"),
        ("Work mode and location", "work_mode_location", "work_mode_location"),
    ):
        fact = facts[key]
        line = f"{label}: {fact['value']}. {fact['vs_requirement']}"
        if fact["vs_requirement"] != wanted[requirement]:
            line += f". Job: {wanted[requirement]}"
        story.append(_p(line))
    documents = facts["documents"]
    story += [
        _p(f"Current pay: {facts['current_pay']}"),
        _p(
            f"Documents available: PAN: {documents['pan']}, Aadhaar: {documents['aadhaar']}, "
            f"PF/UAN: {documents['pf_uan']}"
        ),
        _p(f"Resignation acceptance copy: {facts['resignation_acceptance']}"),
    ]
    return story


def _decision(decision: dict | None) -> list[Any]:
    line = "No decision recorded yet."
    if decision:
        line = decision["choice"] + (f". {decision['reason']}" if decision["reason"] else "")
    return [_p("Hiring manager's decision", "section"), _p(line)]


def _join_stay(section: dict | None) -> list[Any]:
    """Join and Stay (spec section 18.5): both lines, each with the footnote
    under it; the items under the stay line as the screen shows them."""
    if not section:
        return []
    join, stay, footnote = section["join"], section["stay"], section["footnote"]
    story: list[Any] = [_p(section["title"], "section")]
    for line in (join, stay):
        story += [_p(line["line"], "sub"), *_meter(line["grade"]), _p(line["paragraph"]), _p(footnote, "meta")]
    story += _bullets("Top drivers", [f"{d['label']}: {d['fit']}" for d in stay["drivers"]])
    if stay.get("own_words"):
        story += [_p("In the candidate's own words", "sub"), _p(stay["own_words"])]
    story += _bullets(
        "Tenure pattern",
        [f"{job['employer']}, {job['from']} to {job['to']}. {job['source']}" for job in stay["tenure"]],
    )
    reasons = [f"{job['employer']}: {job['reason']}" for job in stay["tenure"] if job["reason"]]
    if reasons:
        story += [_p(join_stay.REASONS_LABEL, "meta"), *_bullets("Reasons for leaving", reasons)]
    return story + _bullets("Questions for the next round", stay["next_round_questions"])


def _bgv(section: dict) -> list[Any]:
    """The last part of the report (V-03)."""
    story: list[Any] = [_p("Background verification", "section"), _p(section["state"])]
    for employer in section["employers"]:
        story.append(_p(employer["name"], "sub"))
        line = employer["status"]
        if employer["responded_at"]:
            line += f". Responded {_day(employer['responded_at'])}"
        if employer["late"]:
            line += ". Late response"
        story.append(_p(line))
        if employer["confirmed"]:
            story.append(
                _p(
                    f"Employer confirmed. Experience: {employer['confirmed']['experience']}. "
                    f"Pay: {employer['confirmed']['pay']}."
                )
            )
    return story


def _footer(canvas: Any, document: Any) -> None:
    canvas.saveState()
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(MUTED)
    canvas.drawString(18 * mm, 8 * mm, FOOTER)
    canvas.drawRightString(192 * mm, 8 * mm, f"Page {document.page}")
    canvas.restoreState()


def _build(story: list[Any], *, title: str) -> bytes:
    output = io.BytesIO()
    document = SimpleDocTemplate(
        output,
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=16 * mm,
        bottomMargin=19 * mm,
        title=title,
        author="Vivekium",
    )
    document.build(story, onFirstPage=_footer, onLaterPages=_footer)
    return output.getvalue()


def render_analysis_pdf(
    report: dict, bgv: dict, *, tenant_name: str, generated_at: datetime
) -> bytes:
    """The full report, in the spec's fixed order. The Q and A has its own."""
    title = "V-HINT Analysis"
    story = _header(report, title, tenant_name, generated_at) + _overall(report)
    for key in spec.PARAMETER_KEYS:
        story += _parameter(report["parameters"][key])
    if report["proof"]["attached"] and report["proof"]["note"]:
        story.append(_p(f"Proof reviewed: {report['proof']['note']}"))
    story += (
        _facts(report["facts"])
        + _decision(report.get("decision"))
        + _join_stay(report.get(join_stay.SECTION_KEY))
        + _bgv(bgv)
    )
    return _build(story, title=title)


def render_qa_pdf(report: dict, *, tenant_name: str, generated_at: datetime) -> bytes:
    """Each answer, per parameter, with its "V-HINT remark" (section 7)."""
    title = "Questions and answers"
    story = _header(report, title, tenant_name, generated_at)
    for key in spec.PARAMETER_KEYS:
        rows = report["qa"].get(key) or []
        if rows:
            story.append(_p(spec.PARAMETER_LABELS[key], "section"))
        for row in rows:
            story += [
                _p(row["question"], "sub"),
                _p(row["answer"]),
                _p(f"V-HINT remark: {row['v_hint_remark']}", "meta"),
            ]
    return _build(story, title=title)

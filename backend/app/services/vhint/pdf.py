"""The two V-HINT downloads (docs/spec/V_HINT_ANALYSIS.md sections 3, 8 and
11): the Analysis with its BGV section, and the Q and A report.

Pure rendering of the stored `content_json` and of `bgv_runs.section`: no
database, no model, and nothing is reworded, so the file and the screen
cannot state different grades. The text was validated when the row was
written (`text_rules.assert_writable`). The evidence counts are internal and
are never read here. Who may download is decided by the caller
(`services/report_access`).

The layout is the brand's (DESIGN.md): a paper band with the navy mark and
wordmark on the first page, navy headings, teal accents, the grade word with
its four-block meter, and a footer with the confidentiality line and "Page N
of M". The demo host builds the same document in the browser
(`frontend/lib/demo-backend/pdf/`); a change here is made there too.
"""
from __future__ import annotations

import io
import re
from datetime import datetime
from typing import Any, Callable
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import (
    CondPageBreak,
    Flowable,
    KeepTogether,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)
from reportlab.platypus.flowables import HRFlowable

from app.services import rating
from app.services.vhint import join_stay, spec, text_rules

#: The tick the candidate gave is for this job only (section 11).
FOOTER = "Confidential. Prepared for this job only."
SUBTITLE = "Vivekium's Human Intelligence Analysis"
#: Under a text listed in `short_sections` (W-87); the screen says the same.
SHORT_NOTE = "This part is shorter than our standard."

# DESIGN.md section 2: navy is structure, teal is evidence, paper is the field.
NAVY = colors.HexColor("#1B2B4B")
TEAL = colors.HexColor("#0F6B5C")
MUTED = colors.HexColor("#5B6578")
LINE = colors.HexColor("#DDD6CB")
PAPER = colors.HexColor("#F6F2EB")
#: Navy at 14 percent on white, solid so every viewer prints it the same.
KITE_FILL = colors.HexColor("#DFE1E6")

# shortcut: the standard PDF faces stand in for Fraunces (Times) and Outfit
# (Helvetica); embed the OFL TTFs from backend/app/assets/fonts once bundled.
SERIF, SERIF_BOLD = "Times-Roman", "Times-Bold"
SANS, SANS_BOLD = "Helvetica", "Helvetica-Bold"

PAGE_W, PAGE_H = A4
MARGIN = 18 * mm
TOP = 25 * mm
BOTTOM = 20 * mm
#: The text column: the frame pads its content by 6 points on each side.
FRAME_W = PAGE_W - 2 * MARGIN - 12

_STYLES = {
    "name": ParagraphStyle("VName", fontName=SERIF_BOLD, fontSize=24, leading=28, textColor=NAVY, spaceAfter=1.5 * mm),
    "lead": ParagraphStyle("VLead", fontName=SANS, fontSize=11, leading=15, textColor=NAVY, spaceAfter=3 * mm),
    "section": ParagraphStyle(
        "VSection", fontName=SERIF_BOLD, fontSize=16, leading=20, textColor=NAVY,
        spaceBefore=7 * mm, spaceAfter=1 * mm,
    ),
    "sub": ParagraphStyle(
        "VSub", fontName=SANS_BOLD, fontSize=10.5, leading=14, textColor=NAVY,
        spaceBefore=3.5 * mm, spaceAfter=0.8 * mm,
    ),
    "body": ParagraphStyle(
        "VBody", fontName=SANS, fontSize=9.8, leading=14.5, textColor=NAVY, spaceAfter=2.6 * mm
    ),
    "meta": ParagraphStyle(
        "VMeta", fontName=SANS, fontSize=8.8, leading=12.5, textColor=MUTED, spaceAfter=2 * mm
    ),
    "label": ParagraphStyle("VLabel", fontName=SANS, fontSize=8.5, leading=11, textColor=MUTED),
    "value": ParagraphStyle("VValue", fontName=SANS_BOLD, fontSize=9.8, leading=13, textColor=NAVY),
    "cell": ParagraphStyle("VCell", fontName=SANS, fontSize=9.8, leading=13.5, textColor=NAVY),
    "bullet": ParagraphStyle(
        "VBullet", fontName=SANS, fontSize=9.8, leading=14, textColor=NAVY,
        leftIndent=4.5 * mm, bulletIndent=0.8 * mm, spaceAfter=1.2 * mm,
    ),
    "remark": ParagraphStyle("VRemark", fontName=SANS, fontSize=9.3, leading=13.5, textColor=NAVY),
}


def _p(value: Any, style: str = "body") -> Paragraph:
    return Paragraph(escape(str(value or "")).replace("\n", "<br/>"), _STYLES[style])


def _paras(text: Any, short: bool = False) -> list[Paragraph]:
    """Long server text: one paragraph for each block between blank lines,
    as the screen splits it, and the note under a text recorded as short."""
    parts = [part.strip() for part in re.split(r"\n\s*\n", str(text or ""))]
    paragraphs = [_p(part) for part in parts if part] or [_p("")]
    return [*paragraphs, _p(SHORT_NOTE, "meta")] if short else paragraphs


def _bullets(title: str, items: list[str]) -> list[Any]:
    if not items:
        return []
    rows = [Paragraph(escape(item), _STYLES["bullet"], bulletText="\u2022") for item in items]
    return [KeepTogether([_p(title, "sub"), rows[0]]), *rows[1:]]


def _day(value: str) -> str:
    return datetime.fromisoformat(value).strftime("%d %B %Y")


def _level(grade: str) -> int:
    """Blocks to fill, 4 for the best word. 0 for "Not assessed"."""
    words = rating.PARAMETER_GRADES
    return len(words) - words.index(grade) if grade in words else 0


class _Meter(Flowable):
    """Section 8: four rising blocks, filled up to the grade, and its word."""

    BAR, GAP, HEIGHT = 2.6 * mm, 0.8 * mm, 8 * mm

    def __init__(self, grade: str) -> None:
        super().__init__()
        self.grade = grade

    def wrap(self, available_width: float, available_height: float) -> tuple[float, float]:
        return available_width, self.HEIGHT

    def draw(self) -> None:
        canvas, level = self.canv, _level(self.grade)
        canvas.setStrokeColor(NAVY)
        canvas.setFillColor(NAVY)
        canvas.setLineWidth(0.6)
        for index in range(4):
            x = index * (self.BAR + self.GAP)
            canvas.rect(x, 2.4 * mm, self.BAR, (2 + 0.9 * index) * mm, stroke=1, fill=int(index < level))
        canvas.setFont(SANS_BOLD, 9.8)
        canvas.drawString(4 * (self.BAR + self.GAP) + 2 * mm, 2.8 * mm, self.grade)


class _Kite(Flowable):
    """The four parameters on four axes (A top, then clockwise), as on screen."""

    SIZE = 58 * mm

    def __init__(self, grades: list[str]) -> None:
        super().__init__()
        self.grades = grades

    def wrap(self, available_width: float, available_height: float) -> tuple[float, float]:
        return self.SIZE, self.SIZE

    def draw(self) -> None:
        canvas = self.canv
        centre, step = self.SIZE / 2, self.SIZE * 0.11
        axes = ((0, 1), (1, 0), (0, -1), (-1, 0))

        def point(index: int, level: float) -> tuple[float, float]:
            return centre + axes[index][0] * level * step, centre + axes[index][1] * level * step

        def polygon(points: list[tuple[float, float]], *, fill: bool) -> None:
            path = canvas.beginPath()
            path.moveTo(*points[0])
            for x, y in points[1:]:
                path.lineTo(x, y)
            path.close()
            canvas.drawPath(path, stroke=1, fill=int(fill))

        shape = [point(index, _level(grade)) for index, grade in enumerate(self.grades)]
        canvas.setFillColor(KITE_FILL)
        canvas.setStrokeColor(KITE_FILL)
        polygon(shape, fill=True)
        # The rings stay visible through the shape, as on screen.
        canvas.setLineWidth(0.6)
        canvas.setStrokeColor(LINE)
        for level in (1, 2, 3, 4):
            polygon([point(index, level) for index in range(4)], fill=False)
        for index in range(4):
            canvas.line(centre, centre, *point(index, 4))
        canvas.setStrokeColor(NAVY)
        canvas.setLineWidth(1.5)
        polygon(shape, fill=False)
        canvas.setFillColor(TEAL)
        for x, y in shape:
            canvas.circle(x, y, 1.1 * mm, stroke=0, fill=1)


def _mark(canvas: Any, x: float, y: float, size: float) -> None:
    """The Vivekium mark (`LogoGlyph`): four navy chevrons round a teal core."""
    scale = size / 48

    def at(px: float, py: float) -> tuple[float, float]:
        return x + px * scale, y + (48 - py) * scale

    canvas.saveState()
    canvas.setStrokeColor(NAVY)
    canvas.setLineWidth(4 * scale)
    canvas.setLineCap(0)
    canvas.setLineJoin(0)
    for chevron in (
        ((18, 14), (24, 4), (30, 14)),
        ((34, 18), (44, 24), (34, 30)),
        ((30, 34), (24, 44), (18, 34)),
        ((14, 30), (4, 24), (14, 18)),
    ):
        path = canvas.beginPath()
        path.moveTo(*at(*chevron[0]))
        for corner in chevron[1:]:
            path.lineTo(*at(*corner))
        canvas.drawPath(path, stroke=1, fill=0)
    canvas.setFillColor(TEAL)
    canvas.circle(*at(24, 24), 6 * scale, stroke=0, fill=1)
    canvas.restoreState()


class _Pages(Canvas):
    """Holds every page until the end, so the footer can say "of M"."""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self._pages: list[dict] = []

    def showPage(self) -> None:  # noqa: N802 (reportlab's name)
        self._pages.append(dict(self.__dict__))
        self._startPage()

    def save(self) -> None:
        total = len(self._pages)
        for number, state in enumerate(self._pages, start=1):
            self.__dict__.update(state)
            self.saveState()
            self.setFont(SANS, 8)
            self.setFillColor(MUTED)
            self.drawRightString(PAGE_W - MARGIN, 9 * mm, f"Page {number} of {total}")
            self.restoreState()
            super().showPage()
        super().save()


def _page_decor(title: str, candidate: str) -> tuple[Callable, Callable]:
    def footer(canvas: Any) -> None:
        canvas.setStrokeColor(LINE)
        canvas.setLineWidth(0.6)
        canvas.line(MARGIN, 13 * mm, PAGE_W - MARGIN, 13 * mm)
        canvas.setFont(SANS, 8)
        canvas.setFillColor(MUTED)
        canvas.drawString(MARGIN, 9 * mm, FOOTER)

    def first(canvas: Any, document: Any) -> None:
        canvas.saveState()
        band = 24 * mm
        canvas.setFillColor(PAPER)
        canvas.rect(0, PAGE_H - band, PAGE_W, band, stroke=0, fill=1)
        canvas.setFillColor(TEAL)
        canvas.rect(0, PAGE_H - band, PAGE_W, 0.6 * mm, stroke=0, fill=1)
        _mark(canvas, MARGIN, PAGE_H - 18.5 * mm, 12 * mm)
        canvas.setFillColor(NAVY)
        canvas.setFont(SERIF, 22)
        canvas.drawString(MARGIN + 15 * mm, PAGE_H - 15 * mm, "Vivekium")
        canvas.setFont(SANS_BOLD, 10)
        canvas.drawRightString(PAGE_W - MARGIN, PAGE_H - 11 * mm, title)
        canvas.setFont(SANS, 8.5)
        canvas.setFillColor(MUTED)
        canvas.drawRightString(PAGE_W - MARGIN, PAGE_H - 15.5 * mm, SUBTITLE)
        footer(canvas)
        canvas.restoreState()

    def later(canvas: Any, document: Any) -> None:
        canvas.saveState()
        _mark(canvas, MARGIN, PAGE_H - 15 * mm, 7 * mm)
        canvas.setFillColor(NAVY)
        canvas.setFont(SERIF, 13)
        canvas.drawString(MARGIN + 9 * mm, PAGE_H - 12.6 * mm, "Vivekium")
        canvas.setFont(SANS, 8)
        canvas.setFillColor(MUTED)
        canvas.drawRightString(PAGE_W - MARGIN, PAGE_H - 12.4 * mm, f"{title}, {candidate}")
        canvas.setStrokeColor(LINE)
        canvas.setLineWidth(0.6)
        canvas.line(MARGIN, PAGE_H - 18 * mm, PAGE_W - MARGIN, PAGE_H - 18 * mm)
        footer(canvas)
        canvas.restoreState()

    return first, later


def _section(title: str, *opening: Any) -> list[Any]:
    """A heading never sits alone at the foot of a page: it moves with its
    accent rule and the first block under it."""
    accent = HRFlowable(width=16 * mm, thickness=1.6, color=TEAL, hAlign="LEFT", spaceBefore=0.5 * mm, spaceAfter=3 * mm)
    return [CondPageBreak(40 * mm), KeepTogether([_p(title, "section"), accent, *opening])]


def _graded(title: str, grade: str, text: Any, short: bool) -> list[Any]:
    """A sub-heading with its meter and text, the heading kept with the first paragraph."""
    paragraphs = _paras(text, short)
    return [KeepTogether([_p(title, "sub"), _Meter(grade), paragraphs[0]]), *paragraphs[1:]]


def _short(report: dict) -> list[str]:
    """The texts written short of their minimum; an older analysis has no list."""
    return report.get(text_rules.SHORT_SECTIONS) or []


def _header(report: dict, title: str, tenant_name: str, generated_at: datetime) -> list[Any]:
    job = report["job"]
    rows = [
        ("Company", tenant_name),
        ("Job", f"{job['title']}, {job['grade']}"),
        ("Analysis dated", f"{_day(report['date'])}. {report['lock_status']}."),
        ("Downloaded", generated_at.strftime("%d %B %Y")),
    ]
    details = Table(
        [[_p(label, "label"), _p(value, "cell")] for label, value in rows],
        colWidths=[32 * mm, FRAME_W - 32 * mm],
        hAlign="LEFT",
    )
    details.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), PAPER),
                ("BOX", (0, 0), (-1, -1), 0.6, LINE),
                ("LINEBELOW", (0, 0), (-1, -2), 0.4, LINE),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 2.2 * mm),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 2.2 * mm),
                ("LEFTPADDING", (0, 0), (-1, -1), 3 * mm),
            ]
        )
    )
    return [
        Spacer(1, 5 * mm),
        _p(report["candidate"].get("name") or "Candidate", "name"),
        _p(f"{title}. {SUBTITLE}.", "lead"),
        details,
        Spacer(1, 2 * mm),
    ]


def _overall(report: dict) -> list[Any]:
    overall, parameters = report["overall"], report["parameters"]
    caption = Table(
        [
            [
                [_p(parameters[key]["label"], "label"), _p(parameters[key]["grade"], "value")]
                for key in pair
            ]
            for pair in (spec.PARAMETER_KEYS[:2], spec.PARAMETER_KEYS[2:])
        ],
        colWidths=[48 * mm, 48 * mm],
        hAlign="LEFT",
    )
    caption.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("BOTTOMPADDING", (0, 0), (-1, -1), 4 * mm)]))
    chart = Table(
        [[_Kite([parameters[key]["grade"] for key in spec.PARAMETER_KEYS]), caption]],
        colWidths=[_Kite.SIZE + 12, None],
        hAlign="LEFT",
    )
    chart.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("LEFTPADDING", (0, 0), (0, 0), 0)]))
    verdict = Paragraph(
        f"<b>{escape(overall['phrase'])}</b>. {escape(overall['recommendation'])}.", _STYLES["lead"]
    )
    summary = _paras(overall["summary"], "overall_summary" in _short(report))
    story: list[Any] = [*_section("Overall analysis", chart, Spacer(1, 3 * mm), verdict, summary[0]), *summary[1:]]
    if overall["must_have_cap_applied"]:
        story.append(_p("A must-have skill was not shown, which limits the overall phrase."))
    story += _bullets("Where to focus", overall["focus"])
    story += _bullets("First questions", overall["first_questions"])
    return story


def _parameter(report: dict, key: str) -> list[Any]:
    parameter, short, here = report["parameters"][key], _short(report), f"parameters.{key}"
    summary = _paras(parameter["summary"], f"{here}.summary" in short)
    story: list[Any] = [*_section(parameter["label"], _Meter(parameter["grade"]), summary[0]), *summary[1:]]
    for sub in parameter.get("sub", []):
        story += _graded(sub["label"], sub["grade"], sub["text"], f"{here}.sub.{sub['key']}" in short)
        if sub["key"] == "capabilities_at_grade" and parameter.get("expected_at_grade"):
            story.append(_p(f"Expected at this grade: {parameter['expected_at_grade']}", "meta"))
        # The named rows beside the screen's pie; the counts stay internal.
        if isinstance(sub.get("evidence"), list):
            story += _bullets("Skills evidence", [f"{row['name']}: {row['status']}" for row in sub["evidence"]])
    for outcome in parameter.get("outcomes", []):
        # The whole description, in its paragraphs; the heading stays with the first.
        description = _paras(
            f"{outcome['status']}. {outcome['description']}", f"{here}.outcomes.{outcome['id']}" in short
        )
        story += [KeepTogether([_p(outcome["text"], "sub"), description[0]]), *description[1:]]
    story += _bullets("Questions you may ask", parameter["probes"])
    if report["qa"].get(key):
        story.append(_p("The questions and answers for this parameter are in the separate Q and A download.", "meta"))
    return story


def _facts(facts: dict) -> list[Any]:
    wanted = facts["requirements"]
    rows: list[tuple[str, str]] = []
    for label, key, requirement in (
        ("Expected pay", "expected_pay", "pay_range"),
        ("Notice period", "notice", "joining_window"),
        ("Work mode and location", "work_mode_location", "work_mode_location"),
    ):
        fact = facts[key]
        line = f"{fact['value']}. {fact['vs_requirement']}"
        if fact["vs_requirement"] != wanted[requirement]:
            line += f". Job: {wanted[requirement]}"
        rows.append((label, line))
    documents = facts["documents"]
    rows += [
        ("Current pay", facts["current_pay"]),
        (
            "Documents available",
            f"PAN: {documents['pan']}, Aadhaar: {documents['aadhaar']}, PF/UAN: {documents['pf_uan']}",
        ),
        ("Resignation acceptance copy", facts["resignation_acceptance"]),
    ]
    table = Table(
        [[_p(label, "value"), _p(value, "cell")] for label, value in rows],
        colWidths=[48 * mm, FRAME_W - 48 * mm],
        hAlign="LEFT",
    )
    table.setStyle(
        TableStyle(
            [
                ("LINEBELOW", (0, 0), (-1, -1), 0.4, LINE),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("TOPPADDING", (0, 0), (-1, -1), 1.8 * mm),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 1.8 * mm),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
            ]
        )
    )
    return _section("Facts for the decision", _p("Facts are not graded.", "meta"), table)


def _decision(decision: dict | None) -> list[Any]:
    line = "No decision recorded yet."
    if decision:
        line = "Recorded: " + decision["choice"] + (f". {decision['reason']}" if decision["reason"] else "")
    return _section("Hiring manager's decision", _p(line))


def _join_stay(report: dict) -> list[Any]:
    """Join and Stay (spec section 18.5): both lines, each with the footnote
    under it; the items under the stay line as the screen shows them."""
    section = report.get(join_stay.SECTION_KEY)
    if not section:
        return []
    join, stay, footnote = section["join"], section["stay"], section["footnote"]
    story: list[Any] = _section(section["title"])
    for line, location in ((join, "join_paragraph"), (stay, "stay_paragraph")):
        text = _graded(line["line"], line["grade"], line["paragraph"], location in _short(report))
        story += [*text, _p(footnote, "meta")]
    story += _bullets("Top drivers", [f"{d['label']}: {d['fit']}" for d in stay["drivers"]])
    if stay.get("own_words"):
        story += [KeepTogether([_p("In the candidate's own words", "sub"), _p(stay["own_words"])])]
    story += _bullets(
        "Tenure pattern",
        [f"{job['employer']}, {job['from']} to {job['to']}. {job['source']}" for job in stay["tenure"]],
    )
    reasons = [f"{job['employer']}: {job['reason']}" for job in stay["tenure"] if job["reason"]]
    if reasons:
        rows = [Paragraph(escape(item), _STYLES["bullet"], bulletText="\u2022") for item in reasons]
        story += [KeepTogether([_p("Reasons for leaving", "sub"), _p(join_stay.REASONS_LABEL, "meta"), rows[0]]), *rows[1:]]
    return story + _bullets("Questions for the next round", stay["next_round_questions"])


def _bgv(section: dict) -> list[Any]:
    """The last part of the report (V-03)."""
    story: list[Any] = _section("Background verification", _p(section["state"]))
    for employer in section["employers"]:
        line = employer["status"]
        if employer["responded_at"]:
            line += f". Responded {_day(employer['responded_at'])}"
        if employer["late"]:
            line += ". Late response"
        block = [_p(employer["name"], "sub"), _p(line)]
        if employer["confirmed"]:
            block.append(
                _p(
                    f"Employer confirmed. Experience: {employer['confirmed']['experience']}. "
                    f"Pay: {employer['confirmed']['pay']}."
                )
            )
        story.append(KeepTogether(block))
    return story


def _remark(text: str) -> Table:
    """The V-HINT remark under an answer, set off by a teal rule."""
    box = Table(
        [[Paragraph(f'<font color="#0F6B5C"><b>V-HINT remark:</b></font> {escape(text)}', _STYLES["remark"])]],
        colWidths=[FRAME_W],
    )
    box.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), PAPER),
                ("LINEBEFORE", (0, 0), (0, -1), 2, TEAL),
                ("LEFTPADDING", (0, 0), (-1, -1), 3.5 * mm),
                ("TOPPADDING", (0, 0), (-1, -1), 2 * mm),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 2.4 * mm),
            ]
        )
    )
    return box


def _build(story: list[Any], *, title: str, report: dict) -> bytes:
    candidate = report["candidate"].get("name") or "Candidate"
    output = io.BytesIO()
    document = SimpleDocTemplate(
        output,
        pagesize=A4,
        leftMargin=MARGIN,
        rightMargin=MARGIN,
        topMargin=TOP,
        bottomMargin=BOTTOM,
        title=f"{title}, {candidate}",
        author="Vivekium",
        subject=f"{report['job']['title']}. {FOOTER}",
        creator="Vivekium",
    )
    first, later = _page_decor(title, candidate)
    document.build(story, onFirstPage=first, onLaterPages=later, canvasmaker=_Pages)
    return output.getvalue()


def render_analysis_pdf(
    report: dict, bgv: dict, *, tenant_name: str, generated_at: datetime
) -> bytes:
    """The full report, in the screen's order. The Q and A has its own."""
    title = "V-HINT Analysis"
    story = _header(report, title, tenant_name, generated_at) + _overall(report)
    for key in spec.PARAMETER_KEYS:
        story += _parameter(report, key)
    if report["proof"]["attached"] and report["proof"]["note"]:
        story.append(_p(f"Proof reviewed: {report['proof']['note']}"))
    story += (
        _facts(report["facts"])
        + _decision(report.get("decision"))
        + _join_stay(report)
        + _bgv(bgv)
    )
    return _build(story, title=title, report=report)


def render_qa_pdf(report: dict, *, tenant_name: str, generated_at: datetime) -> bytes:
    """Each answer, per parameter, with its "V-HINT remark" (section 7)."""
    title = "Questions and answers"
    story = _header(report, title, tenant_name, generated_at)
    answered = False
    for key in spec.PARAMETER_KEYS:
        rows = report["qa"].get(key) or []
        if not rows:
            continue
        answered = True
        parameter = report["parameters"].get(key) or {}
        opening: list[Any] = [_Meter(parameter["grade"])] if parameter.get("grade") else []
        story += _section(spec.PARAMETER_LABELS[key], *opening)
        for row in rows:
            answer = _paras(row["answer"])
            story += [
                KeepTogether([_p(row["question"], "sub"), answer[0]]),
                *answer[1:],
                KeepTogether([_remark(row["v_hint_remark"]), Spacer(1, 2 * mm)]),
            ]
    if not answered:
        story.append(_p("No answers are recorded for this analysis."))
    return _build(story, title=title, report=report)

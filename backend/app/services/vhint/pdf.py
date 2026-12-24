"""The V-HINT Analysis report as one PDF (checklist D13, D14).

Pure rendering of a `VHintReport`: no database, no model, and nothing is
reworded, so the file and the screen cannot state different grades. Who may
download is decided by the caller (`services/report_access`), and what this
reader may not see was left out before the report got here (`reading`).

The layout follows the owner's styled sample: an ink opening panel, violet
accents, a radar for each parameter, ink table heads and the grade in a
tinted chip. Every page repeats the candidate, the position and the company
over a violet rule. A row, a card or a transcript item moves to the next page
whole; only one longer than a page is cut.
"""
from __future__ import annotations

import io
import math
import re
from collections.abc import Callable, Sequence
from typing import Any

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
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
    XPreformatted,
)

from app.schemas.vhint_report import (
    EVIDENCE_STANDING,
    Code,
    Group,
    Parameter,
    Prediction,
    TranscriptItem,
    VHintReport,
)
from app.services import rating
from app.services.vhint.pdf_text import BOLD, MONO, SANS, markup, plain_lines, register
from app.services.vhint.sections import SEVERAL

# The violet brand palette (W-102).
INK = colors.HexColor("#060E36")
INK_CARD = colors.HexColor("#101942")
TEXT = colors.HexColor("#434A68")
VIOLET = colors.HexColor("#7F43EC")
VIOLET_DEEP = colors.HexColor("#5A25C4")
VIOLET_MID = colors.HexColor("#BFA0F7")
VIOLET_LIGHT = colors.HexColor("#E6DAFF")
VIOLET_PALE = colors.HexColor("#F5F0FF")
LINE = colors.HexColor("#E3E4EE")
WHITE = colors.white

#: A chip: (text, ground, border).
STRONG = (WHITE, VIOLET_DEEP, None)
GOOD = (INK, VIOLET_MID, None)
FAIR = (INK, VIOLET_LIGHT, None)
WEAK = (INK, WHITE, INK)
NONE = (TEXT, VIOLET_PALE, LINE)

#: Every word that is drawn as a chip, and its tint.
_TINTS = {
    rating.GRADE_HIGHLY: STRONG, rating.GRADE_MATCHING: GOOD,
    rating.GRADE_PARTLY: FAIR, rating.GRADE_NOT: WEAK,
    "Right": STRONG, "Partly right": FAIR, "Wrong": WEAK,
    "Strongest choice": STRONG, "Acceptable choice": GOOD,
    "Weak choice": FAIR, "Harmful choice": WEAK,
    "Strong solution": STRONG, "Workable solution": GOOD, "Weak solution": WEAK,
    "Very High": STRONG, "High": GOOD, "Medium": FAIR, "Low": WEAK,
    "No flags observed": FAIR, "Flagged for review": WEAK,
}
_LIKELIHOODS = ("Low", "Medium", "High", "Very High")

PAGE_W, PAGE_H = A4
MARGIN = 15 * mm
TOP = 27 * mm
BOTTOM = 17 * mm
WIDTH = PAGE_W - 2 * MARGIN
FRAME_H = PAGE_H - TOP - BOTTOM
PAD = 4 * mm
#: The text column inside a card.
INNER = WIDTH - 2 * PAD
#: The most one table row may take of a page.
_TALL = FRAME_H * 0.85


def _style(name: str, size: float, leading: float, **rest: Any) -> ParagraphStyle:
    rest.setdefault("textColor", TEXT)
    rest.setdefault("fontName", SANS)
    return ParagraphStyle(name, fontSize=size, leading=leading, **rest)


_STYLES = {
    "kicker": _style("kicker", 7.6, 11, fontName=BOLD, textColor=VIOLET_MID),
    "title": _style("title", 23, 29, fontName=BOLD, textColor=WHITE),
    "lead": _style("lead", 9.2, 13.5, textColor=WHITE),
    "tile_label": _style("tile_label", 6.8, 9.5, textColor=VIOLET_MID),
    "tile_value": _style("tile_value", 9.2, 12.5, fontName=BOLD, textColor=WHITE),
    "eyebrow": _style("eyebrow", 7.6, 11, fontName=BOLD, textColor=VIOLET_DEEP),
    "h1": _style("h1", 15.5, 20, fontName=BOLD, textColor=INK),
    "h2": _style("h2", 11, 15, fontName=BOLD, textColor=INK),
    "h3": _style("h3", 9.2, 13, fontName=BOLD, textColor=INK),
    "purpose": _style("purpose", 8.4, 12, textColor=TEXT),
    "body": _style("body", 9.2, 13.8),
    "small": _style("small", 8.2, 11.8),
    "muted": _style("muted", 8.2, 11.8, textColor=TEXT),
    "label": _style("label", 7, 10, fontName=BOLD, textColor=TEXT),
    "value": _style("value", 9.2, 12.8, fontName=BOLD, textColor=INK),
    "th": _style("th", 8, 11, fontName=BOLD, textColor=WHITE),
    "td": _style("td", 8.4, 12),
    "td_bold": _style("td_bold", 8.4, 12, fontName=BOLD, textColor=INK),
    "tiny": _style("tiny", 7.3, 10.2),
    "tiny_th": _style("tiny_th", 7, 9.5, fontName=BOLD, textColor=WHITE),
    "bullet": _style("bullet", 9, 13.2, leftIndent=4.6 * mm, bulletIndent=0.6 * mm,
                     spaceAfter=1, bulletFontName=SANS, bulletFontSize=9),
    "big": _style("big", 15, 19, fontName=BOLD, textColor=INK, alignment=TA_CENTER),
    "centre": _style("centre", 8.4, 12, alignment=TA_CENTER),
    "axis": _style("axis", 7.4, 9.4, alignment=TA_CENTER),
    "code": _style("code", 7.6, 10.6, fontName=MONO, textColor=INK),
    "head_name": _style("head_name", 9.2, 12, fontName=BOLD, textColor=INK),
    "head_role": _style("head_role", 8, 11, textColor=TEXT),
}


# ── Pieces ───────────────────────────────────────────────────────────────────


def _p(value: str | None, style: str = "body") -> Paragraph:
    return Paragraph(markup(value or "", _STYLES[style]), _STYLES[style])


def _paras(text: str, style: str = "body") -> list[Any]:
    """Long text: one paragraph for each block between blank lines. No piece is
    taller than a page, so a card can always end a page between two of them."""
    out: list[Any] = []
    for part in re.split(r"\n\s*\n", text):
        if part.strip():
            out += [_p(piece, style) for piece in _pieces(part.strip())]
            out.append(Spacer(1, 1.6 * mm))
    return out


def _cell(text: str) -> list[Any]:
    return _paras(text, "td")[:-1] or [_p("", "td")]


def _pieces(part: str, *, letters: int = 2400, lines: int = 25) -> list[str]:
    out = []
    while len(part) > letters or part.count("\n") >= lines:
        cut = min([letters, *(at.start() for at in list(re.finditer("\n", part))[lines - 1:lines])])
        cut = cut if part[cut:cut + 1] == "\n" else part.rfind(" ", letters // 2, cut)
        cut = cut if cut > 0 else letters
        out.append(part[:cut].rstrip())
        part = part[cut:].lstrip()
    return [*out, part] if part else out


def _bullet_rows(items: Sequence[str], *, numbered: bool = False) -> list[Any]:
    return [
        Paragraph(
            markup(piece, _STYLES["bullet"]), _STYLES["bullet"],
            bulletText=(f"{number}." if numbered else "\u2022") if at == 0 else None,
        )
        for number, item in enumerate(items, start=1)
        for at, piece in enumerate(_pieces(item) or [""])
    ]


def _bullets(title: str, items: Sequence[str], *, numbered: bool = False) -> list[Any]:
    """Rows for a card. The title shares a row with the first item."""
    if not items:
        return []
    rows = _bullet_rows(items, numbered=numbered)
    return [[_p(title, "h3"), rows[0]], *rows[1:], Spacer(1, 2 * mm)]


class _Chip(Flowable):
    """A word in its tinted, rounded chip."""

    HEIGHT = 5.2 * mm

    def __init__(self, word: str, *, align: str = "left") -> None:
        super().__init__()
        self.word, self.align = word, align
        self.ink, self.tint, self.edge = _TINTS.get(word, NONE)

    def wrap(self, available_width: float, available_height: float) -> tuple[float, float]:
        from reportlab.pdfbase.pdfmetrics import stringWidth  # noqa: PLC0415

        register()
        self.size = 7.8
        while self.size > 5 and stringWidth(self.word, BOLD, self.size) + 4 * mm > available_width:
            self.size -= 0.2
        self.chip_width = stringWidth(self.word, BOLD, self.size) + 4 * mm
        self.width = available_width
        return available_width, self.HEIGHT

    def draw(self) -> None:
        spare = max(self.width - self.chip_width, 0)
        x = {"left": 0.0, "centre": spare / 2, "right": spare}[self.align]
        self.canv.setFillColor(self.tint)
        if self.edge:
            self.canv.setStrokeColor(self.edge)
            self.canv.setLineWidth(0.7)
        self.canv.roundRect(
            x, 0, self.chip_width, self.HEIGHT, self.HEIGHT / 2, stroke=int(bool(self.edge)), fill=1
        )
        self.canv.setFillColor(self.ink)
        self.canv.setFont(BOLD, self.size)
        self.canv.drawCentredString(x + self.chip_width / 2, self.HEIGHT / 2 - self.size * 0.36, self.word)


def _steps(grade: str) -> int:
    """How many of the four steps a grade fills. None for Not assessed."""
    return 4 - rating.GRADES.index(grade) if grade in rating.GRADES else 0


class _Steps(Flowable):
    """Four steps, filled up to the grade. Beside its word, never instead of it."""

    HEIGHT = 1.7 * mm

    def __init__(self, filled: int, total: int = 4) -> None:
        super().__init__()
        self.filled, self.total = filled, total

    def wrap(self, available_width: float, available_height: float) -> tuple[float, float]:
        self.width = available_width
        return available_width, self.HEIGHT

    def draw(self) -> None:
        gap = 1.2 * mm
        each = (self.width - gap * (self.total - 1)) / self.total
        for index in range(self.total):
            self.canv.setFillColor(VIOLET if index < self.filled else LINE)
            self.canv.roundRect(index * (each + gap), 0, each, self.HEIGHT, 0.8 * mm, stroke=0, fill=1)


class _Radar(Flowable):
    """The grades of one chart on their axes, best at the rim. A line that was
    not assessed sits at the centre with an open marker."""

    LABEL_W = 34 * mm

    def __init__(self, points: Sequence[tuple[str, str]], width: float, radius: float) -> None:
        super().__init__()
        self.points, self.wide, self.radius = points, width, radius
        self.labels = [
            _axis_label(label, self._room(index)) for index, (label, _) in enumerate(points)
        ]
        self.tall = 2 * radius + 21 * mm

    def wrap(self, available_width: float, available_height: float) -> tuple[float, float]:
        return self.wide, self.tall

    def _angle(self, index: int) -> float:
        return math.pi / 2 - 2 * math.pi * index / len(self.points)

    def _room(self, index: int) -> float:
        """What is left for a label beside the rim, or above and below it."""
        across = abs(math.cos(self._angle(index)))
        beside = self.wide / 2 - self.radius * across - 2.5 * mm
        return min(self.LABEL_W, beside if across > 0.3 else self.wide / 2)

    def _at(self, index: int, share: float) -> tuple[float, float]:
        angle = self._angle(index)
        return (
            self.wide / 2 + math.cos(angle) * self.radius * share,
            self.tall / 2 + math.sin(angle) * self.radius * share,
        )

    def _shape(self, points: Sequence[tuple[float, float]], *, stroke: int, fill: int) -> None:
        path = self.canv.beginPath()
        path.moveTo(*points[0])
        for point in points[1:]:
            path.lineTo(*point)
        path.close()
        self.canv.drawPath(path, stroke=stroke, fill=fill)

    def draw(self) -> None:
        canvas, count = self.canv, len(self.points)
        canvas.setLineWidth(0.6)
        canvas.setStrokeColor(LINE)
        canvas.setFillColor(WHITE)
        for ring in (4, 3, 2, 1):
            self._shape([self._at(i, ring / 4) for i in range(count)], stroke=1, fill=int(ring == 4))
        for index in range(count):
            canvas.line(self.wide / 2, self.tall / 2, *self._at(index, 1))
        reached = [self._at(i, _steps(grade) / 4) for i, (_, grade) in enumerate(self.points)]
        if any(_steps(grade) for _, grade in self.points):
            canvas.setFillColor(VIOLET)
            canvas.setFillAlpha(0.22)
            self._shape(reached, stroke=0, fill=1)
            canvas.setFillAlpha(1)
            canvas.setStrokeColor(VIOLET)
            canvas.setLineWidth(1.5)
            canvas.setLineJoin(1)
            self._shape(reached, stroke=1, fill=0)
        for (x, y), (_, grade) in zip(reached, self.points):
            canvas.setLineWidth(0.8)
            canvas.setStrokeColor(VIOLET if _steps(grade) else TEXT)
            canvas.setFillColor(VIOLET if _steps(grade) else WHITE)
            canvas.circle(x, y, 1 * mm, stroke=1, fill=1)
        for index, label in enumerate(self.labels):
            x, y = self._at(index, 1)
            room = self._room(index)
            _, height = label.wrap(room, 20 * mm)
            across = (x - self.wide / 2) / self.radius
            up = (y - self.tall / 2) / self.radius
            side = 0 if abs(across) <= 0.3 else math.copysign(1, across)
            left = x - room / 2 + side * (room / 2 + 2.5 * mm)
            left = min(max(left, 0), self.wide - room)
            label.drawOn(canvas, left, y - height / 2 + up * (height / 2 + 2 * mm))


def _axis_label(label: str, width: float) -> Paragraph:
    """At most three lines on an axis; the table beside it has the whole name."""
    text = label
    while True:
        paragraph = _p(text if text == label else f"{text.rstrip()}...", "axis")
        paragraph.wrap(width, 100 * mm)
        if paragraph.height <= 3 * _STYLES["axis"].leading or len(text) < 8:
            return paragraph
        text = text[: int(len(text) * 0.85)]


def _chart(points: Sequence[tuple[str, str]], width: float, radius: float) -> list[Any]:
    """A radar for three to ten lines, and one bar a line for any other count."""
    if 3 <= len(points) <= 10:
        return [_Radar(points, width, radius)]
    return [_ladder(points, width)] if points else []


def _ladder(points: Sequence[tuple[str, str]], width: float) -> Table:
    """Each name with its grade and its four steps."""
    rows: list[list[Any]] = []
    for label, grade in points:
        rows += [[_p(label, "small"), _Chip(grade, align="right")], [_Steps(_steps(grade)), ""]]
    table = Table(rows, colWidths=[width - 32 * mm, 32 * mm], splitByRow=1)
    commands: list[tuple] = [
        ("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0),
        ("TOPPADDING", (0, 0), (-1, -1), 1.5), ("BOTTOMPADDING", (0, 0), (-1, -1), 1.5),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ]
    for row in range(1, len(rows), 2):
        commands += [("SPAN", (0, row), (1, row)), ("BOTTOMPADDING", (0, row), (1, row), 5),
                     ("NOSPLIT", (0, row - 1), (1, row))]
    table.setStyle(TableStyle(commands))
    return table


class _Card(Table):
    """A card; `_section` moves one that fits a page whole."""


def _panel(
    content: list[Any], *, fill: Any = WHITE, edge: Any = LINE, bar: Any = None,
    top: Any = None, width: float = WIDTH,
) -> _Card:
    """A card. One that fits a page is never cut; a longer one runs on, with
    its ground, its edge and its bar on every page it covers. It is cut between
    two pieces of its content, so no piece may be taller than a page."""
    rows = [[item] for item in content]
    while isinstance(rows[-1][0], Spacer):
        rows.pop()
    table = _Card(rows, colWidths=[width], splitByRow=1)
    commands: list[tuple] = [
        ("BACKGROUND", (0, 0), (-1, -1), fill),
        ("LEFTPADDING", (0, 0), (-1, -1), PAD), ("RIGHTPADDING", (0, 0), (-1, -1), PAD),
        ("TOPPADDING", (0, 0), (-1, -1), 0), ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
        ("TOPPADDING", (0, 0), (-1, 0), 3 * mm), ("BOTTOMPADDING", (0, -1), (-1, -1), 3 * mm),
    ]
    if edge is not None:
        commands.append(("BOX", (0, 0), (-1, -1), 0.7, edge))
    if bar is not None:
        commands.append(("LINEBEFORE", (0, 0), (0, -1), 2.4, bar))
    if top is not None:
        commands.append(("LINEABOVE", (0, 0), (-1, 0), 2.2, top))
    table.setStyle(TableStyle(commands))
    return table


def _columns(cells: Sequence[list[Any]], widths: Sequence[float], *, edges: bool = False) -> Table:
    """Blocks side by side, top aligned, or as separate cards with `edges`."""
    table = Table([list(cells)], colWidths=list(widths))
    commands: list[tuple] = [
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0),
        ("TOPPADDING", (0, 0), (-1, -1), 0), ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
    ]
    if edges:
        commands += [
            ("BACKGROUND", (0, 0), (-1, -1), WHITE), ("BOX", (0, 0), (-1, -1), 0.7, LINE),
            ("LINEBEFORE", (1, 0), (-1, -1), 0.7, LINE),
            ("LEFTPADDING", (0, 0), (-1, -1), 3 * mm), ("RIGHTPADDING", (0, 0), (-1, -1), 3 * mm),
            ("TOPPADDING", (0, 0), (-1, -1), 3 * mm), ("BOTTOMPADDING", (0, 0), (-1, -1), 3 * mm),
        ]
    table.setStyle(TableStyle(commands))
    return table


def _grid(
    head: Sequence[str], rows: Sequence[Sequence[Any]], widths: Sequence[float], *,
    head_style: str = "th",
) -> Table:
    """A table under an ink head that repeats on every page it reaches. A row
    is never cut. One whose last cell is taller than a page goes on in rows of
    its own, with the other cells empty."""
    body: list[list[Any]] = [[_p(cell, head_style) for cell in head]]
    stripes: list[tuple] = []
    for number, row in enumerate(rows):
        start = len(body)
        for at, part in enumerate(_shares(row[-1], widths[-1])):
            body.append([*(row[:-1] if at == 0 else [""] * (len(row) - 1)), part])
        stripes.append(
            ("BACKGROUND", (0, start), (-1, len(body) - 1), VIOLET_PALE if number % 2 else WHITE)
        )
    table = Table(body, colWidths=list(widths), repeatRows=1, splitByRow=1)
    table.setStyle(TableStyle([*_GRID, *stripes]))
    return table


def _shares(cell: Any, width: float) -> list[list[Any]]:
    """The pieces of a cell, in shares that each fit a page."""
    shares: list[list[Any]] = [[]]
    used = 0.0
    for piece in cell if isinstance(cell, list) else [cell]:
        height = piece.wrap(width - 4 * mm, FRAME_H)[1]
        if shares[-1] and used + height > _TALL:
            shares.append([])
            used = 0.0
        shares[-1].append(piece)
        used += height
    return shares


_GRID: list[tuple] = [
    ("BACKGROUND", (0, 0), (-1, 0), INK),
    ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ("GRID", (0, 0), (-1, -1), 0.5, LINE),
    ("LEFTPADDING", (0, 0), (-1, -1), 2 * mm), ("RIGHTPADDING", (0, 0), (-1, -1), 2 * mm),
    ("TOPPADDING", (0, 0), (-1, -1), 1.6 * mm), ("BOTTOMPADDING", (0, 0), (-1, -1), 1.8 * mm),
]


def _stripes(count: int, head: int) -> list[tuple]:
    return [
        ("BACKGROUND", (0, head + row), (-1, head + row), VIOLET_PALE if row % 2 else WHITE)
        for row in range(count)
    ]


def _heading(eyebrow: str, title: str, purpose: str, chip: str | None = None) -> Table:
    words = [_p(eyebrow.upper(), "eyebrow"), _p(title, "h1"), _p(purpose, "purpose")]
    side = [Spacer(1, 6 * mm), _Chip(chip, align="right")] if chip else [Spacer(1, 1)]
    return _columns([words, side], [WIDTH - 45 * mm, 45 * mm])


def _section(first: list[Any], rest: list[Any]) -> list[Any]:
    """A heading never stands alone at the foot of a page, and a card is moved
    whole when it fits one."""
    kept = [KeepTogether([piece]) if isinstance(piece, _Card) else piece for piece in rest]
    return [Spacer(1, 6 * mm), KeepTogether(first), *kept]


def _labelled(rows: Sequence[tuple[str, str | None]], across: int, width: float) -> Table:
    """Small label over value, `across` to a line."""
    cells = [[_p(label.upper(), "label"), _p(value or "Not recorded", "value")] for label, value in rows]
    cells += [""] * (-len(cells) % across)
    lines = [cells[at:at + across] for at in range(0, len(cells), across)]
    table = Table(lines, colWidths=[width / across] * across)
    table.setStyle(
        TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0),
            ("RIGHTPADDING", (0, 0), (-1, -1), 3 * mm), ("TOPPADDING", (0, 0), (-1, -1), 1 * mm),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 1.4 * mm),
        ])
    )
    return table


# ── The opening page ─────────────────────────────────────────────────────────


def _hero(report: VHintReport) -> Table:
    header = report.header
    notice = Table(
        [[_p(header.confidentiality, "tile_label")],
         [_p(header.candidate_reference, "tile_value")], [_p(header.report_date, "tile_label")]],
        colWidths=[50 * mm],
    )
    notice.setStyle(TableStyle([
        ("BOX", (0, 0), (-1, -1), 0.6, VIOLET_MID), ("LEFTPADDING", (0, 0), (-1, -1), 2.5 * mm),
        ("RIGHTPADDING", (0, 0), (-1, -1), 2.5 * mm), ("TOPPADDING", (0, 0), (-1, -1), 1),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 1.5),
    ]))
    words = [
        _p("V-HINT · HUMAN INTELLIGENCE ANALYSIS", "kicker"), _p(header.title, "title"),
        Spacer(1, 1 * mm), _p(header.subtitle, "lead"),
    ]
    tiles = [
        ("Candidate", report.candidate.name), ("Employer", report.job.employer),
        ("Position", report.job.title), ("Job reference", header.job_reference),
    ]
    tile_w = INNER / len(tiles)
    row = Table(
        [[[_p(label.upper(), "tile_label"), _p(value, "tile_value")] for label, value in tiles]],
        colWidths=[tile_w] * len(tiles),
    )
    row.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), INK_CARD), ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LINEBEFORE", (1, 0), (-1, -1), 2.5, INK),
        ("LEFTPADDING", (0, 0), (-1, -1), 2.5 * mm), ("RIGHTPADDING", (0, 0), (-1, -1), 2 * mm),
        ("TOPPADDING", (0, 0), (-1, -1), 2 * mm), ("BOTTOMPADDING", (0, 0), (-1, -1), 2.4 * mm),
    ]))
    content = [_columns([words, [notice]], [INNER - 52 * mm, 52 * mm])]
    if report.candidate.headline:
        content += [Spacer(1, 2 * mm), _p(report.candidate.headline, "lead")]
    content += [Spacer(1, 4 * mm), row]
    return _panel(content, fill=INK, edge=None)


def _brief(report: VHintReport) -> list[Any]:
    job = report.job
    out: list[Any] = [
        _panel(
            [_p("The job", "h2"), _labelled(
                [("Employer", job.employer), ("Position", job.title), ("Job level", job.grade_level),
                 ("Location", job.location), ("Reporting to", job.reporting_line),
                 ("Compensation", job.compensation), ("Joining requirement", job.joining_requirement)],
                3, INNER,
            )],
            top=VIOLET,
        )
    ]
    if report.candidate.facts:
        out += [
            Spacer(1, 3 * mm),
            _panel([
                _p("About the candidate", "h2"),
                _labelled([(fact.label, fact.value) for fact in report.candidate.facts], 3, INNER),
            ]),
        ]
    if report.from_earlier_assessment:
        out += [
            Spacer(1, 3 * mm),
            _panel(
                [_p("This report comes from an earlier assessment. It shows what was recorded then. "
                    "Anything that assessment did not collect reads Not assessed, which is not a "
                    "negative finding.", "small")],
                fill=VIOLET_LIGHT, edge=None, bar=VIOLET,
            ),
        ]
    return out


def _overall(report: VHintReport) -> list[Any]:
    overall = report.overall
    third = WIDTH * 0.24
    grade = [
        _p("OVERALL V-HINT GRADE", "label"), Spacer(1, 7 * mm), _p(overall.grade, "big"),
        Spacer(1, 2.5 * mm), _Steps(_steps(overall.grade)), Spacer(1, 4 * mm),
        _p(overall.recommendation, "centre"), Spacer(1, 3 * mm), _Chip(overall.confidence, align="centre"),
    ]
    points = [(point.label, point.grade) for point in overall.radar]
    radar_w = WIDTH * 0.41
    spread_w = WIDTH - third - radar_w
    cards = _columns(
        [grade,
         [_p("Overall Analysis", "h3"), *_chart(points, radar_w - 6 * mm, 14 * mm)],
         [_p("The four parameters", "h3"), Spacer(1, 2 * mm), _ladder(points, spread_w - 6 * mm)]],
        [third, radar_w, spread_w], edges=True,
    )
    rest: list[Any] = [Spacer(1, 3 * mm)]
    for note in (overall.must_have_note, overall.conduct_note):
        if note:
            rest += [_panel([_p(note, "h3")], fill=VIOLET_LIGHT, edge=None, bar=VIOLET_DEEP),
                     Spacer(1, 3 * mm)]
    rest += [_panel(_paras(overall.narrative), fill=VIOLET_PALE, edge=None, bar=VIOLET), Spacer(1, 3 * mm)]
    lists = [
        block for block in (
            _bullets("Strengths", overall.strengths), _bullets("Gaps", overall.gaps),
            _bullets("What to focus on next", overall.focus),
        ) if block
    ]
    if lists:
        rest += [_panel([item for block in lists for item in block]), Spacer(1, 3 * mm)]
    if report.scale:
        rest.append(
            KeepTogether([
                _p("How to read the grades", "h3"), Spacer(1, 1 * mm),
                _grid(["Grade", "What it means"],
                      [[_Chip(row.grade), _p(row.meaning, "td")] for row in report.scale],
                      [38 * mm, WIDTH - 38 * mm]),
            ])
        )
    return _section(
        [_heading("Consolidated view", "Overall Analysis",
                  "What the four parameters say together. It is not a fifth parameter."),
         Spacer(1, 3 * mm), cards],
        rest,
    )


# ── The four parameters ──────────────────────────────────────────────────────


def _group(group: Group) -> list[Any]:
    head = [
        _columns([[_p(group.label, "h2")], [_Chip(group.grade, align="right")]],
                 [WIDTH - 45 * mm, 45 * mm]),
        Spacer(1, 1.5 * mm), _Steps(_steps(group.grade)), Spacer(1, 2 * mm),
    ]
    remarks = _paras(group.remarks)
    # Room for the first rows too, so a heading is not left alone above its table.
    out: list[Any] = [
        CondPageBreak((62 if group.lines else 25) * mm), Spacer(1, 3 * mm),
        KeepTogether([*head, *remarks[:1]]), *remarks[1:],
    ]
    if group.lines and not any(line.finding or line.evidence for line in group.lines):
        # A reader without the detailed analysis: the names and their grades.
        out += [_ladder([(line.name, line.grade) for line in group.lines], WIDTH), Spacer(1, 2 * mm)]
    elif group.lines:
        rows = [
            [
                _p(line.name, "td_bold"), _Chip(line.grade),
                [*_cell(line.finding), *_evidence(line.evidence)],
            ]
            for line in group.lines
        ]
        out += [
            CondPageBreak(30 * mm),
            _grid(["Requirement", "Grade", "Finding and evidence"], rows,
                  [46 * mm, 32 * mm, WIDTH - 78 * mm]),
            Spacer(1, 2 * mm),
        ]
    return out


def _evidence(rows: Sequence[Any]) -> list[Any]:
    out: list[Any] = []
    for row in rows:
        style = _STYLES["tiny"]
        standing = EVIDENCE_STANDING.get(row.status)
        lead = markup(f"{row.source}, {standing}: ", style) if standing else ""
        out += [
            Spacer(1, 0.8 * mm),
            Paragraph(f'<font color="#434A68">{lead}</font>{markup(row.text, style)}', style),
        ]
    return out


def _parameter(number: int, block: Parameter) -> list[Any]:
    points = [(point.label, point.grade) for point in block.chart]
    half = WIDTH / 2
    covered, *more = _pieces(block.coverage, letters=1200) or [""]
    cover = [_p("What was covered", "h3"), Spacer(1, 1 * mm), _p(covered, "small"),
             Spacer(1, 3 * mm), _Chip(block.confidence)]
    heading = _heading(f"Parameter {number}", block.label, block.purpose, block.grade)
    if 3 <= len(points) <= 10:
        first = [heading, Spacer(1, 3 * mm),
                 _columns([[*_chart(points, half - 6 * mm, 21 * mm)], cover], [half, half], edges=True)]
        rest: list[Any] = []
    else:
        first = [heading, Spacer(1, 3 * mm), _panel(cover)]
        shown = [(group.label, group.grade) for group in block.groups]
        rest = [Spacer(1, 3 * mm), _ladder(points, WIDTH)] if points and points != shown else []
    rest = [*(_p(piece, "small") for piece in more), *rest]
    if block.remarks.strip():
        rest += [Spacer(1, 3 * mm), _panel(_paras(block.remarks), fill=VIOLET_PALE, edge=None, bar=VIOLET)]
    for group in block.groups:
        rest += _group(group)
    findings = [
        item for title, items in (
            ("Aligned", block.aligned), ("Partly aligned", block.partial), ("Gaps", block.gaps),
            ("Contradictions to clear up", block.contradictions),
            ("What this reading assumes", block.assumptions),
        ) for item in _bullets(title, items)
    ]
    if findings:
        rest += [Spacer(1, 3 * mm), _panel(findings)]
    if block.probes:
        rest += [Spacer(1, 3 * mm), _probes(f"Recommended questions: {block.label}", block.probes)]
    return _section(first, rest)


def _probes(title: str, probes: Sequence[str]) -> _Card:
    return _panel(_bullets(title, probes, numbered=True), fill=VIOLET_PALE)


# ── Joining, staying, integrity, background ──────────────────────────────────


def _prediction(title: str, purpose: str, block: Prediction) -> list[Any]:
    filled = _LIKELIHOODS.index(block.likelihood) + 1 if block.likelihood in _LIKELIHOODS else 0
    lead, *more = _pieces(block.statement, letters=900) or [""]
    said = _columns(
        [[_p("LIKELIHOOD", "label"), Spacer(1, 2 * mm), _p(block.likelihood, "big"),
          Spacer(1, 2.5 * mm), _Steps(filled), Spacer(1, 2 * mm)],
         [_p(lead, "h3"), Spacer(1, 1.5 * mm), _p(block.limits, "muted")]],
        [WIDTH * 0.3, WIDTH * 0.7], edges=True,
    )
    rest: list[Any] = [
        Spacer(1, 3 * mm), *(_p(piece) for piece in more), *_paras(block.rationale)
    ]
    if block.signals:
        rest += [
            CondPageBreak(30 * mm),
            _grid(["Signal", "What was recorded"],
                  [[_p(signal.label, "td_bold"), _cell(signal.reading)] for signal in block.signals],
                  [55 * mm, WIDTH - 55 * mm]),
            Spacer(1, 3 * mm),
        ]
    if block.unknowns:
        rest += [_panel(_bullets("Not known", block.unknowns)), Spacer(1, 3 * mm)]
    if block.probes:
        rest += [_probes(f"Recommended questions: {title}", block.probes)]
    return _section([_heading("Additional decision insight", title, purpose), Spacer(1, 3 * mm), said], rest)


def _proctoring(report: VHintReport) -> list[Any]:
    block = report.proctoring
    rest: list[Any] = [Spacer(1, 3 * mm)]
    if block.checks:
        rest += [
            _grid(["Check", "What was recorded"],
                  [[_p(check.label, "td_bold"), _cell(check.status)] for check in block.checks],
                  [55 * mm, WIDTH - 55 * mm]),
            Spacer(1, 3 * mm),
        ]
    if block.events:
        rest += [
            CondPageBreak(30 * mm),
            _grid(["When", "What happened", "Detail"],
                  [[_p(event.at, "td"), _p(event.label, "td_bold"), _cell(event.detail)]
                   for event in block.events],
                  [28 * mm, 62 * mm, WIDTH - 90 * mm]),
            Spacer(1, 3 * mm),
        ]
    rest.append(
        _panel(
            [_p("Employer review", "h3"), Spacer(1, 1 * mm),
             _p(block.review_note or "Read this section beside the rest of the report. It moves no "
                "grade, and it holds nothing back.", "small")],
            fill=VIOLET_PALE, edge=None, bar=VIOLET,
        )
    )
    return _section(
        [_heading("Assessment integrity", "Proctoring and Session Integrity",
                  "What was observed during the assessment session.", block.status),
         Spacer(1, 3 * mm), _panel(_paras(block.summary))],
        rest,
    )


#: Employer, response, period, title, pay, then the three third-party checks.
_BGV_WIDTHS = tuple(share * WIDTH for share in (0.165, 0.105, 0.17, 0.18, 0.12, 0.09, 0.08, 0.09))


def _background(report: VHintReport) -> list[Any]:
    block = report.background
    first = [
        _heading("Verification", "Background Verification",
                 "What previous employers have confirmed so far, one row for each employer."),
        Spacer(1, 3 * mm), _panel([_p(block.status, "h3")]),
    ]
    if not block.employers:
        return _section(first, [])
    head = [
        [_p(word, "tiny_th") for word in
         ("Previous employer", "Response", "Employment period", "Job title", "Compensation",
          "Third-party checks by the previous employer", "", "")],
        [*[""] * 5, *(_p(word, "tiny_th") for word in ("Education", "Address", "Identity proof"))],
    ]
    rows = [
        [_p(value, "tiny") for value in
         (row.employer, row.response, row.period, row.title, row.compensation, row.education,
          row.address, row.identity)]
        for row in block.employers
    ]
    table = Table([*head, *rows], colWidths=list(_BGV_WIDTHS), repeatRows=2, splitByRow=1)
    table.setStyle(TableStyle([
        *_GRID, *_stripes(len(rows), 2), ("BACKGROUND", (0, 1), (-1, 1), INK),
        *(("SPAN", (column, 0), (column, 1)) for column in range(5)), ("SPAN", (5, 0), (7, 0)),
        ("LEFTPADDING", (0, 0), (-1, -1), 1.3 * mm), ("RIGHTPADDING", (0, 0), (-1, -1), 1 * mm),
    ]))
    return _section(first, [
        Spacer(1, 3 * mm), table, Spacer(1, 3 * mm),
        _panel(
            [_p("How to read this view", "h3"), Spacer(1, 1 * mm),
             _p("Each entry shows what the previous employer answered. Pending means no answer "
                "yet. Not reported means the employer did not say, and it is not a failed "
                "check.", "small")],
            fill=VIOLET_PALE, edge=None, bar=VIOLET,
        ),
    ])


# ── The transcript ───────────────────────────────────────────────────────────


def _code(code: Code) -> list[Any]:
    style = _STYLES["code"]
    columns = int((INNER - 6 * mm) / (style.fontSize * 0.6))
    lines = [markup(line, style, pictures=False) for line in plain_lines(code.text, columns)]
    out: list[Any] = []
    for at in range(0, len(lines), 40):
        block = XPreformatted("\n".join(lines[at:at + 40]), style)
        table = Table(
            [*([] if at else [[_p(code.language, "label")]]), [block]], colWidths=[INNER]
        )
        table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), VIOLET_PALE), ("LEFTPADDING", (0, 0), (-1, -1), 3 * mm),
            ("RIGHTPADDING", (0, 0), (-1, -1), 3 * mm), ("TOPPADDING", (0, 0), (-1, -1), 1 * mm),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 1 * mm),
        ]))
        out.append(table)
    return [*out, Spacer(1, 2 * mm)]


def _options(item: TranscriptItem, text: str, style: str) -> list[Any]:
    """An answer. The options of a question with several are one on each line; the
    lines of any other answer are the candidate's own."""
    lines = text.split("\n")
    if item.kind != SEVERAL or len(lines) == 1:
        return _paras(text, style)
    return [*_bullet_rows(lines), Spacer(1, 1.6 * mm)]


def _item(item: TranscriptItem, *, situation: bool) -> list[Any]:
    out: list[Any] = [
        _columns(
            [[_p(f"Question {item.number} · {item.kind}", "label")],
             [_Chip(item.grade_word or item.result, align="right")]
             if item.grade_word or item.result else [Spacer(1, 1)]],
            [INNER - 45 * mm, 45 * mm],
        ),
        Spacer(1, 1 * mm),
    ]
    if situation and item.situation:
        out += [_p(item.case_title or "The situation", "h3"), *_paras(item.situation, "small")]
    out += _paras(item.question, "value")
    if item.code:
        out += _code(item.code)
    out += [_p("CANDIDATE'S ANSWER", "label"), *_options(item, item.answer, "body")]
    if item.answer_code:
        out += _code(item.answer_code)
    if item.extra_question:
        out += [_p("FOLLOW-UP", "label"), *_paras(item.extra_question, "value"),
                _p("ANSWER TO THE FOLLOW-UP", "label"), *_paras(item.extra_answer or "", "body")]
    if item.reason:
        out += [_p("WHY THIS GRADE", "label"), *_paras(item.reason, "small")]
    if item.correct_answer:
        several = item.kind == SEVERAL and "\n" in item.correct_answer
        label = (
            "STRONGEST CHOICE" if item.case_title
            else "CORRECT ANSWERS" if several else "CORRECT ANSWER"
        )
        out += [_p(label, "label"), *_options(item, item.correct_answer, "small")]
    if item.explanation:
        out += [_p("WHY", "label"), *_paras(item.explanation, "small")]
    return out


def _transcript(report: VHintReport) -> list[Any]:
    block = report.transcript
    first: list[Any] = [
        _heading("Candidate interaction record", "Questions and Answers",
                 "Each question in the order it was asked, with the answer as given."),
        Spacer(1, 2 * mm), _p(block.note, "small"), Spacer(1, 2 * mm),
    ]
    rest: list[Any] = []
    told: str | None = None
    for section in block.sections:
        cards: list[Any] = []
        for item in section.items:
            # The situation is printed with the first question asked about it.
            cards.append(_panel(_item(item, situation=item.situation != told), bar=VIOLET))
            told = item.situation
        opening = [_p(section.label, "h2"), Spacer(1, 2 * mm), *cards[:1]]
        if section is block.sections[0]:
            first += opening
        else:
            rest.append(KeepTogether(opening))
        for card in cards[1:]:
            rest += [Spacer(1, 3 * mm), KeepTogether([card])]
        rest.append(Spacer(1, 5 * mm))
    return _section(first, rest)


# ── Pages ────────────────────────────────────────────────────────────────────


def _mark(canvas: Any, x: float, y: float, size: float) -> None:
    """The Vivekium mark (`LogoGlyph`): four ink chevrons round a violet dot."""
    scale = size / 48

    def at(px: float, py: float) -> tuple[float, float]:
        return x + px * scale, y + (48 - py) * scale

    canvas.saveState()
    canvas.setStrokeColor(INK)
    canvas.setLineWidth(2.65 * scale)
    canvas.setLineCap(0)
    canvas.setLineJoin(0)
    for chevron in (
        ((17.7, 14), (24, 3.25), (30.3, 14)),
        ((34, 17.7), (44.75, 24), (34, 30.3)),
        ((30.3, 34), (24, 44.75), (17.7, 34)),
        ((14, 30.3), (3.25, 24), (14, 17.7)),
    ):
        path = canvas.beginPath()
        path.moveTo(*at(*chevron[0]))
        for corner in chevron[1:]:
            path.lineTo(*at(*corner))
        canvas.drawPath(path, stroke=1, fill=0)
    canvas.setFillColor(VIOLET)
    canvas.circle(*at(24, 24), 5.2 * scale, stroke=0, fill=1)
    canvas.restoreState()


def _one_line(text: str, style: str, width: float) -> Paragraph:
    """The text on one line, cut with dots when it is longer than that."""
    kept = " ".join(text.split())
    whole = kept
    while True:
        paragraph = _p(kept if kept == whole else f"{kept.rstrip()}...", style)
        paragraph.wrap(width, 100 * mm)
        if paragraph.height <= _STYLES[style].leading or len(kept) < 4:
            return paragraph
        kept = kept[: min(len(kept) - 1, int(len(kept) * 0.92))]


class _Pages(Canvas):
    """Holds every page until the end, so the foot can say "of M"."""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self._pages: list[dict] = []

    def showPage(self) -> None:  # noqa: N802 (reportlab's name)
        self._pages.append(dict(self.__dict__))
        self._startPage()

    def save(self) -> None:
        total = len(self._pages)
        for number, page in enumerate(self._pages, start=1):
            self.__dict__.update(page)
            self.setFont(SANS, 7.4)
            self.setFillColor(TEXT)
            self.drawRightString(PAGE_W - MARGIN, 9 * mm, f"Page {number} of {total}")
            Canvas.showPage(self)
        Canvas.save(self)


def _furniture(report: VHintReport) -> Callable[[Any, Any], None]:
    header, half = report.header, WIDTH / 2
    name = _one_line(report.candidate.name, "head_name", half)
    role = _one_line(f"Position: {report.job.title}", "head_role", half)
    foot = _one_line(header.confidentiality, "tiny", WIDTH - 40 * mm)

    def draw(canvas: Any, _document: Any) -> None:
        canvas.saveState()
        top = PAGE_H - 10 * mm
        name.drawOn(canvas, MARGIN, top - 4 * mm)
        role.drawOn(canvas, MARGIN, top - 8.3 * mm)
        _mark(canvas, PAGE_W - MARGIN - 9 * mm, top - 8.4 * mm, 9 * mm)
        right = PAGE_W - MARGIN - 11.5 * mm
        canvas.setFillColor(INK)
        canvas.setFont(BOLD, 9.2)
        canvas.drawRightString(right, top - 3 * mm, f"{header.company} / {header.legal_name}")
        canvas.setFillColor(TEXT)
        canvas.setFont(SANS, 8)
        canvas.drawRightString(right, top - 7.4 * mm, header.title)
        canvas.setStrokeColor(VIOLET)
        canvas.setLineWidth(1.2)
        canvas.line(MARGIN, PAGE_H - 21 * mm, PAGE_W - MARGIN, PAGE_H - 21 * mm)
        canvas.setStrokeColor(LINE)
        canvas.setLineWidth(0.6)
        canvas.line(MARGIN, 13.5 * mm, PAGE_W - MARGIN, 13.5 * mm)
        foot.drawOn(canvas, MARGIN, 8.4 * mm)
        canvas.restoreState()

    return draw


def render(report: VHintReport) -> bytes:
    """The whole report, in order, the questions and answers last."""
    register()
    story = [
        _hero(report), Spacer(1, 4 * mm), *_brief(report), *_overall(report),
        *(piece for number, block in enumerate(report.parameters, start=1)
          for piece in _parameter(number, block)),
        *_prediction("Joining Prediction", "How likely the candidate is to accept and join. It is "
                     "separate from the four parameters.", report.joining),
        *_prediction("Stay Prediction", "How likely the candidate is to stay and contribute. It is "
                     "separate from the joining prediction.", report.stay),
        *_proctoring(report), *_background(report), *_transcript(report),
    ]
    held = io.BytesIO()
    document = SimpleDocTemplate(
        held, pagesize=A4, leftMargin=MARGIN - 6, rightMargin=MARGIN - 6, topMargin=TOP - 6,
        bottomMargin=BOTTOM - 6,
        title=f"{report.header.title}: {report.candidate.name}", author=report.header.company,
        subject=report.job.title, lang="en",
    )
    furniture = _furniture(report)
    document.build(story, onFirstPage=furniture, onLaterPages=furniture, canvasmaker=_Pages)
    return held.getvalue()

"""The V-HINT Analysis report (5.0) as one PDF.

Pure rendering of a `VHintReport`: no database, no model, and nothing is
reworded, so the file and the screen cannot state different grades. Who may
download is decided by the caller (`services/report_access`), and what this
reader may not see was left out before the report got here (`reading`).

The layout follows the owner's Version 14 sample report (Final Build Document
section 8), in the screen's order and under the screen's headings: the summary
page, the four parts, Join and Stay, expects and offers, the first 90 days,
background verification, conversation notes, and the full conversation last.
Violet is the accent only (grade chips, steps, charts, small labels); the
opening panel and table heads are ink and the pale boxes grey (W-105). Every
page repeats the candidate, the position, V-HINT Analysis, Vivekium, Varpitech
Private Limited and the page number. A row, an item or an answer moves to the
next page whole; only one longer than a page is cut.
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
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from app.schemas.vhint_report_v14 import Likely, Part, VHintReport
from app.services.vhint.pdf_text import BOLD, SANS, markup, register

INK = colors.HexColor("#060E36")
TEXT = colors.HexColor("#434A68")
VIOLET = colors.HexColor("#7F43EC")
VIOLET_DEEP = colors.HexColor("#5A25C4")
VIOLET_MID = colors.HexColor("#BFA0F7")
VIOLET_LIGHT = colors.HexColor("#E6DAFF")
#: The grey of a pale box and a table stripe (`--neutral-fill`).
PALE = colors.HexColor("#F4F4F6")
LOW = colors.HexColor("#ECEDF4")
LINE = colors.HexColor("#E3E4EE")
TEAL_PALE = colors.HexColor("#D8F3EC")
TEAL_INK = colors.HexColor("#075E4C")
WHITE = colors.white

#: A chip: (text, ground, border).
STRONG = (WHITE, VIOLET_DEEP, None)
GOOD = (INK, VIOLET_MID, None)
FAIR = (INK, VIOLET_LIGHT, None)
WEAK = (INK, LOW, None)
NONE = (INK, WHITE, LINE)
#: Teal only for what a previous employer confirmed (W-105).
CONFIRMED = (TEAL_INK, TEAL_PALE, None)
SETTLED = (INK, WHITE, INK)
OPEN = (INK, PALE, LINE)
PROOF = (TEXT, WHITE, VIOLET_MID)

#: The four graded words, best first. Not enough information has no step.
GRADE_WORDS = ("Very High", "High", "Medium", "Low")

#: Every word that is drawn as a chip, and its tint.
_TINTS = {
    "Very High": STRONG, "High": GOOD, "Medium": FAIR, "Low": WEAK,
    "Not enough information": NONE,
    "Replied": CONFIRMED, "Confirmed": CONFIRMED, "Checked": CONFIRMED,
    "Supported": SETTLED, "Meets the need": SETTLED, "Reached": SETTLED,
    "Shown": PROOF, "Only stated": PROOF, "Not shown": PROOF,
}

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
    # A hair inside the frame: a full line must not touch the printed edge.
    rest.setdefault("rightIndent", 2)
    return ParagraphStyle(name, fontSize=size, leading=leading, **rest)


_STYLES = {
    "kicker": _style("kicker", 8.4, 12, fontName=BOLD, textColor=LOW),
    "title": _style("title", 21, 26, fontName=BOLD, textColor=WHITE),
    "lead": _style("lead", 9.6, 13.5, textColor=WHITE),
    "tile_label": _style("tile_label", 7.4, 10, textColor=LOW),
    "tile_value": _style("tile_value", 9.2, 12.5, fontName=BOLD, textColor=WHITE),
    "eyebrow": _style("eyebrow", 8.2, 11, fontName=BOLD, textColor=VIOLET_DEEP),
    "h1": _style("h1", 15.5, 20, fontName=BOLD, textColor=INK),
    "h2": _style("h2", 11.5, 15, fontName=BOLD, textColor=INK),
    "h3": _style("h3", 9.6, 13, fontName=BOLD, textColor=INK),
    "tag": _style("tag", 8, 11, fontName=BOLD, textColor=TEXT),
    "purpose": _style("purpose", 8.6, 12, textColor=TEXT),
    "body": _style("body", 9.2, 13.8),
    "small": _style("small", 8.2, 11.8),
    "muted": _style("muted", 8.2, 11.8, textColor=TEXT),
    "label": _style("label", 7.4, 10, textColor=TEXT),
    "value": _style("value", 9.2, 12.8, fontName=BOLD, textColor=INK),
    "th": _style("th", 8, 11, fontName=BOLD, textColor=WHITE),
    "td": _style("td", 8.4, 12),
    "td_bold": _style("td_bold", 8.4, 12, fontName=BOLD, textColor=INK),
    "tiny": _style("tiny", 7.3, 10.2),
    "tiny_th": _style("tiny_th", 7, 9.5, fontName=BOLD, textColor=WHITE),
    "bullet": _style("bullet", 9, 13.2, leftIndent=4.6 * mm, bulletIndent=0.6 * mm,
                     spaceAfter=1, bulletFontName=SANS, bulletFontSize=9),
    "centre": _style("centre", 8.4, 12, alignment=TA_CENTER),
    "axis": _style("axis", 7.4, 9.4, alignment=TA_CENTER),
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
    """How many of the four steps a grade fills. None for Not enough information."""
    return 4 - GRADE_WORDS.index(grade) if grade in GRADE_WORDS else 0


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
    has Not enough information sits at the centre with an open marker."""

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


def _ladder(points: Sequence[tuple[str, str]], width: float) -> Any:
    """Each name with its grade and its four steps. Nothing for no names."""
    if not points:
        return Spacer(1, 1)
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
            ("BACKGROUND", (0, start), (-1, len(body) - 1), PALE if number % 2 else WHITE)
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
        ("BACKGROUND", (0, head + row), (-1, head + row), PALE if row % 2 else WHITE)
        for row in range(count)
    ]


def _heading(
    eyebrow: str, title: str, purpose: str, chip: str | None = None, proof: str | None = None,
) -> Table:
    """A section's small label, title and purpose, its grade (with the proof
    level beside it) on the right."""
    words = [_p(eyebrow, "eyebrow"), _p(title, "h1"), _p(purpose, "purpose")]
    side = [Spacer(1, 6 * mm), _Chips(proof, chip)] if chip else [Spacer(1, 1)]
    return _columns([words, side], [WIDTH - 62 * mm, 62 * mm])


def _section(first: list[Any], rest: list[Any]) -> list[Any]:
    """A heading never stands alone at the foot of a page, and a card is moved
    whole when it fits one."""
    kept = [KeepTogether([piece]) if isinstance(piece, _Card) else piece for piece in rest]
    return [Spacer(1, 6 * mm), KeepTogether(first), *kept]


def _labelled(rows: Sequence[tuple[str, str | None]], across: int, width: float) -> Any:
    """Small label over value, `across` to a line. Nothing for no rows."""
    if not rows:
        return Spacer(1, 1)
    cells: list[Any] = [[_p(label, "label"), _p(value or "Not stated", "value")] for label, value in rows]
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


class _Chips(Flowable):
    """Words in their chips on one line, right aligned: a proof level, then its grade."""

    GAP = 1.5 * mm

    def __init__(self, *words: str | None) -> None:
        super().__init__()
        self.chips = [_Chip(word) for word in words if word]

    def wrap(self, available_width: float, available_height: float) -> tuple[float, float]:
        for chip in self.chips:
            chip.wrap(available_width, available_height)
        self.width = available_width
        return available_width, _Chip.HEIGHT

    def draw(self) -> None:
        # Drawn from the left, so the proof level is read before its grade.
        x = self.width - sum(chip.chip_width for chip in self.chips) - self.GAP * max(len(self.chips) - 1, 0)
        for chip in self.chips:
            self.canv.saveState()
            self.canv.translate(x, 0)
            chip.width = chip.chip_width
            chip.canv = self.canv
            chip.draw()
            self.canv.restoreState()
            x += chip.chip_width + self.GAP


def _remark(text: str, *, lead: str = "Remarks.") -> list[Any]:
    """The server's remark after a bold "Remarks.", one paragraph per block."""
    style = _STYLES["body"]
    parts = [part.strip() for part in re.split(r"\n\s*\n", text) if part.strip()]
    if not parts:
        return []
    first, *more = parts
    pieces = _pieces(first)
    out: list[Any] = [
        Paragraph(f'<font name="{BOLD}" color="#060E36">{lead}</font> {markup(pieces[0], style)}', style),
        *(_p(piece) for piece in pieces[1:]),
    ]
    for part in more:
        out += [Spacer(1, 1.6 * mm), *(_p(piece) for piece in _pieces(part))]
    return [*out, Spacer(1, 2 * mm)]


def _box(content: list[Any]) -> _Card:
    """A pale grey box: a quote, a note, the questions."""
    return _panel(content, fill=PALE, edge=None)


def _questions(items: Sequence[str]) -> list[Any]:
    if not items:
        return []
    return [Spacer(1, 3 * mm),
            _box([_p("Recommended questions for the interview team", "h3"), Spacer(1, 1 * mm),
                  *_bullet_rows(items, numbered=True)])]


def _graded_item(
    title: str, tag: str | None, grade: str, proof: str | None, remark: str, source: str,
) -> list[Any]:
    """One sub-parameter, result or check: its name and tag, its proof level and
    grade, then the remark and where it was read. Kept whole on a page."""
    name = Paragraph(
        markup(title, _STYLES["h3"])
        + (f'  <font name="{BOLD}" size="8" color="#434A68">{markup(tag, _STYLES["tag"])}</font>'
           if tag else ""),
        _STYLES["h3"],
    )
    style = _STYLES["body"]
    pieces = _pieces(remark) or [""]
    said = [_p(piece) for piece in pieces[:-1]]
    tail = markup(pieces[-1], style)
    if source:
        tail += f' <font name="{BOLD}" color="#5A25C4">{markup(source, style)}</font>'
    said.append(Paragraph(tail, style))
    head = _columns([[name], [_Chips(proof, grade)]], [WIDTH - 62 * mm, 62 * mm])
    return [KeepTogether([Spacer(1, 2.5 * mm), head, Spacer(1, 1 * mm), *said[:1]]), *said[1:]]


def _items(blocks: list[list[Any]]) -> list[Any]:
    """Items one after another, a thin rule between two."""
    out: list[Any] = []
    for number, block in enumerate(blocks):
        if number:
            out.append(_Rule())
        out += block
    return out


class _Rule(Flowable):
    def wrap(self, available_width: float, available_height: float) -> tuple[float, float]:
        self.width = available_width
        return available_width, 2 * mm

    def draw(self) -> None:
        self.canv.setStrokeColor(LINE)
        self.canv.setLineWidth(0.6)
        self.canv.line(0, 1 * mm, self.width, 1 * mm)


# ── The summary page ─────────────────────────────────────────────────────────


def _hero(report: VHintReport) -> _Card:
    header = report.header
    notice = Table(
        [[_p("Employer view, confidential", "tile_label")],
         [_p(header.candidate_reference, "tile_value")], [_p(header.report_date, "tile_label")]],
        colWidths=[50 * mm],
    )
    notice.setStyle(TableStyle([
        ("BOX", (0, 0), (-1, -1), 0.6, LOW), ("LEFTPADDING", (0, 0), (-1, -1), 2.5 * mm),
        ("RIGHTPADDING", (0, 0), (-1, -1), 2.5 * mm), ("TOPPADDING", (0, 0), (-1, -1), 1),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 1.5),
    ]))
    words = [
        _p(header.title, "kicker"), _p(report.candidate.name, "title"), Spacer(1, 1 * mm),
        _p(report.candidate.headline, "lead"),
    ]
    return _panel([_columns([words, [notice]], [INNER - 52 * mm, 52 * mm])], fill=INK, edge=None)


def _summary(report: VHintReport) -> list[Any]:
    job, summary = report.job, report.summary
    out: list[Any] = [_hero(report), Spacer(1, 3 * mm)]
    if report.earlier_format:
        out += [_box([_p("This report was written in an earlier format. It shows what was "
                         "recorded then; anything that was not collected reads Not enough "
                         "information.", "small")]), Spacer(1, 3 * mm)]
    out += [
        _panel([_labelled(
            [("Employer", job.employer), ("Position", job.title), ("Location", job.location),
             ("Reporting to", job.reporting_to), ("Pay for the role", job.pay),
             ("Joining", job.joining)],
            3, INNER,
        )]),
        Spacer(1, 3 * mm),
    ]
    notes = [note for note in (job.assessed_at, summary.coverage_note) if note]
    if notes:
        out += [_box([_p(note, "value") for note in notes]), Spacer(1, 3 * mm)]
    points = [(part.label, part.grade) for part in summary.parts]
    half = WIDTH / 2
    out += [
        _columns([_chart(points, half - 6 * mm, 14 * mm), [Spacer(1, 3 * mm), _ladder(points, half - 6 * mm)]],
                 [half, half], edges=True),
        Spacer(1, 3 * mm),
        _panel([
            _columns([[_p("Overall analysis", "h2")], [_Chips(summary.overall)]],
                     [INNER - 50 * mm, 50 * mm]),
            Spacer(1, 2 * mm), *_remark(summary.remark),
            *([_p(summary.missing_note, "value")] if summary.missing_note else []),
        ], fill=PALE, edge=None),
        Spacer(1, 3 * mm),
        _columns(
            [[_p("Three strengths", "h3"), *_bullet_rows(summary.strengths)],
             [_p("Confirm before you decide", "h3"), *_bullet_rows(summary.confirm)]],
            [half, half], edges=True,
        ),
        Spacer(1, 3 * mm),
        _panel([
            _p("What each grade means for this job", "h3"), Spacer(1, 1 * mm),
            _p(report.scale.note, "small"), Spacer(1, 2 * mm),
            *([_columns([[_Chip(row.grade), Spacer(1, 1.2 * mm), _p(row.meaning, "tiny")]
                         for row in report.scale.rows],
                        [INNER / len(report.scale.rows)] * len(report.scale.rows))]
              if report.scale.rows else []),
        ]),
    ]
    return out


# ── The four parts ───────────────────────────────────────────────────────────

#: Headings the 5.0 payload leaves to the page, in the sample's words.
ITEMS_TITLE = {
    "job_requirements": "Each requirement",
    "functional_alignment": "Each area",
    "business_match": "Each area",
    "performance_outcomes": "Each agreed result",
}


def _tag(kind: str, reached: str | None) -> str | None:
    return reached if kind == "Agreed result" else None if kind == "Area" else kind


def _part(number: int, part: Part) -> list[Any]:
    points = [(group.label, group.grade) for group in part.groups]
    half = WIDTH / 2
    first = [
        _heading(f"Part {number}", part.label, part.purpose, part.grade, part.proof),
        Spacer(1, 3 * mm),
        _columns([_chart(points, half - 6 * mm, 19 * mm), [Spacer(1, 6 * mm), _ladder(points, half - 6 * mm)]],
                 [half, half], edges=True),
    ]
    rest: list[Any] = [Spacer(1, 3 * mm), *_remark(part.remark)]
    if part.quote:
        quote = part.quote.strip("\u201c\u201d\"")
        rest += [_box([Paragraph(
            f'<font name="{BOLD}" color="#060E36">Their words:</font> '
            f'\u201c{markup(quote, _STYLES["body"])}\u201d', _STYLES["body"])]), Spacer(1, 2 * mm)]
    if part.note:
        rest += [_p(part.note, "small"), Spacer(1, 1 * mm)]
    rest += [CondPageBreak(40 * mm), _p(ITEMS_TITLE[part.key], "h2")]
    rest += _items([
        _graded_item(item.name, _tag(item.kind, item.reached), item.grade, item.proof,
                     item.remark or item.reason or "", item.source)
        for item in part.items
    ])
    if part.resume_claims:
        rest += [
            Spacer(1, 4 * mm), CondPageBreak(40 * mm), _p("Resume and answers", "h2"), Spacer(1, 1.5 * mm),
            _grid(["Resume claim", "Their answers", "Result"],
                  [[_p(row.claim, "td_bold"), _cell(row.answers), _Chip(row.result)]
                   for row in part.resume_claims],
                  [62 * mm, WIDTH - 104 * mm, 42 * mm]),
        ]
    if part.after_joining:
        block = part.after_joining
        rest += [
            Spacer(1, 4 * mm), CondPageBreak(45 * mm), _p("Performance after joining", "h2"),
            _p("How they are likely to perform in this job, by the measures your company uses "
               "for its own people.", "small"),
            *_graded_item("Against your own measures", None, block.grade, block.proof,
                          block.remark or block.reason or "", block.source),
        ]
    rest += _questions(part.questions)
    return _section(first, rest)


# ── Join and Stay, expects and offers, the first 90 days ─────────────────────

#: In place of a table the report holds no rows for, as on the screen.
NOT_RECORDED = "Not recorded in this report."


def _likely(block: Likely) -> list[Any]:
    rows = [[_p(check.label, "td_bold"), _Chip(check.grade), _cell(check.reason)]
            for check in block.checks]
    out: list[Any] = [
        KeepTogether([
            Spacer(1, 3 * mm),
            _columns([[_p(block.label, "h2")], [_Chips(block.proof, block.grade)]],
                     [WIDTH - 62 * mm, 62 * mm]),
            Spacer(1, 1.5 * mm),
            *_remark(block.remark)[:1],
        ]),
        *_remark(block.remark)[1:],
    ]
    if rows:
        out += [CondPageBreak(30 * mm),
                _grid(["Check", "Grade", "Reason"], rows, [50 * mm, 42 * mm, WIDTH - 92 * mm])]
    if block.survey:
        out += [Spacer(1, 1.5 * mm), _p(block.survey, "muted")]
    return out


def _join_stay(report: VHintReport) -> list[Any]:
    block = report.join_stay
    first = [_heading("Part 5", "Join and Stay", block.note)]
    rest = [*_likely(block.join), *_likely(block.stay), *_questions(block.questions)]
    return _section(first, rest)


def _expects(report: VHintReport) -> list[Any]:
    rows = [[_p(row.point, "td_bold"), _cell(row.expects), _cell(row.offers), _Chip(row.result)]
            for row in report.expects_offers]
    return _section(
        [_heading("Expects and offers", "What they expect and what the job offers",
                  "Settle the differences before the offer."), Spacer(1, 3 * mm)],
        [_grid(["Point", "They expect", "The job offers", "Result"], rows,
               [34 * mm, (WIDTH - 72 * mm) / 2, (WIDTH - 72 * mm) / 2, 38 * mm])
         if rows else _p(NOT_RECORDED)],
    )


def _first_days(report: VHintReport) -> list[Any]:
    rows = [[_p(row.period, "td_bold"), _cell(row.support), _cell(row.agree)]
            for row in report.first_90_days]
    return _section(
        [_heading("First 90 days", "If they join",
                  "Where they will need support, and what to agree early."), Spacer(1, 3 * mm)],
        [_grid(["Time", "Support needed", "What the manager should agree"], rows,
               [30 * mm, (WIDTH - 30 * mm) / 2, (WIDTH - 30 * mm) / 2])
         if rows else _p(NOT_RECORDED)],
    )


# ── Background verification and conversation notes ───────────────────────────

#: Employer, reply, period, title, pay, education, address, identity.
_BGV_WIDTHS = tuple(share * WIDTH for share in (0.19, 0.1, 0.15, 0.17, 0.1, 0.1, 0.09, 0.1))


def _background(report: VHintReport) -> list[Any]:
    block = report.background
    first = [_heading("Background verification", "What past employers confirmed",
                      "With the candidate's consent, every previous employer is asked. The report "
                      "shows who replied.", block.status), Spacer(1, 3 * mm)]
    rest: list[Any] = []
    if block.employers:
        head = [_p(word, "tiny_th") for word in
                ("Employer", "Reply", "Period", "Job title", "Pay", "Education", "Address", "Identity")]
        rows = [
            [[_p(row.employer, "tiny"), *([_p("Present employer", "label")] if row.present else [])],
             _p(row.reply, "tiny"),
             [_p(row.period, "tiny"), *([_p(row.period_note, "label")] if row.period_note else [])],
             [_p(row.title, "tiny"), *([_p(row.title_note, "label")] if row.title_note else [])],
             *(_p(value, "tiny") for value in (row.pay, row.education, row.address, row.identity))]
            for row in block.employers
        ]
        table = Table([head, *rows], colWidths=list(_BGV_WIDTHS), repeatRows=1, splitByRow=1)
        table.setStyle(TableStyle([
            *_GRID, *_stripes(len(rows), 1),
            ("LEFTPADDING", (0, 0), (-1, -1), 1.3 * mm), ("RIGHTPADDING", (0, 0), (-1, -1), 1 * mm),
        ]))
        rest += [table, Spacer(1, 3 * mm)]
    rest += [*_remark(block.remark), _p(block.note, "muted")]
    return _section(first, rest)


def _conversation_notes(report: VHintReport) -> list[Any]:
    block = report.conversation_notes
    first = [_heading("Conversation notes", "How the conversation took place", block.note),
             *([Spacer(1, 3 * mm),
                _panel([_labelled([(fact.label, fact.value) for fact in block.facts], 4, INNER)])]
               if block.facts else [])]
    rest: list[Any] = [
        Spacer(1, 3 * mm), *_remark(block.remark),
        *([_p(block.conduct), Spacer(1, 2 * mm)] if block.conduct else []), _p(block.identity, "value"),
    ]
    if report.clarity:
        rest += [
            Spacer(1, 4 * mm),
            KeepTogether([
                _columns([[_p("Clarity of answers", "h2")],
                          [_Chips(report.clarity.proof, report.clarity.grade)]],
                         [WIDTH - 62 * mm, 62 * mm]),
                Spacer(1, 1.5 * mm), *_remark(report.clarity.remark)[:1],
            ]),
            *_remark(report.clarity.remark)[1:],
        ]
    return _section(first, rest)


# ── The full conversation ────────────────────────────────────────────────────


def _conversation(report: VHintReport) -> list[Any]:
    block = report.questions_answers
    first: list[Any] = [
        _heading("Questions and answers", "The full conversation", block.note), Spacer(1, 2 * mm),
    ]
    cards: list[Any] = []
    for item in block.items:
        said = (_paras(item.answer, "body")[:-1] if item.answer is not None
                else [_p(f"Private answer. Topic for discussion: {item.private_topic}.", "muted")])
        cards.append(_panel([
            _p(" \u00b7 ".join(part for part in (f"{item.ref}. {item.kind}", item.mode) if part), "tag"), Spacer(1, 0.6 * mm),
            *_paras(item.question, "value")[:-1], Spacer(1, 1 * mm), *said,
        ]))
    rest: list[Any] = []
    for number, card in enumerate(cards):
        if number == 0:
            first.append(card)
        else:
            rest += [Spacer(1, 2 * mm), KeepTogether([card])]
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
    """The whole report, in the screen's order, the full conversation last."""
    register()
    story = [
        *_summary(report), PageBreak(),
        *(piece for number, part in enumerate(report.parts, start=1) for piece in _part(number, part)),
        *_join_stay(report), *_expects(report), *_first_days(report), *_background(report),
        *_conversation_notes(report), PageBreak(), *_conversation(report),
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

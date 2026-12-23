"""Text for the report's PDF in any script the bundled fonts hold.

A name or an answer can arrive in another script. Latin text uses the embedded
Noto faces directly. The Indian and Arabic scripts need their letters shaped,
which the PDF library cannot do, so those words are set by Pillow (raqm, in the
deployed image) and placed as pictures of text. Chinese, Japanese and Korean use
the viewer's own standard faces. A character no font holds is named in square
brackets, never printed as an empty box.
"""
from __future__ import annotations

import base64
import io
import logging
import re
import textwrap
import unicodedata
from functools import lru_cache
from pathlib import Path
from xml.sax.saxutils import escape

from PIL import Image, ImageDraw, ImageFont, features
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.cidfonts import UnicodeCIDFont
from reportlab.pdfbase.ttfonts import TTFont

logger = logging.getLogger(__name__)

_FONTS = Path(__file__).resolve().parents[2] / "assets" / "fonts"
SANS, BOLD, MONO = "NotoSans-Regular", "NotoSans-Bold", "NotoSansMono-Regular"
_SYMBOLS = "NotoSansSymbols2-Regular"

#: (first, last, font) of every script whose letters join or reorder.
_SHAPED = (
    (0x0600, 0x06FF, "NotoSansArabic-Regular"),
    (0x0750, 0x077F, "NotoSansArabic-Regular"),
    (0x0900, 0x097F, "NotoSansDevanagari-Regular"),
    (0x0980, 0x09FF, "NotoSansBengali-Regular"),
    (0x0A00, 0x0A7F, "NotoSansGurmukhi-Regular"),
    (0x0A80, 0x0AFF, "NotoSansGujarati-Regular"),
    (0x0B00, 0x0B7F, "NotoSansOriya-Regular"),
    (0x0B80, 0x0BFF, "NotoSansTamil-Regular"),
    (0x0C00, 0x0C7F, "NotoSansTelugu-Regular"),
    (0x0C80, 0x0CFF, "NotoSansKannada-Regular"),
    (0x0D00, 0x0D7F, "NotoSansMalayalam-Regular"),
    (0xFB50, 0xFDFF, "NotoSansArabic-Regular"),
    (0xFE70, 0xFEFC, "NotoSansArabic-Regular"),
)
_EAST_ASIAN = (
    (0x3040, 0x30FF, "HeiseiKakuGo-W5"),
    (0x3000, 0x9FFF, "STSong-Light"),
    (0xF900, 0xFAFF, "STSong-Light"),
    (0xFF00, 0xFFEF, "STSong-Light"),
)
#: Marks with no shape of their own: joiners, direction marks, picture selectors.
_INVISIBLE = re.compile("[\u200b-\u200f\u202a-\u202e\u2060-\u2069\ufe00-\ufe0f\ufeff]")
#: Characters a PDF text string cannot hold at all.
_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f\ud800-\udfff\ufffe\uffff]")
#: The picture is drawn this many times larger than it is placed.
_SCALE = 6


def _font(name: str) -> str:
    if name not in pdfmetrics.getRegisteredFontNames():
        path = _FONTS / f"{name}.ttf"
        pdfmetrics.registerFont(TTFont(name, str(path)) if path.exists() else UnicodeCIDFont(name))
    return name


def register() -> None:
    for name in (SANS, BOLD, MONO):
        _font(name)


def _holds(name: str, code: int) -> bool:
    return code in pdfmetrics.getFont(_font(name)).face.charToGlyph


def _in(table: tuple[tuple[int, int, str], ...], code: int) -> str | None:
    return next((font for first, last, font in table if first <= code <= last), None)


@lru_cache(maxsize=4096)
def _kind(character: str, base: str) -> tuple[str, str]:
    """(how to set this character, with which font)."""
    code = ord(character)
    if (font := _in(_SHAPED, code)) is not None:
        return "shaped", font
    if _holds(base, code):
        return "plain", base
    for font in (SANS, _SYMBOLS):
        if _holds(font, code):
            return "plain", font
    if (font := _in(_EAST_ASIAN, code)) is not None:
        return "plain", font
    return "named", ""


@lru_cache(maxsize=2048)
def _picture(word: str, font: str, size: float, color: str) -> tuple[str, float, float, float]:
    """(data address, width, height, drop below the line) of one shaped word."""
    face = ImageFont.truetype(
        str(_FONTS / f"{font}.ttf"), round(size * _SCALE), layout_engine=ImageFont.Layout.RAQM
    )
    left, top, right, bottom = face.getbbox(word, anchor="ls")
    width, height = max(right - left, 1), max(bottom - top, 1)
    image = Image.new("RGBA", (width, height), (255, 255, 255, 0))
    ImageDraw.Draw(image).text((-left, -top), word, font=face, fill=color, anchor="ls")
    held = io.BytesIO()
    image.save(held, "PNG")
    return (
        "data:image/png;base64," + base64.b64encode(held.getvalue()).decode(),
        width / _SCALE, height / _SCALE, bottom / _SCALE,
    )


@lru_cache(maxsize=1)
def _can_shape() -> bool:
    able = bool(features.check("raqm"))
    if not able:
        logger.warning("vhint_pdf.shaping_unavailable: Pillow has no raqm, letters are set unjoined")
    return able


def _shaped(run: str, font: str, size: float, color: str) -> str:
    # shortcut: words of a right-to-left run are reversed as one line; a run long
    # enough to wrap reads its lines bottom up. Use a bidi layout if one is ever needed.
    words = run.split(" ")
    if font == "NotoSansArabic-Regular":
        words.reverse()
    if not _can_shape():
        return f'<font name="{_font(font)}">{escape(" ".join(words))}</font>'
    out = []
    for word in words:
        if word:
            source, width, height, drop = _picture(word, font, size, color)
            out.append(
                f'<img src="{source}" width="{width:.2f}" height="{height:.2f}" '
                f'valign="{-drop:.2f}"/>'
            )
        else:
            out.append("")
    return " ".join(out)


_UNSHOWN = "[text in a script this file cannot show]"


def _named(run: str) -> str:
    if any(unicodedata.category(character)[0] == "L" for character in run):
        return _UNSHOWN
    return "".join(f"[{unicodedata.name(c, 'symbol').lower()}]" for c in dict.fromkeys(run))


def markup(value: str, style: ParagraphStyle, *, pictures: bool = True) -> str:
    """`value` as paragraph markup: every character in a font that holds it.
    `pictures=False` is for preformatted text, which can hold no picture."""
    register()
    text = _CONTROL.sub("", unicodedata.normalize("NFC", value))
    base = style.fontName
    if text.isascii():
        return escape(text).replace("\n", "<br/>")
    size, color = style.fontSize, f"#{style.textColor.hexval()[2:]}"
    out: list[str] = []
    run, held = "", ("plain", base)

    def close() -> None:
        kind, font = held
        if not run:
            return
        if kind == "shaped" and pictures:
            body = run.rstrip(" ")
            out.append(_shaped(body, font, size, color) + run[len(body):])
            return
        clean = _INVISIBLE.sub("", run)
        if kind == "named":
            out.append(escape(_named(clean)) if clean else "")
        elif font == base:
            out.append(escape(clean))
        else:
            out.append(f'<font name="{_font(font)}">{escape(clean)}</font>')

    for character in text:
        if character == "\n":
            close()
            out.append("<br/>")
            run, held = "", ("plain", base)
            continue
        if held[0] == "shaped" and (character in " \u0964\u0965" or _INVISIBLE.match(character)):
            run += character
            continue
        if _INVISIBLE.match(character):
            continue
        kind = _kind(character, base)
        if kind != held:
            close()
            run, held = "", kind
        run += character
    close()
    # One note for a run of words, not one for each word.
    return re.sub(rf"{re.escape(_UNSHOWN)}(?: {re.escape(_UNSHOWN)})+", _UNSHOWN, "".join(out))


def plain_lines(text: str, columns: int) -> list[str]:
    """Code, one string per drawn line: kept as typed. A line wider than the
    page goes on below, indented past its own start."""
    lines: list[str] = []
    for line in _CONTROL.sub("", text).expandtabs(4).rstrip().split("\n"):
        indent = min(len(line) - len(line.lstrip()), columns // 2)
        lines += textwrap.wrap(
            line.rstrip(), columns, drop_whitespace=False, replace_whitespace=False,
            break_on_hyphens=False, subsequent_indent=" " * (indent + 4),
        ) or [""]
    return lines

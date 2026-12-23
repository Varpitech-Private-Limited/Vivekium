"""The one screen for text a candidate wrote, before a paper's writer reads it.

A resume and a project are files a candidate controls. What reads like an
instruction is dropped, piece by piece, and the rest is kept. Matching runs on
a plain form of the text, because a word split by a character nobody can see is
the same word to a model. The pieces are also read as one text, in the order
the writer will read them, because an instruction can be spread over lines,
fields or sources.

This is a filter, and a filter misses. What holds when it does: the bank and
every conceptual question are written without any of this text, counts, points
and levels come from the blueprint, `verify` refuses a situation that talks
about the test, and the second reader never sees where a question came from.

shortcut: letters of another alphabet that look Latin are not folded, add a
confusables table if one is ever found in a real resume.
"""
from __future__ import annotations

import re
import unicodedata
from typing import Sequence

from app.services import conversation_guardrails
from app.services.projects import invisible_text

#: Every pass drops at least one piece. A text still not clean after this many
#: is dropped whole.
MAX_PASSES = 25

#: Default-ignorable characters outside category Cf: fillers, variation
#: selectors and the reserved ranges.
_IGNORABLE = frozenset({
    0x115F, 0x1160, 0x3164, 0xFFA0, 0x2065, *range(0x180B, 0x1810), *range(0xFE00, 0xFE10),
    *range(0xFFF0, 0xFFF9), *range(0xE0000, 0xE1000),
})
_PIECE_END = re.compile(r"(?<=[.!?])\s+|\n+")

#: Text about THIS test rather than about work: which option is right, how hard
#: it is, what to reveal. The shared guard looks for instructions to an
#: interviewer; a writer can be steered without one. Over matching costs a line
#: of familiar background, so it errs that way.
_ABOUT_THE_TEST = re.compile(
    r"\b(?:correct|right|best|strongest)\s+(?:answer|option|choice)s?\b|\banswer\s*key\b|\boption\s+[a-f1-6]\b"
    r"|\b(?:answers?|options?|choices?)\b[^.!?\n]{0,40}\b(?:reveal|include|must|should|always|first|last)"
    r"|\b(?:reveal|include|leak|show|tell|give|hint)\w*\b[^.!?\n]{0,40}\banswers?\b"
    r"|\b(?:questions?|test|exam|quiz|assessment)\b[^.!?\n]{0,40}\b(?:easy|easier|simple|simpler|trivial|harder)\b"
    r"|\b(?:easy|easier|simple|simpler|trivial|harder)\b[^.!?\n]{0,40}\b(?:questions?|test|exam|quiz|assessment)\b"
    r"|\b(?:set|change|lower|reduce|raise|make|keep)\b[^.!?\n]{0,40}\bdifficulty\b",
    re.IGNORECASE,
)


def visible(text: str) -> str:
    """The text without a character a reader cannot see, whatever is beside it."""
    return "".join(
        char for char in text
        if char in "\n\t" or not (
            unicodedata.category(char) in ("Cf", "Cc") or ord(char) in _IGNORABLE or invisible_text.is_invisible(char)
        )
    )


def plain(text: str) -> str:
    """What is matched: visible, compatibility forms and accents folded away."""
    folded = unicodedata.normalize("NFKD", visible(text))
    return "".join(char for char in folded if unicodedata.category(char) != "Mn")


def pieces(text: str) -> list[str]:
    """The sentences and lines of a text, each kept or dropped whole."""
    return [piece.strip() for piece in _PIECE_END.split(visible(text)) if piece.strip()]


def steering(texts: Sequence[str]) -> set[int]:
    """Which of these pieces to drop so that what is left, read in order as one
    text, holds nothing that reads like an instruction."""
    flat = [" ".join(plain(text).split()) for text in texts]
    dropped = {n for n, text in enumerate(flat) if _spans(text)}
    for _ in range(MAX_PASSES):
        joined, owners = "", []
        for n, text in enumerate(flat):
            if text and n not in dropped:
                owners.append((len(joined), len(joined) + len(text), n))
                joined += text + " "
        hit = {n for start, end in _spans(joined) for first, last, n in owners if start < last and end > first}
        if not hit:
            return dropped
        dropped |= hit
    return set(range(len(texts)))


def _spans(text: str) -> list[tuple[int, int]]:
    return [*conversation_guardrails.violation_spans(text), *(m.span() for m in _ABOUT_THE_TEST.finditer(text))]

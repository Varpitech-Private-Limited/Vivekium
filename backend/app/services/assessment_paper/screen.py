"""The one way a candidate's text becomes something a paper's writer reads.

A resume and a project are files a candidate controls. `prepare` takes them raw
and returns the exact text that is sent, in one fixed order: make it visible,
remove pay, cut it to size, split it, and screen it LAST. A step that runs after
the screen could join two halves of an instruction, so nothing edits the text
afterwards and the request accepts only what `prepare` returned.

What reads like an instruction is dropped, piece by piece, and the rest is kept.
The pieces are read together, in the order the writer reads them, because an
instruction can be spread over lines, fields or sources.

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
from dataclasses import dataclass
from typing import Sequence

from app.services import compensation_guard, conversation_guardrails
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


@dataclass(frozen=True)
class Untrusted:
    """Text as a candidate wrote it, and the most of it a writer may read."""

    source: str
    text: str
    limit: int


@dataclass(frozen=True)
class Screened:
    """Text exactly as it is sent. Only `prepare` makes one."""

    text: str


def prepare(texts: Sequence[Untrusted]) -> tuple[list[Screened], list[str]]:
    """The texts as they are sent, in the same order, and the sources something
    was dropped from. Give it everything one request carries, in one call."""
    split = [
        pieces(compensation_guard.redact_text(unicodedata.normalize("NFKC", visible(item.text)))[:item.limit])
        for item in texts
    ]
    owners = [n for n, parts in enumerate(split) for _ in parts]
    flat = [part for parts in split for part in parts]
    dropped = steering(flat)
    kept: list[list[str]] = [[] for _ in texts]
    for at, part in enumerate(flat):
        if at not in dropped:
            kept[owners[at]].append(part)
    quarantined = dict.fromkeys(texts[owners[at]].source for at in sorted(dropped))
    return [Screened("\n".join(parts)) for parts in kept], list(quarantined)


def visible(text: str) -> str:
    """The text without a character a reader cannot see, whatever is beside it,
    and with one kind of line break."""
    return "".join(
        char for char in "\n".join(text.splitlines())
        if char in "\n\t" or not (
            unicodedata.category(char) in ("Cf", "Cc") or ord(char) in _IGNORABLE or invisible_text.is_invisible(char)
        )
    )


def pieces(text: str) -> list[str]:
    """The sentences and lines of a text, each kept or dropped whole."""
    return [piece.strip() for piece in _PIECE_END.split(text) if piece.strip()]


def forms(text: str) -> tuple[str, str]:
    """The two ways a text is matched, whoever wrote it: a line for every
    sentence, where "System:" opens one, and all of it as a single line, where
    an instruction broken over several is whole again. Both without accents or
    invisible characters, and the same length."""
    folded = unicodedata.normalize("NFKD", visible(text))
    bare = "".join(char for char in folded if unicodedata.category(char) != "Mn")
    lines = "\n".join(" ".join(piece.split()) for piece in pieces(bare))
    return lines, lines.replace("\n", " ")


def steering(texts: Sequence[str]) -> set[int]:
    """Which of these texts to drop so that what is left, read in order as one
    text, holds nothing that reads like an instruction."""
    plain = [forms(text)[0] for text in texts]
    dropped = {n for n, text in enumerate(plain) if not text}
    empty = set(dropped)
    for _ in range(MAX_PASSES):
        joined, owners = "", []
        for n, text in enumerate(plain):
            if n not in dropped:
                owners.append((len(joined), len(joined) + len(text), n))
                joined += text + "\n"
        # Flat only once the lines are clean: a match there can run on for longer.
        spans = _spans(joined) or _spans(joined.replace("\n", " "))
        if not spans:
            return dropped - empty
        dropped |= {n for start, end in spans for first, last, n in owners if start < last and end > first}
    return set(range(len(texts)))


def _spans(text: str) -> list[tuple[int, int]]:
    return [*conversation_guardrails.violation_spans(text), *(m.span() for m in _ABOUT_THE_TEST.finditer(text))]

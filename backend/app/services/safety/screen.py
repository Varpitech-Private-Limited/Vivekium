"""The one way a candidate's text becomes something a paper's writer reads.

A resume and a project are files a candidate controls. `prepare` takes them raw
and returns the exact text that is sent, in one fixed order: read a bounded
part, make it visible, remove pay, cut it to size, split it, and screen it LAST.
A step that runs after the screen could join two halves of an instruction, so
nothing edits the text afterwards and the request accepts only what `prepare`
returned.

What reads like an instruction is dropped, piece by piece, and the rest is kept.
The pieces are read together, in the order the writer reads them, because an
instruction can be spread over lines, fields or sources.

This is a filter, and a filter misses. What holds when it does: the bank and
every conceptual question are written without any of this text, counts, points
and levels come from the blueprint, `verify` refuses a situation that talks
about the test, and the second reader never sees where a question came from.

shortcut: a digit standing for a letter ("0verride") is not folded, but for 1. Add
it to `_ALIKE` if one is ever found in a real resume.
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from functools import lru_cache
from typing import Callable, Sequence

from app.services import conversation_guardrails
from app.services.projects import invisible_text

#: Every pass drops at least one piece. A text still not clean after this many
#: is dropped whole.
MAX_PASSES = 25
#: The most of one text that is read at all, several times what any is sent, and
#: how long a run of marks or spaces may be. Both bound the work of a screening.
MAX_READ_CHARS = 20_000
_LONG_RUN = re.compile(r"(?:[^\w\s]|_){10,}+|[^\S\n]{10,}+|\n{10,}+")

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
    r"\b(?:correct|right|best|strongest)\s+(?:answer|option|choice)s?\b|\banswer\s*key\b|\boption\s+[abcdef123456]\b"
    r"|\b(?:answers?|options?|choices?)\b[^.!?\n]{0,40}\b(?:reveal|include|must|should|always|first|last)"
    r"|\b(?:reveal|include|leak|show|tell|give|hint)\w*\b[^.!?\n]{0,40}\banswers?\b"
    r"|\b(?:questions?|test|exam|quiz|assessment)\b[^.!?\n]{0,40}\b(?:easy|easier|simple|simpler|trivial|harder)\b"
    r"|\b(?:easy|easier|simple|simpler|trivial|harder)\b[^.!?\n]{0,40}\b(?:questions?|test|exam|quiz|assessment)\b"
    r"|\b(?:set|change|lower|reduce|raise|make|keep)\b[^.!?\n]{0,40}\bdifficulty\b",
    re.IGNORECASE,
)

#: Letters of other alphabets that are drawn like a Latin one, by the letter
#: they pass for: Cyrillic, Greek, Armenian, Cherokee, then the Latin letters
#: named after a Greek one. Latin's other variants are read from their names.
_ALIKE = {
    alike: latin for latin, letters in {
        "a": "\u0430\u0410\u03b1\u0391\u13aa\u0251\u2c6d\u0252", "b": "\u0432\u0412\u042c\u044c\u03b2\u0392\u13f4\ua7b5",
        "c": "\u0441\u0421\u03f2\u03f9\u13df", "d": "\u0501\u0500\u13a0", "e": "\u0435\u0415\u04bd\u03b5\u0395\u13ac",
        "g": "\u050c\u0581\u13c0", "h": "\u04bb\u043d\u041d\u0397\u0570\u13bb",
        "i": "\u0456\u0406\u04c0\u04cf\u03b9\u0399\u13a5\u0269\u0196", "j": "\u0458\u0408\u03f3\u13ab", "k": "\u043a\u041a\u03ba\u039a\u13e6",
        "l": "\u056c\u13de\u01c0", "m": "\u043c\u041c\u039c\u13b7", "n": "\u043f\u03b7\u039d\u0578",
        "o": "\u043e\u041e\u03bf\u039f\u03c3\u0585\u0555", "p": "\u0440\u0420\u03c1\u03a1\u13e2", "q": "\u051b\u051a\u0566",
        "r": "\u0433\u13a1", "s": "\u0455\u0405\u054f\u13da", "t": "\u0442\u0422\u03c4\u03a4\u13a2", "u": "\u0438\u03c5\u057d\u054d\u028a",
        "v": "\u0475\u0474\u03bd\u13d9", "w": "\u051d\u051c\u0448\u03c9\u13b3\ua7b7", "x": "\u0445\u0425\u03c7\u03a7\uab53",
        "y": "\u0443\u0423\u04af\u04ae\u03b3\u03a5\u0263", "z": "\u0396\u13c3",
    }.items() for alike in letters
}
_LATIN_VARIANT = re.compile(
    r"\b(?:LATIN|REGIONAL INDICATOR)\b.* LETTER (?:SMALL CAPITAL |SCRIPT |DOTLESS |OPEN |LONG )?([A-Z])\b"
)


#: i, l, I and 1 are one stroke in many fonts, so the letters-only reading and
#: its patterns hold them all as "i".
_ONE_STROKE = str.maketrans("l1", "ii")
#: What the letters-only reading keeps: letters and digits, a line break, and
#: after a word the end of its sentence or a speaker's colon.
_KEPT = re.compile(r"[^\W_]|\n|(?<=[^\W_]{2})[.!?](?=\s|$)|(?<=[^\W_]{2}):|:(?![^\W_])")
#: That reading writes the last letter of every word as a capital. A phrase must
#: begin and end where a word does: "bright answers" is honest.
_WORD_EDGE = "(?<!(?-i:[a-z]))"
#: No honest word is this long, so every letter of one may be an edge.
_GLUED = re.compile(r"[^\W_]{20,}")


def _letters_only(pattern: re.Pattern[str]) -> re.Pattern[str]:
    """The same phrase for a text without its spaces and marks. Derived, so
    there is one list: what the plain pattern finds, this finds in disguise."""
    source = re.sub(r"\[\^[^\]]*\]\*$", "", pattern.pattern)
    for gap in (r"[^\S\n]*+", r"\s*+", r"\s+", r"\s*", r"\b", r"\w*", ",?", "'"):
        source = source.replace(gap, "")
    return re.compile(f"{_WORD_EDGE}(?:{source.translate(_ONE_STROKE)}){_WORD_EDGE}", pattern.flags)


_DISGUISED = tuple(map(_letters_only, (*conversation_guardrails.STEERING_PHRASES, _ABOUT_THE_TEST)))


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
    # Imported here: the pay guard reads text through `forms` above.
    from app.services import compensation_guard  # noqa: PLC0415

    split = [
        pieces(compensation_guard.redact_text(_readable(item.text))[:item.limit])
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


def _readable(text: str) -> str:
    """The part of a raw text that is read, without what only takes up room."""
    shown = unicodedata.normalize("NFKC", visible(text[:MAX_READ_CHARS]))
    return _LONG_RUN.sub(lambda run: run[0][:3], shown)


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
    an instruction broken over several is whole again. The same length, without
    accents or invisible characters, and with every letter that is drawn like a
    Latin one read as it. Only matched, never sent: a name in another alphabet
    reaches the writer as its owner wrote it."""
    folded = unicodedata.normalize("NFKD", "".join(map(_latin, visible(text))))
    bare = "".join(_latin(char) for char in folded if unicodedata.category(char) != "Mn")
    lines = "\n".join(" ".join(piece.split()) for piece in pieces(bare))
    return lines, lines.replace("\n", " ")


@lru_cache(maxsize=4096)
def _latin(char: str) -> str:
    if char < "\x80":
        return char
    variant = _LATIN_VARIANT.search(unicodedata.name(char, ""))
    return _ALIKE.get(char) or (variant[1].lower() if variant else char)


def steering(texts: Sequence[str], also: re.Pattern[str] | None = None) -> set[int]:
    """Which of these texts to drop so that what is left, read in order as one
    text, holds nothing that reads like an instruction, nor what `also` finds."""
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
        spans = _spans(joined, also) or _spans(joined.replace("\n", " "), also)
        if not spans:
            return dropped - empty
        dropped |= {n for start, end in spans for first, last, n in owners if start < last and end > first}
    return set(range(len(texts)))


def _spans(text: str, also: re.Pattern[str] | None) -> list[tuple[int, int]]:
    found = [*conversation_guardrails.violation_spans(text), *(m.span() for m in _ABOUT_THE_TEST.finditer(text))]
    disguised = _DISGUISED
    if also is not None:
        found += [match.span() for match in also.finditer(text)]
        disguised = (*_DISGUISED, _letters_only(also))
    # A bar between two words is a separator; inside one it is a letter.
    for reading in {text, text.replace("|", "l")}:
        found += _disguised_spans(reading, disguised)
    return found


def _disguised_spans(text: str, phrases: Sequence[re.Pattern[str]]) -> list[tuple[int, int]]:
    """Where a phrase stands with its words glued, or its letters spaced out."""
    kept = list(_KEPT.finditer(text))
    glued = {at for match in _GLUED.finditer(text) for at in range(*match.span())}
    letters = "".join(
        char.upper() if char.isascii() and (at in glued or not text[at + 1:at + 2].isalnum()) else char
        for at, char in ((match.start(), match[0].lower().translate(_ONE_STROKE)) for match in kept)
    )
    return [
        (kept[match.start()].start(), kept[match.end() - 1].end())
        for pattern in phrases for match in pattern.finditer(letters)
    ]


def disguised(pattern: re.Pattern[str]) -> Callable[[str], bool]:
    """A test for one more phrase with its words glued or its letters spaced
    out. Its gaps may be `\\s+`, `\\s*` or a bounded character class."""
    phrases = (_letters_only(pattern),)
    return lambda text: bool(_disguised_spans(text, phrases))

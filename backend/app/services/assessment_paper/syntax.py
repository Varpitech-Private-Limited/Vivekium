"""Whether a coding answer parses in its language. It is read and never run.

`LANGUAGES` is what a question offers on the screen, what the writer is told and
what is checked: the parsers of `syntax_child`, and no other list.

The candidate wrote the text, so a child process parses it: one that takes too
long is killed, and one that nests until a parser gives up harms nothing else.
The child gets no credential and no setting of this service. A text no parser
could finish is `None`, which says nothing about the answer.
"""
# shortcut: kept only to drain reviews owed by completed papers; remove once none is owed (REVIEW_MAX_WAIT 48h after release)
from __future__ import annotations

import json
import logging
import re
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

from app.services.assessment_formats.types import MAX_CODE_CHARS
from app.services.assessment_paper.syntax_child import PARSERS
from app.services.projects.reading import child_environment

logger = logging.getLogger(__name__)

LANGUAGES: tuple[str, ...] = tuple(PARSERS)
LANGUAGES_IN_WORDS = ", ".join(name for name, _, _ in PARSERS.values())

#: For the whole child, its start included. An honest answer takes a fraction.
PARSE_SECONDS = 8.0
#: Lines are named in words, and no further than this.
_LINE_WORDS = (
    "zero", "one", "two", "three", "four", "five", "six", "seven", "eight",
    "nine", "ten", "eleven", "twelve", "thirteen", "fourteen", "fifteen",
    "sixteen", "seventeen", "eighteen", "nineteen", "twenty", "twenty-one",
    "twenty-two", "twenty-three", "twenty-four", "twenty-five", "twenty-six",
    "twenty-seven", "twenty-eight", "twenty-nine", "thirty",
)


@dataclass(frozen=True)
class Syntax:
    #: None when no parser could finish reading it.
    parses: bool | None
    #: The same for the reviewer, with where the first fault is.
    fact: str
    #: The code without its comments and the strings that are no part of a
    #: statement, line for line. None when no parser finished.
    bare: str | None = field(default=None, repr=False, compare=False)
    #: Whether every comment was found for certain, and so is empty in `bare`.
    located: bool = field(default=False, compare=False)


NOT_ESTABLISHED = Syntax(None, "not established")


def check(language: str, code: str) -> Syntax:
    """One answer, in at most `PARSE_SECONDS`. ValueError for a language that is
    not offered."""
    if language not in PARSERS:
        raise ValueError(f"no parser for {language!r}")
    if len(code) > MAX_CODE_CHARS:
        raise ValueError("the code is longer than an answer may be")
    source = code.replace("\r\n", "\n").replace("\r", "\n").encode("utf-8", "replace")
    try:
        child = subprocess.run(
            [sys.executable, "-m", "app.services.assessment_paper.syntax_child", language],
            input=source, capture_output=True, timeout=PARSE_SECONDS,
            env=child_environment(), cwd=Path(__file__).resolve().parents[3], check=False,
        )
    except subprocess.TimeoutExpired:
        logger.warning("paper_syntax.too_slow language=%s chars=%d", language, len(code))
        return NOT_ESTABLISHED
    if child.returncode != 0:
        # The kind of error and not its message, which could quote the answer.
        kind = (child.stderr.decode("utf-8", "replace").strip().splitlines() or ["died"])[-1].split(":")[0]
        logger.error("paper_syntax.child_failed language=%s code=%d error=%s", language, child.returncode, kind)
        return NOT_ESTABLISHED
    found = json.loads(child.stdout)
    if found is None:
        logger.warning("paper_syntax.not_finished language=%s chars=%d", language, len(code))
        return NOT_ESTABLISHED
    fault, asides, located = found
    bare = _without(source, asides)
    if fault is None:
        return Syntax(True, "it parses", bare, located)
    line, missing = fault
    where = f"near line {_LINE_WORDS[line]}" if line < len(_LINE_WORDS) else f"after line {_LINE_WORDS[-1]}"
    what = f"a '{missing}' is missing {where}" if missing else f"the part that begins {where} cannot be read"
    return Syntax(False, f"it does not parse: {what}", bare, located)


#: How a comment, a directive or a string opens, and what closes it.
_OPENS = re.compile(rb"//|/\*|#[^\S\n]*(?:region|endregion|error|warning)\b|#|[A-Za-z@$]{0,2}(\"\"\"|\'\'\'|[\"'`])")


def _without(source: bytes, asides: list[list[int]]) -> str:
    """The source with the text of these places emptied. What opens and closes
    them stays, and so does every line."""
    kept, at = [], 0
    for start, end in sorted(asides):
        if start >= at:
            opened = _OPENS.match(source, start, end)
            mark = opened[0] if opened else b" "
            closed = b"*/" if mark == b"/*" else (opened and opened[1]) or b""
            kept += [source[at:start], mark, b"\n" * source.count(b"\n", start, end), closed]
            at = end
    return b"".join([*kept, source[at:]]).decode("utf-8", "replace")

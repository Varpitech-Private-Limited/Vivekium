"""The checks a short writing task runs on what the model wrote (Luna harness).

WHY A HARNESS
-------------
`jd_generation` and `email_composition` run on the Luna tier (approved
2026-12-26) only because the model's part is small and checked in code. The
caller fixes the layout and fills every fact slot itself; the model writes the
prose slots under a strict JSON schema; and these checks run on each slot
before anything is used. A failed check is fed back once through `agent_loop`
(one corrective retry); a second failure ends at the caller's template, and
the caller says so (`generated_by_ai = False`).

Two kinds of check, both deterministic:

  style  no em dash or en dash, no house banned phrase
         (`generation_sufficiency.meta_commentary_defects`), a length window,
         and no Markdown heading (a heading inside a slot would split the
         document the caller assembles).
  facts  every number the model wrote appears in the facts it was given, and
         no contact detail (an email address or a web address) appears at all:
         neither was supplied, so either would be invented. The caller adds
         its own required-fact checks, because which facts are required is
         the caller's knowledge.

shortcut: a NAME the model invents (a manager, a team) is not caught here,
because telling an invented proper noun from ordinary capitalised English
needs more than a pattern. The prompts forbid it and the callers fill every
name slot in code; upgrade if a live sample shows an invented name.
"""
from __future__ import annotations

import re
from typing import Iterable

from app.services.agent_loop import Defect
from app.services import generation_sufficiency

#: Em dash, en dash and horizontal bar, built from code points so a repository
#: sweep for the character cannot rewrite the class that exists to find it.
DASHES: tuple[str, ...] = (chr(8212), chr(8211), chr(8213))

_NUMBER_RE = re.compile(r"\d+")
_CONTACT_RE = re.compile(r"@|https?://|www\.", re.IGNORECASE)


def style_defects(
    text: str, *, location: str, min_chars: int = 0, max_chars: int
) -> list[Defect]:
    """Every style problem in one slot, each phrased as the fix."""
    value = text or ""
    defects: list[Defect] = []
    if any(dash in value for dash in DASHES):
        defects.append(Defect(
            "style", location, f"{location}: remove every em dash and en dash; use a comma or a colon."
        ))
    if len(value.strip()) < min_chars:
        defects.append(Defect(
            "length", location, f"{location}: write at least {min_chars} characters."
        ))
    if len(value) > max_chars:
        defects.append(Defect(
            "length", location, f"{location}: keep it under {max_chars} characters."
        ))
    if any(line.lstrip().startswith("#") for line in value.splitlines()):
        defects.append(Defect(
            "style", location, f"{location}: plain text only, no Markdown heading."
        ))
    defects.extend(generation_sufficiency.meta_commentary_defects(value, location=location))
    return defects


def numbers_in(values: Iterable[str]) -> set[str]:
    """Every digit run in the given values: the numbers a draft may repeat."""
    found: set[str] = set()
    for value in values:
        found.update(_NUMBER_RE.findall(str(value or "")))
    return found


def fact_defects(text: str, *, location: str, allowed_numbers: set[str]) -> list[Defect]:
    """Numbers and contact details the facts did not supply."""
    value = text or ""
    defects: list[Defect] = []
    invented = set(_NUMBER_RE.findall(value)) - allowed_numbers
    if invented:
        # The numbers are the model's own output, never a candidate's text.
        defects.append(Defect(
            "grounding", location,
            f"{location}: remove {', '.join(sorted(invented))}; write no number "
            "the facts do not contain.",
        ))
    if _CONTACT_RE.search(value):
        defects.append(Defect(
            "grounding", location,
            f"{location}: remove the email or web address; none was supplied.",
        ))
    return defects

"""V-HINT grades and how they combine, in code (Final Build Document section 7).

Pure: no database, no model. Every value is one of five words; nothing here is
a number that leaves the module (a grade's position in `GRADES` is used only to
order and compare).

THE RULES
---------
* Any group: order its grades. Odd count, the middle one; even count, the lower
  of the two middle ones. "Not enough information" is not a grade and is left
  out.
* Must-haves: the same, but never more than one grade above the weakest.
* Job requirements: the must-haves' grade.
* Performance outcomes: the grades of the five agreed results.
* Overall: the four parts by the same rule, never above Job requirements.
* Missing information: one must-have ungraded caps Job requirements at High
  (and the first page names it); two or more make it "Not enough information".
  Any other part with more than half of it ungraded reads "Not enough
  information", and so does Overall with two or more parts ungraded.
* Join and Stay, clarity, background verification and conversation notes are
  not arguments of `overall`, so they cannot change it.

WHEN A GRADE MAY STAND
----------------------
`permitted` is the floor of honesty for one sub-parameter: never asked is "Not
enough information" with the reason "Not asked", never Low; Low stands only
where the item was asked AND followed up specifically.
"""
from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

VERY_HIGH = "Very High"
HIGH = "High"
MEDIUM = "Medium"
LOW = "Low"
NOT_ENOUGH = "Not enough information"
#: Best first. Never shown as positions.
GRADES: tuple[str, ...] = (VERY_HIGH, HIGH, MEDIUM, LOW)
ALL_GRADES: tuple[str, ...] = (*GRADES, NOT_ENOUGH)

SHOWN = "Shown"
ONLY_STATED = "Only stated"
NOT_SHOWN = "Not shown"
PROOFS: tuple[str, ...] = (SHOWN, ONLY_STATED, NOT_SHOWN)

REACHED = "Reached"
NOT_REACHED = "Not reached"
NOT_CLEAR = "Not clear"
REACHED_WORDS: tuple[str, ...] = (REACHED, NOT_REACHED, NOT_CLEAR)

#: The reasons a sub-parameter reads "Not enough information".
NOT_ASKED = "Not asked"
NO_FOLLOW_UP = "Asked, without a specific follow-up"
SYSTEM_PROBLEM = "A system problem stopped this from being graded"
HELD = "The answer was held for text that tried to direct the AI, so it was not graded"

#: Section 7: what each grade means. The first page prints this table.
MEANINGS: tuple[tuple[str, str], ...] = (
    (VERY_HIGH, "Has done this alone, at this size, with a clear result."),
    (HIGH, "Has done this with a clear result, with some support or at a smaller size."),
    (MEDIUM, "Has done part of it, or gave a sound plan without having done it."),
    (LOW, "Asked clearly, with specific follow-ups, and still little or no proof."),
    (NOT_ENOUGH, "Not asked, no specific follow-up, or a system problem. This is not a "
                 "negative finding."),
)


def proof_middle(proofs: Sequence[str | None]) -> str | None:
    """The middle proof level of a group, by the same rule as grades."""
    known = sorted((p for p in proofs if p in PROOFS), key=PROOFS.index)
    return known[len(known) // 2] if known else None


def _rank(grade: str) -> int:
    return GRADES.index(grade)


def graded(grades: Sequence[str]) -> list[str]:
    return [grade for grade in grades if grade in GRADES]


def middle(grades: Sequence[str]) -> str:
    """The middle grade; with an even count the lower of the two middle ones."""
    known = sorted(graded(grades), key=_rank)
    if not known:
        return NOT_ENOUGH
    # Best first, so the lower of two middles is the later one.
    return known[len(known) // 2]


def at_most(grade: str, ceiling: str) -> str:
    """`grade`, lowered to `ceiling` when it is above it."""
    if grade == NOT_ENOUGH or ceiling == NOT_ENOUGH:
        return grade
    return grade if _rank(grade) >= _rank(ceiling) else ceiling


def lower(a: str, b: str) -> str:
    """The lower of two grades; unknown when either is."""
    if NOT_ENOUGH in (a, b):
        return NOT_ENOUGH
    return a if _rank(a) >= _rank(b) else b


def must_haves(grades: Sequence[str]) -> str:
    """The middle grade, never more than one above the weakest must-have."""
    known = graded(grades)
    if not known:
        return NOT_ENOUGH
    weakest = max(known, key=_rank)
    ceiling = GRADES[max(_rank(weakest) - 1, 0)]
    return at_most(middle(known), ceiling)


def part(grades: Sequence[str]) -> str:
    """A part other than Job requirements: unknown when more than half of it
    has no grade."""
    if not grades or len(graded(grades)) * 2 < len(grades):
        return NOT_ENOUGH
    return middle(grades)


@dataclass(frozen=True)
class Requirements:
    grade: str
    #: The must-haves without a grade; the first page names them.
    missing: tuple[str, ...]


def job_requirements(must: Sequence[tuple[str, str]], others: Sequence[str]) -> Requirements:
    """`must` is (name, grade) for every must-have; `others` the remaining
    grades of the part, used only when the job names no must-have."""
    if not must:
        return Requirements(part(others), ())
    missing = tuple(name for name, grade in must if grade not in GRADES)
    if len(missing) >= 2:
        return Requirements(NOT_ENOUGH, missing)
    grade = must_haves([grade for _, grade in must])
    if missing:
        grade = at_most(grade, HIGH)
    return Requirements(grade, missing)


def overall(parts: Sequence[str], requirements: str) -> str:
    """The four part grades, never above Job requirements. Two or more parts
    ungraded, or Job requirements ungraded, leave nothing to stand on."""
    if len(parts) - len(graded(parts)) >= 2 or requirements == NOT_ENOUGH:
        return NOT_ENOUGH
    return at_most(middle(parts), requirements)


def after_joining(grade: str, performance: str) -> str:
    """Performance after joining is never above Performance outcomes."""
    if grade == NOT_ENOUGH:
        return grade
    if performance == NOT_ENOUGH:
        return NOT_ENOUGH
    return at_most(grade, performance)


@dataclass(frozen=True)
class Permitted:
    grade: str
    reason: str | None


def permitted(grade: str, *, asked: bool, followed_up: bool, reason: str | None = None) -> Permitted:
    """What one sub-parameter may honestly read.

    Never asked: "Not enough information", "Not asked". Low without a
    specific follow-up: "Not enough information", because the item was never
    pressed. A grade the writer marked unknown keeps its own reason.
    """
    if not asked:
        return Permitted(NOT_ENOUGH, NOT_ASKED)
    if grade == LOW and not followed_up:
        return Permitted(NOT_ENOUGH, NO_FOLLOW_UP)
    if grade == NOT_ENOUGH:
        return Permitted(NOT_ENOUGH, reason or (NO_FOLLOW_UP if not followed_up else SYSTEM_PROBLEM))
    return Permitted(grade, None)

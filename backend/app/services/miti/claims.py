"""How much a claim matters to the decision, and whether it can be checked.

MATERIALITY IS NOT IMPORTANCE
-------------------------------
`materiality` answers "how much does this claim matter to the DECISION", which
is a different question from "how impressive is it". A claim about a Must-have
competency is material because getting it wrong caps the report; a claim about a
technology mentioned once in passing is not, however senior it sounds. It is
derived from the matrix, deterministically, and never from the claim's own
wording -- otherwise a confidently written resume would rate itself material.
"""
from __future__ import annotations

import re
from typing import Mapping, Sequence

__all__ = [
    "MATERIALITY_CRITICAL",
    "MATERIALITY_HIGH",
    "MATERIALITY_MODERATE",
    "MATERIALITY_LOW",
    "MATERIALITIES",
    "has_specifics",
    "materiality_for",
]

# ── Materiality ──────────────────────────────────────────────────────────────

MATERIALITY_CRITICAL = "critical"   # a Must-have; getting it wrong caps the report
MATERIALITY_HIGH = "high"
MATERIALITY_MODERATE = "moderate"
MATERIALITY_LOW = "low"

MATERIALITIES: tuple[str, ...] = (
    MATERIALITY_CRITICAL,
    MATERIALITY_HIGH,
    MATERIALITY_MODERATE,
    MATERIALITY_LOW,
)

_BY_CATEGORY: dict[str, str] = {
    "must_have": MATERIALITY_CRITICAL,
    "nice_to_have": MATERIALITY_MODERATE,
    "behavioural": MATERIALITY_HIGH,
}


def materiality_for(
    competencies: Sequence[str], matrix: Mapping[str, str]
) -> str:
    """Materiality from the MATRIX, never from the claim's own wording.

    `matrix` is {competency name: category}. A claim bearing on several
    competencies takes the highest materiality among them, because the cost of
    being wrong is set by the most consequential thing it touches.

    A claim mapped to NOTHING is LOW rather than dropped. Dropping it would lose
    a piece of the candidate's account for the crime of not matching a matrix
    item, and Miti's triangulation stage legitimately reads claims the matrix
    does not grade -- an inconsistency in an ungraded claim is still an
    inconsistency.
    """
    best = MATERIALITY_LOW
    order = {name: index for index, name in enumerate(MATERIALITIES)}
    for name in competencies:
        category = matrix.get(name)
        if category is None:
            continue
        candidate = _BY_CATEGORY.get(category, MATERIALITY_LOW)
        if order[candidate] < order[best]:
            best = candidate
    return best


# ── Specifics ────────────────────────────────────────────────────────────────

#: A number, a date, a version, a named product. What makes a claim checkable.
_SPECIFIC = re.compile(
    r"(\b\d[\d,.]*\s*(%|percent|ms|s\b|k\b|m\b|x\b|hours?|days?|weeks?|months?|years?)"
    r"|\b(19|20)\d{2}\b"
    r"|\bv?\d+\.\d+\b)",
    re.I,
)


def has_specifics(text: str) -> bool:
    return bool(_SPECIFIC.search(text or ""))

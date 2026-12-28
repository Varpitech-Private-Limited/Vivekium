"""The AI Match key and its words, and the offline blend.

THE AI MATCH KEY (build document 2026-12-27, item 8)
---------------------------------------------------
`pre_score_sql` is the one key every list reads: Yukti's pre-assessment score
on the link, when Yukti scored it (`scored`, or `legacy` for a row carried over
from the retired matcher), NULL otherwise, which sorts LAST. It is never
blended with the assessment, so the same resume shows the same AI Match in the
databank, on the Candidates list and on the Candidate Dashboard. The V-HINT
Analysis stands beside it.

THE OFFLINE BLEND
-----------------
`rank_score` blends the assessment's overall with the pre score by the
tenant's weight and caps it by a failed Must-have (`must_have_ceiling`, applied
after the blend, as a `min`). No list reads it; the offline evaluation report
(`app/scripts/eval_report.py`) does.

NUMBERS NEVER LEAVE THE SERVER. A key converts to one of the four grade words
(`grade_word`); the ceiling never reaches anybody.
"""
from __future__ import annotations

from app.services import rating
from app.services.miti import caps

__all__ = [
    "RANKED_STATUSES",
    "grade_filter_sql",
    "grade_word",
    "must_have_ceiling",
    "pre_score_sql",
    "rank_score",
]

#: The Yukti statuses whose pre score may rank a candidate. Written out rather
#: than imported from `yukti.config` so the SQL literal below and this tuple are
#: visibly the same two words; `tests/test_yukti_rank_expression.py` asserts
#: they equal `config.STATUS_SCORED` and `config.STATUS_LEGACY`.
RANKED_STATUSES: tuple[str, str] = ("scored", "legacy")

#: The Candidate Dashboard's note while nobody on a job has been assessed.
#: Owner copy, verbatim.
HEADER_RESUME_ONLY = "Resume check only. Real skills are tested in the assessment."


def must_have_ceiling() -> int:
    """The ONE Must-have cap number, read through ONE function (CONTRACT v2).

    It is the top of the Runbook's "Consider with reservations" band
    (section 10.8 via section 12.2), which grades Partly Matching on the
    product's four-word scale. Phase 5 owns the number as
    `miti.caps.must_have_ceiling()`, and this delegates to it (CONTRACT v2 P2):
    one implementation, so Miti's aggregation and the ranking blend cannot
    hold two numbers for one rule.
    """
    return caps.must_have_ceiling()


def pre_score_sql(link: str = "l") -> str:
    """The AI Match key: the resume check's pre score alone, NULL when Yukti
    has not scored the link. Never blended with the assessment (build document
    2026-12-27, item 8): the same resume shows the same AI Match in the
    databank and after applying, and the V-HINT Analysis stands beside it."""
    if not link.isidentifier():
        raise ValueError(f"{link!r} is not a SQL alias")
    statuses = ", ".join(f"'{status}'" for status in RANKED_STATUSES)
    return (
        f"(CASE WHEN {link}.yukti_status IN ({statuses})"
        f" THEN CAST({link}.yukti_pre_score AS double precision) END)"
    )


def grade_filter_sql(grade: str, link: str = "l") -> str:
    """A WHERE fragment keeping the rows whose AI Match is `grade`.

    The bounds come from `rating.GRADE_FLOORS`, the same table `grade_word`
    reads, and the key is rounded to six places exactly as `grade_word` rounds
    it, so a row the filter finds always shows the word that was asked for.
    A row with no key has no grade and matches no grade. `grade` must be one of
    `rating.GRADES`; anything else is a programming error, never caller text.
    """
    if grade not in rating.GRADES:
        raise ValueError(f"{grade!r} is not a grade word")
    key = f"ROUND(CAST({pre_score_sql(link)} AS numeric), 6)"
    floors = dict(rating.GRADE_FLOORS)
    ordered = [floor for _, floor in rating.GRADE_FLOORS]
    clauses = [f"{key} IS NOT NULL"]
    if grade in floors:
        clauses.append(f"{key} >= {int(floors[grade])}")
        index = ordered.index(floors[grade])
        if index > 0:
            clauses.append(f"{key} < {int(ordered[index - 1])}")
    else:
        clauses.append(f"{key} < {int(ordered[-1])}")
    return "(" + " AND ".join(clauses) + ")"


def rank_score(
    pre: float | None,
    status: str | None,
    overall: float | None,
    must_have_failed: bool | None,
    weight_pct: int | float,
) -> float | None:
    """The offline blend (module docstring). `overall` is the report's overall, or
    None when there is no report or the report carries no overall."""
    has_pre = status in RANKED_STATUSES and pre is not None
    if overall is not None:
        weight = float(weight_pct)
        if has_pre:
            base: float | None = (
                weight * float(overall) + (100.0 - weight) * float(pre)
            ) / 100.0
        else:
            base = float(overall)
    elif has_pre:
        base = float(pre)
    else:
        base = None
    if base is None:
        return None
    if must_have_failed:
        return min(float(must_have_ceiling()), base)
    return base


def grade_word(score: float | None) -> str | None:
    """One of the four grade words for a key, or None for no key.

    Rounded to six places first: a blend is floating-point arithmetic, and a
    key that is exactly 90 on paper must not read as 89.99999999999999 and
    grade one band down (bands are inclusive upward, rule 8).
    """
    if score is None:
        return None
    return rating.grade_for_percent(round(float(score), 6))

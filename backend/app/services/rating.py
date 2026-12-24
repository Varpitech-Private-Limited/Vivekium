"""The client-facing rating words: two word sets on one set of cut-points.

V-17 and V-18 (owner, 2026-12-09) replaced the one-scale rule of P-03 with a
PAIR of word sets that share the same three cut-points (90 / 75 / 60,
inclusive upward, CLAUDE.md rule 8):

    Overall phrase (V-17):   Highly Matching | Matching | Partly Matching | Not Matching
    Parameter grade (V-18):  Very High       | High     | Medium          | Low

The phrase says how well a candidate matches the job as a whole; the grade is
the word on every V-HINT parameter and sub-parameter. Both come from here and
nowhere else, and they move together position by position. The next-round
labels of V-29 live here too: they are the third client-facing word set.

Reports written before V-HINT (V-01) keep their structure and grade their
items on the phrase set. NO NUMBER crosses the API boundary: the internal
0-100 score is converted to a word HERE, server-side, so a score cannot leak by
a caller forgetting to convert it.
"""
from __future__ import annotations

__all__ = [
    "GRADES",
    "GRADE_HIGHLY",
    "GRADE_MATCHING",
    "GRADE_PARTLY",
    "GRADE_NOT",
    "PARTLY_CEILING",
    "MODERATE_OR_BELOW",
    "NEXT_DO_NOT_PROCEED",
    "NEXT_HOLD",
    "NEXT_PROCEED",
    "NEXT_PROCEED_WITH_FOCUS",
    "NEXT_ROUND_LABELS",
    "PARAMETER_GRADES",
    "PARAM_HIGH",
    "PARAM_LOW",
    "PARAM_MEDIUM",
    "PARAM_VERY_HIGH",
    "PROBE_THRESHOLD",
    "band_index_for",
    "grade_for_percent",
    "grade_for_ten",
    "lower_score",
    "lower_word",
    "parameter_grade_for_percent",
    "parameter_word_for_phrase",
]

GRADE_HIGHLY = "Highly Matching"
GRADE_MATCHING = "Matching"
GRADE_PARTLY = "Partly Matching"
GRADE_NOT = "Not Matching"

#: Ordered best to worst. The UI colour ramp and the radar geometry both key
#: off this order, so nothing may be inserted into the middle of it.
GRADES: tuple[str, ...] = (
    GRADE_HIGHLY,
    GRADE_MATCHING,
    GRADE_PARTLY,
    GRADE_NOT,
)

#: V-18: the parameter and sub-parameter words, best first, in step with
#: `GRADES` position by position (same cut-points).
PARAM_VERY_HIGH = "Very High"
PARAM_HIGH = "High"
PARAM_MEDIUM = "Medium"
PARAM_LOW = "Low"
PARAMETER_GRADES: tuple[str, ...] = (PARAM_VERY_HIGH, PARAM_HIGH, PARAM_MEDIUM, PARAM_LOW)

#: V-29: the next-round recommendation, best first.
NEXT_PROCEED = "Proceed"
NEXT_PROCEED_WITH_FOCUS = "Proceed with focus areas"
NEXT_HOLD = "Hold"
NEXT_DO_NOT_PROCEED = "Do not proceed"
NEXT_ROUND_LABELS: tuple[str, ...] = (
    NEXT_PROCEED, NEXT_PROCEED_WITH_FOCUS, NEXT_HOLD, NEXT_DO_NOT_PROCEED,
)

#: The two grades that make an item probe-worthy (spec §10.3, suggested
#: interview questions).
MODERATE_OR_BELOW: frozenset[str] = frozenset({GRADE_PARTLY, GRADE_NOT})

#: Internal 0-100 score at or above which an item is NOT probe-worthy. Kept as
#: a number because it is a scoring-side threshold; it never leaves the server.
PROBE_THRESHOLD = 75

#: The highest internal score that still grades Partly Matching. Derived
#: from the cut-points above rather than typed: the bands are inclusive upward,
#: so the Partly band ends one point below where Matching begins, and a
#: hand-written 74 here would silently stop agreeing with `grade_for_percent`
#: the first time a cut-point moved.
#:
#: IT IS NOT THE BAND CAP'S CEILING, and it used to be. The Runbook's controls
#: cap at the top of "Consider with reservations", which is 71 (RPN-PHIL-001
#: section 10.8), and this is the top of "Partly Matching" on the product's
#: four-grade scale, which is 74. They are the SAME BAND on two scales and
#: three points apart as numbers. The ceiling now comes from
#: `runbook_data/bands.yaml` through `miti/caps.py`, and
#: `tests/test_band_caps.py` pins both numbers so that anybody who "fixes" one
#: to match the other has to decide which document they are following.
PARTLY_CEILING = PROBE_THRESHOLD - 1


#: The inclusive floor of each grade word on the internal 0-100 scale, best
#: first. ONE table read by `grade_for_percent` and by the candidate table's
#: grade filter (`yukti.ranking.grade_filter_sql`), so the word a row shows and
#: the filter that finds it cannot disagree. Anything below the last floor is
#: `GRADE_NOT`.
GRADE_FLOORS: tuple[tuple[str, int], ...] = (
    (GRADE_HIGHLY, 90),
    (GRADE_MATCHING, 75),
    (GRADE_PARTLY, 60),
)


def grade_for_percent(score: int | float | None) -> str | None:
    """Grade for an internal 0-100 score. None in, None out.

    Pure and side-effect free. Swept across the whole 0-100 range by
    tests/test_grade_scale_consistency.py, which also asserts that the
    persisted `Tier` scale agrees with it at every point.
    """
    if score is None or isinstance(score, bool):
        return None
    try:
        percent = float(score)
    except (TypeError, ValueError):
        return None
    for grade, floor in GRADE_FLOORS:
        if percent >= floor:
            return grade
    return GRADE_NOT


def lower_score(score: float, steps: int) -> float:
    """`score` moved down `steps` grade words: each step lands one point below
    the floor of the word it is in. Never below the scale; a Not Matching
    score stays where it is. INTERNAL, like every score."""
    floors = dict(GRADE_FLOORS)
    for _ in range(max(0, steps)):
        floor = floors.get(grade_for_percent(score) or GRADE_NOT)
        if floor is None:
            break
        score = min(score, floor - 1)
    return score


def lower_word(word: str, steps: int) -> str:
    """The grade word `steps` places down `GRADES`, never below Not Matching.
    Agrees with `lower_score` position by position."""
    return GRADES[min(GRADES.index(word) + max(0, steps), len(GRADES) - 1)]


def parameter_word_for_phrase(phrase: str | None) -> str | None:
    """The V-18 grade at the same position as a V-17 phrase. None in, None out."""
    if phrase is None:
        return None
    return PARAMETER_GRADES[GRADES.index(phrase)]


def parameter_grade_for_percent(score: int | float | None) -> str | None:
    """V-18 grade word for an internal 0-100 score, on the same cut-points."""
    return parameter_word_for_phrase(grade_for_percent(score))


def grade_for_ten(score: int | float | None) -> str | None:
    """Grade for a 1-10 matching-parameter score. None in, None out."""
    if score is None or isinstance(score, bool):
        return None
    try:
        return grade_for_percent(float(score) * 10.0)
    except (TypeError, ValueError):
        return None


# `cap_to_moderately` was DELETED on 2026-08-29, not deprecated. It was the
# arithmetic half of a rule called "the Must-have hard cap" that cited a spec
# section the Runbook does not have, and it implemented ONE of the three
# band-capping controls RPN-PHIL-001 states. All three now live in
# `services/miti/caps.py`, with their ceilings read from
# `runbook_data/bands.yaml` and composed by taking the lowest. Leaving this
# function in place would have been a second implementation of one concept,
# capping three points higher than the Runbook does, available to any caller
# who reached for the obvious name.


def band_index_for(label: str | None) -> int:
    """Radar radius for a grade: 1 (Not Matching, innermost) .. 4 (outermost).

    This is a RENDERING COORDINATE, not a disclosed score -- a radar chart has
    no geometry without a radius, and the four grades ARE the radial axis. It
    is the coarsest value that can draw the required chart and is never shown
    to anyone as a number.

    An unknown label lands on the innermost ring rather than raising, so a
    report written by an older build still draws.
    """
    try:
        return len(GRADES) - GRADES.index(str(label))
    except ValueError:
        return 1

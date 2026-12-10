"""V-HINT grades, computed in code from Miti's internal scores (spec section 5).

Pure: no database, no model. Miti stays the only scoring authority (S-01): the
inputs here are its internal 0-100 item scores and its must-have predicate,
and everything that leaves this module is a word. A model never chooses a
grade; it only tags an assessed item to a sub-parameter and states an
outcome's status from the evidence (`generation`).

THE INTERNAL WEIGHTS ARE NEVER SHOWN (V-38). The emphasis words of the table
map to weights here so the Overall phrase can be built; the words are what
the report prints.
"""
from __future__ import annotations

from dataclasses import dataclass
from statistics import fmean

from app.services import rating
from app.services.vhint import spec

#: V-38's emphasis words to internal weights. Never serialised.
_EMPHASIS_WEIGHT = {"Highest": 3.0, "High": 2.5, "Moderate": 2.0, "Lower": 1.0}

#: An outcome status as an internal reading for the Parameter D grade:
#: five Reached grade Very High, five Not reached grade Low.
_OUTCOME_READING = {
    spec.OUTCOME_REACHED: 95.0,
    spec.OUTCOME_NOT_CLEAR: 67.0,
    spec.OUTCOME_NOT_REACHED: 30.0,
}

EVIDENCE_DEMONSTRATED = "Demonstrated"
EVIDENCE_PARTLY = "Partly shown"
EVIDENCE_NOT_SHOWN = "Not shown"
EVIDENCE_STATUSES = (EVIDENCE_DEMONSTRATED, EVIDENCE_PARTLY, EVIDENCE_NOT_SHOWN)

#: V-17 phrase to V-29 label.
_RECOMMENDATION = dict(zip(rating.GRADES, rating.NEXT_ROUND_LABELS))


def grade_word(score: float | None) -> str | None:
    """The V-18 word for an internal score. The cut-points live in rating.py."""
    return rating.parameter_grade_for_percent(score)


@dataclass(frozen=True)
class Item:
    """One graded line of the source report, tagged to a sub-parameter."""

    name: str
    sub: str
    score: float | None


@dataclass(frozen=True)
class Grades:
    """Everything the report states as a grade, in words, plus the internal
    readings that built them (`_readings`, never serialised)."""

    sub: dict[str, str | None]
    parameter: dict[str, str | None]
    phrase: str
    recommendation: str
    must_have_cap_applied: bool
    evidence: dict[str, list[dict[str, str]]]
    focus: list[str]
    emphasis: dict[str, str]


def _mean(values: list[float]) -> float | None:
    return fmean(values) if values else None


def evidence_status(score: float | None) -> str:
    word = grade_word(score)
    if word in (rating.PARAM_VERY_HIGH, rating.PARAM_HIGH):
        return EVIDENCE_DEMONSTRATED
    if word == rating.PARAM_MEDIUM:
        return EVIDENCE_PARTLY
    return EVIDENCE_NOT_SHOWN


def compute(
    *,
    job_grade: str,
    items: list[Item],
    outcome_statuses: list[str],
    must_have_failed: bool,
) -> Grades:
    if job_grade not in spec.EMPHASIS:
        raise ValueError(f"unknown job grade {job_grade!r}")
    if len(outcome_statuses) != spec.OUTCOME_COUNT or any(
        status not in _OUTCOME_READING for status in outcome_statuses
    ):
        raise ValueError("exactly five outcome statuses from the closed set are required")
    for item in items:
        if item.sub not in spec.SUB_LABELS:
            raise ValueError(f"unknown sub-parameter {item.sub!r}")

    sub_reading: dict[str, float | None] = {
        key: _mean([i.score for i in items if i.sub == key and i.score is not None])
        for key in spec.SUB_LABELS
    }
    param_reading: dict[str, float | None] = {
        parameter: _mean(
            [sub_reading[key] for key, _ in subs if sub_reading[key] is not None]
        )
        for parameter, subs in spec.SUB_PARAMETERS.items()
    }
    param_reading["D"] = fmean(_OUTCOME_READING[s] for s in outcome_statuses)

    emphasis = spec.EMPHASIS[job_grade]
    weighted = [
        (param_reading[key], _EMPHASIS_WEIGHT[emphasis[key]])
        for key in spec.PARAMETER_KEYS
        if param_reading[key] is not None
    ]
    overall = sum(r * w for r, w in weighted) / sum(w for _, w in weighted)
    phrase = rating.grade_for_percent(overall)
    # Section 5: a Must-have not shown caps the phrase at Partly Matching.
    cap = must_have_failed and rating.GRADES.index(phrase) < rating.GRADES.index(
        rating.GRADE_PARTLY
    )
    if cap:
        phrase = rating.GRADE_PARTLY

    sub_words = {key: grade_word(value) for key, value in sub_reading.items()}
    param_words = {key: grade_word(value) for key, value in param_reading.items()}
    focus = [
        spec.SUB_LABELS[key]
        for parameter, subs in spec.SUB_PARAMETERS.items()
        if param_words[parameter] not in (None, rating.PARAM_VERY_HIGH)
        for key, _ in subs
        if sub_words[key] not in (None, rating.PARAM_VERY_HIGH)
    ]
    if param_words["D"] != rating.PARAM_VERY_HIGH:
        focus.append(spec.PARAMETER_LABELS["D"])
    evidence = {
        key: sorted(
            (
                {"name": i.name, "status": evidence_status(i.score)}
                for i in items
                if i.sub == key
            ),
            key=lambda row: EVIDENCE_STATUSES.index(row["status"]),
        )
        for key in sorted(spec.PIE_SUBS)
    }
    return Grades(
        sub=sub_words,
        parameter=param_words,
        phrase=phrase,
        recommendation=_RECOMMENDATION[phrase],
        must_have_cap_applied=cap,
        evidence=evidence,
        focus=focus,
        emphasis=dict(emphasis),
    )

"""Points of one paper answer, 0 to 1 (design section 2). INTERNAL, never sent.

Choices are scored here, in code, when the paper ends. A coding answer has no
points here: the reviewer's band is its judgement (`coding_review`).
"""
from __future__ import annotations

from typing import Any

from app.services.assessment_formats import scoring as format_scoring
from app.services.assessment_formats import types as question_types

CASE_POINTS: dict[str, float] = {"strongest": 1.0, "acceptable": 0.7, "weak": 0.3, "harmful": 0.0}
if tuple(CASE_POINTS) != question_types.CASE_LEVELS:
    raise RuntimeError("scoring.CASE_POINTS and types.CASE_LEVELS disagree")


def points(question_type: str, payload: dict[str, Any], answer: dict[str, Any]) -> float | None:
    if question_type == question_types.MCQ_SINGLE:
        return format_scoring.score_mcq_single(payload, answer)
    if question_type == question_types.MCQ_MULTI:
        return format_scoring.score_mcq_multi(payload, answer)
    if question_type == question_types.CASE_SINGLE:
        chosen = question_types.McqSingleAnswer.model_validate(answer).selected_option_id
        options = question_types.CaseSinglePayload.model_validate(payload).options
        return CASE_POINTS[{option.id: option.level for option in options}[chosen]]
    if question_type == question_types.CODING:
        return None
    raise ValueError(f"a paper holds no {question_type!r} question")

"""Objective-answer correctness as a WORD (spec section 6.1).

The objective formats (multiple choice and fill in the blank) are no longer
written or scored: the AI interview asks no multiple choice (W-106), and the
scorer `score` with its fill-in-the-blank equivalence model call had no caller
(AI-08, removed 2026-12-26, `tests/test_objective_scoring_removed.py`). What
stays is how an answer stored before then is read: the per-blank outcome
values and the one projection of `auto_score` that crosses a boundary.
"""
from __future__ import annotations

__all__ = [
    "CORRECTNESS_WORDS",
    "correctness_word",
]

#: A stored per-blank outcome the model could not judge. Never read as
#: incorrect: a model failure is "not assessed", not a substitute grade.
RESULT_NOT_ASSESSED = "not_assessed"

#: Correctness of a whole objective answer, as a WORD. The only projection of
#: `auto_score` that ever crosses a boundary.
CORRECT = "correct"
PARTIALLY_CORRECT = "partially_correct"
INCORRECT = "incorrect"
NOT_ANSWERED = "not_answered"
NOT_ASSESSED = "not_assessed"
CORRECTNESS_WORDS: tuple[str, ...] = (
    CORRECT, PARTIALLY_CORRECT, INCORRECT, NOT_ANSWERED, NOT_ASSESSED
)

FULL_CREDIT = 1.0
NO_CREDIT = 0.0


def correctness_word(auto_score: float | None) -> str:
    if auto_score is None:
        return NOT_ANSWERED
    if auto_score >= FULL_CREDIT:
        return CORRECT
    if auto_score <= NO_CREDIT:
        return INCORRECT
    return PARTIALLY_CORRECT

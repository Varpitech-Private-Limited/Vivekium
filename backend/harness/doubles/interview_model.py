"""The model that words interview questions, scripted.

Every answer is built from the request, never from the world. Questions differ
by the marker words in them, so no two are the same question to the product's
own repeat check, and each passes the style check (`assessment_conversation.style`).
"""
from __future__ import annotations

import itertools
import string
from typing import Any, Mapping

WRITE_TASK = "interview_question_writing"
RUBRIC_TASK = "rubric_writing"

_serial = itertools.count(1)


def _word(n: int) -> str:
    letters = ""
    while n:
        n, rest = divmod(n - 1, 26)
        letters = string.ascii_lowercase[rest] + letters
    # Capitalised mid-sentence, so each counts as a specific term to the repeat check.
    return f"Zq{letters}"


def _marks(count: int = 10) -> str:
    n = next(_serial)
    return " ".join(_word(n * 100 + i) for i in range(count))


def write(request: Mapping[str, Any]) -> dict[str, Any]:
    """A question for a request that carries the candidate, else a rubric."""
    skill = request["slot"]["skill"]
    if "candidate" in request:
        return {"question": f"When you used {skill} on {_marks()}, what did you decide and why did it work?"}
    return {
        "rubric": {
            "what_good_looks_like": f"Explains a real decision about {skill} and the reason it worked.",
            "criteria": [
                {"shows": "Names the decision they took.", "probe": "What exactly did you decide in that work?"},
                {"shows": "Gives the reason the decision worked.", "probe": "Why did that choice work out the way it did?"},
                {"shows": "Names an alternative they weighed.", "probe": "What other option did you weigh before choosing?"},
            ],
            "Highly Matching": f"Names the decision, the alternatives weighed and the result, all about {skill}.",
            "Matching": "Names the decision and a sound reason, with little on the alternatives.",
            "Partly Matching": "Stays general where the decision itself was asked for.",
            "Not Matching": "Describes no decision, or one good practice would not support.",
        },
    }


ANSWERS = {WRITE_TASK: write, RUBRIC_TASK: write}

"""The models of the interview, scripted: the question writer (a set that
covers the checklist, or one question for `write_for`), the rubric writer,
the resume study and the conversation agent.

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
AGENT_TASK = "interview_coverage"
#: Twelve lines of invented code, for a code reading question.
CODE = "\n".join(f"total_{n} = sum(row.amount for row in rows if row.day == {n})" for n in range(12))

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


def _question(covers: list[str], kind: str = "past_experience") -> dict[str, Any]:
    return {
        "question": f"On {_marks(6)}, what did you do yourself, and what result did you see?",
        "covers": covers, "kind": kind, "project": "", "code": CODE if kind == "code_reading" else "",
    }


def question_set(request: Mapping[str, Any]) -> dict[str, Any]:
    """One question per checklist line (or one for `write_for`), with a
    business situation and a code reading question when the job asks."""
    ids = [row["id"] for row in request["checklist"]]
    if "write_for" in request:
        return {"questions": [_question(list(request["write_for"])[:3])]}
    settings = request["job_settings"]
    questions = [_question([item]) for item in ids]
    if settings.get("business_situation_required") and questions:
        questions[0]["kind"] = "business"
    if settings.get("writes_or_reviews_code") and ids:
        questions.append(_question([ids[0]], "code_reading"))
    return {"questions": questions}


def study(request: Mapping[str, Any]) -> dict[str, Any]:
    return {"needs": [{"id": row["id"], "mark": "Claimed", "example": ""} for row in request["needs"]]}


def assess(request: Mapping[str, Any]) -> dict[str, Any]:
    """Enough for every covered sub-parameter of a long answer; a short one
    is Partly, missing the result."""
    words = len(" ".join(request["answers_on_this_question"]).split())
    mark = "Enough" if words >= 40 else "Partly"
    items = [{"id": c["id"], "mark": mark, "missing": [] if mark == "Enough" else ["result"]} for c in request["covers"]]
    first = request["covers"][0]["id"] if request["covers"] else ""
    return {"items": items, "follow_up": "" if mark == "Enough" else "What result did you see in that work?",
            "follow_up_for": "" if mark == "Enough" else first, "signal": "none"}


def write(request: Mapping[str, Any]) -> dict[str, Any]:
    """The answer to any interview request, by its shape."""
    if "checklist" in request:
        return question_set(request)
    if "needs" in request:
        return study(request)
    if "covers" in request:
        return assess(request)
    skill = request["slot"]["skill"]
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


ANSWERS = {WRITE_TASK: write, RUBRIC_TASK: write, AGENT_TASK: write}

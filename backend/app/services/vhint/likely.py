"""Likely to join and Likely to stay, as the report states them (build document
section 6).

`join_stay.grade` decides both grades and the fourteen checks from the facts;
this module turns each part into what the model writes from and into the
report's block. Neither grade ever changes another grade, and Overall never
reads them.

What the model is given is only what an employer may read: the check lines,
the rules that held a grade down, and the explanations of answers that are not
private. A private answer's words never reach it, so they cannot reach a remark.
Pay is never given as an amount.
"""
from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from app.services.vhint import evidence, join_stay

JOINING = "joining"
STAY = "stay"
LIMITS = f"{join_stay.FOOTNOTE} It does not change any grade in this analysis."
STAY_TITLE = "Likely to stay"
_OWN_WORDS_CHARS = 240
#: Pay never reaches the model, not even how the ask compares (A-09): a check
#: line that speaks of it is given as its label and grade only.
_PAY = re.compile(r"\b(?:pay|increments?|salary|ctc|compensation|range)\b", re.IGNORECASE)

OPEN_QUESTIONS: dict[str, tuple[str, ...]] = {
    JOINING: (
        "What would have to be true about this role for you to accept it?",
        "What notice do you have to serve, and what could shorten it?",
        "Which other conversations are you in, and when do you expect to decide?",
    ),
    STAY: (
        "What kept you in the job you stayed in longest?",
        "What would you want to be doing here once the first year is behind you?",
        "What would make you start looking again?",
    ),
}

_NOT_ENOUGH = {
    JOINING: (
        "There is not enough information to say how likely the candidate is to join. This is a "
        "gap in what is known and it is not held against the candidate. It says nothing about "
        "how serious they are about the role. The hiring team can close it with a short call. "
        "Ask when they could start, what has to end first and whether anyone else is waiting "
        "for their answer. Agree on a date to speak again, and write down what each side "
        "promised. Until then, plan the offer without assuming that it will be accepted or "
        "refused."
    ),
    STAY: (
        "There is not enough information to say how likely the candidate is to stay. That "
        "silence is not a sign of leaving early and should not be treated as one. Ask what they "
        "want from the next job, what made them leave the last one and what they need to know "
        "before deciding. Compare the answers with what the role can really offer, and say "
        "plainly where it falls short. A frank talk about the first year does more for staying "
        "than any reading made in advance of it."
    ),
}


@dataclass(frozen=True)
class Reading:
    key: str
    title: str
    part: join_stay.Part
    #: What the model writes from. None: not enough information.
    payload: dict[str, Any] | None

    @property
    def assessed(self) -> bool:
        return self.payload is not None

    @property
    def grade(self) -> str:
        return self.part.grade


def _reading(
    key: str, title: str, part: join_stay.Part, answers: Mapping[str, Any] | None
) -> Reading:
    assessed = part.grade in join_stay.GRADES
    return Reading(
        key=key, title=title, part=part,
        payload={
            "title": title,
            "grade": part.grade,
            "checks": [
                {"label": check.label, "grade": check.grade}
                | ({} if _PAY.search(check.reason) else {"reason": check.reason})
                for check in part.checks if check.key != "pay_offer"
            ],
            "held": [line for line in part.held if not _PAY.search(line)],
            "candidate_words": [
                evidence.FromCandidate(evidence.clean(words, _OWN_WORDS_CHARS))
                for words in join_stay.shown_words(answers, part.key)
            ],
        } if assessed else None,
    )


def readings(
    answers: Mapping[str, Any] | None,
    inputs: Mapping[str, Any] | None,
    stated: Mapping[str, Any] | None,
) -> tuple[Reading, Reading]:
    """Likely to join and Likely to stay. `inputs` is the locked Join and Stay
    settings (None before the lock), `stated` the application facts."""
    graded = join_stay.grade(answers, inputs, stated)
    years = (inputs or {}).get("stay_horizon_years")
    return (
        _reading(JOINING, join_stay.JOIN_LINE, graded.join, answers),
        _reading(STAY, join_stay.stay_line(years) if years else STAY_TITLE, graded.stay, answers),
    )


def block(reading: Reading, prose: Mapping[str, Any] | None) -> dict[str, Any]:
    """The contract's `Likely`."""
    written = prose is not None and reading.assessed
    return {
        "title": reading.title,
        "grade": reading.grade,
        "remark": prose["remark"].strip() if written and prose else _NOT_ENOUGH[reading.key],
        "checks": [
            {"key": check.key, "label": check.label, "grade": check.grade, "reason": check.reason}
            for check in reading.part.checks
        ],
        "survey": join_stay.SURVEY[reading.part.key],
        "questions": [q.strip() for q in prose["questions"]] if written and prose
        else list(OPEN_QUESTIONS[reading.key]),
        "limits": LIMITS,
    }


_OLD_GRADE = {"Not assessed": join_stay.NOT_ENOUGH}


def from_stored(key: str, stored: Mapping[str, Any]) -> dict[str, Any]:
    """A block stored before section 6 (statement, rationale, signals), read in
    the `Likely` shape. Its signals carried no grade, so it has no checks."""
    if "checks" in stored:
        return dict(stored)
    likelihood = str(stored.get("likelihood") or "Not assessed")
    return {
        "title": join_stay.JOIN_LINE if key == JOINING else STAY_TITLE,
        "grade": _OLD_GRADE.get(likelihood, likelihood),
        "remark": str(stored.get("rationale") or _NOT_ENOUGH[key]),
        "checks": [],
        "survey": join_stay.SURVEY[join_stay.PART_JOIN if key == JOINING else join_stay.PART_STAY],
        "questions": list(stored.get("probes") or []),
        "limits": str(stored.get("limits") or LIMITS),
    }

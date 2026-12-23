"""Joining and stay, as the report states them (design section 4).

`join_stay` decides the likelihood from the facts; this module puts that word
beside the report's own grade scale, lists the signals the decision was read
from and what is still open, and says in plain words why a reading is missing.
Neither reading ever changes another grade.

Pay is a signal the employer sees here in words. It is never in `facts`, which
is what the model is given.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from typing import Any

from app.services import rating
from app.services.vhint import evidence, join_stay, spec

JOINING = "joining"
STAY = "stay"
#: V-18's word and the report's grade are the same position on two scales.
_GRADE = dict(zip(rating.PARAMETER_GRADES, rating.GRADES))
NOT_EVIDENCED = "Not evidenced"
LIMITS = f"{join_stay.FOOTNOTE} It does not change any grade in this analysis."
_OWN_WORDS_CHARS = 240

NO_INPUTS = (
    "the hiring team has not recorded what the role offers and when the person is needed, so "
    "there is nothing to compare the candidate's answers with"
)
NO_ANSWERS = (
    "the candidate did not answer the questions this reading needs, and they were free to "
    "leave them out"
)

OPEN_PROBES: dict[str, tuple[str, ...]] = {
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


@dataclass(frozen=True)
class Reading:
    key: str
    line: str
    likelihood: str
    signals: tuple[dict[str, str], ...]
    unknowns: tuple[str, ...]
    #: What the model writes from. None: not assessed, and `missing` says why.
    payload: dict[str, Any] | None
    missing: str | None = None

    @property
    def assessed(self) -> bool:
        return self.payload is not None

    @property
    def grade(self) -> str:
        return _GRADE.get(self.likelihood, spec.NOT_ASSESSED)


def _said(answers: Mapping[str, Any], key: str) -> str | None:
    text = (join_stay.answered(answers, key) or {}).get("text")
    return evidence.clean(text, _OWN_WORDS_CHARS) or None if text else None


def _own(text: str | None) -> evidence.FromCandidate | None:
    return evidence.FromCandidate(text) if text else None


def _quote(answers: Mapping[str, Any], key: str) -> str:
    said = _said(answers, key)
    return f'The candidate says: "{said}"' if said else NOT_EVIDENCED


def _signals(rows: Sequence[tuple[str, str]]) -> tuple[dict[str, str], ...]:
    return tuple({"label": label, "reading": reading} for label, reading in rows)


def _open(facts: Sequence[join_stay.Fact]) -> tuple[str, ...]:
    return tuple(f"{fact.word}." for fact in facts if fact.state == join_stay.OPEN)


def joining(
    answers: Mapping[str, Any], inputs: Mapping[str, Any] | None, *,
    pay_fit: str | None, today: date,
) -> Reading:
    if not join_stay.is_complete(inputs):
        result = join_stay.JoinResult(join_stay.NOT_ASSESSED, ())
        missing = NO_INPUTS
    else:
        result = join_stay.grade_join(answers, inputs, pay_fit=pay_fit, today=today)
        missing = NO_ANSWERS if result.grade == join_stay.NOT_ASSESSED else None
    words = {fact.key: fact.word for fact in result.facts}
    competing = [words[key] for key in ("other_offers", "counter_offer") if key in words]
    return Reading(
        key=JOINING,
        line=join_stay.JOIN_LINE,
        likelihood=result.grade,
        signals=_signals((
            ("Motivation for the opportunity", _quote(answers, "interest_in_role")),
            ("Compensation expectation and offer", words.get("pay", NOT_EVIDENCED)),
            ("Role and career expectation", _quote(answers, "reason_looking_now")),
            ("Notice period and availability", words.get("notice", NOT_EVIDENCED)),
            ("Competing options", ". ".join(competing) or NOT_EVIDENCED),
        )),
        unknowns=_open(result.facts),
        payload=None if missing else {
            "line": join_stay.JOIN_LINE,
            "likelihood": result.grade,
            # Pay stays out: neither an amount nor how the ask compares (A-09).
            "facts": [fact.word for fact in result.facts if fact.key != "pay"],
            "reason_looking_now": _own(_said(answers, "reason_looking_now")),
            "interest_in_role": _own(_said(answers, "interest_in_role")),
        },
        missing=missing,
    )


def _fits(drivers: Sequence[Mapping[str, str]], keys: Sequence[str]) -> str:
    said = [f"{d['label']}: {d['fit'].lower()}" for d in drivers if d["key"] in keys]
    return "; ".join(said) or NOT_EVIDENCED


def stay(answers: Mapping[str, Any], inputs: Mapping[str, Any] | None) -> Reading:
    if not join_stay.is_complete(inputs):
        result = join_stay.StayResult(join_stay.NOT_ASSESSED, (), ())
        missing, line = NO_INPUTS, "Likely to stay"
    else:
        result = join_stay.grade_stay(answers, inputs)
        missing = NO_ANSWERS if result.grade == join_stay.NOT_ASSESSED else None
        line = join_stay.stay_line(inputs["stay_horizon_years"])
    tenure = next((f.word for f in result.facts if f.key == "tenure"), NOT_EVIDENCED)
    drivers = [d for d in result.drivers if d["key"] != "pay_path"]
    return Reading(
        key=STAY,
        line=line,
        likelihood=result.grade,
        signals=_signals((
            ("Career motivation and direction", _quote(answers, "want_next_3_years")),
            ("Role scope and growth", _fits(result.drivers, ("growth", "scope", "learning"))),
            ("Leadership and work environment",
             _fits(result.drivers, ("manager_style", "location_flexibility"))),
            ("Tenure and transitions", tenure),
            ("Expectations and what the role offers", _fits(result.drivers, join_stay.DRIVER_KEYS)),
        )),
        unknowns=_open(result.facts),
        payload=None if missing else {
            "line": line,
            "likelihood": result.grade,
            "facts": [fact.word for fact in result.facts if fact.key != "driver:pay_path"],
            "drivers": [{"label": d["label"], "fit": d["fit"]} for d in drivers],
            "own_words": _own(evidence.clean(join_stay.own_words(answers), _OWN_WORDS_CHARS)),
            "want_next_3_years": _own(_said(answers, "want_next_3_years")),
            "leave_in_first_year": _own(_said(answers, "leave_in_first_year")),
            "past_jobs": [
                {"employer": _own(evidence.clean(job["employer"])), "from": job["from"],
                 "to": job["to"], "reason": _own(evidence.clean(job["reason"]))}
                for job in join_stay.tenure_rows(answers)
            ],
            "manager_notes": [
                evidence.clean(inputs[key]) for key in ("past_leavers_note", "retention_note")
                if inputs.get(key)
            ],
        },
        missing=missing,
    )


_NOT_ASSESSED = {
    JOINING: (
        "Insufficient evidence. There is no reading on joining, because {missing}. This is a gap "
        "in what is known and it is not held against the candidate. It says nothing about how "
        "serious they are about the role. The hiring team can close it with a short call. Ask "
        "when they could start, what has to end first and whether anyone else is waiting for "
        "their answer. Agree on a date to speak again, and write down what each side promised. "
        "Until then, plan the offer without assuming that it will be accepted or refused."
    ),
    STAY: (
        "Insufficient evidence. How long the candidate would stay cannot be read, because "
        "{missing}. That silence is not a sign of leaving early and should not be treated as "
        "one. Ask what they want from the next job, what made them leave the last one and what "
        "they need to know before deciding. Compare the answers with what the role can really "
        "offer, and say plainly where it falls short. A frank talk about the first year does "
        "more for staying than any reading made in advance of it."
    ),
}


def _not_assessed(reading: Reading) -> dict[str, Any]:
    return {
        "statement": f"Not assessed: {reading.missing}.",
        "rationale": _NOT_ASSESSED[reading.key].format(missing=reading.missing),
        "probes": list(OPEN_PROBES[reading.key]),
    }


def block(reading: Reading, prose: Mapping[str, Any] | None) -> dict[str, Any]:
    """The contract's `Prediction`."""
    text = _not_assessed(reading) if prose is None else {
        "statement": prose["statement"].strip(),
        "rationale": prose["rationale"].strip(),
        "probes": [p.strip() for p in prose["probes"]],
    }
    return {
        "grade": reading.grade,
        "likelihood": reading.likelihood,
        **text,
        "signals": list(reading.signals),
        "unknowns": list(reading.unknowns)
        or ([] if reading.assessed else [f"Everything about {'joining' if reading.key == JOINING else 'staying'}."]),
        "limits": LIMITS,
    }

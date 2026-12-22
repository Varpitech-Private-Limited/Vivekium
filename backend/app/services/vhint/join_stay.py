"""Join and Stay: the rules, in one place (docs/spec/V_HINT_ANALYSIS.md section 18).

Pure functions, no database and no model call. This module owns:

* the locked wording (V-54) and the six drivers;
* the manager inputs: validate, merge, and what the role lock still needs;
* the candidate's questions and the validation of one answer;
* the protected-topic scrub (V-57) and the section's banned words;
* the grades, decided here from the facts (S-01: a model never chooses one);
* the tenure rows and their source tag, resolved when the report is read.

DRAFT RULES. The grading rules are the owner's draft (O-J1, still open) and
are built as written in section 18.6. A grade is a word; the counts that make
it never leave this module.

Refusals raise `JoinStayRefused`, a ValueError carrying the server's plain
sentence. `job_settings` cannot be imported here (it imports this module), so
the caller turns it into `SettingsRefused` for the settings routes and into a
422 for the candidate route.
"""
from __future__ import annotations

import re
import statistics
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any

from app.services import rating
from app.services.bgv_runs import EMPLOYER_CONFIRMED
from app.services.vhint import facts as vhint_facts
from app.services.vhint import spec
from app.services.vhint.text_rules import EM_DASH, word_count

# ── Locked wording (V-54): used exactly, on screen and in the PDF ────────────

SECTION_KEY = "join_stay"
TITLE = "Join and Stay"
JOIN_LINE = "Likely to join"
FOOTNOTE = "Based on what the candidate told us. Not a promise."
REASONS_LABEL = "As the candidate stated them. Not verified."
#: W-87: each of the two paragraphs is detailed, at least this many words.
PARAGRAPH_MIN_WORDS = 675
NEXT_QUESTION_MIN = 2
NEXT_QUESTION_MAX = 3
NEXT_QUESTION_WORD_LIMIT = 20

#: Grades, best first. Words only. A line with no answer reads NOT_ASSESSED.
GRADES: tuple[str, ...] = rating.PARAMETER_GRADES
NOT_ASSESSED = spec.NOT_ASSESSED

FIT_FITS = "Fits"
FIT_PARTLY = "Partly fits"
FIT_FALLS_SHORT = "Falls short"
FITS: tuple[str, ...] = (FIT_FITS, FIT_PARTLY, FIT_FALLS_SHORT)

OFFERED = "Offered"
PARTLY = "Partly"
NOT_OFFERED = "Not offered"
LEVELS: tuple[str, ...] = (OFFERED, PARTLY, NOT_OFFERED)
_LEVEL_FIT = {OFFERED: FIT_FITS, PARTLY: FIT_PARTLY, NOT_OFFERED: FIT_FALLS_SHORT}

#: The six drivers, in their fixed order.
DRIVERS: tuple[tuple[str, str], ...] = (
    ("growth", "Growth"),
    ("scope", "Scope"),
    ("pay_path", "Pay path"),
    ("manager_style", "Manager style"),
    ("learning", "Learning"),
    ("location_flexibility", "Location or flexibility"),
)
DRIVER_KEYS: tuple[str, ...] = tuple(key for key, _ in DRIVERS)
DRIVER_LABELS: dict[str, str] = dict(DRIVERS)

SOURCE_CANDIDATE = "From the candidate"
SOURCE_EMPLOYER = "Confirmed by employer"

#: A section ban (build decision 2): never in a paragraph or a question.
_SECTION_BANNED = re.compile(
    r"\b(?:predict(?:s|ed|ing|ion|ions)?|match(?:es|ed|ing)?|scor(?:e|es|ed|ing))\b",
    re.IGNORECASE,
)


def stay_line(horizon_years: int) -> str:
    """"Likely to stay for 3 years"; "1 year" when the horizon is one."""
    return f"Likely to stay for {horizon_years} {'year' if horizon_years == 1 else 'years'}"


def banned_word(text: str | None) -> str | None:
    """The first word of prediction, predict, match, matching, score (and their
    forms) found in `text`, else None. For paragraphs and next-round questions."""
    found = _SECTION_BANNED.search(text or "")
    return found.group(0) if found else None


class JoinStayRefused(ValueError):
    """A write the rules refuse. The message is the sentence shown to the person."""


# ── Protected topics (V-57, build decision 6) ────────────────────────────────

#: Marital status, marriage, spouse, family plans, pregnancy, children, age,
#: health, illness, disability, religion, caste. Whole words; "health" only in
#: the senses that state somebody's health, so "health insurance" is kept.
_PROTECTED = re.compile(
    r"\b(?:"
    r"marital|married|unmarried|marriage|marry|wedding|spouse|wife|husband|fianc\w+"
    r"|family\s+plan(?:s|ning)?|start(?:ing)?\s+a\s+family|pregnan\w+|expecting\s+a\s+baby"
    r"|maternity|paternity|baby|newborn|toddler|child|children|kids?|son|daughter"
    r"|age|aged|years?\s+old"
    r"|(?:my|his|her|their|mental|physical|poor|bad|ill|ongoing)\s+health|health\s+(?:issues?|problems?|conditions?|reasons?|concerns?|grounds?)"
    r"|ill|illness|sick|sickness|disease|cancer|diabet\w+|surgery|chronic|medical\s+(?:condition|reasons?|leave|issues?)"
    r"|disab\w+|handicap\w*"
    r"|relig\w+|caste|church|temple|mosque|hindu|muslim|christian|sikh"
    r")\b",
    re.IGNORECASE,
)
_SENTENCE_BREAK = re.compile(r"(?<=[.!?])\s+|\n+")


def mentions_protected_topic(text: str | None) -> bool:
    return bool(_PROTECTED.search(text or ""))


def scrub(text: str | None) -> str:
    """The text with every sentence that names a protected topic removed, and
    the em dash made a hyphen (CLAUDE.md rule 7). Never reworded."""
    kept = [
        sentence.strip()
        for sentence in _SENTENCE_BREAK.split((text or "").replace(EM_DASH, "-"))
        if sentence.strip() and not _PROTECTED.search(sentence)
    ]
    return " ".join(kept)


# ── Small validators ─────────────────────────────────────────────────────────

_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
_MONTH = re.compile(r"(\d{4})-(0[1-9]|1[0-2])")


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _int_in(value: Any, low: int, high: int, refusal: str) -> int:
    if not _is_int(value) or not low <= value <= high:
        raise JoinStayRefused(refusal)
    return value


def _date(value: Any, refusal: str) -> str:
    if not isinstance(value, str) or not _DATE.fullmatch(value.strip()):
        raise JoinStayRefused(refusal)
    try:
        date.fromisoformat(value.strip())
    except ValueError as exc:
        raise JoinStayRefused(refusal) from exc
    return value.strip()


def _month(value: Any, refusal: str) -> str:
    if not isinstance(value, str) or not _MONTH.fullmatch(value.strip()):
        raise JoinStayRefused(refusal)
    return value.strip()


def _text(value: Any, *, limit: int, what: str) -> str:
    """A manager's text: trimmed, at most `limit` words, no em dash."""
    if not isinstance(value, str):
        raise JoinStayRefused(f"{what} must be text.")
    cleaned = value.strip()
    if EM_DASH in cleaned:
        raise JoinStayRefused(f"Remove the long dash from {what[0].lower()}{what[1:]}.")
    if word_count(cleaned) > limit:
        raise JoinStayRefused(f"Keep {what[0].lower()}{what[1:]} to {limit} words or fewer.")
    return cleaned


# ── Manager inputs (V-55) ────────────────────────────────────────────────────

HORIZON_RANGE = (1, 40)
NOTICE_RANGE = (0, 365)
DECISION_DAYS_RANGE = (0, 90)
EXAMPLE_WORD_LIMIT = 25
NOTE_WORD_LIMIT = 60

#: field -> the phrase the lock refusal uses when it is missing.
_REQUIRED: tuple[tuple[str, str], ...] = (
    ("stay_horizon_years", "how many years you want the person to stay"),
    ("needed_by_date", "the date you need the person in the seat"),
    ("max_notice_days", "the longest notice period you can accept"),
    ("notice_buyout_allowed", "whether you will buy out a notice period"),
    ("decision_days_after_final_round", "how quickly you can decide after the final round"),
)
_KEYS = {
    *(key for key, _ in _REQUIRED),
    "notice_buyout_limit_inr", "role_offer", "past_leavers_note", "retention_note",
}


def _clean_role_offer(raw: Any, current: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    if not isinstance(raw, Mapping):
        raise JoinStayRefused("Say, for each of the six, whether the role offers it.")
    merged = {key: dict(value) for key, value in current.items()}
    for key, entry in raw.items():
        if key not in DRIVER_LABELS:
            raise JoinStayRefused("Unknown driver. Use growth, scope, pay path, manager style, learning, or location or flexibility.")
        label = DRIVER_LABELS[key]
        if entry is None:
            merged.pop(key, None)
            continue
        if not isinstance(entry, Mapping) or set(entry) - {"level", "example"}:
            raise JoinStayRefused(f"Give a level and an optional example for {label}.")
        combined = {**merged.get(key, {}), **entry}
        if combined.get("level") not in LEVELS:
            raise JoinStayRefused(f"Choose Offered, Partly or Not offered for {label}.")
        example = combined.get("example")
        cleaned: dict[str, Any] = {"level": combined["level"], "example": None}
        if example is not None and str(example).strip():
            cleaned["example"] = _text(
                example, limit=EXAMPLE_WORD_LIMIT, what=f"The example for {label}"
            )
        merged[key] = cleaned
    return {key: merged[key] for key in DRIVER_KEYS if key in merged}


def merge_inputs(current: Mapping[str, Any] | None, patch: Mapping[str, Any]) -> dict[str, Any]:
    """Validate `patch` (partial) and merge it onto `current`. Returns the new
    stored object; a key set to None is cleared; `role_offer` merges per driver.

    The result may still be incomplete: `missing_for_lock` says what the lock
    needs. Raises `JoinStayRefused`."""
    if not isinstance(patch, Mapping):
        raise JoinStayRefused("Join and Stay answers must be an object.")
    unknown = set(patch) - _KEYS
    if unknown:
        raise JoinStayRefused(f"Unknown Join and Stay field: {sorted(unknown)[0]}.")
    out: dict[str, Any] = {k: v for k, v in (current or {}).items() if v is not None}
    for key, value in patch.items():
        if value is None or (isinstance(value, str) and not value.strip()):
            out.pop(key, None)
            continue
        if key == "stay_horizon_years":
            out[key] = _int_in(value, *HORIZON_RANGE, "Choose a number of years from 1 to 40.")
        elif key == "needed_by_date":
            out[key] = _date(value, "Give the date you need the person as YYYY-MM-DD.")
        elif key == "max_notice_days":
            out[key] = _int_in(value, *NOTICE_RANGE, "The longest notice period is 0 to 365 days.")
        elif key == "decision_days_after_final_round":
            out[key] = _int_in(
                value, *DECISION_DAYS_RANGE, "Days to decide after the final round is 0 to 90."
            )
        elif key == "notice_buyout_allowed":
            if not isinstance(value, bool):
                raise JoinStayRefused("Say yes or no: will you buy out a notice period?")
            out[key] = value
        elif key == "notice_buyout_limit_inr":
            if not _is_int(value) or value < 0:
                raise JoinStayRefused("The buy-out limit is a whole amount in rupees, 0 or more.")
            out[key] = value
        elif key == "role_offer":
            out[key] = _clean_role_offer(value, out.get("role_offer", {}))
        else:  # past_leavers_note, retention_note
            label = "The note on people who left" if key == "past_leavers_note" else "The note on what keeps people"
            out[key] = _text(value, limit=NOTE_WORD_LIMIT, what=label)
    if out.get("notice_buyout_allowed") is False:
        out.pop("notice_buyout_limit_inr", None)
    return out


def missing_for_lock(
    inputs: Mapping[str, Any] | None, pay_min_inr: int | None, pay_max_inr: int | None
) -> list[str]:
    """What the role lock still needs, as phrases (V-55). Empty when ready."""
    inputs = inputs or {}
    missing: list[str] = []
    if pay_min_inr is None or pay_max_inr is None:
        missing.append("the pay range")
    missing += [phrase for key, phrase in _REQUIRED if inputs.get(key) is None]
    offers = inputs.get("role_offer") or {}
    missing += [
        f"what the role offers for {label.lower()}"
        for key, label in DRIVERS
        if (offers.get(key) or {}).get("level") not in LEVELS
    ]
    return missing


def lock_refusal(missing: list[str]) -> str:
    """"Answer the Join and Stay questions before locking: ..." (V-55)."""
    listed = (
        missing[0] if len(missing) == 1 else ", ".join(missing[:-1]) + " and " + missing[-1]
    )
    return f"Answer the Join and Stay questions before locking: {listed}."


def is_complete(inputs: Mapping[str, Any] | None) -> bool:
    """True when every required input and all six role offers are set (the pay
    range is a separate job setting). Siddhi writes the section only then."""
    return not [m for m in missing_for_lock(inputs, 0, 0)]


# ── Candidate questions (V-56) ───────────────────────────────────────────────

INTRO = (
    "A few questions about joining and staying. Answer in your own words. "
    "You can skip any question."
)
SECTION_JOIN = "About joining"
SECTION_STAY = "About staying"
TEXT_WORD_LIMIT = 120
REASON_WORD_LIMIT = 60
MAX_PAST_JOBS = 5

NEGOTIABLE: tuple[str, ...] = ("Yes", "No")
OFFER_STATUS: tuple[str, ...] = ("None", "In progress", "Holding")
COUNTER_OFFER: tuple[str, ...] = ("Would stay", "Would consider", "Would leave")
ENDED_BY: tuple[str, ...] = ("My choice", "Layoff or closure", "Contract ended", "Career break")
_BY_CHOICE = "My choice"

#: key, section, exact text, kind, options (choice only). Asked in this order.
_QUESTIONS: tuple[tuple[str, str, str, str, tuple[str, ...] | None], ...] = (
    ("notice", SECTION_JOIN, "What is your notice period? Can it be shortened or bought out?", "notice", None),
    ("other_offers", SECTION_JOIN, "Are you in other interviews, or holding other offers? When will you decide?", "other_offers", None),
    ("reason_looking_now", SECTION_JOIN, "Why are you looking now?", "text", None),
    ("counter_offer", SECTION_JOIN, "If your employer offers you more to stay, what would you do?", "choice", COUNTER_OFFER),
    ("interest_in_role", SECTION_JOIN, "What attracts you to this role?", "text", None),
    ("earliest_join_date", SECTION_JOIN, "When could you realistically join?", "date", None),
    ("keep_words", SECTION_STAY, "What would keep you in a job for many years?", "text", None),
    ("top_drivers", SECTION_STAY, "Of growth, scope, pay path, manager style, learning, and location or flexibility, which three matter most to you?", "drivers", None),
    ("past_jobs", SECTION_STAY, "Why did you leave each of your last few jobs?", "past_jobs", None),
    ("want_next_3_years", SECTION_STAY, "Where do you want to be in three years?", "text", None),
    ("leave_in_first_year", SECTION_STAY, "What would make you leave within the first year?", "text", None),
)
QUESTION_KEYS: tuple[str, ...] = tuple(q[0] for q in _QUESTIONS)
#: The five answers the join grade reads (reason_looking_now is not graded).
JOIN_GRADED: tuple[str, ...] = (
    "notice", "other_offers", "counter_offer", "interest_in_role", "earliest_join_date",
)


def questions() -> list[dict[str, Any]]:
    """The question list for the candidate, as the route returns it."""
    return [
        {"key": key, "section": section, "text": text, "kind": kind}
        | ({"options": list(options)} if options else {})
        for key, section, text, kind, options in _QUESTIONS
    ]


def _own_words(value: Any, what: str, limit: int = TEXT_WORD_LIMIT) -> str:
    if not isinstance(value, str):
        raise JoinStayRefused(f"Write {what} in your own words.")
    if word_count(value) > limit:
        raise JoinStayRefused(f"Keep {what} to {limit} words or fewer.")
    return scrub(value)


def _one_of(value: Any, options: tuple[str, ...], refusal: str) -> str:
    if value not in options:
        raise JoinStayRefused(refusal)
    return value


def _clean_past_job(raw: Any) -> dict[str, str]:
    if not isinstance(raw, Mapping):
        raise JoinStayRefused("Each job needs an employer, dates, a reason and how it ended.")
    employer = str(raw.get("employer") or "").strip().replace(EM_DASH, "-")
    if not employer or len(employer) > 120:
        raise JoinStayRefused("Give the employer's name for each job, in 120 characters or fewer.")
    start = _month(raw.get("from"), "Give the month you started as YYYY-MM.")
    end = _month(raw.get("to"), "Give the month you left as YYYY-MM.")
    if end < start:
        raise JoinStayRefused("The month you left is before the month you started.")
    return {
        "employer": employer,
        "from": start,
        "to": end,
        "reason": _own_words(raw.get("reason"), "the reason for leaving", REASON_WORD_LIMIT),
        "ended_by": _one_of(
            raw.get("ended_by"), ENDED_BY,
            "Say how it ended: My choice, Layoff or closure, Contract ended, or Career break.",
        ),
    }


def clean_answer(key: str, answer: Any) -> dict[str, Any]:
    """Validate one answer and return what is stored. None (or a stored skip) is
    a skip, never guessed. Free text is scrubbed of protected topics on write.
    Raises `JoinStayRefused` with a plain sentence."""
    kind = {q[0]: q[3] for q in _QUESTIONS}.get(key)
    if kind is None:
        raise JoinStayRefused("That question is not part of this step.")
    if answer is None or answer == {"skipped": True}:
        return {"skipped": True}
    if not isinstance(answer, Mapping):
        raise JoinStayRefused("Send the answer as an object, or null to skip.")
    if key == "notice":
        return {
            "notice_days": _int_in(
                answer.get("notice_days"), *NOTICE_RANGE, "Give your notice period in days, 0 to 365."
            ),
            "negotiable": _one_of(
                answer.get("negotiable"), NEGOTIABLE, "Say Yes or No: can the notice be shortened or bought out?"
            ),
        }
    if key == "other_offers":
        status = _one_of(
            answer.get("status"), OFFER_STATUS, "Say None, In progress or Holding for other offers."
        )
        decision = answer.get("decision_date")
        return {
            "status": status,
            "decision_date": None
            if status == "None" or decision in (None, "")
            else _date(decision, "Give the decision date as YYYY-MM-DD."),
        }
    if key == "counter_offer":
        return {
            "stance": _one_of(
                answer.get("stance"), COUNTER_OFFER, "Choose Would stay, Would consider or Would leave."
            )
        }
    if key == "earliest_join_date":
        return {"date": _date(answer.get("date"), "Give the date as YYYY-MM-DD.")}
    if key == "top_drivers":
        drivers = answer.get("drivers")
        if (
            not isinstance(drivers, list)
            or not 1 <= len(drivers) <= 3
            or len(set(drivers)) != len(drivers)
            or any(d not in DRIVER_LABELS for d in drivers)
        ):
            raise JoinStayRefused("Choose one to three different drivers from the six.")
        return {"drivers": list(drivers)}
    if key == "past_jobs":
        jobs = answer.get("jobs")
        if not isinstance(jobs, list) or not 1 <= len(jobs) <= MAX_PAST_JOBS:
            raise JoinStayRefused(f"Add one to {MAX_PAST_JOBS} jobs, or skip this question.")
        return {"jobs": [_clean_past_job(job) for job in jobs]}
    return {"text": _own_words(answer.get("text"), "your answer")}


def answered(answers: Mapping[str, Any] | None, key: str) -> dict[str, Any] | None:
    """The stored answer for `key`, or None when skipped or never given."""
    value = (answers or {}).get(key)
    return value if isinstance(value, Mapping) and not value.get("skipped") else None


def own_words(answers: Mapping[str, Any] | None) -> str | None:
    """What would keep the candidate in a job, in their words (kept beside the
    driver mapping)."""
    text = (answered(answers, "keep_words") or {}).get("text")
    return text or None


# ── Grading (code; the owner's draft, O-J1) ──────────────────────────────────

LINES_UP = "Lines up"
OPEN = "Open"
CONFLICT = "Conflict"
NOT_COUNTED = "Not counted"


@dataclass(frozen=True)
class Fact:
    """One fact: its state, and a plain sentence for the model. The sentence
    carries no pay amount and no buy-out limit (A-09)."""

    key: str
    state: str
    word: str


@dataclass(frozen=True)
class JoinResult:
    grade: str
    facts: tuple[Fact, ...]


@dataclass(frozen=True)
class StayResult:
    grade: str
    facts: tuple[Fact, ...]
    #: [{"key", "label", "fit"}] in the candidate's order, for the report.
    drivers: tuple[dict[str, str], ...]


def grade_from_counts(conflicts: int, opens: int) -> str:
    """No conflict and nothing open: Very High. No conflict, one open: High.
    Two or more conflicts: Low. Anything else: Medium."""
    if conflicts >= 2:
        return GRADES[3]
    if conflicts == 0 and opens == 0:
        return GRADES[0]
    if conflicts == 0 and opens == 1:
        return GRADES[1]
    return GRADES[2]


def _count(items: Iterable[Fact]) -> tuple[int, int]:
    counted = [fact.state for fact in items]
    return counted.count(CONFLICT), counted.count(OPEN)


def _notice_fact(answers: Mapping[str, Any] | None, inputs: Mapping[str, Any], today: date) -> Fact:
    notice = answered(answers, "notice")
    if notice is None:
        return Fact("notice", OPEN, "The candidate did not answer about notice")
    days = notice["notice_days"]
    joined = answered(answers, "earliest_join_date")
    earliest = date.fromisoformat(joined["date"]) if joined else today + timedelta(days=days)
    needed = date.fromisoformat(inputs["needed_by_date"])
    too_long = days > inputs["max_notice_days"]
    too_late = earliest > needed
    stated = f"Notice of {days} days; earliest join date {earliest.isoformat()}"
    if not too_long and not too_late:
        return Fact("notice", LINES_UP, f"{stated}, within what the role needs")
    gap = "longer than the role can accept" if too_long else "after the date the role needs"
    if inputs.get("notice_buyout_allowed") and notice["negotiable"] == "Yes":
        return Fact(
            "notice", LINES_UP,
            f"{stated}, {gap}; a buy-out is allowed and the candidate says the notice is negotiable",
        )
    if notice["negotiable"] == "Yes":
        return Fact("notice", OPEN, f"{stated}, {gap}; the candidate says the notice is negotiable")
    return Fact("notice", CONFLICT, f"{stated}, {gap}; the candidate says the notice is not negotiable")


def _offers_fact(answers: Mapping[str, Any] | None) -> Fact:
    offers = answered(answers, "other_offers")
    if offers is None:
        return Fact("other_offers", OPEN, "The candidate did not answer about other offers")
    if offers["status"] == "None":
        return Fact("other_offers", LINES_UP, "The candidate has no other offer or interview in progress")
    when = f"; decision expected {offers['decision_date']}" if offers.get("decision_date") else ""
    what = "holding another offer" if offers["status"] == "Holding" else "in other interviews"
    return Fact("other_offers", OPEN, f"The candidate is {what}{when}")


_COUNTER_FACT = {
    "Would leave": (LINES_UP, "Would leave if the current employer offers more"),
    "Would consider": (OPEN, "Would consider staying if the current employer offers more"),
    "Would stay": (CONFLICT, "Would stay if the current employer offers more"),
}


def _counter_fact(answers: Mapping[str, Any] | None) -> Fact:
    counter = answered(answers, "counter_offer")
    if counter is None:
        return Fact("counter_offer", OPEN, "The candidate did not answer about a counter-offer")
    state, word = _COUNTER_FACT[counter["stance"]]
    return Fact("counter_offer", state, word)


def _pay_fact(pay_fit: str | None) -> Fact | None:
    if pay_fit in (None, vhint_facts.NOT_SET):
        return None
    if pay_fit in (vhint_facts.WITHIN_RANGE, vhint_facts.BELOW_RANGE):
        return Fact("pay", LINES_UP, f"The pay ask is {pay_fit.lower()}")
    return Fact("pay", OPEN, f"The pay ask: {pay_fit.lower()}")


def grade_join(
    answers: Mapping[str, Any] | None,
    inputs: Mapping[str, Any],
    *,
    pay_fit: str | None,
    today: date,
) -> JoinResult:
    """The join line. `pay_fit` is `facts.expected_pay.vs_requirement`. Not
    assessed when the candidate skipped all five join questions."""
    if not any(answered(answers, key) for key in JOIN_GRADED):
        return JoinResult(NOT_ASSESSED, ())
    interest = answered(answers, "interest_in_role")
    items = [
        _notice_fact(answers, inputs, today),
        _offers_fact(answers),
        _counter_fact(answers),
        Fact("interest_in_role", LINES_UP, "The candidate says what attracts them to the role")
        if interest
        else Fact("interest_in_role", OPEN, "The candidate did not say what attracts them to the role"),
    ]
    pay = _pay_fact(pay_fit)
    if pay is not None:
        items.append(pay)
    return JoinResult(grade_from_counts(*_count(items)), tuple(items))


def tenure_months(answers: Mapping[str, Any] | None) -> list[int]:
    """Months in each past job the candidate left by their own choice, with a
    valid from and to. A layoff, closure, contract end or career break is
    never counted (V-57)."""
    months: list[int] = []
    for job in (answered(answers, "past_jobs") or {}).get("jobs", []):
        if job.get("ended_by") != _BY_CHOICE:
            continue
        start, end = _MONTH.fullmatch(str(job.get("from"))), _MONTH.fullmatch(str(job.get("to")))
        if start and end:
            length = (int(end[1]) - int(start[1])) * 12 + int(end[2]) - int(start[2])
            if length >= 0:
                months.append(length)
    return months


def _years_phrase(months: float) -> str:
    if months < 12:
        return "under a year"
    years = int(months / 12 + 0.5)
    return f"about {years} {'year' if years == 1 else 'years'}"


def grade_stay(answers: Mapping[str, Any] | None, inputs: Mapping[str, Any]) -> StayResult:
    """The stay line. Not assessed when no driver was chosen (tenure alone
    never decides). Tenure is never a conflict."""
    chosen = (answered(answers, "top_drivers") or {}).get("drivers", [])
    offers = inputs.get("role_offer") or {}
    drivers: list[dict[str, str]] = []
    items: list[Fact] = []
    for key in chosen:
        level = (offers.get(key) or {}).get("level")
        if level not in _LEVEL_FIT:
            continue
        fit = _LEVEL_FIT[level]
        drivers.append({"key": key, "label": DRIVER_LABELS[key], "fit": fit})
        state = {FIT_FITS: LINES_UP, FIT_PARTLY: OPEN, FIT_FALLS_SHORT: CONFLICT}[fit]
        items.append(Fact(f"driver:{key}", state, f"{DRIVER_LABELS[key]}: the role offers it ({level.lower()})"))
    if not drivers:
        return StayResult(NOT_ASSESSED, (), ())
    months = tenure_months(answers)
    if months:
        median = statistics.median(months)
        horizon = inputs["stay_horizon_years"]
        items.append(
            Fact(
                "tenure",
                LINES_UP if median >= horizon * 12 else OPEN,
                f"Jobs the candidate left by choice lasted {_years_phrase(median)}; "
                f"the role asks for {horizon} {'year' if horizon == 1 else 'years'}",
            )
        )
    return StayResult(grade_from_counts(*_count(items)), tuple(items), tuple(drivers))


# ── Tenure rows and their source tag (build decision 7) ──────────────────────


def tenure_rows(answers: Mapping[str, Any] | None) -> list[dict[str, str]]:
    """The past jobs as the report shows them, every one tagged "From the
    candidate". Reasons are the candidate's, as stated."""
    return [
        {
            "employer": job["employer"],
            "from": job["from"],
            "to": job["to"],
            "reason": job["reason"],
            "source": SOURCE_CANDIDATE,
        }
        for job in (answered(answers, "past_jobs") or {}).get("jobs", [])
    ]


def _norm(name: Any) -> str:
    return str(name or "").strip().casefold()


def confirmed_employers(bgv_section: Mapping[str, Any] | None) -> set[str]:
    """Normalised names of the BGV employers whose status is "Employer confirmed"."""
    return {
        _norm(employer.get("name"))
        for employer in (bgv_section or {}).get("employers", [])
        if employer.get("status") == EMPLOYER_CONFIRMED
    }


def resolve_tenure_sources(
    content: Mapping[str, Any] | None, bgv_section: Mapping[str, Any] | None
) -> dict[str, Any] | None:
    """A copy of the stored `join_stay` content with each tenure row's source
    resolved now (the analysis row is insert-only): "Confirmed by employer"
    when its employer matches a confirmed BGV employer, else "From the
    candidate". None stays None."""
    if content is None:
        return None
    confirmed = confirmed_employers(bgv_section)
    stay = dict(content.get("stay") or {})
    stay["tenure"] = [
        {**row, "source": SOURCE_EMPLOYER if _norm(row.get("employer")) in confirmed else SOURCE_CANDIDATE}
        for row in stay.get("tenure", [])
    ]
    return {**content, "stay": stay}

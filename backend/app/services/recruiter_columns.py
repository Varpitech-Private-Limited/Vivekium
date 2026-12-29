"""Derived recruiter words, deterministic and with no model call.

* CTC Match      - the candidate's expected CTC against a stated range, read by
                   Yukti's application-answer words (`yukti.answers`)
* Notice Period  - the candidate's stated notice, bucketed (`yukti.answers`)
* Compensation   - the Candidates list's column (build document 2026-12-27,
                   section 10): expected pay against the job's budget and the
                   limit the company sets above it
* Expected pay   - the amount parser every pay word reads (`parse_ctc_rupees`)
                   and the resume's own statement of expected pay, read by
                   code at parse time (`stated_expected_pay`)

EVERY FUNCTION RETURNS A WORD OR None. Nothing here guesses, rounds a guess, or
substitutes a default, because each of these words sits beside a hiring
decision. Nothing here scores or ranks: the recruiter reads the word and
decides. THERE IS NO NUMBER ON THE LIST: these are words.
"""
from __future__ import annotations

import math
import re
from typing import Any

# ── CTC Match ────────────────────────────────────────────────────────────────

#: The three words the brief specifies, exactly.
CTC_WITHIN = "Within range"
CTC_ABOVE = "Above range"
CTC_BELOW = "Below range"

#: One lakh, the unit "4 LPA" and "12L" are stated in; one crore, "1.15 Cr".
_LAKH = 100_000
_CRORE = 10_000_000
#: No annual pay is above this. A larger "amount" is a typo or a hostile
#: string of digits, and is read as no amount rather than as a comparison.
_MAX_CTC_RUPEES = 100 * _CRORE

#: A number with optional Indian digit grouping, optionally followed by a
#: crore or lakh/LPA marker. `4,00,000`, `400000`, `4 LPA`, `4.5lpa`, `12L`,
#: `12 lakhs`, `1.15 crore`, `1.15 Cr.`, `1,15,00,000`.
_CTC_PATTERN = re.compile(
    # The comma-grouped alternative REQUIRES a comma (`+`, not `*`): with `*`
    # it also matched the first three digits of a plain "400000" and read four
    # lakh as four hundred.
    r"(?P<number>\d{1,3}(?:,\d{2,3})+(?:\.\d+)?|\d+(?:\.\d+)?)"
    r"\s*(?P<unit>crores?|cr\b|lpa|lakhs?|lacs?|l\b)?",
    re.IGNORECASE,
)


def parse_ctc_rupees(raw: Any) -> int | None:
    """A candidate-typed CTC as annual rupees, or None.

    The application form deliberately accepts free text (the hint says the
    field is never scored), so "4 LPA", "4,00,000" and "400000" are all real
    answers. The heuristic for a bare number: anything under 1000 is read as
    lakhs, because nobody's annual CTC is 12 rupees and nobody writes
    12,00,000 as "12" meaning rupees. A crore marker ("1.15 crore", "1.15 Cr")
    is read as crores: before it was, "1.15 crore" read as 1.15 lakh.
    """
    if raw is None:
        return None
    text = str(raw).strip()
    if not text:
        return None
    match = _CTC_PATTERN.search(text)
    if match is None:
        return None
    try:
        value = float(match.group("number").replace(",", ""))
    except ValueError:  # a comma pattern the regex admitted but float refuses
        return None
    if value <= 0:
        return None
    unit = (match.group("unit") or "").lower()
    if unit.startswith("cr"):
        value *= _CRORE
    elif unit or value < 1000:
        value *= _LAKH
    if not math.isfinite(value) or value > _MAX_CTC_RUPEES:
        return None  # hundreds of digits float to inf, and int(inf) raises
    return int(round(value))  # 1.15 * one crore is 11499999.99... in floats


#: Where `resume_parsing` stores what `stated_expected_pay` read, on the
#: profile's `parsed_fields_json`. Written by code, never by the model. The
#: name carries "pay", so `compensation_guard.strip_keys` drops it from any
#: structured data a prompt builder is handed.
RESUME_EXPECTED_PAY_KEY = "stated_expected_pay"

#: A resume's own statement of the pay it expects: a label, then an amount on
#: the same line. "Current CTC" is not a label here: it is not what they expect.
_EXPECTED_PAY = re.compile(
    r"(?<![a-z])(?:"
    r"expected\s+(?:pay|ctc|c\.\s?t\.\s?c\.?|salary|compensation|package|remuneration)"
    r"|(?:salary|pay|ctc|compensation)\s+expectations?"
    r"|expectations?"
    r")(?![a-z])"
    r"[^\S\n]*(?:\([^)\n]{0,30}\))?[^\w\n\u20b9]{0,4}(?:(?:is|of|would\s+be)[^\S\n]+)?"
    # Digit runs are bounded: a resume is untrusted text of any length.
    r"(?P<amount>(?:(?:rs\.?|inr)[^\S\n]*|\u20b9[^\S\n]*)?\d[\d,]{0,14}(?:\.\d{1,4})?(?![\d,]*\d|\.\d)"
    r"(?:[^\S\n]*(?:-|to)[^\S\n]*\d[\d,]{0,14}(?:\.\d{1,4})?(?![\d,]*\d|\.\d))?"
    r"(?:[^\S\n]*(?:crores?|cr\b\.?|lakhs?|lacs?|lpa|l\b))?"
    r"(?:[^\S\n]*(?:per\s+annum|p\.\s?a\.?|per\s+year|annually))?)",
    re.IGNORECASE,
)


def stated_expected_pay(resume_text: Any) -> str | None:
    """The expected pay a resume states, as written ("Rs 1.15 crore"), or None.

    Deterministic, no model call: pay never reaches a model, so the resume is
    read here, by code, once at parse time. Only an expectation counts; a
    resume that states its current CTC alone states no expected pay.
    """
    if not resume_text:
        return None
    match = _EXPECTED_PAY.search(str(resume_text))
    return match.group("amount").strip().rstrip(",") if match else None


def ctc_match(expected_ctc: Any, compensation: Any) -> str | None:
    """Within / Above / Below the job's declared range, or None.

    Reads the canonical `ctc_min` / `ctc_max` keys the compensation editor
    writes. A job with no range, or a candidate answer that does not parse,
    is None: rendering "Within range" against a range that does not exist
    would be a comparison the data cannot support.

    Boundaries are inclusive (house rule 8): an expectation exactly at
    `ctc_max` is within the range, ties go to the candidate.
    """
    if not isinstance(compensation, dict):
        return None
    lo = compensation.get("ctc_min")
    hi = compensation.get("ctc_max")
    if not isinstance(lo, (int, float)) or not isinstance(hi, (int, float)):
        return None
    if lo <= 0 or hi <= 0 or hi < lo:
        return None
    expected = parse_ctc_rupees(expected_ctc)
    if expected is None:
        return None
    if expected > hi:
        return CTC_ABOVE
    if expected < lo:
        return CTC_BELOW
    return CTC_WITHIN


# ── Notice Period ────────────────────────────────────────────────────────────

#: The brief's buckets, verbatim, keyed by the application form's own options
#: (`application_validation.NOTICE_PERIOD_OPTIONS`). A form option maps to a
#: bucket HERE rather than being re-derived per client, so the form and the
#: column cannot drift. "Serving notice period" states no day count, so it is
#: shown as itself rather than forced into a numeric bucket it never claimed.
_NOTICE_BUCKETS: dict[str, str] = {
    "immediate": "Immediate",
    "15 days": "Within 30 days",
    "30 days": "Within 30 days",
    "45 days": "30 to 60 days",
    "60 days": "30 to 60 days",
    "90 days": "60 to 90 days",
    "serving notice period": "Serving notice",
}


def notice_period_bucket(raw: Any) -> str | None:
    """The brief's bucket for a stated notice period, or None.

    Falls back to parsing a bare day count for answers submitted before the
    select existed (the field was once free text), inclusive upward per house
    rule 8: exactly 30 is "Within 30 days", exactly 60 is "30 to 60 days".
    """
    if raw is None:
        return None
    text = str(raw).strip().lower()
    if not text:
        return None
    if text in _NOTICE_BUCKETS:
        return _NOTICE_BUCKETS[text]
    match = re.search(r"(\d+)", text)
    if match is None:
        return None
    days = int(match.group(1))
    if days == 0:
        return "Immediate"
    if days <= 30:
        return "Within 30 days"
    if days <= 60:
        return "30 to 60 days"
    if days <= 90:
        return "60 to 90 days"
    return "Above 90 days"


# ── Compensation (build document 2026-12-27, section 10) ────────────────────

COMPENSATION_MATCHING = "Matching"
COMPENSATION_MARGINAL = "Marginally matching"
COMPENSATION_NOT_MATCHING = "Not matching"
COMPENSATION_NOT_STATED = "Not stated"


def compensation_word(
    expected: Any, pay_max_inr: int | None, pay_limit_inr: int | None
) -> str | None:
    """The Compensation column's word for an expected pay, or None.

    Matching: within the budget (at or below its top). Marginally matching:
    above the budget, at or below the limit the company set for this job. Not
    matching: above that limit, or above the budget when no limit is set. Not
    stated: no expected pay was given (or it does not read as an amount). None
    when the job has no budget, so there is nothing to compare with.
    Boundaries are inclusive, ties go to the candidate.
    """
    if pay_max_inr is None:
        return None
    amount = parse_ctc_rupees(expected)
    if amount is None:
        return COMPENSATION_NOT_STATED
    if amount <= pay_max_inr:
        return COMPENSATION_MATCHING
    if pay_limit_inr is not None and amount <= pay_limit_inr:
        return COMPENSATION_MARGINAL
    return COMPENSATION_NOT_MATCHING

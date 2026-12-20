"""Facts for the decision (spec section 9), compared in code. No model sees pay.

Facts are not grades and never change the Overall phrase (V-10). Each is the
candidate's own answer, shown as stated, beside a WORD comparing it with what
the employer set for the job. A blank requirement reads "Job requirement not
set". Two words beyond the spec's lists, both honest states rather than
guesses: "Not answered" when the candidate gave no answer, and "Could not
compare" when the answer is not in a form the code can compare (for example
"Serving notice period" with no end date).

Government numbers are never asked (V-26); the document facts are Yes or No
for PAN, Aadhaar and PF/UAN, read from the documents the candidate ticked on
My Profile (owner 2026-12-21). ESI is not asked and not shown until the lawyer
sets the threshold its rule waits for (V-26).
"""
from __future__ import annotations

import re
from typing import Any

from app.services import application_validation as av

WITHIN_RANGE = "Within range"
ABOVE_RANGE = "Above range"
BELOW_RANGE = "Below range"
WITHIN_WINDOW = "Within the joining window"
LONGER_THAN_REQUIRED = "Longer than required"
MATCHES = "Matches"
DOES_NOT_MATCH = "Does not match"
NOT_SET = "Job requirement not set"
NOT_ANSWERED = "Not answered"
CANNOT_COMPARE = "Could not compare"
YES = "Yes"
NO = "No"

_AMOUNT = re.compile(
    r"(\d[\d,]*(?:\.\d+)?)\s*(lpa|lakhs?|lacs?|l\b|crores?|cr\b)?", re.IGNORECASE
)
_MULTIPLIER = {"l": 100_000, "lpa": 100_000, "lakh": 100_000, "lakhs": 100_000,
               "lac": 100_000, "lacs": 100_000, "cr": 10_000_000,
               "crore": 10_000_000, "crores": 10_000_000}

#: Profile-form work mode options to the job's work modes.
_WORK_MODE = {
    "work from office (wfo)": "Work from office",
    "work from home (wfh)": "Work from home",
    "hybrid (combination of wfo and wfh)": "Hybrid",
}
_ANY_WORK_MODE = "as per requirement"


def parse_inr(value: Any) -> int | None:
    """An annual amount in rupees from what a candidate typed, or None.

    Accepts "4,00,000", "400000", "Rs. 4,00,000", "4 LPA", "4.5 lakh" and
    "1.2 cr". Anything else is None, never a guess.
    """
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return int(value) if value >= 0 else None
    match = _AMOUNT.search(str(value))
    if match is None:
        return None
    number = float(match.group(1).replace(",", ""))
    unit = (match.group(2) or "").lower()
    return int(round(number * _MULTIPLIER.get(unit, 1)))


def parse_notice_days(value: Any) -> int | None:
    text = str(value or "").strip().lower()
    if not text:
        return None
    if text == "immediate":
        return 0
    match = re.fullmatch(r"(\d{1,3})\s*(days?|weeks?|months?)", text)
    if match is None:
        return None
    count = int(match.group(1))
    return count * {"d": 1, "w": 7, "m": 30}[match.group(2)[0]]


def _stated(value: Any) -> str:
    text = str(value).strip() if value is not None else ""
    return text or NOT_ANSWERED


def _pay_fact(value: Any, low: int | None, high: int | None) -> dict[str, str]:
    stated = _stated(value)
    if low is None and high is None:
        return {"value": stated, "vs_requirement": NOT_SET}
    if stated == NOT_ANSWERED:
        return {"value": stated, "vs_requirement": NOT_ANSWERED}
    amount = parse_inr(value)
    if amount is None:
        return {"value": stated, "vs_requirement": CANNOT_COMPARE}
    if high is not None and amount > high:
        word = ABOVE_RANGE
    elif low is not None and amount < low:
        word = BELOW_RANGE
    else:
        word = WITHIN_RANGE
    return {"value": stated, "vs_requirement": word}


def _notice_fact(value: Any, window_days: int | None) -> dict[str, str]:
    stated = _stated(value)
    if window_days is None:
        return {"value": stated, "vs_requirement": NOT_SET}
    if stated == NOT_ANSWERED:
        return {"value": stated, "vs_requirement": NOT_ANSWERED}
    days = parse_notice_days(value)
    if days is None:
        return {"value": stated, "vs_requirement": CANNOT_COMPARE}
    return {
        "value": stated,
        "vs_requirement": WITHIN_WINDOW if days <= window_days else LONGER_THAN_REQUIRED,
    }


def _work_fact(answer: Any, mode: str | None, location: str | None) -> dict[str, str]:
    chosen = answer if isinstance(answer, list) else ([answer] if answer else [])
    chosen = [str(option).strip() for option in chosen if str(option).strip()]
    stated = ", ".join(chosen) or NOT_ANSWERED
    if mode is None:
        return {"value": stated, "vs_requirement": NOT_SET}
    if not chosen:
        return {"value": stated, "vs_requirement": NOT_ANSWERED}
    lowered = [option.lower() for option in chosen]
    accepted = _ANY_WORK_MODE in lowered or mode in {_WORK_MODE.get(o) for o in lowered}
    requirement = f"{mode}, {location}" if location else mode
    return {
        "value": stated,
        "requirement": requirement,
        "vs_requirement": MATCHES if accepted else DOES_NOT_MATCH,
    }


def _yes_no(value: Any, yes_values: tuple[str, ...]) -> str:
    text = str(value or "").strip()
    if not text:
        return NOT_ANSWERED
    return YES if text.lower() in {v.lower() for v in yes_values} else NO


def _document_fact(ticked: Any, name: str) -> str:
    """Yes when the candidate ticked the document, No when they answered the
    list without it, Not answered when they never answered the list."""
    if not isinstance(ticked, list):
        return NOT_ANSWERED
    return YES if name in ticked else NO


def compute(
    *,
    application: dict[str, Any] | None,
    profile: dict[str, Any] | None,
    pay_min_inr: int | None,
    pay_max_inr: int | None,
    joining_window_days: int | None,
    work_mode: str | None,
    work_location: str | None,
) -> dict[str, Any]:
    """The facts block of the report. Every comparison word is from this module."""
    application = application or {}
    profile = profile or {}
    return {
        "expected_pay": _pay_fact(application.get("expected_ctc"), pay_min_inr, pay_max_inr),
        "notice": _notice_fact(application.get("notice_period"), joining_window_days),
        "work_mode_location": _work_fact(profile.get("work_mode"), work_mode, work_location),
        "current_pay": _stated(application.get("current_ctc")),
        "documents": {
            "pan": _document_fact(profile.get(av.DOCUMENTS_KEY), av.DOCUMENT_PAN),
            "aadhaar": _document_fact(profile.get(av.DOCUMENTS_KEY), av.DOCUMENT_AADHAAR),
            "pf_uan": _document_fact(profile.get(av.DOCUMENTS_KEY), av.DOCUMENT_PF_UAN),
        },
        "resignation_acceptance": _yes_no(profile.get("resignation_acceptance"), ("Yes",)),
    }

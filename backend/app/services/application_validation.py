"""What an application carries for the decision, captured never assessed (spec section 7).

OWNER 2026-12-21 (walkthrough 1): the facts that describe the CANDIDATE move
to My Profile and are answered once; the facts that describe THIS JOB stay on
the application. So:

* Profile facts: current CTC, expected CTC, notice period, earliest joining
  date and the documents the candidate holds. Asked on My Profile
  (`candidate_profile_form`), required before anybody may apply.
* Application facts: "Why does this role interest you?". Asked per job.

Every application still keeps its OWN snapshot. At apply the server copies the
profile facts and the posted application facts onto
`job_candidate_links.validation_json` (`snapshot`), so the recruiter's columns,
the report and the V-HINT facts read what was true when the candidate applied,
not a later edit of the profile.

Nothing here is scored, interpreted or judged. The recruiter sees each answer
as stated.

This module is the single source of truth for the snapshot's fields. The API,
the report's Validation section and the apply form all read it from here.
"""
from __future__ import annotations

from typing import Any

__all__ = [
    "APPLICATION_FIELDS",
    "DOCUMENTS",
    "DOCUMENTS_KEY",
    "MANDATORY_KEYS",
    "NOTICE_PERIOD_OPTIONS",
    "PROFILE_FACT_KEYS",
    "ROLE_INTEREST_MAX_CHARS",
    "ROLE_INTEREST_MIN_CHARS",
    "VALIDATION_FIELDS",
    "display_value",
    "missing_fields",
    "normalise",
    "snapshot",
]

#: The onboarding document list. The candidate ticks the ones they hold; the
#: names are stored, never a level. The V-HINT facts read PAN, Aadhaar and
#: PF/UAN from these ticks (`vhint.facts`), so those three names are load
#: bearing and pinned by a test.
DOCUMENTS: tuple[str, ...] = (
    "Aadhaar card",
    "PAN card",
    "Class X and Class XII certificates",
    "Degree certificates and consolidated marksheets",
    "Relieving or experience letters from every previous employer",
    "Latest three months of pay slips",
    "Most recent Form 16 or income tax return acknowledgement",
    "Provident Fund account number or UAN",
    "Passport size photograph",
)
DOCUMENT_AADHAAR = DOCUMENTS[0]
DOCUMENT_PAN = DOCUMENTS[1]
DOCUMENT_PF_UAN = DOCUMENTS[7]
DOCUMENTS_KEY = "documents_available"

NOTICE_PERIOD_OPTIONS: tuple[str, ...] = (
    "Immediate",
    "15 days",
    "30 days",
    "45 days",
    "60 days",
    "90 days",
    "Serving notice period",
)

#: The open-text field is the candidate's own words and is shown verbatim. The
#: floor stops a one-word answer from passing as a considered response; the
#: ceiling is a storage bound, not an editorial one.
ROLE_INTEREST_MIN_CHARS = 30
ROLE_INTEREST_MAX_CHARS = 2000

#: The profile facts, in the order the profile form asks them. Their labels and
#: inputs live in `candidate_profile_form`; this is what the snapshot copies.
PROFILE_FACT_KEYS: tuple[str, ...] = (
    "current_ctc",
    "expected_ctc",
    "notice_period",
    "joining_date",
    DOCUMENTS_KEY,
)

#: Asked on the apply form, per job.
APPLICATION_FIELDS: tuple[dict[str, Any], ...] = (
    {
        "key": "role_interest",
        "label": "Why does this role interest you?",
        "type": "textarea",
    },
)

#: Every field of the snapshot with its label, for the report. `source` says
#: where the candidate answered it.
VALIDATION_FIELDS: tuple[dict[str, Any], ...] = (
    {"key": "current_ctc", "label": "Current CTC", "source": "profile"},
    {"key": "expected_ctc", "label": "Expected CTC", "source": "profile"},
    {"key": "notice_period", "label": "Notice period", "source": "profile"},
    {"key": "joining_date", "label": "Earliest joining date", "source": "profile"},
    {"key": DOCUMENTS_KEY, "label": "Documents available", "source": "profile"},
    *({**field, "source": "application"} for field in APPLICATION_FIELDS),
)

MANDATORY_KEYS: tuple[str, ...] = tuple(field["key"] for field in VALIDATION_FIELDS)


def _documents(value: Any) -> list[str] | None:
    """The ticked documents, in list order, keeping only names on the list."""
    if not isinstance(value, list):
        return None
    ticked = {str(item) for item in value}
    return [name for name in DOCUMENTS if name in ticked]


def normalise(payload: dict[str, Any] | None) -> dict[str, Any]:
    """Trim and keep only the known keys. Unknown keys are dropped, not
    stored: this blob renders straight into the report, so it accepts exactly
    the fields defined here and nothing a caller invents. The document list
    stays a list (an empty list is an answer: none held)."""
    source = payload or {}
    out: dict[str, Any] = {}
    for key in MANDATORY_KEYS:
        value = source.get(key)
        if value is None:
            continue
        if key == DOCUMENTS_KEY:
            documents = _documents(value)
            if documents is not None:
                out[key] = documents
            continue
        text = str(value).strip()
        if text:
            out[key] = text[:ROLE_INTEREST_MAX_CHARS]
    return out


def missing_fields(payload: dict[str, Any] | None) -> list[str]:
    """Labels of the APPLICATION fields still unanswered, in form order.

    Labels rather than keys because the only caller is an error message the
    candidate reads. The profile facts are checked by the profile gate.
    """
    values = normalise(payload)
    missing = [
        field["label"] for field in APPLICATION_FIELDS if not values.get(field["key"])
    ]
    interest = values.get("role_interest", "")
    if interest and len(interest) < ROLE_INTEREST_MIN_CHARS:
        missing.append(
            "Why does this role interest you? (please write at least a sentence)"
        )
    return missing


def snapshot(profile_answers: dict[str, Any] | None, posted: dict[str, Any] | None) -> dict[str, Any]:
    """The application's `validation_json`: the profile facts as they stand
    now, plus the application fields the candidate posted. A posted value for
    a profile fact is ignored: those are answered on My Profile only."""
    profile = profile_answers or {}
    application_keys = {field["key"] for field in APPLICATION_FIELDS}
    merged = {key: profile.get(key) for key in PROFILE_FACT_KEYS}
    merged.update({k: v for k, v in (posted or {}).items() if k in application_keys})
    return normalise(merged)


def display_value(value: Any) -> str | None:
    """One stored answer as the text a recruiter reads."""
    if value is None:
        return None
    if isinstance(value, list):
        return ", ".join(str(item) for item in value) or "None of the listed documents"
    return str(value).strip() or None

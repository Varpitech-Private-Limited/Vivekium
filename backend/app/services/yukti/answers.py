"""The application answers as words, shown beside Yukti's grade and never scored.

Register S-21: compensation, notice period and document readiness stay
separate from the suitability score. Nothing here calls a model and nothing
here is ever sent to one: the expected CTC is compared with the job's range by
the same function that writes the recruiter's CTC Match column, and only the
resulting WORD travels further, into the provenance, where the projection's
"Application answers" line reads it.

ONE IMPLEMENTATION PER COMPARISON. The three answers are read through
`recruiter_columns` (`ctc_match`, `notice_period_bucket`) and the onboarding
document list the candidate ticks, so the recruiter's table and this line
can never disagree about what an answer means. A missing or unreadable answer
is simply absent.
"""
from __future__ import annotations

from types import MappingProxyType
from typing import Any, Mapping

from app.services import application_validation, recruiter_columns
from app.services.yukti import config

__all__ = ["words"]


def _document_word(raw: Any) -> str | None:
    """A word for the documents the candidate ticked, or None when the list
    was never answered. Never a count."""
    if not isinstance(raw, list):
        return None
    held = [name for name in application_validation.DOCUMENTS if name in raw]
    if len(held) == len(application_validation.DOCUMENTS):
        return "All documents available"
    return "Some documents available" if held else "No documents available"


def words(validation_json: Any, compensation_json: Any) -> Mapping[str, str]:
    """Each answered part mapped to the WORD it produced ("Within range",
    "Within 30 days", "All documents available"): never the stated amount, never
    the job's range."""
    if not isinstance(validation_json, dict):
        return MappingProxyType({})
    found: dict[str, str] = {}
    ctc = recruiter_columns.ctc_match(validation_json.get("expected_ctc"), compensation_json)
    if ctc is not None:
        found[config.VALIDATION_CTC] = ctc
    notice = recruiter_columns.notice_period_bucket(validation_json.get("notice_period"))
    if notice is not None:
        found[config.VALIDATION_NOTICE] = notice
    documents = _document_word(validation_json.get(application_validation.DOCUMENTS_KEY))
    if documents is not None:
        found[config.VALIDATION_DOCUMENTS] = documents
    return MappingProxyType(found)

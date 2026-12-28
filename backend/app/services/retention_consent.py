"""Candidate data-retention consent (Consent & Privacy spec, 2026-09-05).

One consent read here, stored on the `candidates` row beside the databank
consent it extends:

  * ``retain_assessment_consent``: retain the completed assessment (the V-HINT
    Analysis and its underlying record) for future jobs, or for this job only.

(The video consent column stays for rows written earlier; there is no video
any more, owner 2026-12-28, so nothing reads it.)

Semantics of each stored value:

  * ``True``  means retain for future jobs.
  * ``False`` means this job only.
  * ``NULL``  means the candidate was never asked, and is treated exactly as
    ``False``: the safe direction. Absence of consent is never consent.

The spec (Consent & Privacy, "How it would work") wires the flag straight into
client-portal permission logic: **Download is enabled if Yes, View-only if
No.** On-screen viewing is unchanged either way; only the taking-a-copy verb
is gated. These helpers are that permission logic, in one place, so the PDF
route and the report serializer cannot drift apart on what a NULL means.

The helpers are pure functions over the candidate row. They accept ``None``
for the candidate itself because a report can outlive a deleted candidate
record, and a record that can no longer answer "did they consent?" must read
as "no".
"""
from __future__ import annotations

from typing import Any


def _explicitly_true(value: Any) -> bool:
    """True only for a stored, explicit ``True``. None and False both refuse."""
    return value is True


def assessment_download_allowed(candidate: Any) -> bool:
    """May a client-portal user DOWNLOAD this candidate's assessment report?

    Reads ``candidates.retain_assessment_consent``. True only when the
    candidate explicitly consented to retention for future jobs; False for an
    explicit "this job only" and for a candidate who was never asked (NULL),
    which the spec's safe direction treats identically. Viewing on screen is
    not gated here and stays allowed.
    """
    return _explicitly_true(getattr(candidate, "retain_assessment_consent", None))


# `reuse_across_jobs_allowed` USED TO LIVE HERE and was deleted on
# 2026-09-22 rather than deprecated: this module's flag speaks about
# RETENTION and is wired to the DOWNLOAD verb, and reading it for reuse would
# have stretched one consent over two purposes. The reuse it would have
# gated was itself retired on 2026-09-25 (every item of every assessment is
# asked), together with its own catalogue item (`consent_catalog.RETIRED_KEYS`).

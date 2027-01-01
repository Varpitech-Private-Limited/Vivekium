"""Stage 3: EVIDENCE TIERING -- which independent speaker a source belongs to.

THE TIER IS NOT RESTATED HERE. Who is telling us is the trust lattice of
`evidence/ledger.py` (authoritative > validated > observed > inferred), and the
evidence tiers are `evidence/tiers.py`. A second ordered trust scale would be
the two five-label rating scales all over again.
"""
from __future__ import annotations

from app.services.evidence import ledger

__all__ = [
    "GROUP_CANDIDATE",
    "GROUP_EMPLOYER",
    "independence_group_for",
]

# ── Independence ─────────────────────────────────────────────────────────────
#
# The group key is the ORIGINATOR, never the document. See
# `triangulation.independence_groups` for the argument; it is restated in one
# sentence here because this is where the key is assigned.
#
# A resume line and the candidate restating it in the interview could not have
# disagreed. They are one source saying one thing twice, and counting them as
# two is how a confidently written resume becomes a well-corroborated candidate.

GROUP_CANDIDATE = "candidate"
GROUP_EMPLOYER = "employer"

_GROUP_BY_SOURCE: dict[str, str] = {
    ledger.SOURCE_RESUME: GROUP_CANDIDATE,
    ledger.SOURCE_ANSWER: GROUP_CANDIDATE,
    ledger.SOURCE_VALIDATION: GROUP_CANDIDATE,
    # The JD is the EMPLOYER's account of the role. It is not evidence about
    # the candidate at all, and grouping it with the candidate would let a
    # role description corroborate a candidate's claim.
    ledger.SOURCE_JD: GROUP_EMPLOYER,
    # Platform memory. Derived from things already counted, so it must never
    # form an independent group -- that would let the product corroborate a
    # claim with its own earlier reading of the same claim.
    ledger.SOURCE_MEMORY: GROUP_CANDIDATE,
}


def independence_group_for(source_type: str) -> str:
    """Which group a source belongs to. Unknown sources are CANDIDATE.

    The conservative default: assuming a new source type is independent would
    manufacture corroboration, and manufactured corroboration is the failure
    this whole grouping exists to prevent. Assuming it is not independent costs
    a little confidence and cannot invent any.
    """
    return _GROUP_BY_SOURCE.get(source_type, GROUP_CANDIDATE)

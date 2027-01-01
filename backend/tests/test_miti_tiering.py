"""Which independent speaker a source belongs to.

An unknown source type is the candidate's own group. Assuming a new source is
independent would manufacture corroboration; assuming it is not costs a little
confidence and cannot invent any.
"""
from __future__ import annotations

from app.services.evidence import ledger
from app.services.miti import tiering


def test_a_resume_is_the_candidate_speaking() -> None:
    assert tiering.independence_group_for(ledger.SOURCE_RESUME) == tiering.GROUP_CANDIDATE


def test_an_unknown_source_type_is_assumed_to_be_the_candidate() -> None:
    """The conservative default. Assuming a new source type is independent
    would manufacture corroboration, which is the failure this grouping exists
    to prevent."""
    assert tiering.independence_group_for("a_source_added_next_year") == (
        tiering.GROUP_CANDIDATE
    )
    assert tiering.independence_group_for("") == tiering.GROUP_CANDIDATE

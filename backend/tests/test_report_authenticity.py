"""Change 6: differentiated narratives.

The deterministic `report_skill_evidence` extraction (`services/report_evidence`)
and its two tests were DELETED with the grading pipeline split (PLAN-p5 WP5-D):
it wrote a second, keyword-regex reading of the transcript beside Miti's ledger
that nothing read. The table stays as history (S4).
"""
from __future__ import annotations

from difflib import SequenceMatcher

import pytest

from app.services import agent_loop
from app.services.assessment_pipeline.types import ProvenanceRecorder
from app.services.siddhi import remarks


FIXTURE_CASES = [
    (
        "Kafka",
        "The candidate traced Kafka partition skew to one overloaded consumer, rebalanced ownership, and verified recovery through lag metrics during a checkout incident. That concrete diagnosis demonstrates strong distributed-systems judgement. A follow-up should test whether the same reasoning holds during cross-region failure and partial broker availability.",
    ),
    (
        "PostgreSQL",
        "While describing PostgreSQL lock contention, the candidate identified a long transaction, changed the write sequence, and confirmed duplicate billing stopped under peak traffic. The account supports dependable systems reasoning. Interviewers should probe how deadlock risk was measured and which rollback path the candidate personally designed.",
    ),
    (
        "Redis",
        "The Redis example named eviction pressure and a cache-key redesign, but it did not explain how stale reads were detected or which consistency trade-off was accepted at scale. This is partial evidence. A focused discussion should examine invalidation ownership, failure behaviour, and verification under concurrent updates.",
    ),
    (
        "OpenTelemetry",
        "The conversation mentioned OpenTelemetry traces but supplied no owned incident, diagnostic sequence, or resulting production change during a release. Capability therefore remains unresolved. A direct role-specific probe should ask the candidate to isolate one latency regression and distinguish missing observability knowledge from an example they omitted.",
    ),
    (
        "Cloud Run",
        "In the Cloud Run account, the candidate linked concurrency changes to traffic spikes, described testing under load, and explained why minimum capacity was retained. The evidence is relevant and specific. Interviewers should verify cost trade-offs, cold-start measurement, and how the candidate handled a failed rollout.",
    ),
]


@pytest.mark.asyncio
async def test_five_fixture_candidates_have_distinct_banned_phrase_free_narratives(
    monkeypatch,
) -> None:
    responses = iter(text for _, text in FIXTURE_CASES)

    async def _chat(*args, **kwargs):
        return next(responses)

    monkeypatch.setattr(remarks.llm_router, "chat_completion", _chat)
    narratives: list[str] = []
    ratings = [
        "Highly Matching",
        "Matching",
        "Partly Matching",
        "Not Matching",
        "Matching",
    ]
    for (anchor, _), rating in zip(FIXTURE_CASES, ratings, strict=True):
        remark = await remarks.bounded_remark(
            None,
            "Distributed Systems",
            f"{anchor} production evidence",
            45,
            50,
            rating=rating,
            provenance=ProvenanceRecorder(),
        )
        assert remark.source == remarks.SOURCE_MODEL
        narratives.append(remark.text)

    assert all(45 <= remarks.word_count(value) <= 50 for value in narratives)
    assert all(
        agent_loop.banned_phrase_gate(value, remarks.REPORT_BANNED_PHRASES).ok
        for value in narratives
    )
    similarities = [
        SequenceMatcher(None, left.casefold(), right.casefold()).ratio()
        for index, left in enumerate(narratives)
        for right in narratives[index + 1 :]
    ]
    assert max(similarities) < 0.72

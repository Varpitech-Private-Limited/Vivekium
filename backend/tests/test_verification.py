"""The domain critics: what they refuse, and the two spec checks they replace.

A verifier is only worth having if it fails the outputs a human reviewer would
fail and passes the ones they would pass. Both directions are asserted here,
because a critic that rejects everything is indistinguishable from a broken
generator, and a critic that accepts everything is indistinguishable from no
critic at all -- and only one of those two failure modes is visible in
production.
"""
from __future__ import annotations


import pytest

from app.services import agent_loop
from app.services.verification import (
    base,
    contradiction,
    generic_language,
)


# ── base ─────────────────────────────────────────────────────────────────────


def test_confidence_is_arithmetic_a_reviewer_can_reconstruct() -> None:
    """No model is asked. One high finding is disqualifying on its own."""
    clean = base.verdict("v", [])
    assert clean.confidence == 1.0 and clean.passed

    one_high = base.verdict("v", [base.high("i", "l", "d", "r")])
    assert one_high.confidence == 0.0 and not one_high.passed

    one_low = base.verdict("v", [base.low("i", "l", "d", "r")])
    assert one_low.passed, "a low-severity note must not cost a regeneration"


def test_three_mediums_fail_where_one_does_not() -> None:
    """An output individually borderline on three checks is not a passing one."""
    assert base.verdict("v", [base.medium("i", "l", "d", "r")]).passed
    assert not base.verdict("v", [base.medium("i", "l", "d", "r")] * 3).passed


def test_a_verdict_hands_itself_to_the_loop_as_a_critique() -> None:
    """This is the whole integration: no second retry framework."""
    critique = base.verdict("v", [base.high("bad_thing", "here", "d", "fix it")]).to_critique()
    assert isinstance(critique, agent_loop.Critique)
    assert not critique.ok
    assert "fix it" in " ".join(critique.reasons)

    assert base.verdict("v", []).to_critique().ok


def test_combining_verdicts_accumulates_cost_rather_than_resetting_it() -> None:
    merged = base.combine(
        "all",
        [
            base.verdict("a", [base.medium("i", "l", "d", "r")]),
            base.verdict("b", [base.medium("i", "l", "d", "r")]),
            base.verdict("c", [base.medium("i", "l", "d", "r")]),
        ],
    )
    assert not merged.passed


# ── generic language ─────────────────────────────────────────────────────────


def test_filler_is_caught_and_real_content_is_not() -> None:
    """Calibration matters more than coverage.

    A detector that fires on genuine content teaches its callers to ignore it,
    which is worse than not having one.
    """
    assert generic_language.findings("A proven track record of delivery.", location="x")
    assert not generic_language.findings(
        "Led the shard rebalance after the Kafka consumer group stalled.",
        location="x",
    )


def test_cosmetic_rewording_does_not_evade_the_detector() -> None:
    assert generic_language.findings("They are a Strong  Communicator!", location="x")


def test_the_rate_metric_counts_outputs_not_occurrences() -> None:
    """Two filler phrases in one remark is one bad remark."""
    texts = [
        "A team player and a quick learner.",
        "Rebuilt the ingestion path after the regional failover.",
    ]
    assert generic_language.rate(texts) == 0.5


# ── contradiction ────────────────────────────────────────────────────────────


def test_a_wide_experience_gap_is_surfaced_and_a_narrow_one_is_not() -> None:
    wide = contradiction.verify_consistency(
        resume_experience_years=9, validation_experience_years=4
    )
    assert any(f.issue == "experience_conflict" for f in wide.findings)

    narrow = contradiction.verify_consistency(
        resume_experience_years=8, validation_experience_years=7
    )
    assert not narrow.findings, "one year is rounding, not a contradiction"


def test_a_skill_claimed_on_a_resume_and_abandoned_when_asked_is_surfaced() -> None:
    """The most useful contradiction in the set, and the one a report reading
    only the resume can never find."""
    verdict = contradiction.verify_consistency(
        resume_skills=["Kafka", "Terraform"], unanswered_skills=["Kafka"]
    )
    assert any(f.issue == "claimed_but_unevidenced" for f in verdict.findings)


def test_a_skill_described_beyond_the_resume_is_not_held_against_the_candidate() -> None:
    verdict = contradiction.verify_consistency(
        resume_skills=["Kafka"], claimed_skills=["Terraform"]
    )
    finding = next(f for f in verdict.findings if f.issue == "claimed_beyond_resume")
    assert finding.severity == base.SEVERITY_LOW
    assert verdict.passed


def test_no_critic_resolves_a_contradiction_it_finds() -> None:
    """Detected, surfaced, never resolved. Which source is right is a different
    conversation for the recruiter each time."""
    verdict = contradiction.verify_consistency(
        resume_experience_years=9, validation_experience_years=4
    )
    recommendation = verdict.findings[0].recommendation
    assert "raise" in recommendation.lower()
    assert "do not state either as fact" in recommendation.lower()


@pytest.mark.parametrize("module", [contradiction, generic_language])
def test_no_critic_calls_a_model(module) -> None:
    """The guard matters most when the provider is down: an LLM judge turns one
    flaky dependency into two and makes the criteria unfalsifiable."""
    with open(module.__file__, encoding="utf-8") as handle:
        source = handle.read()
    assert "invoke_llm" not in source
    assert "llm_router" not in source

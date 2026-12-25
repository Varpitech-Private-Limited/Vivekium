"""S4: model output is untrusted, one case per output path.

Each case hands a builder a HOSTILE reply (a fabricated citation, a figure, a
grade word, an off-vocabulary label) and pins that code refuses it: the value
is dropped, the attempt is rejected and retried, or the template is used. The
table of paths and checks is in docs/engineering/ai-runtime.md.
"""
from __future__ import annotations

import asyncio
import json

import pytest

from app.api import candidates
from app.services import gap_analysis, llm_router, ppi, rating
from app.services.assessment_formats import evaluation, types
from app.services.assessment_pipeline.types import ProvenanceRecorder
from app.services.bgv import BGVParseError, validate_parsed_fields
from app.services.miti import pipeline
from app.services.projects import ai_reasoning
from app.services.siddhi import citations, numbers, remarks

ANSWER = (
    "I owned the dual-write window during the checkout migration and measured "
    "the read amplification before cutting over."
)


# ── Grade words in free text ────────────────────────────────────────────────


def test_grade_words_are_found_as_the_grade_is_written() -> None:
    assert numbers.grade_words("The answer is Highly Matching overall") == ["Highly Matching"]
    assert numbers.grade_words("partly matching on depth") == ["partly matching"]
    assert numbers.grade_words("Not assessed here") == ["Not assessed"]
    assert numbers.grade_words("pattern matching and string matching") == []


def test_a_remark_carrying_a_grade_word_is_rejected_and_the_template_used(monkeypatch) -> None:
    async def _chat(task_type, messages, **_):
        return "The candidate is Highly Matching: tuned slow queries with query plans " + " ".join(["and"] * 14)

    monkeypatch.setattr(remarks.llm_router, "chat_completion", _chat)
    out = asyncio.run(remarks.bounded_remark(
        None, "PostgreSQL", "I tuned slow queries with query plans.", 25, 30,
        rating=None, provenance=ProvenanceRecorder(),
    ))
    assert out.source == remarks.SOURCE_TEMPLATE
    assert not numbers.grade_words(out.text)


def test_a_probe_carrying_a_grade_word_is_rejected(monkeypatch) -> None:
    async def _chat(task_type, messages, **_):
        return json.dumps({"probes": [
            "You mentioned the dual-write window, which is Partly Matching, so walk me "
            "through how you decided when to cut over and who agreed it with you."
        ]})

    monkeypatch.setattr(gap_analysis.llm_router, "chat_completion", _chat)
    probes, _, _ = asyncio.run(gap_analysis._write_probes(
        None, {"name": "Kafka", "remark": "Partly shown."}, ppi.CATEGORY_MUST_HAVE,
        rating.GRADE_PARTLY, [{"question": "How did you cut over?", "answer": ANSWER}], 1, None,
    ))
    assert all(not numbers.grade_words(probe) for probe in probes)


@pytest.mark.parametrize("rewrite, ok", [
    ("Shows strong systems thinking and explained the trade offs of the cutover clearly to the panel.", True),
    ("Shows strong systems thinking; overall Highly Matching and explained the cutover clearly to us.", False),
    ("Shows strong systems thinking, a solid 9/10, and explained the cutover clearly to the panel.", False),
    ("Too short.", False),
])
def test_the_team_review_rewrite_adds_no_figure_and_no_grade(rewrite, ok) -> None:
    original = "Strong systems thinking, explained the cutover trade offs clearly in the panel."
    assert candidates.rewrite_is_acceptable(original, rewrite) is ok


def test_a_grade_word_the_reviewer_wrote_may_stay() -> None:
    original = "Overall Matching for the role, strong on the cutover and clear in the panel."
    rewrite = "Overall Matching for the role: strong on the cutover and clear when explaining it to the panel."
    assert candidates.rewrite_is_acceptable(original, rewrite)


# ── Citations exist in the evidence supplied ───────────────────────────────


def test_the_evaluator_cannot_cite_what_it_was_not_shown() -> None:
    result = pipeline.parse_result(
        {"band": "strong", "evidence_refs": ["e1", "e404"]}, "track_record_impact",
        supplied_refs=frozenset({"e1"}),
    )
    assert result.evidence_refs == ("e1",) and result.dropped_count == 1


def test_an_answer_evaluation_quoting_words_not_in_the_answer_is_not_accepted(monkeypatch) -> None:
    async def _invoke(task_type, messages, **_):
        return json.dumps({
            "score": 95, "rubric_scores": {name: 0.9 for name in evaluation.EVIDENCE_CRITERIA},
            "reasoning": " ".join(["the answer appears to describe ownership of the migration"] * 6),
            "citations": ["I led a team of forty engineers"],
        })

    monkeypatch.setattr(llm_router, "invoke_llm", _invoke)
    result = asyncio.run(evaluation.evaluate(
        None, question_type=types.EVIDENCE_BASED, prompt="What did you own?",
        answer_text=ANSWER, item_name="Ownership",
    ))
    assert result.degraded and result.value is None


def test_an_answer_evaluation_with_a_score_in_its_prose_is_not_accepted(monkeypatch) -> None:
    async def _invoke(task_type, messages, **_):
        return json.dumps({
            "score": 70, "rubric_scores": {name: 0.7 for name in evaluation.EVIDENCE_CRITERIA},
            "reasoning": "I would give this 9/10. " + " ".join(["the dual-write window appears owned"] * 6),
            "citations": ["the dual-write window"],
        })

    monkeypatch.setattr(llm_router, "invoke_llm", _invoke)
    result = asyncio.run(evaluation.evaluate(
        None, question_type=types.EVIDENCE_BASED, prompt="What did you own?",
        answer_text=ANSWER, item_name="Ownership",
    ))
    assert result.degraded


def test_a_report_statement_citing_unknown_evidence_raises() -> None:
    statement = citations.Statement(citations.KIND_FINDING, "Ran the migration.", ("ev-404",))
    with pytest.raises(citations.UnknownEvidence):
        citations.check([statement], known_refs={"ev-1"})


def _interpretation(**over):
    payload = {
        "evidence_strength": "Moderate",
        "what_it_does": "A ledger.",
        "capabilities": [{"capability": "Event streaming", "evidence": ["E1", "E99"]},
                         {"capability": "Invented", "evidence": ["E77"]}],
        "claim_assessments": [],
        "synthesis": "The files show a ledger with a consumer.",
    }
    return payload | over


def test_a_project_capability_citing_a_missing_finding_is_dropped() -> None:
    strength = next(iter(ai_reasoning.STRENGTH_VOCABULARY))
    out = ai_reasoning.validate_interpretation(_interpretation(evidence_strength=strength), frozenset({"E1"}))
    assert out["capabilities"] == [{"capability": "Event streaming", "evidence": ["E1"]}]


def test_a_project_interpretation_with_a_rating_is_refused() -> None:
    strength = next(iter(ai_reasoning.STRENGTH_VOCABULARY))
    with pytest.raises(ai_reasoning.ProjectReasoningError):
        ai_reasoning.validate_interpretation(
            _interpretation(evidence_strength=strength, synthesis="Strong project, 9/10."), frozenset({"E1"})
        )
    with pytest.raises(ai_reasoning.ProjectReasoningError):
        ai_reasoning.validate_interpretation(_interpretation(evidence_strength="Stellar"), frozenset({"E1"}))


# ── Structured extraction ──────────────────────────────────────────────────


def test_a_bgv_extraction_of_another_shape_is_refused_or_cut() -> None:
    with pytest.raises(BGVParseError):
        validate_parsed_fields(["duration", "2 years"])
    with pytest.raises(BGVParseError):
        validate_parsed_fields({"duration": None, "noc": {"nested": "object"}})
    out = validate_parsed_fields({"duration": "x" * 5000, "invented_key": "dropped"})
    assert len(out["duration"]) == 500 and "invented_key" not in out

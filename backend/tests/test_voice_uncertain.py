"""Uncertain voice spans reach the grader as data (lane L4 I3; setting
VOICE_UNCERTAIN_SPANS). The transcript is never rewritten. No database."""
from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from types import SimpleNamespace

from app.core.config import get_settings
from app.services import answer_classification, conversation_guardrails, voice_relay
from app.services.assessment_contract import ContractSkill
from app.services.assessment_conversation import followup, turns
from app.services.miti import interview, items
from tests import miti_fixtures as mf

SPOKEN = "I used Kafka streams for the ledger and kept every partition ordered by account."


def _taken(input_kind: str) -> turns.Taken:
    return turns.Taken(
        conversation_id=uuid.uuid4(), turn_seq=4, question_id=uuid.uuid4(), prompt="How did you order events?",
        extra_kind=None, input_kind=input_kind, text=SPOKEN, words=followup.word_count(SPOKEN),
        guard=conversation_guardrails.inspect_answer(SPOKEN), now=datetime.now(timezone.utc), position=3,
    )


async def _substantive(**kwargs):
    return answer_classification.Classification(
        label="substantive", confidence="high", reason="x", needs_rechallenge=False, scorable=True,
    )


async def test_only_spans_still_in_the_answer_are_kept(monkeypatch) -> None:
    monkeypatch.setattr(get_settings(), "voice_uncertain_spans", True)
    monkeypatch.setattr(answer_classification, "classify", _substantive)

    async def segments(conversation_id, turn_seq):
        return ["I used Kafka streams", "something the candidate deleted", "I used Kafka streams"]

    monkeypatch.setattr(voice_relay, "take_uncertain", segments)
    judged, _ = await turns.judge_answer(_taken("voice"))
    assert judged.uncertain == ("I used Kafka streams",)
    assert judged.model_text == SPOKEN, "no rewrite of what was said"


async def test_off_or_typed_reads_no_segments(monkeypatch) -> None:
    monkeypatch.setattr(answer_classification, "classify", _substantive)

    async def never(conversation_id, turn_seq):
        raise AssertionError("not read")

    monkeypatch.setattr(voice_relay, "take_uncertain", never)
    assert (await turns.judge_answer(_taken("voice")))[0].uncertain == ()
    monkeypatch.setattr(get_settings(), "voice_uncertain_spans", True)
    assert (await turns.judge_answer(_taken("typed")))[0].uncertain == ()


def test_the_answer_row_keeps_the_spans_beside_the_words() -> None:
    first = turns.revised_answer(None, SPOKEN, extra_kind=None, input_kind="voice", review=None,
                                 uncertain=("I used Kafka streams",))
    assert first == {"main": SPOKEN, "input": "voice", "uncertain_spans": ["I used Kafka streams"]}
    both = turns.revised_answer(first, "And I replayed it.", extra_kind="follow_up", input_kind="voice",
                                review=None, uncertain=("replayed",))
    assert both["extra_uncertain_spans"] == ["replayed"] and both["uncertain_spans"] == ["I used Kafka streams"]
    held = turns.revised_answer(first, "x", extra_kind="follow_up", input_kind="voice",
                                review=interview.REVIEW_NOT_ASSESSED, uncertain=("x",))
    assert "uncertain_spans" not in held and "extra_uncertain_spans" not in held


async def test_the_grader_is_told_the_uncertain_spans_as_data(monkeypatch) -> None:
    monkeypatch.setattr(get_settings(), "criterion_rubrics", True)
    sent = []

    async def judge(task, messages, **kwargs):
        sent.append(messages)
        return json.dumps({"band": "Matching", "position": "mid", "reason": "It names the ordering."})

    skill = ContractSkill(id=mf.skill_id("Kafka"), name="Kafka", bucket="must_have", priority=1, evidence_line="x")
    question = SimpleNamespace(
        id=uuid.uuid4(), competency_id=skill.id, prompt="How did you order events?", weight=None, payload_json={},
        question_type=interview.QUESTION_TYPE, rubric_json={"bands": {"Matching": "m", "Not Matching": "n"}},
    )
    record = SimpleNamespace(ai_evaluation_json=None, answer_json={
        "main": SPOKEN, "input": "voice", "uncertain_spans": ["I used Kafka streams"]})
    await items.evaluate_skill(
        None, context=items.ItemContext(uuid.uuid4(), uuid.uuid4(), uuid.uuid4(), uuid.uuid4()), skill=skill,
        questions=[question], answers={str(question.id): [SPOKEN]}, locators={},
        structured={str(question.id): record}, invoke=judge,
    )
    payload = json.loads(sent[0][1]["content"])
    assert payload[items.UNCERTAIN_KEY] == ["I used Kafka streams"] and payload["answer"] == SPOKEN
    assert "uncertain_speech_spans" in sent[0][0]["content"] and "leniently" in sent[0][0]["content"]

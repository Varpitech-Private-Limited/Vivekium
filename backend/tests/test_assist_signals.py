"""Assisted-answer signals (lane L4 I4; setting ASSIST_SIGNALS): internal
telemetry only. They never change a grade (byte-identical with and without),
no response or report reads them, and nothing builds a verdict from them.
No database."""
from __future__ import annotations

import json
import pathlib
import uuid
from types import SimpleNamespace

from app.core import kv
from app.services import interview_telemetry
from app.services.assessment_contract import ContractSkill
from app.services.miti import interview, items
from tests import miti_fixtures as mf

APP = pathlib.Path(interview_telemetry.__file__).resolve().parents[1]
RUBRIC = {"what_good_looks_like": "Explains the retry design and the failures it prevented.",
          "bands": {"Matching": "m", "Not Matching": "n"}}
ANSWER = "I designed the retry queue and measured the failures it prevented every week."


def _store(monkeypatch) -> dict:
    held: dict = {}

    async def get(pk, sk=kv.NO_SUB):
        return held.get(pk)

    async def put(pk, value, ttl, sk=kv.NO_SUB):
        held[pk] = value

    monkeypatch.setattr(kv, "get", get)
    monkeypatch.setattr(kv, "set", put)
    return held


def test_reference_similarity_is_word_overlap() -> None:
    assert interview_telemetry.reference_similarity("retry design failures", "retry design failures") == 1.0
    assert interview_telemetry.reference_similarity("nothing alike here", "retry design") == 0.0
    assert interview_telemetry.reference_similarity("anything", "a an to") is None


async def test_signals_are_computed_logged_and_varied_across_answers(monkeypatch, caplog) -> None:
    _store(monkeypatch)
    conversation = uuid.uuid4()
    with caplog.at_level("INFO"):
        for position, first in ((1, 900), (2, 1500), (3, 300)):
            behaviour = SimpleNamespace(keydown_offsets_ms=[first, first + 80], blocked_action_count=position - 1)
            signals = await interview_telemetry.record_assist(
                conversation_id=conversation, position=position, behaviour=behaviour, answer=ANSWER, rubric=RUBRIC,
            )
    assert signals.first_word_ms == 300 and signals.pastes == 2 and signals.first_word_variance == 240000.0
    assert 0 < signals.reference_similarity < 1
    lines = [r.getMessage() for r in caplog.records if r.getMessage().startswith("interview_telemetry.assist")]
    assert len(lines) == 3 and "retry" not in " ".join(lines), "never any answer text"


async def test_a_bad_behaviour_or_a_store_outage_never_raises(monkeypatch, caplog) -> None:
    async def down(*a, **k):
        raise kv.KvUnavailable("x")

    monkeypatch.setattr(kv, "get", down)
    with caplog.at_level("WARNING"):
        signals = await interview_telemetry.record_assist(
            conversation_id=uuid.uuid4(), position=1, behaviour=SimpleNamespace(keydown_offsets_ms=[5]),
            answer=ANSWER, rubric=RUBRIC,
        )
        broken = await interview_telemetry.record_assist(
            conversation_id=uuid.uuid4(), position=1, behaviour=SimpleNamespace(keydown_offsets_ms=["SMUGGLED"]),
            answer=ANSWER, rubric=RUBRIC,
        )
    assert signals.first_word_variance is None and broken is None
    lines = [r.getMessage() for r in caplog.records]
    assert any("emit_failed emitter=assist err=ValueError" in line for line in lines)
    # The class and never the message: a message can quote the candidate.
    assert not any("SMUGGLED" in line for line in lines)
    assert all(r.exc_info is None for r in caplog.records)


async def _graded(record) -> tuple[str, str]:
    async def judge(task, messages, **kwargs):
        return json.dumps({"score": 82, "band": "Matching", "reason": "It names the retry design."})

    skill = ContractSkill(id=mf.skill_id("Retries"), name="Retries", bucket="must_have", priority=1, evidence_line="x")
    question = SimpleNamespace(id=uuid.UUID(int=7), competency_id=skill.id, prompt="Why retries?", weight=None,
                               payload_json={}, question_type=interview.QUESTION_TYPE, rubric_json=RUBRIC)
    grade = await items.evaluate_skill(
        None, context=items.ItemContext(uuid.UUID(int=1), uuid.UUID(int=2), uuid.UUID(int=3), uuid.UUID(int=4)),
        skill=skill, questions=[question], answers={str(question.id): [ANSWER]}, locators={},
        structured={str(question.id): record}, invoke=judge,
    )
    return json.dumps(grade.as_dict(), sort_keys=True), json.dumps(record.ai_evaluation_json, sort_keys=True)


async def test_grades_are_byte_identical_with_and_without_the_signals(monkeypatch) -> None:
    _store(monkeypatch)
    without = await _graded(SimpleNamespace(answer_json={"main": ANSWER, "input": "typed"}, ai_evaluation_json=None))
    record = SimpleNamespace(answer_json={"main": ANSWER, "input": "typed"}, ai_evaluation_json=None)
    before = json.dumps(record.answer_json, sort_keys=True)
    await interview_telemetry.record_assist(
        conversation_id=uuid.uuid4(), position=1, answer=ANSWER, rubric=RUBRIC,
        behaviour=SimpleNamespace(keydown_offsets_ms=[40], blocked_action_count=9),
    )
    assert json.dumps(record.answer_json, sort_keys=True) == before, "the signals are written nowhere a grade reads"
    assert await _graded(record) == without


def test_no_response_report_or_grader_reads_the_signals() -> None:
    names = ("record_assist", "AssistSignals", "first_word_ms", "reference_similarity", "interview:assist")
    readers = [*(APP / "api").rglob("*.py"), *(APP / "schemas").rglob("*.py"), *(APP / "services" / "miti").rglob("*.py"),
               *(APP / "services" / "vhint").rglob("*.py"), *(APP / "services" / "siddhi").rglob("*.py"),
               APP / "services" / "assessment_transcript.py"]
    assert len(readers) > 50, "the sweep is looking in the wrong place"
    hits = [str(p) for p in readers if any(name in p.read_text(encoding="utf-8") for name in names)]
    assert hits == []
    assert "record_assist" in (APP / "services" / "interview_telemetry.py").read_text(encoding="utf-8")
    assert not any("ai_written" in p.read_text(encoding="utf-8").casefold() for p in APP.rglob("*.py"))

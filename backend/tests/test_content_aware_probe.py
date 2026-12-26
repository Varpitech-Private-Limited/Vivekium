"""The content-aware probe (lane L4 I2; setting CONTENT_AWARE_PROBE). The
word-count table is kept otherwise; at most one extra turn per question; no
model call is added when the setting is off; with it on the extra time is
bounded. No database."""
from __future__ import annotations

import asyncio
import json
import time
import uuid
from datetime import datetime, timezone

import pytest

from app.core.config import get_settings
from app.services import answer_classification, conversation_guardrails, llm_router
from app.services.assessment_conversation import followup, probe, turns
from harness.doubles import interview_model


@pytest.fixture(autouse=True)
def _criterion_rubrics(monkeypatch):
    """Everything here is CRITERION_RUBRICS behaviour; off is tested in
    tests/test_criterion_rubrics_setting.py."""
    monkeypatch.setattr(get_settings(), "criterion_rubrics", True)

RUBRIC = interview_model.write({"slot": {"skill": "Ledgers"}})["rubric"]
ANSWER = "I decided to rebuild the nightly ledger job so that each account settles in its own transaction."


@pytest.mark.parametrize(("extra", "words", "off_topic", "probe_text", "action"), [
    (False, 20, False, "Why that?", followup.ASK_FOLLOW_UP),
    (False, 20, False, None, followup.NEXT),
    (False, 5, False, "Why that?", followup.ASK_FOLLOW_UP),
    (False, 20, True, "Why that?", followup.ASK_REDIRECT),
    (True, 20, False, "Why that?", followup.NEXT),
])
def test_the_table_with_a_probe(extra, words, off_topic, probe_text, action) -> None:
    assert followup.decide(extra_turn=extra, violation=None, words=words, off_topic=off_topic,
                           probe=probe_text) == action
    assert followup.decide(extra_turn=extra, violation="abusive", words=words, off_topic=off_topic,
                           probe=probe_text) == followup.WARN


def _taken(text: str = ANSWER, extra_kind=None) -> turns.Taken:
    return turns.Taken(
        conversation_id=uuid.uuid4(), turn_seq=3, question_id=uuid.uuid4(), prompt="How did you run the ledger?",
        extra_kind=extra_kind, input_kind="typed", text=text, words=followup.word_count(text),
        guard=conversation_guardrails.inspect_answer(text), now=datetime.now(timezone.utc), position=2,
        rubric=RUBRIC,
    )


@pytest.fixture
def substantive(monkeypatch):
    async def _classify(**kwargs):
        return answer_classification.Classification(
            label="substantive", confidence="high", reason="x", needs_rechallenge=False, scorable=True,
        )

    monkeypatch.setattr(answer_classification, "classify", _classify)


def _marks(*marks: str) -> str:
    return json.dumps({"criteria": {k: {"mark": m, "quote": "rebuild the nightly ledger job" if m != "not_shown" else ""}
                                    for k, m in zip("ABC", marks)}, "reason": "x"})


class Spy:
    def __init__(self, reply: str = "", delay: float = 0.0) -> None:
        self.reply, self.delay, self.calls = reply, delay, 0

    async def __call__(self, task, messages, **kwargs):
        self.calls += 1
        await asyncio.sleep(self.delay)
        return self.reply


async def test_off_adds_no_model_call(monkeypatch, substantive) -> None:
    spy = Spy(_marks("shown", "not_shown", "shown"))
    monkeypatch.setattr(llm_router, "invoke_llm", spy)
    judged, _ = await turns.judge_answer(_taken())
    assert judged.probe is None and spy.calls == 0


async def test_on_a_missing_criterion_is_probed_with_its_own_question(monkeypatch, substantive) -> None:
    monkeypatch.setattr(get_settings(), "content_aware_probe", True)
    spy = Spy(_marks("shown", "not_shown", "not_shown"))
    monkeypatch.setattr(llm_router, "invoke_llm", spy)
    judged, _ = await turns.judge_answer(_taken())
    assert judged.probe == RUBRIC["criteria"][1]["probe"] and spy.calls == 1
    assert followup.decide(extra_turn=False, violation=None, words=20, off_topic=False,
                           probe=judged.probe) == followup.ASK_FOLLOW_UP


async def test_on_an_answer_that_shows_everything_moves_on(monkeypatch, substantive) -> None:
    monkeypatch.setattr(get_settings(), "content_aware_probe", True)
    monkeypatch.setattr(llm_router, "invoke_llm", Spy(_marks("shown", "partly", "shown")))
    judged, _ = await turns.judge_answer(_taken())
    assert judged.probe is None


async def test_an_ungrounded_mark_does_not_hide_a_missing_criterion(monkeypatch, substantive) -> None:
    monkeypatch.setattr(get_settings(), "content_aware_probe", True)
    claimed = json.dumps({"criteria": {k: {"mark": "shown", "quote": "words never said"} for k in "ABC"}, "reason": "x"})
    monkeypatch.setattr(llm_router, "invoke_llm", Spy(claimed))
    judged, _ = await turns.judge_answer(_taken())
    assert judged.probe == RUBRIC["criteria"][0]["probe"]


async def test_on_short_answers_and_extra_turns_are_never_probed(monkeypatch, substantive) -> None:
    monkeypatch.setattr(get_settings(), "content_aware_probe", True)
    spy = Spy(_marks("not_shown", "not_shown", "not_shown"))
    monkeypatch.setattr(llm_router, "invoke_llm", spy)
    short, _ = await turns.judge_answer(_taken("I rebuilt the ledger job."))
    assert short.probe is None and spy.calls == 0


async def test_on_the_extra_latency_is_bounded_and_a_timeout_asks_nothing(monkeypatch, substantive, caplog) -> None:
    monkeypatch.setattr(get_settings(), "content_aware_probe", True)
    monkeypatch.setattr(probe, "PROBE_SECONDS", 0.2)
    monkeypatch.setattr(llm_router, "invoke_llm", Spy(_marks("not_shown", "shown", "shown"), delay=5.0))
    began = time.monotonic()
    with caplog.at_level("WARNING"):
        judged, _ = await turns.judge_answer(_taken())
    assert time.monotonic() - began < 0.2 + 0.5
    assert judged.probe is None
    assert any(r.getMessage() == "interview.probe_degraded reason=TimeoutError" for r in caplog.records)


async def test_a_rubric_without_criteria_asks_nothing_and_calls_no_model(monkeypatch) -> None:
    spy = Spy("{}")
    monkeypatch.setattr(llm_router, "invoke_llm", spy)
    assert await probe.missing("Q?", {"bands": {}}, ANSWER) is None and spy.calls == 0


async def test_a_mark_that_is_a_list_asks_nothing_and_never_fails_the_turn(monkeypatch) -> None:
    """Review G4: the candidate's respond never returns 500 on a bad mark."""
    reply = json.dumps({"criteria": {k: {"mark": ["shown"], "quote": "x"} for k in "ABC"}, "reason": "x"})
    monkeypatch.setattr(llm_router, "invoke_llm", Spy(reply))
    assert await probe.missing("Q?", RUBRIC, ANSWER) is None

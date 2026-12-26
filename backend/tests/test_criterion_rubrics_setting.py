"""CRITERION_RUBRICS (spec rule A7): off, the rubric writer and the grader are
exactly as they were before lane L4, and everything built on criteria is
inert; on, criteria rubrics and the band and position grader. The job pin
rule (a job on the old format keeps it) is tested against Postgres in
tests/test_interview_generation.py. No database here."""
from __future__ import annotations

import json
import uuid
from types import SimpleNamespace

import pytest

from app.core.config import get_settings
from app.prompts import registry
from app.services import llm_router, rating
from app.services.assessment_contract import ContractSkill
from app.services.assessment_conversation import inputs, slots, writer
from app.services.miti import interview, items
from harness.doubles import interview_model
from tests import miti_fixtures as mf

ANSWER = "I designed the retry queue and measured the failures it prevented every week."
CRITERIA_RUBRIC = writer._rubric_of(interview_model.write({"slot": {"skill": "Retries"}}), writer.FORMAT_CRITERIA)


class Router:
    def __init__(self) -> None:
        self.sent: list[tuple[str, str, str | None, dict]] = []

    async def __call__(self, task, messages, **kwargs):
        request = json.loads(messages[1]["content"])
        self.sent.append((task, messages[0]["content"], kwargs.get("schema"), request))
        return json.dumps(interview_model.write(request))


def _job() -> inputs.InterviewInputs:
    skills = (ContractSkill(uuid.uuid4(), "Reconciliation", "must_have", 1, "Has run it."),
              ContractSkill(uuid.uuid4(), "Ownership", "behavioural", 1, "Owned it."))
    return inputs.InterviewInputs(
        contract=SimpleNamespace(role_summary="Owns the close.", skills=skills), title="Analyst", level="Junior",
        level_inferred=False, job_description="Close the books.", outcomes=(), leadership=(),
    )


async def _write(monkeypatch):
    router = Router()
    monkeypatch.setattr(llm_router, "invoke_llm", router)
    job = _job()
    personal = inputs.personal_context(parsed={}, resume_text="I ran the close.", passages=(), project_evidence="",
                                       degraded=(), answers=[])
    result = await writer.write(None, slots.plan_for(job.contract.skills, "Junior")[0], job, personal,
                                avoid=[], related=[], attempts=1)
    return result, router


async def test_off_the_rubric_writer_is_exactly_as_before(monkeypatch) -> None:
    result, router = await _write(monkeypatch)
    rubric_calls = [r for r in router.sent if "candidate" not in r[3]]
    assert [(task, schema) for task, _, schema, _ in rubric_calls] == [(writer.WRITE_TASK, "interview_rubric")]
    assert rubric_calls[0][1] == registry.render(writer.RUBRIC_PROMPT, authority_text_is_data=writer.fragments.AUTHORITY_TEXT_IS_DATA)
    assert registry.version(writer.RUBRIC_PROMPT).startswith("3+")
    assert set(result.value["rubric"]) == {writer.GOOD_LOOKS_LIKE, "bands"}
    assert result.value[writer.FORMAT] == writer.FORMAT_BANDS


async def test_on_the_rubric_carries_criteria_on_its_own_task_and_schema(monkeypatch) -> None:
    monkeypatch.setattr(get_settings(), "criterion_rubrics", True)
    result, router = await _write(monkeypatch)
    rubric_calls = [r for r in router.sent if "candidate" not in r[3]]
    assert [(task, schema) for task, _, schema, _ in rubric_calls] == [(writer.RUBRIC_TASK, "interview_rubric_criteria")]
    assert len(result.value["rubric"][writer.CRITERIA]) == 3
    assert result.value[writer.FORMAT] == writer.FORMAT_CRITERIA


async def _grade(monkeypatch, rubric, response: str):
    sent = []

    async def judge(task, messages, **kwargs):
        sent.append((task, messages, kwargs))
        return response

    skill = ContractSkill(id=mf.skill_id("Retries"), name="Retries", bucket="must_have", priority=1, evidence_line="x")
    question = SimpleNamespace(id=uuid.uuid4(), competency_id=skill.id, prompt="Why retries?", weight=None,
                               payload_json={}, question_type=interview.QUESTION_TYPE, rubric_json=rubric)
    record = SimpleNamespace(answer_json={"main": ANSWER, "input": "voice", "uncertain_spans": ["retry queue"]},
                             ai_evaluation_json=None)
    grade = await items.evaluate_skill(
        None, context=items.ItemContext(uuid.uuid4(), uuid.uuid4(), uuid.uuid4(), uuid.uuid4()), skill=skill,
        questions=[question], answers={str(question.id): [ANSWER]}, locators={},
        structured={str(question.id): record}, invoke=judge,
    )
    return grade, record, sent


async def test_off_the_grader_is_exactly_as_before_even_for_a_criteria_rubric(monkeypatch) -> None:
    monkeypatch.setattr(get_settings(), "grading_cascade", True)
    monkeypatch.setattr(get_settings(), "grading_calibration_anchors", True)
    grade, record, sent = await _grade(
        monkeypatch, CRITERIA_RUBRIC, '{"score": 77, "band": "Matching", "reason": "It names the retry queue."}',
    )
    assert len(sent) == 1, "the cascade is inert"
    task, messages, kwargs = sent[0]
    assert task == items.EVALUATION_TASK and "schema" not in kwargs
    assert messages[0]["content"].startswith(registry.load(items.SCORING_PROMPT).text[:60])
    payload = json.loads(messages[1]["content"])
    assert set(payload) == {"question", items.RUBRIC_KEY, "answer"}, "no anchors, no uncertain spans"
    assert payload[items.RUBRIC_KEY] == {str(k): str(v) for k, v in CRITERIA_RUBRIC.items()}
    assert grade.score == 77 and grade.items[0].prompt is None
    assert record.ai_evaluation_json == {"grade_word": rating.GRADE_MATCHING, "reason": "It names the retry queue."}


async def test_on_a_criteria_rubric_is_marked_with_its_schema_and_recorded(monkeypatch) -> None:
    monkeypatch.setattr(get_settings(), "criterion_rubrics", True)
    marks = {"criteria": {k: {"mark": "shown", "quote": "designed the retry queue"} for k in "ABC"},
             "company_need_quote": "", "reason": "It names the queue and what it prevented."}
    grade, record, sent = await _grade(monkeypatch, CRITERIA_RUBRIC, json.dumps(marks))
    assert sent[0][2]["schema"] == "rubric_criteria_marks"
    assert json.loads(sent[0][1][1]["content"])[items.UNCERTAIN_KEY] == ["retry queue"]
    assert grade.grade == rating.GRADE_HIGHLY and grade.items[0].prompt == items.CRITERIA_PROMPT
    assert items.GRADING_KEY in record.ai_evaluation_json


async def test_off_the_probe_and_the_separation_check_are_inert(monkeypatch) -> None:
    from app.services import answer_classification, conversation_guardrails
    from app.services.assessment_conversation import followup, turns

    monkeypatch.setattr(get_settings(), "content_aware_probe", True)
    monkeypatch.setattr(get_settings(), "rubric_separation_check", True)

    async def substantive(**kwargs):
        return answer_classification.Classification(
            label="substantive", confidence="high", reason="x", needs_rechallenge=False, scorable=True)

    monkeypatch.setattr(answer_classification, "classify", substantive)
    calls = []

    async def router(task, messages, **kwargs):
        calls.append(task)
        return json.dumps(interview_model.write(json.loads(messages[1]["content"])))

    monkeypatch.setattr(llm_router, "invoke_llm", router)
    from datetime import datetime, timezone

    taken = turns.Taken(
        conversation_id=uuid.uuid4(), turn_seq=1, question_id=uuid.uuid4(), prompt="Why retries?", extra_kind=None,
        input_kind="typed", text=ANSWER, words=followup.word_count(ANSWER),
        guard=conversation_guardrails.inspect_answer(ANSWER), now=datetime.now(timezone.utc), position=1,
        rubric=CRITERIA_RUBRIC,
    )
    judged, _ = await turns.judge_answer(taken)
    assert judged.probe is None and calls == []
    result, router_used = await _write(monkeypatch)
    assert not result.degraded and all("weak" not in json.dumps(r[3]) for r in router_used.sent)


@pytest.mark.parametrize("on", [False, True])
async def test_a_band_rubric_is_graded_by_the_setting_s_own_grader(monkeypatch, on) -> None:
    monkeypatch.setattr(get_settings(), "criterion_rubrics", on)
    response = ('{"band": "Matching", "position": "mid", "reason": "It names it."}' if on
                else '{"score": 82, "band": "Matching", "reason": "It names it."}')
    old = {writer.GOOD_LOOKS_LIKE: "Explains it.", "bands": {g: g.lower() for g in rating.GRADES}}
    grade, _, sent = await _grade(monkeypatch, old, response)
    assert grade.score == 82
    assert sent[0][2].get("schema") == ("rubric_band_position" if on else None)


@pytest.mark.parametrize(("task", "schema"), [
    (writer.RUBRIC_TASK, "interview_rubric_criteria"), (items.EVALUATION_TASK, "rubric_band_position"),
    (items.EVALUATION_TASK, "rubric_criteria_marks"), (items.ADJUDICATION_TASK, "rubric_band_position"),
    (items.ADJUDICATION_TASK, "rubric_criteria_marks"), (writer.RUBRIC_TASK, "interview_rubric_samples"),
])
def test_every_criterion_rubric_call_has_a_strict_schema(monkeypatch, task, schema) -> None:
    """The rubric call, the grader, the third grade and the samples, as the
    router shapes them with strict structured output on (the writer's rubric
    call shares one site between the formats, so the sweep in
    test_llm_output_schemas covers only the off one)."""
    from app.config import llm_providers, output_schemas

    monkeypatch.setattr(get_settings(), "llm_strict_json_schema", True)
    shape = llm_router.request_shape(task, llm_providers.model_for(task), json_mode=True, schema=schema)
    assert shape.schema_mode == output_schemas.MODE_STRICT
    assert output_schemas.DEFAULT_SCHEMA_FOR_TASK[writer.RUBRIC_TASK] == "interview_rubric_criteria"


@pytest.mark.parametrize(("want_reason", "text"), [
    (True, 'return one JSON object {"score": <integer 0-100>, "band": "<band key>", "reason": "<one or two '
           'plain sentences, at most 40 words, no figures>"} with the score inside the band you chose'),
    (False, 'return one JSON object {"score": <integer 0-100>, "band": "<band key>"} with the score inside '
            'the band you chose'),
])
def test_off_the_retry_instruction_is_byte_identical_to_before(want_reason, text) -> None:
    """Review G5: the off path's critic says exactly what it said before L4."""
    assert items._critic(want_reason, mode=items.MODE_SCORE)(None).reasons == (text,)

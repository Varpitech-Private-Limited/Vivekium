"""What one interview's writing costs, counted at the router. No database.

A rubric is a function of the job alone and is stored per job, so a second
candidate on the same job pays for no rubric; one candidate's questions are
written in one call for the whole checklist, not one call a question; and the
question writer's request is ordered for the vendor's prompt cache.
"""
from __future__ import annotations

import json
import uuid
from types import SimpleNamespace
from typing import Any

import pytest

from app.core import cache
from app.services import llm_router
from app.services.assessment_contract import ContractSkill
from app.services.assessment_conversation import coverage, inputs, writer
from harness.doubles import interview_model

SKILLS = (
    ContractSkill(uuid.uuid4(), "Reconciliation", "must_have", 1, "Has run the close."),
    ContractSkill(uuid.uuid4(), "Python", "must_have", 2, "Has built tools in it."),
    ContractSkill(uuid.uuid4(), "Reporting", "nice_to_have", 1, "Has built reports."),
    ContractSkill(uuid.uuid4(), "Ownership", "behavioural", 1, "Owned an outcome."),
    ContractSkill(uuid.uuid4(), "Clear writing", "behavioural", 2, "Writes clearly."),
)


def _job(**changes: Any) -> inputs.InterviewInputs:
    contract = SimpleNamespace(role_summary="Owns the close.", skills=SKILLS, digest="d1", job_id=JOB)
    fields = dict(
        contract=contract, title="Analyst", level="Junior", level_inferred=False,
        job_description="Close the books.", outcomes=("Close by the second day.",), leadership=(),
        tenant_id=TENANT,
    )
    return inputs.InterviewInputs(**{**fields, **changes})


TENANT, JOB = uuid.uuid4(), uuid.uuid4()


def _person(name: str) -> inputs.PersonalContext:
    return inputs.personal_context(
        parsed={}, resume_text=f"{name} ran Python reconciliation and reporting.", passages=(),
        project_evidence="", degraded=(),
    )


class Router:
    def __init__(self, bend=None) -> None:
        self.requests: list[dict] = []
        self.bodies: list[str] = []
        self.bend = bend or (lambda request, answer: answer)

    async def __call__(self, task: str, messages: list[dict], *args: Any, **kwargs: Any) -> str:
        request = json.loads(messages[1]["content"])
        self.requests.append(request)
        self.bodies.append(messages[1]["content"])
        return json.dumps(self.bend(request, interview_model.write(request)))

    @property
    def asked(self) -> list[dict]:
        return [r for r in self.requests if "checklist" in r]

    @property
    def graded(self) -> list[dict]:
        return [r for r in self.requests if "slot" in r]


@pytest.fixture
def store(monkeypatch) -> dict[str, Any]:
    """The short-lived store, in memory."""
    kept: dict[str, Any] = {}

    async def _get(key: str) -> Any:
        return kept.get(key)

    async def _set(key: str, value: Any, ttl: int = 0) -> bool:
        assert ttl == writer.RUBRIC_TTL_SECONDS
        kept[key] = json.loads(json.dumps(value))
        return True

    monkeypatch.setattr(cache, "get", _get)
    monkeypatch.setattr(cache, "set", _set)
    return kept


def _router(monkeypatch, bend=None) -> Router:
    router = Router(bend)
    monkeypatch.setattr(llm_router, "invoke_llm", router)
    return router


async def _interview(job: inputs.InterviewInputs, person: inputs.PersonalContext) -> list[dict]:
    """The whole prepared set with every rubric, as preparation writes it."""
    ledger = coverage.new_ledger(SKILLS, job.outcomes)
    result = await writer.write_set(None, job, person, ledger, avoid=[], attempts=1)
    assert not result.degraded, result.missing
    written = []
    for n, question in enumerate(result.questions):
        graded = await writer.rubric_for(None, job, writer.rubric_slot(job, question, n + 1), attempts=1,
                                         deadline=30.0)
        assert not graded.degraded, graded.reasons
        written.append({"question": question.question, **graded.value})
    return written


def _slots(job: inputs.InterviewInputs, written: list[dict]) -> set[tuple[str, str]]:
    return {(w["rubric_pin"], "") for w in written}


async def test_one_candidate_s_questions_are_one_call_and_a_second_candidate_makes_no_rubric_call(
    monkeypatch, store,
) -> None:
    job = _job()
    first = _router(monkeypatch)
    one = await _interview(job, _person("Asha"))
    assert len(first.asked) == 1, "the whole checklist in one call"
    # One a sub-parameter, and a code reading question: the job names Python.
    assert len(one) == len(coverage.conversation_items(coverage.new_ledger(SKILLS, job.outcomes))) + 1
    assert len(first.graded) == len(_slots(job, one)) == len(store), "one rubric per rubric slot and skill"

    second = _router(monkeypatch)
    two = await _interview(job, _person("Ravi"))
    assert len(second.asked) == 1 and second.graded == [], "every rubric is reused"
    assert [w["rubric"] for w in two] == [w["rubric"] for w in one]


@pytest.mark.parametrize("change", [
    {"job_description": "Close the books and run the audit."},
    {"outcomes": ("Close by the first day.",)},
    {"level": "Entry Level"},
    {"contract": SimpleNamespace(role_summary="Owns the close.", skills=SKILLS, digest="d2", job_id=JOB)},
])
async def test_a_changed_job_input_writes_new_rubrics(change, monkeypatch, store) -> None:
    _router(monkeypatch)
    await _interview(_job(), _person("Asha"))
    again = _router(monkeypatch)
    written = await _interview(_job(**change), _person("Ravi"))
    assert len(again.graded) == len(_slots(_job(**change), written)) > 0


def _slot(job: inputs.InterviewInputs) -> writer.Slot:
    return writer.rubric_slot(job, writer.Written("Q?", (f"skill:{SKILLS[0].id}",), "past_experience"), 1)


async def test_another_tenant_or_job_never_reads_the_rubric(monkeypatch, store) -> None:
    job = _job()
    slot = _slot(job)
    system = "rubric prompt"
    keys = {
        writer.rubric_key(slot, job, system),
        writer.rubric_key(slot, _job(tenant_id=uuid.uuid4()), system),
        writer.rubric_key(slot, _job(contract=SimpleNamespace(
            role_summary="Owns the close.", skills=SKILLS, digest="d1", job_id=uuid.uuid4())), system),
        writer.rubric_key(slot, job, system + " v2"),
    }
    assert len(keys) == 4
    assert writer.rubric_key(slot, _job(tenant_id=None), system) is None, "no tenant, nothing stored"


async def test_a_stored_rubric_that_fails_the_check_is_written_again(monkeypatch, store) -> None:
    job = _job()
    slot = _slot(job)
    _router(monkeypatch)
    await writer.rubric_for(None, job, slot, attempts=1, deadline=30.0)
    [key] = store
    store[key] = {**store[key], "what_good_looks_like": "Scores 9 out of 10."}
    again = _router(monkeypatch)
    result = await writer.rubric_for(None, job, slot, attempts=1, deadline=30.0)
    assert len(again.graded) == 1 and "9" not in json.dumps(result.value["rubric"])


def test_the_question_request_runs_from_the_job_to_the_earlier_answers() -> None:
    job = _job()
    person = inputs.personal_context(
        parsed={}, resume_text="Ran the close.", passages=(), project_evidence="", degraded=(),
        answers=[("An earlier question?", "An earlier answer.")],
    )
    ledger = coverage.new_ledger(SKILLS, job.outcomes)
    asked = writer.set_request(job, person, ledger, write_for=None, avoid=["Earlier question?"])
    assert list(asked) == ["job", "job_settings", "depth_for_level", "candidate", "resume_study", "checklist",
                           "do_not_repeat", "earlier_answers"]


async def test_a_retry_asks_only_for_what_is_left_and_the_repeat_check_reads_every_kept_question(
    monkeypatch, store,
) -> None:
    """The first reply covers half the checklist; the second request names
    only the rest and carries the kept questions in do_not_repeat."""
    job = _job()
    ledger = coverage.new_ledger(SKILLS, job.outcomes)
    calls = {"n": 0}

    def bend(request, answer):
        if "checklist" not in request:
            return answer
        calls["n"] += 1
        return {"questions": answer["questions"][: len(answer["questions"]) // 2]} if calls["n"] == 1 else answer

    router = _router(monkeypatch, bend)
    result = await writer.write_set(None, job, _person("Asha"), ledger, avoid=[], attempts=3)
    assert not result.degraded
    first, second = router.asked[:2]
    assert len(second["checklist"]) < len(first["checklist"])
    kept = {q.question for q in result.questions[: len(first["checklist"]) // 2]}
    assert kept <= set(second["do_not_repeat"])

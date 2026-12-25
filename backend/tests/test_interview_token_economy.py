"""What one interview's writing costs, counted at the router. No database.

A rubric is a function of the job alone and is stored per job, so a second
candidate on the same job pays for no rubric; the question writer's request is
ordered for the vendor's prompt cache; and `do_not_repeat` carries only the
questions that could be confused with this one, while the repeat check in code
still reads every question.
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
from app.services.assessment_conversation import inputs, slots, writer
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
        return [r for r in self.requests if "candidate" in r]

    @property
    def graded(self) -> list[dict]:
        return [r for r in self.requests if "candidate" not in r]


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


def _wanted(job: inputs.InterviewInputs) -> list[slots.Slot]:
    return [*slots.plan_for(job, job.level), *slots.reserves_for(job, job.level)]


async def _interview(job: inputs.InterviewInputs, person: inputs.PersonalContext) -> list[dict]:
    """Every position and both reserves, as preparation and live writing ask."""
    asked: list[tuple[str, str, str]] = []
    written = []
    for slot in _wanted(job):
        result = await writer.write(
            None, slot, job, person, avoid=[text for text, _, _ in asked],
            related=writer.nearby(slot, asked, []), attempts=1,
        )
        assert not result.degraded, result.reasons
        asked.append((result.value["question"], slot.competency_id, slot.slot))
        written.append(result.value)
    return written


async def test_a_second_candidate_on_the_same_job_makes_no_rubric_call(monkeypatch, store) -> None:
    job = _job()
    wanted = _wanted(job)
    first = _router(monkeypatch)
    one = await _interview(job, _person("Asha"))
    kinds = {(s.slot, s.competency_id, s.angle) for s in wanted}
    assert len(first.asked) == len(wanted) == 27
    assert len(first.graded) == len(kinds) == len(store), "one rubric per slot kind, skill and angle"

    second = _router(monkeypatch)
    two = await _interview(job, _person("Ravi"))
    assert len(second.asked) == 27 and second.graded == [], "every rubric is reused"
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
    await _interview(_job(**change), _person("Ravi"))
    assert len(again.graded) == len({(s.slot, s.competency_id, s.angle) for s in _wanted(_job(**change))})


async def test_another_tenant_or_job_never_reads_the_rubric(monkeypatch, store) -> None:
    job = _job()
    slot = _wanted(job)[0]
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
    slot = _wanted(job)[0]
    _router(monkeypatch)
    await writer.write(None, slot, job, _person("Asha"), avoid=[], related=[], attempts=1)
    [key] = store
    store[key] = {**store[key], "what_good_looks_like": "Scores 9 out of 10."}
    again = _router(monkeypatch)
    result = await writer.write(None, slot, job, _person("Ravi"), avoid=[], related=[], attempts=1)
    assert len(again.graded) == 1 and "9" not in json.dumps(result.value["rubric"])


def test_the_question_request_runs_from_the_job_to_the_earlier_answers() -> None:
    job = _job()
    person = inputs.personal_context(
        parsed={}, resume_text="Ran the close.", passages=(), project_evidence="", degraded=(),
        answers=[("How did you close the month?", "Daily, by account.")],
    )
    asked = writer.request(slots.plan_for(job, "Junior")[3], job, person, avoid=["Earlier question?"])
    assert list(asked) == ["job", "candidate", "slot", "do_not_repeat", "earlier_answers"]


async def test_do_not_repeat_holds_only_related_questions_and_the_check_reads_them_all(monkeypatch, store) -> None:
    job = _job()
    plan = slots.plan_for(job, "Junior")
    target = plan[-1]
    other = next(s for s in plan if s.slot != target.slot and s.competency_id != target.competency_id)
    same_kind = next(s for s in plan if s.slot == target.slot and s is not target)
    unrelated = "When you reconciled the Zqunrelated ledger at the bank, what did you decide and why did it work?"
    related = "When you handled the Zqrelated escalation for the team, what did you decide and why did it work?"
    asked = [(unrelated, other.competency_id, other.slot), (related, same_kind.competency_id, same_kind.slot)]
    shown = writer.nearby(target, asked, ["Asked on another application?"])
    assert shown == ["Asked on another application?", related]

    # The model repeats the unrelated question, which it was never shown: the
    # check in code still refuses it.
    calls = []

    def bend(request, answer):
        if "candidate" in request:
            calls.append(request["do_not_repeat"])
            if len(calls) == 1:
                return {"question": unrelated}
        return answer

    _router(monkeypatch, bend)
    result = await writer.write(
        None, target, job, _person("Asha"), avoid=[text for text, _, _ in asked], related=shown, attempts=2,
    )
    assert not result.degraded and result.value["question"] != unrelated
    assert len(calls) == 2 and all(unrelated not in sent for sent in calls)


def test_a_25_question_interview_sends_far_fewer_avoided_questions() -> None:
    """The bytes `do_not_repeat` costs across one Junior interview, measured."""
    job = _job()
    wanted = _wanted(job)
    asked: list[tuple[str, str, str]] = []
    every, nearby = 0, 0
    for slot in wanted:
        every += len(asked)
        nearby += len(writer.nearby(slot, asked, []))
        asked.append((f"Question {slot.position}?", slot.competency_id, slot.slot))
    assert every == 27 * 26 // 2
    assert nearby < every / 2, (nearby, every)

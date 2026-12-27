"""The rubric separation check (lane L4 Q4; setting RUBRIC_SEPARATION_CHECK).

Before a freshly written rubric is used, a weak and a strong sample answer
written with it are graded by the real grader; fewer than two bands apart and
the rubric is refused (the set is then not stored, or a live position takes a
prepared question that fits, the existing degraded-write path). No database."""
from __future__ import annotations

import json
import uuid
from types import SimpleNamespace

import pytest

from app.core.config import get_settings
from app.services import llm_router
from app.services.assessment_contract import ContractSkill
from app.services.assessment_conversation import inputs, writer
from harness.doubles import interview_model
from tests.test_ctc_never_in_prompt import JD_WITH_PAY, RESUME_WITH_PAY, _leaked


@pytest.fixture(autouse=True)
def _criterion_rubrics(monkeypatch):
    """Everything here is CRITERION_RUBRICS behaviour; off is tested in
    tests/test_criterion_rubrics_setting.py."""
    monkeypatch.setattr(get_settings(), "criterion_rubrics", True)

WEAK = "I have used it on a few projects and it generally worked well for the team."
STRONG = "I chose it over the queue we had because retries were lost, measured the drop and kept a fallback."


class Router:
    """Routes by what the request carries: the question writer, the rubric
    writer, the sample writer, or the grader."""

    def __init__(self, grade) -> None:
        self.grade = grade
        self.sent: list[tuple[str, dict]] = []

    async def __call__(self, task, messages, **kwargs):
        request = json.loads(messages[1]["content"])
        self.sent.append((task, request))
        if "answer" in request:
            return json.dumps(self.grade(request["answer"]))
        if "rubric" in request:
            return json.dumps({"weak": WEAK, "strong": STRONG})
        return json.dumps(interview_model.write(request))

    def kinds(self) -> list[str]:
        return ["grade" if "answer" in r else "samples" if "rubric" in r else
                "question" if "candidate" in r else "rubric" for _, r in self.sent]


def _flat(answer):
    return {"criteria": {k: {"mark": "partly", "quote": answer.split()[0]} for k in "ABC"}, "reason": "Some."}


def _sharp(answer):
    mark = "shown" if answer == STRONG else "not_shown"
    return {"criteria": {k: {"mark": mark, "quote": answer} for k in "ABC"}, "reason": "Clear."}


def _job(text: str = "Owns the close.") -> inputs.InterviewInputs:
    skills = (ContractSkill(uuid.uuid4(), "Reconciliation", "must_have", 1, "Has run it."),
              ContractSkill(uuid.uuid4(), "Ownership", "behavioural", 1, "Owned it."))
    return inputs.InterviewInputs(
        contract=SimpleNamespace(role_summary=text, skills=skills), title="Analyst", level="Junior",
        level_inferred=False, job_description=text, outcomes=(), leadership=(),
    )


async def _write(monkeypatch, router: Router, job=None):
    monkeypatch.setattr(llm_router, "invoke_llm", router)
    job = job or _job()
    personal = inputs.personal_context(parsed={}, resume_text="I ran the close.", passages=(), project_evidence="",
                                       degraded=(), answers=[])
    return await _write_only(job, personal)


async def _write_only(job, personal):
    """One question for the first sub-parameter, then its rubric."""
    from app.services.assessment_conversation import coverage

    ledger = coverage.new_ledger(job.contract.skills, [])
    written = await writer.write_set(None, job, personal, ledger, avoid=[], attempts=1,
                                     write_for=[coverage.conversation_items(ledger)[0]["id"]])
    return await writer.rubric_for(None, job, writer.rubric_slot(job, written.questions[0], 1), attempts=1,
                                   deadline=60.0)


@pytest.fixture
def check_on(monkeypatch):
    monkeypatch.setattr(get_settings(), "rubric_separation_check", True)


async def test_off_no_sample_is_written_or_graded(monkeypatch) -> None:
    router = Router(_flat)
    result = await _write(monkeypatch, router)
    assert not result.degraded and router.kinds() == ["question", "rubric"]


async def test_a_flat_rubric_is_refused(monkeypatch, check_on, caplog) -> None:
    router = Router(_flat)
    with caplog.at_level("WARNING"):
        result = await _write(monkeypatch, router)
    assert result.degraded and result.value is None and result.reasons == (writer.FLAT_RUBRIC,)
    assert router.kinds() == ["question", "rubric", "samples", "grade", "grade"]
    assert any("interview_writer.rubric_flat" in r.getMessage() for r in caplog.records)


async def test_a_rubric_that_separates_is_served(monkeypatch, check_on) -> None:
    router = Router(_sharp)
    result = await _write(monkeypatch, router)
    assert not result.degraded and result.value["rubric"]["criteria"]
    graded = [r for t, r in router.sent if "answer" in r]
    assert [g["answer"] for g in graded] == [WEAK, STRONG]
    assert {t for t, r in router.sent if "rubric" in r and "answer" not in r} == {writer.RUBRIC_TASK}


async def test_a_sample_writer_failure_fails_closed(monkeypatch, check_on) -> None:
    router = Router(_sharp)

    async def broken(task, messages, **kwargs):
        if "rubric" in json.loads(messages[1]["content"]) and "answer" not in messages[1]["content"]:
            return json.dumps({"weak": "", "strong": ""})
        return await router(task, messages, **kwargs)

    monkeypatch.setattr(llm_router, "invoke_llm", broken)
    job = _job()
    personal = inputs.personal_context(parsed={}, resume_text="", passages=(), project_evidence="",
                                       degraded=(), answers=[])
    result = await _write_only(job, personal)
    assert result.degraded


async def test_the_sample_writer_reads_no_candidate_text_and_no_pay(monkeypatch, check_on) -> None:
    router = Router(_sharp)
    job = _job(JD_WITH_PAY)
    monkeypatch.setattr(llm_router, "invoke_llm", router)
    personal = inputs.personal_context(parsed={}, resume_text=RESUME_WITH_PAY, passages=(RESUME_WITH_PAY,),
                                       project_evidence="", degraded=(), answers=[])
    await _write_only(job, personal)
    samples = [r for t, r in router.sent if "rubric" in r and "answer" not in r]
    assert samples and not _leaked(json.dumps(samples, ensure_ascii=False))
    assert "query plans" not in json.dumps(samples), "nothing from the resume reaches the sample writer"


@pytest.mark.parametrize("reply", ['["weak", "strong"]', '"just text"', "not json"])
async def test_a_sample_reply_that_is_not_an_object_degrades(monkeypatch, check_on, reply) -> None:
    """Review G3: a list or string from the sample writer is a malformed
    answer, so the rubric fails closed and the write degrades; it never
    crashes the question write."""
    router = Router(_sharp)

    async def odd(task, messages, **kwargs):
        request = json.loads(messages[1]["content"])
        if "rubric" in request and "answer" not in request:
            return reply
        return await router(task, messages, **kwargs)

    monkeypatch.setattr(llm_router, "invoke_llm", odd)
    job = _job()
    personal = inputs.personal_context(parsed={}, resume_text="", passages=(), project_evidence="",
                                       degraded=(), answers=[])
    result = await _write_only(job, personal)
    assert result.degraded and result.reasons == (writer.FLAT_RUBRIC,)

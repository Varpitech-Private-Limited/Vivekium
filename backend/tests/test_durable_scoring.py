"""The durable scoring pipeline and the bulk priority (Humalligence T2).

On REAL rows, read back from a second connection. A run whose writes fail
after Miti and Siddhi finished stores the composed stage; the rerun resumes
from it, calls no model, writes the report and removes the stage. With the
setting off, nothing is stored and the rerun pays again, exactly as before.

The item judge, the evaluators and the evidence evaluation are scripted at
their injection points, as in `test_miti_report_rows.py`; nothing reaches a
provider.
"""
from __future__ import annotations

import json
import uuid

import pytest

from app.core.config import get_settings
from app.models import Job, JobCandidateLink
from app.services import agent_loop, erasure
from app.services import functional_assessment as fa
from app.services.assessment_formats import evaluation as format_evaluation
from app.services.assessment_pipeline import checkpoints, persistence
from app.services.assessment_pipeline.types import ProvenanceRecorder
from app.services.miti import live as miti_live
from app.workers import dispatch, jobs
from app.workers.registry import Queue
from app.workers.runtime import worker_session
from tests.test_assessment_contract import _drop, _factory, _seed
from tests.test_miti_live_rows import _EVIDENCE_VALUE, _INSUFFICIENT, _Script, _issue, _second_read
from tests.test_miti_report_rows import _application

_REAL_EVALUATE = miti_live.evaluate_application
_REAL_WRITE = persistence.write_report


class _StageFourFails(RuntimeError):
    pass


async def _score(monkeypatch, w, *, judge, evaluators, fail_writes: bool):
    """Scoring as the task runs it, on a worker session (the bypass survives
    the checkpoint's commit). `fail_writes` breaks stage 4's report insert."""

    async def _evaluate(session, **kwargs):
        return await _REAL_EVALUATE(session, **kwargs, invoke=evaluators, item_invoke=judge)

    async def _write(*args, **kwargs):
        if fail_writes:
            raise _StageFourFails("the report insert failed")
        return await _REAL_WRITE(*args, **kwargs)

    monkeypatch.setattr(miti_live, "evaluate_application", _evaluate)
    monkeypatch.setattr(persistence, "write_report", _write)
    async with worker_session() as session:
        job = await session.get(Job, w.job)
        link = await session.get(JobCandidateLink, w.links[0])
        try:
            result = await fa.run_assessment(session, job, link)
        except BaseException:
            await session.rollback()
            raise
        await session.commit()
    return result


async def _state(factory, link_id):
    reports = await _second_read(
        factory, "SELECT count(*) FROM functional_skills_reports WHERE job_candidate_link_id = :l",
        l=link_id,
    )
    stages = await _second_read(
        factory, "SELECT stage FROM scoring_checkpoints WHERE job_candidate_link_id = :l", l=link_id,
    )
    return reports[0][0], [row[0] for row in stages]


async def _world(monkeypatch):
    engine, factory = await _factory()
    w = await _seed(factory)
    await _issue(factory, w)
    await _application(factory, w)

    async def _evaluation(session, **kwargs):
        return agent_loop.LoopResult(value=dict(_EVIDENCE_VALUE), degraded=False)

    monkeypatch.setattr(format_evaluation, "evaluate", _evaluation)
    return engine, factory, w


@pytest.mark.asyncio
async def test_a_failure_in_the_writes_resumes_without_a_model_call(monkeypatch) -> None:
    monkeypatch.setattr(get_settings(), "durable_scoring_pipeline", True)
    engine, factory, w = await _world(monkeypatch)
    try:
        judge, evaluators = _Script('{"score": 82, "band": "75_89"}'), _Script(_INSUFFICIENT)
        with pytest.raises(_StageFourFails):
            await _score(monkeypatch, w, judge=judge, evaluators=evaluators, fail_writes=True)
        assert judge.calls, "the first run graded"
        # The paid stage survived the failed writes; no report exists.
        assert await _state(factory, w.links[0]) == (0, [checkpoints.STAGE_COMPOSED])

        again_judge, again_evaluators = _Script('{"score": 10, "band": "0_39"}'), _Script(_INSUFFICIENT)
        result = await _score(
            monkeypatch, w, judge=again_judge, evaluators=again_evaluators, fail_writes=False
        )
        assert (result.status, result.attempts) == ("written", 1)
        assert again_judge.calls == [] and again_evaluators.calls == [], "no model is paid twice"
        # One report, the stage gone with it, and the grade the FIRST run made.
        assert await _state(factory, w.links[0]) == (1, [])
        scores = await _second_read(
            factory,
            "SELECT d.name, d.score FROM report_dimensions d JOIN functional_skills_reports r "
            "ON r.id = d.report_id WHERE r.job_candidate_link_id = :l AND d.name = 'SQL'",
            l=w.links[0],
        )
        assert scores and scores[0][1] != 10
        live = await _second_read(
            factory,
            "SELECT status, attempts, report_id IS NOT NULL FROM evaluations "
            "WHERE link_id = :l AND superseded_at IS NULL", l=w.links[0],
        )
        assert live == [("complete", 1, True)]
    finally:
        await _drop(factory, w)
        await engine.dispose()


@pytest.mark.asyncio
async def test_with_the_setting_off_nothing_is_stored_and_the_rerun_pays(monkeypatch) -> None:
    monkeypatch.setattr(get_settings(), "durable_scoring_pipeline", False)
    engine, factory, w = await _world(monkeypatch)
    try:
        with pytest.raises(_StageFourFails):
            await _score(monkeypatch, w, judge=_Script('{"score": 82, "band": "75_89"}'),
                         evaluators=_Script(_INSUFFICIENT), fail_writes=True)
        assert await _state(factory, w.links[0]) == (0, [])
        judge = _Script('{"score": 82, "band": "75_89"}')
        await _score(monkeypatch, w, judge=judge, evaluators=_Script(_INSUFFICIENT), fail_writes=False)
        assert judge.calls, "without the checkpoint the rerun grades again"
        assert await _state(factory, w.links[0]) == (1, [])
    finally:
        await _drop(factory, w)
        await engine.dispose()


@pytest.mark.asyncio
async def test_a_stage_made_from_other_inputs_is_not_reused(monkeypatch) -> None:
    engine, factory, w = await _world(monkeypatch)
    try:
        async with worker_session() as session:
            await checkpoints.save_and_commit(
                session, tenant_id=w.tenant, link_id=w.links[0], stage=checkpoints.STAGE_COMPOSED,
                input_digest="0" * 64, payload={"attempt": 1},
            )
            assert await checkpoints.load(
                session, w.links[0], checkpoints.STAGE_COMPOSED, "1" * 64
            ) is None
            assert await checkpoints.load(
                session, w.links[0], checkpoints.STAGE_COMPOSED, "0" * 64
            ) == {"attempt": 1}
            # Not plain JSON: refused and said so, never stored half.
            assert not await checkpoints.save_and_commit(
                session, tenant_id=w.tenant, link_id=w.links[0], stage="other",
                input_digest="0" * 64, payload={"when": uuid.uuid4()},
            )
            # The job-closure purge removes a stage a run left behind.
            await erasure.job_closure_erasure(session, job_id=w.job)
            await session.commit()
        assert (await _state(factory, w.links[0]))[1] == []
    finally:
        await _drop(factory, w)
        await engine.dispose()


def test_a_restored_recorder_names_the_same_calls() -> None:
    recorded = {"models": ["gpt-6.1-terra"], "prompts": ["remark@3"], "templates": ["probe"],
                "not_run": [], "build": "sha256:abc"}
    restored = ProvenanceRecorder.restore(json.loads(json.dumps(recorded)))
    assert restored.as_json() == recorded
    assert (restored.model_id(), restored.prompt_version()) == ("gpt-6.1-terra", "remark@3")


# ── Priority: a sweep's re-run never takes a fresh run's queue ──────────────


@pytest.fixture
def recorded(monkeypatch):
    monkeypatch.setattr(get_settings(), "task_dispatch_backend", "record")
    dispatch.clear_recorded()
    yield
    dispatch.clear_recorded()


@pytest.mark.parametrize("durable,expected", [(True, Queue.BULK), (False, Queue.SCORING)])
def test_a_bulk_rerun_goes_to_the_bulk_queue_only_when_on(
    monkeypatch, recorded, durable, expected
) -> None:
    monkeypatch.setattr(get_settings(), "durable_scoring_pipeline", durable)
    name = "pickready.run_functional_assessment"
    assert dispatch.dispatch(name, args=["x"]).queue == Queue.SCORING
    assert dispatch.dispatch(name, args=["x"], priority=dispatch.PRIORITY_BULK).queue == expected


def test_an_unknown_priority_is_refused(recorded) -> None:
    with pytest.raises(dispatch.DispatchError):
        dispatch.dispatch("pickready.run_functional_assessment", priority="urgent")


class _Session:
    def __init__(self) -> None:
        self.rows: list = []
        self.info: dict = {}

    def add(self, row) -> None:
        self.rows.append(row)


@pytest.mark.asyncio
async def test_the_ledger_remembers_the_queue_for_a_redrive(monkeypatch, recorded) -> None:
    monkeypatch.setattr(get_settings(), "durable_scoring_pipeline", True)
    monkeypatch.setattr(dispatch, "_send_when_committed", lambda *args: None)
    session = _Session()
    handle = dispatch.dispatch_after_commit(
        session, "pickready.generate_vhint_analysis", args=["x"], priority=dispatch.PRIORITY_BULK
    )
    assert handle.queue == Queue.BULK
    [row] = session.rows
    assert row.payload["queue"] == Queue.BULK.value
    sent: list = []
    monkeypatch.setattr(get_settings(), "task_dispatch_backend", "aws")
    monkeypatch.setattr(dispatch, "_send_message", lambda spec, body: sent.append(spec.queue))
    outcome = await dispatch.redrive(row, 1)
    assert outcome == jobs.Outcome(True) and sent == [Queue.BULK]
    # An interactive dispatch writes no queue: its row re-drives to the declared one.
    session = _Session()
    monkeypatch.setattr(get_settings(), "task_dispatch_backend", "record")
    dispatch.dispatch_after_commit(session, "pickready.generate_vhint_analysis", args=["x"])
    assert "queue" not in session.rows[0].payload

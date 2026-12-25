"""Spend is attributed where RLS attribution is missing (review M1, E3).

A bypass task and a candidate route run with no `tenant_scope`, so the model
call's company and application come from the job's own row and from the
conversation; a live turn and a finished assessment's scoring are never
refused by the daily budget."""
from __future__ import annotations

import asyncio
import uuid

import pytest

from app.core.config import get_settings
from app.core.db import current_tenant_id
from app.services import ai_caps, llm_router
from app.services.observability import trace

TENANT = uuid.uuid4()
LINK = uuid.uuid4()


class _NoBeat:
    def __enter__(self):
        return self

    def __exit__(self, *_exc):
        return None


def _spec(fn):
    from app.workers import registry

    return registry.TaskSpec(
        name="pickready.test_attribution", fn=fn, queue="default", max_attempts=1,
        max_attempts_setting=None, backoff_seconds=0.0, backoff_max_seconds=0.0,
        retry_on=(Exception,), bind=False, summary="test", rls="bypass",
    )


def test_a_tracked_bypass_job_attributes_its_calls_to_its_company_and_link(monkeypatch) -> None:
    from app.workers import jobs, runtime

    seen: list[tuple] = []

    def _ledger(fn, *args, **kwargs):
        if fn is jobs.claim:
            return jobs.CLAIMED
        if fn is ai_caps.job_attribution:
            return (TENANT, LINK)
        return None

    def body() -> None:
        seen.append((current_tenant_id(), trace.current_link_id()))

    monkeypatch.setattr(runtime, "_ledger", _ledger)
    monkeypatch.setattr(runtime, "resolve", lambda name: _spec(body))
    monkeypatch.setattr(runtime, "_Heartbeat", lambda run_id: _NoBeat())
    runtime.run_task({"task": "pickready.test_attribution", "run_id": "run-1"})
    assert seen == [(TENANT, LINK)]
    # Nothing leaks past the run.
    assert current_tenant_id() is None and trace.current_link_id() is None


def test_the_trace_carries_the_link(monkeypatch) -> None:
    seen: list[trace.ModelCall] = []

    async def _capture(call):
        seen.append(call)
        return True

    monkeypatch.setattr(trace, "record_model_call", _capture)
    monkeypatch.setattr(
        llm_router, "key_for_model",
        lambda model: llm_router._RouterKey(api_key="k", fingerprint="fp"),
    )

    async def _call(*_a, **_k):
        return llm_router._Result(content="ok")

    monkeypatch.setattr(llm_router, "_call_openai", _call)

    async def go() -> None:
        with trace.link_attribution(LINK):
            await llm_router.invoke_llm("remark_writing", [{"role": "user", "content": "x"}])

    asyncio.run(go())
    assert seen[0].link_id == LINK


@pytest.fixture
def over_budget(monkeypatch):
    monkeypatch.setattr(get_settings(), "ai_call_traces", True)
    monkeypatch.setattr(get_settings(), "ai_daily_budget_usd_per_company", 1.0)

    async def _spent(_tenant, **_kw):
        return 50.0

    monkeypatch.setattr(ai_caps, "spend_today_usd", _spent)


def _check(task: str, kind: str | None) -> None:
    from app.core.db import tenant_attribution

    async def go() -> None:
        token = ai_caps.current_job.set(
            ai_caps.RunningJob(run_id="r", kind=kind, admitted=False) if kind else None
        )
        try:
            with tenant_attribution(TENANT):
                await ai_caps.check_spend(task, 0.0, background_only=task == "embedding")
        finally:
            ai_caps.current_job.reset(token)

    asyncio.run(go())


@pytest.mark.parametrize("task", ["embedding", "context_prefix", "extraction"])
def test_inside_a_scoring_job_nothing_is_refused(over_budget, task) -> None:
    _check(task, "pickready.run_functional_assessment")


def test_outside_a_scoring_job_an_embedding_is_deferred(over_budget) -> None:
    with pytest.raises(llm_router.SpendCapDeferred):
        _check("embedding", "pickready.index_document")


def test_the_live_question_writer_is_a_live_turn(monkeypatch) -> None:
    """`rubric_writing` and the sample answers run inside `write_live`; they
    are not interactive tasks, so the live turn marker is what exempts them."""
    from app.services.assessment_conversation import generation

    seen: list[bool] = []

    async def _inner(*_a, **_k):
        seen.append(ai_caps._live_turn.get())
        return "row"

    monkeypatch.setattr(generation, "_write_live", _inner)
    assert asyncio.run(generation.write_live(None, None, 1)) == "row"
    assert seen == [True]
    assert ai_caps._live_turn.get() is False

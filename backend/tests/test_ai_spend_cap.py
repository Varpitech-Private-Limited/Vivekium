"""The per-company daily AI budget (Humalligence S5) at the router, without a
database: the spend reading is stubbed. The SQL and the ledger deferral run
against Postgres in `tests/test_ai_caps.py`."""
from __future__ import annotations

import asyncio
import logging
import uuid

import pytest

from app.core.config import get_settings
from app.core.db import tenant_attribution
from app.services import ai_caps, llm_router
from app.services.llm_router import _RouterKey
from app.services.observability import trace

TENANT = uuid.uuid4()


@pytest.fixture(autouse=True)
def _wiring(monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "ai_call_traces", True)
    monkeypatch.setattr(settings, "ai_daily_budget_usd_per_company", 20.0)
    monkeypatch.setattr(
        llm_router, "key_for_model", lambda model: _RouterKey(api_key="k", fingerprint="fp")
    )
    calls: list[str] = []

    async def _call(client, key, model, messages, json_mode, max_tokens, shape=None):
        calls.append(model)
        return llm_router._Result(content="ok", prompt_tokens=10, completion_tokens=5, had_usage=True)

    async def _no_write(call):
        return False

    monkeypatch.setattr(llm_router, "_call_openai", _call)
    monkeypatch.setattr(trace, "_write_model_call", _no_write)
    ai_caps.clear_spend_cache()
    llm_router.reset_provider_stats()
    yield calls
    ai_caps.clear_spend_cache()


def _spent(monkeypatch, usd: float) -> list[uuid.UUID]:
    reads: list[uuid.UUID] = []

    async def _read(tenant_id, **_kw):
        reads.append(tenant_id)
        return usd

    monkeypatch.setattr(ai_caps, "spend_today_usd", _read)
    return reads


def _invoke(task: str) -> str:
    async def go() -> str:
        with tenant_attribution(TENANT):
            return await llm_router.invoke_llm(task, [{"role": "user", "content": "x"}])

    return asyncio.run(go())


def test_under_the_cap_the_call_runs(monkeypatch, _wiring) -> None:
    _spent(monkeypatch, 1.0)
    assert _invoke("extraction") == "ok"
    assert _wiring == [llm_router.model_for("extraction")]


def test_over_the_cap_background_work_is_deferred_before_any_call(
    monkeypatch, _wiring, caplog
) -> None:
    _spent(monkeypatch, 20.0)
    caplog.set_level(logging.INFO)
    with pytest.raises(llm_router.SpendCapDeferred) as raised:
        _invoke("extraction")
    assert isinstance(raised.value, llm_router.LLMUnavailableError)
    assert _wiring == []
    assert any("outcome=budget_deferred" in r.getMessage() for r in caplog.records)


@pytest.mark.parametrize("task", ["conversation_turn", "interview_question_writing"])
def test_over_the_cap_a_live_turn_goes_on_and_alerts(monkeypatch, _wiring, caplog, task) -> None:
    _spent(monkeypatch, 50.0)
    caplog.set_level(logging.WARNING)
    assert _invoke(task) == "ok"
    alerts = [r.getMessage() for r in caplog.records if "ai.spend_cap_exceeded_live" in r.getMessage()]
    assert alerts and f"tenant={TENANT}" in alerts[0]


@pytest.mark.parametrize("task", ["dimension_evaluation", "report_synthesis", "answer_evaluation"])
def test_over_the_cap_scoring_a_finished_assessment_goes_on_and_alerts(
    monkeypatch, caplog, task
) -> None:
    _spent(monkeypatch, 50.0)
    caplog.set_level(logging.WARNING)
    assert _invoke(task) == "ok"
    assert any("ai.spend_cap_exceeded_live" in r.getMessage() for r in caplog.records)


def test_an_explicit_live_turn_context_goes_on(monkeypatch) -> None:
    _spent(monkeypatch, 50.0)
    with ai_caps.live_turn():
        assert _invoke("extraction") == "ok"


def test_a_cap_of_zero_disables_it(monkeypatch) -> None:
    monkeypatch.setattr(get_settings(), "ai_daily_budget_usd_per_company", 0.0)
    reads = _spent(monkeypatch, 1_000.0)
    assert _invoke("extraction") == "ok"
    assert reads == []


def test_with_traces_off_there_is_nothing_to_read_so_no_cap(monkeypatch) -> None:
    monkeypatch.setattr(get_settings(), "ai_call_traces", False)
    reads = _spent(monkeypatch, 1_000.0)
    assert _invoke("extraction") == "ok"
    assert reads == []


def test_platform_work_with_no_tenant_is_never_capped(monkeypatch) -> None:
    reads = _spent(monkeypatch, 1_000.0)
    assert asyncio.run(
        llm_router.invoke_llm("extraction", [{"role": "user", "content": "x"}])
    ) == "ok"
    assert reads == []


def test_a_job_admit_already_weighed_goes_on(monkeypatch) -> None:
    reads = _spent(monkeypatch, 1_000.0)
    token = ai_caps.current_job.set(
        ai_caps.RunningJob(run_id="r", kind="pickready.run_matching", admitted=True)
    )
    try:
        assert _invoke("yukti_matching") == "ok"
    finally:
        ai_caps.current_job.reset(token)
    assert reads == []


def test_the_worst_case_counts_before_the_call(monkeypatch) -> None:
    """19.99 spent plus a large call's worst case passes 20."""
    _spent(monkeypatch, 19.99)
    with pytest.raises(llm_router.SpendCapDeferred):
        asyncio.run(_big())


async def _big() -> str:
    with tenant_attribution(TENANT):
        return await llm_router.invoke_llm(
            "skills_drafting", [{"role": "user", "content": "x" * 20_000}]
        )


def test_the_runtime_defers_a_tracked_job_instead_of_failing_it(monkeypatch) -> None:
    from app.workers import jobs, registry, runtime

    deferred: list[str] = []

    def _ledger(fn, *args, **kwargs):
        if fn is jobs.claim:
            return jobs.CLAIMED
        if fn is ai_caps.defer_for_spend:
            deferred.append(args[0])
            return jobs.DEFERRED_DAILY_CAP
        return None

    def body() -> None:
        raise llm_router.SpendCapDeferred("over", tenant_id=TENANT)

    spec = registry.TaskSpec(
        name="pickready.test_spend", fn=body, queue="default", max_attempts=3,
        max_attempts_setting=None, backoff_seconds=0.0, backoff_max_seconds=0.0,
        retry_on=(Exception,), bind=False, summary="test", rls="bypass",
    )
    monkeypatch.setattr(runtime, "_ledger", _ledger)
    monkeypatch.setattr(runtime, "resolve", lambda name: spec)
    monkeypatch.setattr(runtime, "_Heartbeat", lambda run_id: _NoBeat())
    assert runtime.run_task({"task": "pickready.test_spend", "run_id": "run-1"}) is None
    assert deferred == ["run-1"]


class _NoBeat:
    def __enter__(self):
        return self

    def __exit__(self, *_exc):
        return None


def _read_fails(monkeypatch) -> None:
    def _down(*_a, **_k):
        raise ConnectionRefusedError("database down")

    monkeypatch.setattr(trace, "_trace_sessions", _down)


def test_a_failed_spend_read_falls_back_to_the_last_reading(monkeypatch, caplog) -> None:
    """Review follow-up 3: stale, not zero. Spend only grows within a day."""
    from datetime import datetime, timezone

    _read_fails(monkeypatch)
    start, _ = ai_caps.day_window(datetime.now(timezone.utc))
    ai_caps._spend_cache[(TENANT, start)] = (-1e9, 7.5)  # long stale
    caplog.set_level(logging.WARNING)
    assert asyncio.run(ai_caps.spend_today_usd(TENANT)) == 7.5
    assert any("ai.spend_read_failed" in r.getMessage() and "using=stale" in r.getMessage()
               for r in caplog.records)


def test_a_failed_spend_read_with_no_reading_counts_nothing_and_says_so(monkeypatch, caplog) -> None:
    _read_fails(monkeypatch)
    caplog.set_level(logging.WARNING)
    assert asyncio.run(ai_caps.spend_today_usd(TENANT)) == 0.0
    assert any("ai.spend_read_failed" in r.getMessage() and "using=none" in r.getMessage()
               for r in caplog.records)


def test_yesterdays_reading_is_not_a_fallback_for_today(monkeypatch) -> None:
    from datetime import datetime, timedelta, timezone

    _read_fails(monkeypatch)
    yesterday, _ = ai_caps.day_window(datetime.now(timezone.utc) - timedelta(days=1))
    ai_caps._spend_cache[(TENANT, yesterday)] = (-1e9, 99.0)
    assert asyncio.run(ai_caps.spend_today_usd(TENANT)) == 0.0

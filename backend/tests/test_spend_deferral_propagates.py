"""Over the daily AI budget, tracked work is deferred, not failed (review M2).

`SpendCapDeferred` subclasses `LLMUnavailableError`, so every handler that
degrades on an outage would also swallow the budget and record a failed or
degraded result. The loop and the named catch sites re-raise it first, so the
worker runtime defers the job to midnight India time."""
from __future__ import annotations

import ast
import asyncio
import pathlib
import uuid

import pytest

from app.services import agent_loop, ai_caps, llm_router

APP = pathlib.Path(__file__).resolve().parents[1] / "app"


def _over(*_a, **_k):
    raise llm_router.SpendCapDeferred("over", tenant_id=uuid.uuid4())


async def _over_async(*_a, **_k):
    _over()


def _loop() -> agent_loop.LoopResult:
    return asyncio.run(
        agent_loop.run_loop(
            name="test", execute=_over_async, evaluate=lambda v: agent_loop.ok(),
            fallback="fallback", max_attempts=3, deadline_seconds=5,
        )
    )


def test_the_loop_re_raises_the_budget() -> None:
    with pytest.raises(llm_router.SpendCapDeferred):
        _loop()


def test_the_loop_still_degrades_on_an_outage() -> None:
    async def _down(_reflection: str) -> str:
        raise llm_router.LLMUnavailableError("down")

    result = asyncio.run(
        agent_loop.run_loop(
            name="test", execute=_down, evaluate=lambda v: agent_loop.ok(),
            fallback="fallback", max_attempts=2, deadline_seconds=5,
        )
    )
    assert result.degraded and result.value == "fallback"


def test_a_context_prefix_re_raises_the_budget(monkeypatch) -> None:
    from app.services.rag import contextual

    monkeypatch.setattr(contextual, "invoke_llm", _over_async)
    with pytest.raises(llm_router.SpendCapDeferred):
        asyncio.run(contextual._generate_one(
            document="a document", chunk_content="a chunk", source_type="resume", model="m",
        ))


#: Catch sites that degrade on `LLMUnavailableError` and must let the budget
#: through: (file, how many such handlers).
CATCH_SITES = {
    "services/rag/contextual.py": 1,
    "services/yukti/judge.py": 2,
    "services/projects/pipeline.py": 1,
}


def _handler_names(handler: ast.ExceptHandler) -> set[str]:
    kinds = handler.type.elts if isinstance(handler.type, ast.Tuple) else [handler.type]
    return {k.attr if isinstance(k, ast.Attribute) else getattr(k, "id", "") for k in kinds if k}


@pytest.mark.parametrize("file,count", sorted(CATCH_SITES.items()))
def test_each_catch_site_lets_the_budget_through_first(file: str, count: int) -> None:
    tree = ast.parse((APP / file).read_text(encoding="utf-8"))
    guarded = 0
    for node in ast.walk(tree):
        if not isinstance(node, ast.Try):
            continue
        names = [_handler_names(h) for h in node.handlers]
        if any("LLMUnavailableError" in n for n in names):
            first = next(i for i, n in enumerate(names) if "LLMUnavailableError" in n)
            assert any("SpendCapDeferred" in n for n in names[:first]), file
            guarded += 1
    assert guarded == count


def test_a_tracked_job_over_budget_in_a_loop_is_deferred_not_failed(monkeypatch) -> None:
    from app.workers import jobs, registry, runtime

    deferred: list[str] = []
    failed: list[str] = []

    def _ledger(fn, *args, **kwargs):
        if fn is jobs.claim:
            return jobs.CLAIMED
        if fn is ai_caps.defer_for_spend:
            deferred.append(args[0])
            return jobs.DEFERRED_DAILY_CAP
        if fn is jobs.fail:
            failed.append(args[0])
        return None

    spec = registry.TaskSpec(
        name="pickready.draft_job_skills", fn=_loop, queue="default", max_attempts=1,
        max_attempts_setting=None, backoff_seconds=0.0, backoff_max_seconds=0.0,
        retry_on=(Exception,), bind=False, summary="test", rls="bypass",
    )

    class _NoBeat:
        def __enter__(self):
            return self

        def __exit__(self, *_exc):
            return None

    monkeypatch.setattr(runtime, "_ledger", _ledger)
    monkeypatch.setattr(runtime, "resolve", lambda name: spec)
    monkeypatch.setattr(runtime, "_Heartbeat", lambda run_id: _NoBeat())
    assert runtime.run_task({"task": "pickready.draft_job_skills", "run_id": "run-9"}) is None
    assert deferred == ["run-9"] and failed == []

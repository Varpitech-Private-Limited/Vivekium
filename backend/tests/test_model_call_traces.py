"""One trace per model call (O1), without a database: the `ai.call` line, the
outcome classes, and a trace write that fails never failing the call.

The database half (one row per call, no content, the caller's transaction
untouched) is `tests/test_model_call_traces_db.py`.
"""
from __future__ import annotations

import asyncio
import logging
import re
import uuid

import httpx
import pytest

from app.config import llm_providers
from app.core.config import get_settings
from app.core.db import tenant_attribution
from app.services import llm_router
from app.services.llm_router import _RouterKey
from app.services.observability import trace

SECRET = "CANDIDATE-SAID-ZEBRA-42"

_LINE = re.compile(
    r"^ai\.call task=(?P<task>\S+) tier=(?P<tier>\S+) model=(?P<model>\S+) "
    r"outcome=(?P<outcome>\S+) in=(?P<in>\d+) cached_in=(?P<cached>\d+) out=(?P<out>\d+) "
    r"effort=(?P<effort>\S+) retries=(?P<retries>\d+) cost_usd=(?P<cost>[\d.]+) "
    r"tenant=(?P<tenant>\S+)$"
)


@pytest.fixture(autouse=True)
def _key(monkeypatch):
    monkeypatch.setattr(
        llm_router, "key_for_model", lambda model: _RouterKey(api_key="k", fingerprint="fp")
    )
    llm_router.reset_provider_stats()
    yield
    llm_router.reset_provider_stats()


def _vendor(monkeypatch, *results):
    """A call layer returning `results` in turn (an exception is raised)."""
    queue = list(results)

    async def _call(client, key, model, messages, json_mode, max_tokens, shape=None):
        item = queue.pop(0) if len(queue) > 1 else queue[0]
        if isinstance(item, BaseException):
            raise item
        return item

    monkeypatch.setattr(llm_router, "_call_openai", _call)


def _ok(text: str = "fine") -> llm_router._Result:
    return llm_router._Result(
        content=text, prompt_tokens=1000, completion_tokens=200, had_usage=True,
        cached_prompt_tokens=400, finish_reason="stop",
    )


def _lines(caplog) -> list[re.Match]:
    return [
        m for r in caplog.records
        if (m := _LINE.match(r.getMessage())) is not None
    ]


def _invoke(task="gap_probe_writing", **kwargs):
    return asyncio.run(
        llm_router.invoke_llm(task, [{"role": "user", "content": SECRET}], **kwargs)
    )


def test_one_ai_call_line_per_call_with_counts_and_no_content(monkeypatch, caplog) -> None:
    _vendor(monkeypatch, _ok())
    caplog.set_level(logging.INFO)
    tenant = uuid.uuid4()
    with tenant_attribution(tenant):
        _invoke()
    lines = _lines(caplog)
    assert len(lines) == 1
    line = lines[0]
    assert line["task"] == "gap_probe_writing"
    assert line["tier"] == "terra"
    assert line["model"] == llm_providers.MODEL_TERRA
    assert line["outcome"] == "ok"
    assert (line["in"], line["cached"], line["out"]) == ("1000", "400", "200")
    assert line["retries"] == "0"
    assert float(line["cost"]) == pytest.approx(
        llm_providers.estimate_cost_usd(
            llm_providers.MODEL_TERRA, 1000, 200, cached_prompt_tokens=400
        ),
        abs=1e-6,
    )
    assert line["tenant"] == str(tenant)
    assert all(SECRET not in r.getMessage() for r in caplog.records)


def test_a_failed_call_is_traced_as_unavailable_with_its_retries(monkeypatch, caplog) -> None:
    request = httpx.Request("POST", llm_providers.OPENAI_CHAT_COMPLETIONS_URL)
    boom = httpx.HTTPStatusError("x", request=request, response=httpx.Response(500, request=request))
    _vendor(monkeypatch, boom)
    monkeypatch.setattr(llm_providers, "jittered_backoff_seconds", lambda *_: 0.0)
    monkeypatch.setattr(llm_router, "jittered_backoff_seconds", lambda *_: 0.0)
    caplog.set_level(logging.INFO)
    with pytest.raises(llm_router.LLMUnavailableError):
        _invoke()
    (line,) = _lines(caplog)
    assert line["outcome"] == "unavailable"
    assert int(line["retries"]) == llm_providers.retry_budget_for("gap_probe_writing") - 1
    assert line["tenant"] == "-"


def test_a_refusal_and_a_schema_violation_have_their_own_outcomes(monkeypatch, caplog) -> None:
    caplog.set_level(logging.INFO)
    _vendor(monkeypatch, llm_router._Result(content="", finish_reason="content_filter"))
    with pytest.raises(llm_router.ModelRefusal):
        _invoke()

    def _never(_text: str) -> None:
        raise ValueError("not the shape")

    _vendor(monkeypatch, _ok("{}"))
    with pytest.raises(llm_router.LLMUnavailableError):
        _invoke("gap_probe_writing", response_format_json=True, validate=_never)
    outcomes = [line["outcome"] for line in _lines(caplog)]
    assert outcomes == ["refusal", "schema_violation"]


def test_with_traces_off_nothing_touches_a_database(monkeypatch) -> None:
    assert get_settings().ai_call_traces is False

    def _no(*_a, **_k):
        raise AssertionError("no session may be opened with AI_CALL_TRACES off")

    monkeypatch.setattr(trace, "_trace_sessions", _no)
    _vendor(monkeypatch, _ok())
    assert _invoke() == "fine"


def test_a_failing_trace_write_never_fails_the_call(monkeypatch, caplog) -> None:
    monkeypatch.setattr(get_settings(), "ai_call_traces", True)

    def _down(*_a, **_k):
        raise ConnectionRefusedError("database down")

    monkeypatch.setattr(trace, "_trace_sessions", _down)
    _vendor(monkeypatch, _ok())
    caplog.set_level(logging.WARNING)

    async def go() -> str:
        text = await llm_router.invoke_llm("gap_probe_writing", [{"role": "user", "content": SECRET}])
        await trace.drain()
        return text

    assert asyncio.run(go()) == "fine"
    assert any("ai.call_trace_failed" in r.getMessage() for r in caplog.records)


def test_a_call_its_caller_cancelled_is_still_traced(monkeypatch) -> None:
    """A `wait_for` around a billed call times out: the call is traced and
    counted as cancelled, not lost (review M3)."""
    seen: list[trace.ModelCall] = []
    monkeypatch.setattr(trace, "submit_model_call", seen.append)

    async def _slow(*_a, **_k):
        await asyncio.sleep(5)

    monkeypatch.setattr(llm_router, "_call_openai", _slow)

    async def go() -> None:
        await asyncio.wait_for(
            llm_router.invoke_llm("gap_probe_writing", [{"role": "user", "content": "x"}]), 0.2
        )

    with pytest.raises(asyncio.TimeoutError):
        asyncio.run(go())
    assert [c.outcome_class for c in seen] == ["cancelled"]
    # Charged its worst case: the request had left and may be billed.
    assert seen[0].cost_usd > 0
    assert seen[0].cost_usd == pytest.approx(
        llm_router._worst_case_cost_usd(
            llm_providers.MODEL_TERRA, [{"role": "user", "content": "x"}],
            llm_providers.max_tokens_for("gap_probe_writing"),
        )
    )


def test_the_trace_write_is_outside_the_callers_deadline(monkeypatch) -> None:
    """A slow trace connection must not cancel a call whose answer arrived."""
    monkeypatch.setattr(get_settings(), "ai_call_traces", True)
    _vendor(monkeypatch, _ok())
    written: list[str] = []

    async def _slow_write(call):
        await asyncio.sleep(3.0)
        written.append(call.task_type)
        return True

    monkeypatch.setattr(trace, "_write_model_call", _slow_write)

    llm_router._graph()  # compiled once, so its import time is not in the deadline

    async def go() -> str:
        text = await asyncio.wait_for(
            llm_router.invoke_llm("gap_probe_writing", [{"role": "user", "content": "x"}]), 2.0
        )
        await trace.drain()
        return text

    assert asyncio.run(go()) == "fine"
    assert written == ["gap_probe_writing"]


def test_prompt_version_and_effort_reach_the_trace(monkeypatch) -> None:
    seen: list[trace.ModelCall] = []
    monkeypatch.setattr(trace, "submit_model_call", seen.append)
    monkeypatch.setattr(get_settings(), "llm_reasoning_effort", True)
    _vendor(monkeypatch, _ok())
    _invoke(prompt_version="remark.v3")
    (call,) = seen
    assert call.prompt_version == "remark.v3"
    assert call.reasoning_effort == "low"
    assert call.schema_mode == "text"
    assert call.cached_input_tokens == 400
    assert SECRET not in repr(call)


def test_an_embedding_call_is_traced_the_same_way(monkeypatch) -> None:
    from app.services import embeddings

    seen: list[trace.ModelCall] = []

    async def _capture(call: trace.ModelCall) -> bool:
        seen.append(call)
        return True

    async def _batch(_client, _key, texts, _input_type):
        sink = embeddings._usage_sink.get()
        if sink is not None:
            sink.append(7 * len(texts))
        return [[0.0] * embeddings.EMBEDDING_DIM for _ in texts]

    monkeypatch.setattr(trace, "record_model_call", _capture)
    monkeypatch.setattr(embeddings, "_embed_batch", _batch)
    monkeypatch.setattr(get_settings(), "voyage_context_4", "a-key")
    asyncio.run(embeddings.embed([SECRET, "two"]))
    (call,) = seen
    assert (call.task_type, call.model_id, call.outcome_class) == ("embedding", "voyage-4", "ok")
    assert call.input_tokens == 14
    assert SECRET not in repr(call)


def _slow_writes(monkeypatch, seconds: float) -> list[str]:
    monkeypatch.setattr(get_settings(), "ai_call_traces", True)
    written: list[str] = []

    async def _write(call):
        await asyncio.sleep(seconds)
        written.append(call.task_type)
        return True

    monkeypatch.setattr(trace, "_write_model_call", _write)
    return written


def test_a_finished_calls_row_is_written_before_the_call_returns(monkeypatch) -> None:
    """Durable on the normal path: awaited (under a shield), not left behind."""
    written = _slow_writes(monkeypatch, 0.2)
    _vendor(monkeypatch, _ok())
    assert _invoke() == "fine"
    assert written == ["gap_probe_writing"]


def test_a_worker_task_finishes_its_trace_writes_before_it_returns(monkeypatch) -> None:
    """Past the call's own wait, the runtime drains before its loop closes."""
    from app.workers import runtime

    written = _slow_writes(monkeypatch, trace.TRACE_WAIT_SECONDS + 0.5)
    _vendor(monkeypatch, _ok())

    async def body() -> str:
        return await llm_router.invoke_llm("gap_probe_writing", [{"role": "user", "content": "x"}])

    assert runtime._run(body()) == "fine"
    assert written == ["gap_probe_writing"]


def test_a_request_finishes_its_trace_writes_before_its_last_byte(monkeypatch) -> None:
    written = _slow_writes(monkeypatch, 0.3)
    events: list[str] = []

    async def app(scope, receive, send):
        trace.submit_model_call(trace.ModelCall(
            task_type="gap_probe_writing", model_id="m", model_tier="terra",
            outcome_class="ok", duration_ms=1,
        ))
        await send({"type": "http.response.start", "status": 200, "headers": []})
        await send({"type": "http.response.body", "body": b"ok", "more_body": False})

    async def send(message):
        if message["type"] == "http.response.body":
            events.append(f"body after {list(written)}")

    async def receive():
        return {"type": "http.request"}

    asyncio.run(trace.TraceDrainMiddleware(app)({"type": "http"}, receive, send))
    assert events == ["body after ['gap_probe_writing']"]


def _worst(task: str = "gap_probe_writing") -> float:
    return llm_router._worst_case_cost_usd(
        llm_providers.MODEL_TERRA, [{"role": "user", "content": SECRET}],
        llm_providers.max_tokens_for(task),
    )


def _failed_call(monkeypatch, failure: BaseException) -> trace.ModelCall:
    """The trace of a call whose every attempt failed with `failure`."""
    seen: list[trace.ModelCall] = []
    monkeypatch.setattr(trace, "submit_model_call", seen.append)
    monkeypatch.setattr(llm_router, "jittered_backoff_seconds", lambda *_: 0.0)
    _vendor(monkeypatch, failure)
    with pytest.raises(llm_router.LLMUnavailableError):
        _invoke()
    (call,) = seen
    return call


def _failed_cost(monkeypatch, failure: BaseException) -> float:
    return _failed_call(monkeypatch, failure).cost_usd


def test_a_read_timeout_is_charged_its_worst_case(monkeypatch) -> None:
    """The request was sent; the answer may have been billed."""
    request = httpx.Request("POST", llm_providers.OPENAI_CHAT_COMPLETIONS_URL)
    call = _failed_call(monkeypatch, httpx.ReadTimeout("slow", request=request))
    assert call.attempts >= 1
    assert call.cost_usd == pytest.approx(_worst() * call.attempts)


def test_a_connect_failure_and_an_error_status_are_not_charged(monkeypatch) -> None:
    request = httpx.Request("POST", llm_providers.OPENAI_CHAT_COMPLETIONS_URL)
    assert _failed_cost(monkeypatch, httpx.ConnectError("refused", request=request)) == 0.0
    rate_limited = httpx.HTTPStatusError(
        "429", request=request, response=httpx.Response(429, request=request)
    )
    assert _failed_cost(monkeypatch, rate_limited) == 0.0


def test_a_200_whose_body_cannot_be_read_is_charged_its_worst_case(monkeypatch) -> None:
    import json as _json

    cost = _failed_cost(monkeypatch, _json.JSONDecodeError("bad", "{", 0))
    assert cost == pytest.approx(_worst())

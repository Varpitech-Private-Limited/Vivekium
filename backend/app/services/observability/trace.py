"""One row per model call: which call, how long, what it cost and why it failed.

`llm_router.invoke_llm`, `embeddings.embed` and the batch path record every
model call here. The row goes to `agent_execution_traces` when `AI_CALL_TRACES`
is on; the log line is always written.

CONTENT NEVER CROSSES THIS MODULE. Labels, counts, timings and an outcome class
only: no prompt, no answer, no remark. A trace is far more widely readable than
the database it came from.

RECORDING NEVER BREAKS THE CALL. A failed write is a WARNING naming the
exception class: the model work it observes has already happened.
"""
from __future__ import annotations

import asyncio
import contextlib
import contextvars
import logging
import uuid
from collections.abc import Iterator
from dataclasses import dataclass
from typing import Any

from sqlalchemy import text

from app.models.agent import STATUS_FAILED, STATUS_SUCCESS

logger = logging.getLogger(__name__)

# ── Failure categories (System 9's RCA) ──────────────────────────────────────
# Deliberately few. A taxonomy with twenty categories is one nobody uses
# consistently, and the point is to be able to say "70% of failures are
# retrieval quality" without arguing about the boundary.
RCA_PROMPT_QUALITY = "prompt_quality"
RCA_RETRIEVAL_QUALITY = "retrieval_quality"
RCA_TOOL_OUTPUT = "tool_output"
RCA_TIMEOUT = "timeout"
RCA_AUTHORIZATION = "authorization"
RCA_PROVIDER = "provider"
RCA_BUDGET = "budget"
RCA_UNKNOWN = "unknown"

#: Defect type or error substring to category. First match wins, so the more
#: specific entries come first.
_RCA_RULES: tuple[tuple[str, str], ...] = (
    ("permission", RCA_AUTHORIZATION),
    ("toolpermission", RCA_AUTHORIZATION),
    ("timeout", RCA_TIMEOUT),
    ("timed out", RCA_TIMEOUT),
    ("deadline", RCA_TIMEOUT),
    ("tooloutput", RCA_TOOL_OUTPUT),
    ("bad_output", RCA_TOOL_OUTPUT),
    ("budget", RCA_BUDGET),
    ("cost", RCA_BUDGET),
    ("llmunavailable", RCA_PROVIDER),
    ("provider", RCA_PROVIDER),
    ("no_context", RCA_RETRIEVAL_QUALITY),
    ("not_grounded", RCA_RETRIEVAL_QUALITY),
    ("retrieval", RCA_RETRIEVAL_QUALITY),
    ("generic_language", RCA_PROMPT_QUALITY),
    ("word_count", RCA_PROMPT_QUALITY),
    ("banned_phrase", RCA_PROMPT_QUALITY),
    ("similarity", RCA_PROMPT_QUALITY),
    ("missing_", RCA_PROMPT_QUALITY),
)


def categorise(defects: list[dict[str, Any]], error: str | None = None) -> str:
    """Map what went wrong onto one of the eight categories.

    Reads the DEFECT TYPE first and the error string second, because a defect is
    structured and an error message is prose somebody may reword.
    """
    haystacks = [str(defect.get("type", "")).casefold() for defect in defects]
    haystacks += [str(defect.get("location", "")).casefold() for defect in defects]
    if error:
        haystacks.append(str(error).casefold())

    for needle, category in _RCA_RULES:
        if any(needle in haystack for haystack in haystacks):
            return category
    return RCA_UNKNOWN


# ── One row per model call (O1) ──────────────────────────────────────────────
#
# Written by `llm_router.invoke_llm` (and `embeddings.embed`) after the call
# has finished, success or failure: labels and counts only, never a message.
# The row goes through its OWN short session on a NullPool engine, never the
# caller's session, so a failed write cannot abort the caller's transaction,
# and nothing is pooled across a worker's `asyncio.run` loops.

AGENT_TYPE_MODEL_CALL = "model_call"

#: The application (job_candidate_links row) a model call is for, when the
#: code running it knows one: a worker job on a link, set by the runtime.
_current_link: contextvars.ContextVar[uuid.UUID | None] = contextvars.ContextVar(
    "trace_current_link", default=None
)


def current_link_id() -> uuid.UUID | None:
    return _current_link.get()


@contextlib.contextmanager
def link_attribution(link_id: uuid.UUID | str | None) -> Iterator[None]:
    """Attribute model calls inside this block to one application."""
    token = _current_link.set(uuid.UUID(str(link_id)) if link_id else None)
    try:
        yield
    finally:
        _current_link.reset(token)

OUTCOME_OK = "ok"


@dataclass(frozen=True)
class ModelCall:
    """One logical model call. A closed field set: nothing here is content."""

    task_type: str
    model_id: str
    model_tier: str | None
    outcome_class: str
    duration_ms: int
    tenant_id: uuid.UUID | None = None
    link_id: uuid.UUID | None = None
    prompt_version: str | None = None
    input_tokens: int = 0
    cached_input_tokens: int | None = None
    output_tokens: int = 0
    reasoning_effort: str | None = None
    attempts: int = 1
    cost_usd: float = 0.0
    schema_mode: str | None = None

    @property
    def retries(self) -> int:
        return max(self.attempts - 1, 0)


def log_model_call(call: ModelCall) -> None:
    """The `ai.call` line. CloudWatch metric filters match this exact prefix
    and these keys, so they are a contract: no content, ever."""
    logger.info(
        "ai.call task=%s tier=%s model=%s outcome=%s in=%d cached_in=%d out=%d "
        "effort=%s retries=%d cost_usd=%.6f tenant=%s",
        call.task_type,
        call.model_tier or "-",
        call.model_id,
        call.outcome_class,
        call.input_tokens,
        call.cached_input_tokens or 0,
        call.output_tokens,
        call.reasoning_effort or "-",
        call.retries,
        call.cost_usd,
        call.tenant_id or "-",
    )


_trace_engine: Any = None


def _trace_sessions() -> Any:
    """A session factory on this module's own NullPool engine."""
    global _trace_engine
    from sqlalchemy.ext.asyncio import async_sessionmaker  # noqa: PLC0415
    from sqlalchemy.pool import NullPool  # noqa: PLC0415

    from app.core.db import new_engine  # noqa: PLC0415 -- import cycle

    if _trace_engine is None:
        _trace_engine = new_engine(poolclass=NullPool)  # type: ignore[no-untyped-call]
    return async_sessionmaker(_trace_engine, expire_on_commit=False)


_MODEL_CALL_INSERT = text(
    """
    INSERT INTO agent_execution_traces (
        request_id, tenant_id, link_id, agent_type, task_type, status, attempts, degraded,
        duration_ms, generated_tokens, cost_usd, tool_calls, stages, defects,
        failure_category, model_id, model_tier, prompt_version, input_tokens,
        cached_input_tokens, output_tokens, reasoning_effort, retries,
        outcome_class, schema_mode
    ) VALUES (
        :request_id, :tenant_id, :link_id, :agent_type, :task_type, :status, :attempts, false,
        :duration_ms, 0, :cost_usd, 0, '[]'::jsonb, '[]'::jsonb,
        :failure_category, :model_id, :model_tier, :prompt_version, :input_tokens,
        :cached_input_tokens, :output_tokens, :reasoning_effort, :retries,
        :outcome_class, :schema_mode
    )
    """
)


#: Trace writes the router started and nobody awaits. Strong references, so
#: a task is not collected mid-write; `drain` waits for them.
_pending: set[asyncio.Task[bool]] = set()


#: How long a finished call waits for its own trace row. The write is shielded,
#: so it carries on past this; the wait only bounds the caller's delay.
TRACE_WAIT_SECONDS = 1.0

#: How long the end of a request or a worker task waits for pending writes.
DRAIN_SECONDS = 5.0


def submit_model_call(call: ModelCall) -> asyncio.Task[bool] | None:
    """Log the call now and start writing its row (review M3).

    Synchronous, so it is safe while the caller is being cancelled: that path
    only starts the write. The normal path awaits the returned task under
    `asyncio.shield` (`await_model_call`), and whatever is still pending is
    drained at the end of every request (`TraceDrainMiddleware`) and every
    worker task (`workers.runtime._run`), so a frozen Lambda loses none.
    """
    from app.core.config import get_settings  # noqa: PLC0415

    log_model_call(call)
    if not get_settings().ai_call_traces:
        return None
    try:
        task = asyncio.get_running_loop().create_task(_write_model_call(call))
    except RuntimeError:  # no running loop: nothing to write on
        logger.warning("ai.call_trace_failed task=%s err=NoRunningLoop", call.task_type)
        return None
    _pending.add(task)
    task.add_done_callback(_pending.discard)
    return task


async def await_model_call(call: ModelCall, wait: float = TRACE_WAIT_SECONDS) -> None:
    """Write the row and wait for it, up to `wait`. Shielded: a caller's
    cancellation or the bound stops the WAIT, never the write."""
    task = submit_model_call(call)
    if task is None:
        return
    try:
        await asyncio.wait_for(asyncio.shield(task), wait)
    except asyncio.TimeoutError:
        logger.warning("ai.call_trace_slow task=%s left_pending=1", call.task_type)


async def drain(timeout: float = DRAIN_SECONDS) -> None:
    """Wait for the trace writes this process started, bounded."""
    if _pending:
        await asyncio.wait(list(_pending), timeout=timeout)


class TraceDrainMiddleware:
    """Finish pending model-call trace writes before a response completes.

    Pure ASGI: the drain runs before the LAST body message is sent, so on
    Lambda the invocation cannot end (and freeze) with a write half done.
    """

    def __init__(self, app: Any) -> None:
        self.app = app

    async def __call__(self, scope: dict[str, Any], receive: Any, send: Any) -> None:
        if scope.get("type") != "http":
            await self.app(scope, receive, send)
            return

        async def _send(message: dict[str, Any]) -> None:
            if message.get("type") == "http.response.body" and not message.get("more_body"):
                await drain()
            await send(message)

        await self.app(scope, receive, _send)


async def record_model_call(call: ModelCall) -> bool:
    """Log the call and, with `AI_CALL_TRACES` on, write its row now. Never
    raises. For callers outside a deadline (embeddings, the batch path)."""
    from app.core.config import get_settings  # noqa: PLC0415

    log_model_call(call)
    if not get_settings().ai_call_traces:
        return False
    return await _write_model_call(call)


async def _write_model_call(call: ModelCall) -> bool:
    """Write one model-call row in its own short session. Never raises.

    A write that fails is a recorded degradation (a WARNING naming the
    exception class), not a failed call: the model work already happened.
    """
    from app.core.db import tenant_scope  # noqa: PLC0415

    ok = call.outcome_class == OUTCOME_OK
    params = {
        "request_id": uuid.uuid4().hex[:16],
        "tenant_id": str(call.tenant_id) if call.tenant_id else None,
        "link_id": str(call.link_id) if call.link_id else None,
        "agent_type": AGENT_TYPE_MODEL_CALL,
        "task_type": call.task_type[:40],
        "status": STATUS_SUCCESS if ok else STATUS_FAILED,
        "attempts": call.attempts,
        "duration_ms": call.duration_ms,
        "cost_usd": round(call.cost_usd, 6),
        "failure_category": None if ok else categorise([], call.outcome_class),
        "model_id": call.model_id[:64],
        "model_tier": call.model_tier,
        "prompt_version": call.prompt_version[:80] if call.prompt_version else None,
        "input_tokens": call.input_tokens,
        "cached_input_tokens": call.cached_input_tokens,
        "output_tokens": call.output_tokens,
        "reasoning_effort": call.reasoning_effort,
        "retries": call.retries,
        "outcome_class": call.outcome_class[:32],
        "schema_mode": call.schema_mode,
    }
    try:
        async with _trace_sessions()() as session:
            async with session.begin():
                if call.tenant_id is not None:
                    async with tenant_scope(session, call.tenant_id):
                        await session.execute(_MODEL_CALL_INSERT, params)
                else:
                    await session.execute(_MODEL_CALL_INSERT, params)
        return True
    except Exception as exc:  # noqa: BLE001 -- observing must never fail the work
        logger.warning(
            "ai.call_trace_failed task=%s err=%s", call.task_type, type(exc).__name__
        )
        return False

"""One trace row per model call (O1), against real Postgres.

Needs the test database (`scripts/test.sh`). Asserts from a second connection:
one `agent_type = 'model_call'` row per call, attributed to the tenant, with
no message content anywhere in it, and a trace write that fails neither fails
the call nor touches the caller's own transaction.
"""
from __future__ import annotations

import asyncio
import uuid

import pytest
import sqlalchemy as sa
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.core.config import get_settings
from app.core.db import tenant_attribution
from app.models.agent import AgentExecutionTrace
from app.services import llm_router
from app.services.llm_router import _RouterKey
from app.services.observability import trace

SECRET = "CANDIDATE-SAID-OKAPI-77"
LINK = uuid.uuid4()


def _run(coro):
    loop = asyncio.new_event_loop()
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()


def _sessions():
    return async_sessionmaker(
        create_async_engine(get_settings().database_url, poolclass=NullPool),
        expire_on_commit=False,
    )


@pytest.fixture(autouse=True)
def _wiring(monkeypatch):
    monkeypatch.setattr(get_settings(), "ai_call_traces", True)
    monkeypatch.setattr(trace, "_trace_engine", None)
    monkeypatch.setattr(
        llm_router, "key_for_model", lambda model: _RouterKey(api_key="k", fingerprint="fp")
    )

    async def _call(client, key, model, messages, json_mode, max_tokens, shape=None):
        return llm_router._Result(
            content=f"echo {SECRET}", prompt_tokens=500, completion_tokens=60,
            had_usage=True, cached_prompt_tokens=100, finish_reason="stop",
        )

    monkeypatch.setattr(llm_router, "_call_openai", _call)
    llm_router.reset_provider_stats()
    yield
    llm_router.reset_provider_stats()


async def _tenant() -> uuid.UUID:
    tenant = uuid.uuid4()
    async with _sessions()() as session:
        async with session.begin():
            await session.execute(
                sa.text(
                    "INSERT INTO tenants (id, name, domain, spf_dkim_status) "
                    "VALUES (:id, :name, :domain, 'pending')"
                ),
                {"id": str(tenant), "name": f"Trace-{tenant.hex[:6]}",
                 "domain": f"{tenant.hex[:10]}.trace.test"},
            )
    return tenant


async def _rows(tenant: uuid.UUID) -> list[dict]:
    async with _sessions()() as session:
        result = await session.execute(
            sa.text(
                "SELECT * FROM agent_execution_traces "
                "WHERE agent_type = 'model_call' AND tenant_id = :tid ORDER BY created_at"
            ),
            {"tid": str(tenant)},
        )
        return [dict(row._mapping) for row in result]


def test_one_row_per_model_call_with_no_content() -> None:
    async def go() -> tuple[uuid.UUID, list[dict]]:
        tenant = await _tenant()
        with tenant_attribution(tenant), trace.link_attribution(LINK):
            for _ in range(2):
                await llm_router.invoke_llm(
                    "gap_probe_writing", [{"role": "user", "content": SECRET}],
                    prompt_version="remark.v3",
                )
        await trace.drain()
        return tenant, await _rows(tenant)

    tenant, rows = _run(go())
    assert len(rows) == 2
    row = rows[0]
    assert row["task_type"] == "gap_probe_writing"
    assert row["model_tier"] == "terra"
    assert row["outcome_class"] == "ok"
    assert row["status"] == "success"
    assert (row["input_tokens"], row["cached_input_tokens"], row["output_tokens"]) == (500, 100, 60)
    assert row["retries"] == 0
    assert row["prompt_version"] == "remark.v3"
    assert row["schema_mode"] == "text"
    assert row["link_id"] == LINK
    assert float(row["cost_usd"]) > 0
    # No message content, in any column.
    assert all(SECRET not in str(value) for r in rows for value in r.values())


async def _caller_row(session, marker: str, task_type: str) -> None:
    await session.execute(
        sa.insert(AgentExecutionTrace).values(
            request_id=marker, agent_type="caller", task_type=task_type, status="success"
        )
    )


def test_a_failing_trace_write_leaves_the_call_and_the_callers_transaction_alone() -> None:
    """The trace names a tenant that does not exist, so its insert fails the
    foreign key in the trace's own session. The call still returns, and the
    caller's open transaction commits both of its own rows."""

    async def go() -> tuple[str, int]:
        ghost = uuid.uuid4()
        marker = uuid.uuid4().hex[:16]
        async with _sessions()() as session:
            async with session.begin():
                await _caller_row(session, marker, "before")
                with tenant_attribution(ghost):
                    text = await llm_router.invoke_llm(
                        "gap_probe_writing", [{"role": "user", "content": SECRET}]
                    )
                await _caller_row(session, marker, "after")
            await trace.drain()
        async with _sessions()() as second:
            count = (
                await second.execute(
                    sa.text("SELECT count(*) FROM agent_execution_traces WHERE request_id = :r"),
                    {"r": marker},
                )
            ).scalar_one()
            ghosts = (
                await second.execute(
                    sa.text("SELECT count(*) FROM agent_execution_traces WHERE tenant_id = :t"),
                    {"t": str(ghost)},
                )
            ).scalar_one()
        assert ghosts == 0
        return text, int(count)

    text, count = _run(go())
    assert text == f"echo {SECRET}"
    assert count == 2

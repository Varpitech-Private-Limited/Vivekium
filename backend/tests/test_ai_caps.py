"""Per-company limits on paid AI work (W-34): deferred, never dropped.

Drives `ai_caps.admit` against real `background_jobs` rows and reads the
committed row back: a job over the daily cap waits for midnight India time, a
job over the simultaneous-jobs cap waits a minute, and the recruiter's status
sentence names no number.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.core.config import get_settings
from app.core.db import superadmin_scope
from app.models.background_job import BackgroundJob
from app.services import ai_caps
from app.workers import jobs, schedule
from tests.support.tenant_cleanup import purge_tenants_sql

KIND = "pickready.run_matching"


def test_the_day_turns_at_midnight_india_time() -> None:
    # 18:29 UTC is 23:59 IST; 18:31 UTC is 00:01 IST the next day.
    late = ai_caps.day_window(datetime(2026, 12, 16, 18, 29, tzinfo=timezone.utc))
    early = ai_caps.day_window(datetime(2026, 12, 16, 18, 31, tzinfo=timezone.utc))
    assert late[1] == early[0] == datetime(2026, 12, 16, 18, 30, tzinfo=timezone.utc)


def test_a_deferred_job_reads_a_plain_sentence_with_no_number() -> None:
    for why in (jobs.DEFERRED_DAILY_CAP, jobs.DEFERRED_COMPANY_BUSY):
        row = BackgroundJob(
            id=uuid.uuid4(), kind=KIND, route="lambda", state="queued",
            failure_class=why, payload={}, attempts=0,
        )
        message = jobs.public_view(row)["message"]
        assert message != jobs._MESSAGES["queued"]
        assert not any(ch.isdigit() for ch in message), message


@pytest.fixture()
async def world(monkeypatch):
    engine = create_async_engine(get_settings().database_url)
    try:
        async with engine.connect():
            pass
    except Exception:  # noqa: BLE001 -- any connect failure means "no DB here"
        await engine.dispose()
        pytest.skip("no database reachable")
    factory = async_sessionmaker(engine, expire_on_commit=False)
    tenant = uuid.uuid4()
    async with factory() as s:
        async with s.begin():
            async with superadmin_scope(s):
                await s.execute(
                    text(
                        "INSERT INTO tenants (id, name, domain, spf_dkim_status) "
                        "VALUES (:id, :n, :d, 'pending')"
                    ),
                    {"id": str(tenant), "n": f"Caps {tenant.hex[:8]}",
                     "d": f"{tenant.hex[:12]}.caps.test"},
                )
    monkeypatch.setattr(get_settings(), "ai_daily_cap_per_company", 2)
    monkeypatch.setattr(get_settings(), "ai_concurrent_jobs_per_company", 1)
    yield factory, tenant
    async with factory() as s:
        async with s.begin():
            async with superadmin_scope(s):
                await s.execute(
                    text("DELETE FROM background_jobs WHERE tenant_id = :t"), {"t": str(tenant)}
                )
                await s.execute(text(purge_tenants_sql("id = :t")), {"t": str(tenant)})
    await engine.dispose()


async def _job(factory, tenant, *, state="running", started_at=None) -> uuid.UUID:
    run_id = uuid.uuid4()
    async with factory() as s:
        async with s.begin():
            async with superadmin_scope(s):
                s.add(BackgroundJob(
                    id=run_id, tenant_id=tenant, kind=KIND, route="lambda",
                    payload={"args": [], "kwargs": {}}, state=state,
                    started_at=started_at, attempts=1, dispatch_attempts=1,
                ))
    return run_id


async def _admit(factory, run_id) -> str:
    async with factory() as s:
        async with superadmin_scope(s):
            return await ai_caps.admit(s, str(run_id), KIND)


async def _row(factory, run_id) -> BackgroundJob:
    async with factory() as s:
        async with superadmin_scope(s):
            return (
                await s.execute(select(BackgroundJob).where(BackgroundJob.id == run_id))
            ).scalar_one()


async def test_under_both_caps_the_job_runs(world) -> None:
    factory, tenant = world
    run_id = await _job(factory, tenant, started_at=datetime.now(timezone.utc))
    assert await _admit(factory, run_id) == ai_caps.ADMITTED
    assert (await _row(factory, run_id)).state == "running"


async def test_over_the_daily_cap_the_job_waits_for_midnight_india_time(world) -> None:
    factory, tenant = world
    now = datetime.now(timezone.utc)
    for _ in range(2):
        await _job(factory, tenant, state="succeeded", started_at=now)
    # Yesterday's work does not count against today.
    await _job(factory, tenant, state="succeeded", started_at=now - timedelta(days=1))
    run_id = await _job(factory, tenant, started_at=now)
    second = await _job(factory, tenant, started_at=now)
    schedule.clear_recorded()

    assert await _admit(factory, run_id) == jobs.DEFERRED_DAILY_CAP
    assert await _admit(factory, second) == jobs.DEFERRED_DAILY_CAP
    # One re-drive of the ledger sweep at midnight India time, shared by both.
    runs = [r for r in schedule.recorded() if r.task == "pickready.sweep_background_jobs"]
    assert len(runs) == 1 and runs[0].at >= ai_caps.day_window(now)[1]
    row = await _row(factory, run_id)
    assert row.state == "queued" and row.started_at is None
    assert row.next_retry_at == ai_caps.day_window(now)[1]
    assert row.failure_class == jobs.DEFERRED_DAILY_CAP
    assert row.dispatch_attempts == 0 and row.attempts == 0
    # Not dropped: the ledger sweep re-drives it once its time comes.
    assert jobs.due(row, row.next_retry_at)
    assert jobs.decide(row, row.next_retry_at).action == "redrive"


async def test_over_the_simultaneous_cap_the_job_waits_a_moment(world) -> None:
    factory, tenant = world
    now = datetime.now(timezone.utc) - timedelta(days=1)
    await _job(factory, tenant, state="running", started_at=now)
    run_id = await _job(factory, tenant, started_at=datetime.now(timezone.utc))

    assert await _admit(factory, run_id) == jobs.DEFERRED_COMPANY_BUSY
    row = await _row(factory, run_id)
    assert row.state == "queued"
    assert row.next_retry_at - datetime.now(timezone.utc) <= ai_caps.BUSY_WAIT + timedelta(minutes=1)


async def test_a_job_with_no_company_is_never_capped(world) -> None:
    factory, _ = world
    run_id = await _job(factory, None, started_at=datetime.now(timezone.utc))
    try:
        assert await _admit(factory, run_id) == ai_caps.ADMITTED
    finally:
        async with factory() as s:
            async with s.begin():
                async with superadmin_scope(s):
                    await s.execute(
                        text("DELETE FROM background_jobs WHERE id = :i"), {"i": str(run_id)}
                    )


async def test_candidate_uploads_never_share_one_company_limit(world) -> None:
    """`superadmin_scope` pins the all-zero tenant and `tenant_id` defaults to
    that setting, so every candidate's own upload carries the same non-company."""
    factory, _ = world
    now = datetime.now(timezone.utc)
    ids = []
    try:
        for state in ("succeeded", "succeeded", "running", "running"):
            run_id = await _job(factory, None, state=state, started_at=now)
            ids.append(run_id)
        # The value a candidate route really stores, not NULL.
        assert (await _row(factory, ids[-1])).tenant_id == uuid.UUID(int=0)
        assert await _admit(factory, ids[-1]) == ai_caps.ADMITTED
        assert (await _row(factory, ids[-1])).state == "running"
    finally:
        async with factory() as s:
            async with s.begin():
                async with superadmin_scope(s):
                    await s.execute(
                        text("DELETE FROM background_jobs WHERE id = ANY(:ids)"),
                        {"ids": [str(i) for i in ids]},
                    )


# ── The daily dollar budget (Humalligence S5) ────────────────────────────────


async def _spend(factory, tenant, usd: float, *, at=None, agent_type="model_call") -> None:
    async with factory() as s:
        async with s.begin():
            async with superadmin_scope(s):
                await s.execute(
                    text(
                        "INSERT INTO agent_execution_traces (request_id, tenant_id, "
                        " agent_type, task_type, status, cost_usd, created_at) "
                        "VALUES (:r, :t, :a, 'extraction', 'success', :usd, :at)"
                    ),
                    {"r": uuid.uuid4().hex[:16], "t": str(tenant) if tenant else None,
                     "a": agent_type, "usd": usd, "at": at or datetime.now(timezone.utc)},
                )


@pytest.fixture()
def budget_on(monkeypatch):
    monkeypatch.setattr(get_settings(), "ai_call_traces", True)
    monkeypatch.setattr(get_settings(), "ai_daily_budget_usd_per_company", 5.0)
    ai_caps.clear_spend_cache()
    yield
    ai_caps.clear_spend_cache()


async def test_todays_spend_is_this_companys_model_calls_since_midnight_india_time(
    world, budget_on
) -> None:
    factory, tenant = world
    other = uuid.uuid4()
    now = datetime.now(timezone.utc)
    await _spend(factory, tenant, 1.25)
    await _spend(factory, tenant, 0.75)
    await _spend(factory, tenant, 9.0, at=ai_caps.day_window(now)[0] - timedelta(minutes=1))
    await _spend(factory, tenant, 9.0, agent_type="miti")
    await _spend(factory, None, 9.0)
    async with factory() as s:
        async with superadmin_scope(s):
            spent = await ai_caps.spend_today_usd(tenant, session=s)
            ai_caps.clear_spend_cache()
            none = await ai_caps.spend_today_usd(other, session=s)
    assert spent == pytest.approx(2.0)
    assert none == 0.0


async def test_over_the_dollar_budget_a_capped_job_waits_for_midnight(world, budget_on) -> None:
    """Under the item cap (2) but over the 5 USD budget: deferred the same way."""
    factory, tenant = world
    now = datetime.now(timezone.utc)
    await _spend(factory, tenant, 5.0)
    run_id = await _job(factory, tenant, started_at=now)
    assert await _admit(factory, run_id) == jobs.DEFERRED_DAILY_CAP
    row = await _row(factory, run_id)
    assert row.state == "queued" and row.next_retry_at == ai_caps.day_window(now)[1]


async def test_under_the_dollar_budget_the_item_cap_still_decides(world, budget_on) -> None:
    factory, tenant = world
    now = datetime.now(timezone.utc)
    await _spend(factory, tenant, 1.0)
    run_id = await _job(factory, tenant, started_at=now)
    assert await _admit(factory, run_id) == ai_caps.ADMITTED


async def test_a_running_job_the_router_stopped_is_deferred_not_failed(world, budget_on) -> None:
    factory, tenant = world
    run_id = await _job(factory, tenant, started_at=datetime.now(timezone.utc))
    async with factory() as s:
        async with superadmin_scope(s):
            assert await ai_caps.defer_for_spend(s, str(run_id)) == jobs.DEFERRED_DAILY_CAP
    row = await _row(factory, run_id)
    assert row.state == "queued" and row.failure_class == jobs.DEFERRED_DAILY_CAP
    assert jobs.decide(row, row.next_retry_at).action == "redrive"


async def test_a_jobs_calls_are_attributed_from_its_own_row(world) -> None:
    """Review M1, E3: a bypass task has no tenant_scope, so the company and
    the application come from the background_jobs row."""
    factory, tenant = world
    link = uuid.uuid4()
    on_link, plain = uuid.uuid4(), uuid.uuid4()
    async with factory() as s:
        async with s.begin():
            async with superadmin_scope(s):
                for run_id, kind, rtype, rid in (
                    (on_link, "pickready.run_functional_assessment", "job_candidate_link", str(link)),
                    (plain, KIND, "job", str(uuid.uuid4())),
                ):
                    s.add(BackgroundJob(
                        id=run_id, tenant_id=tenant, kind=kind, route="lambda",
                        payload={"args": [], "kwargs": {}}, state="running",
                        resource_type=rtype, resource_id=rid, attempts=1, dispatch_attempts=1,
                    ))
    async with factory() as s:
        async with superadmin_scope(s):
            assert await ai_caps.job_attribution(s, str(on_link)) == (tenant, link)
            assert await ai_caps.job_attribution(s, str(plain)) == (tenant, None)
            assert await ai_caps.job_attribution(s, str(uuid.uuid4())) == (None, None)

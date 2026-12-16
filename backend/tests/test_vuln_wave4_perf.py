"""Regression tests for wave 4, lane 8 (backend performance and reliability).

Each test names the finding it pins. None needs the database or the store.
"""
from __future__ import annotations

import threading

import pytest
from sqlalchemy.orm import Session
from sqlalchemy.pool import NullPool
from sqlalchemy.util.concurrency import greenlet_spawn

from app.core import after_commit, db
from app.core.config import get_settings
from app.workers import runtime


def test_perf_d01_one_rds_client_per_process(monkeypatch):
    import boto3

    built = []
    monkeypatch.setattr(boto3, "client", lambda name: built.append(name) or object())
    db._rds_client.cache_clear()
    settings = get_settings().model_copy(update={
        "db_iam_user": "vivekium_app", "db_endpoint": "db.example.internal", "db_name": "vivekium",
    })
    monkeypatch.setattr(db, "get_settings", lambda: settings)
    try:
        db.new_engine()
        db.new_engine()
    finally:
        db._rds_client.cache_clear()
    assert built == ["rds"]


def test_perf_d01_ledger_ops_share_one_nullpool_engine(monkeypatch):
    made = []
    monkeypatch.setattr(runtime, "_ledger_engine", None)
    monkeypatch.setattr(runtime, "new_engine", lambda **kw: made.append(kw) or object())

    first = runtime._shared_bypass_engine()
    assert runtime._shared_bypass_engine() is first
    assert len(made) == 1
    assert made[0]["poolclass"] is NullPool
    # The bypass is a startup parameter, so a connection opened after a commit has it too.
    assert made[0]["connect_args"] == {"server_settings": {"app.bypass_rls": "on"}}


async def test_perf_d02_after_commit_callbacks_run_off_the_event_loop():
    sync = Session()
    loop_thread = threading.get_ident()
    seen: list[int] = []
    after_commit.on_commit(sync, lambda: seen.append(threading.get_ident()), label="t")

    await greenlet_spawn(after_commit._run_callbacks, sync)

    assert len(seen) == 1 and seen[0] != loop_thread


async def test_perf_d02_a_failing_offloaded_callback_is_still_never_raised():
    sync = Session()

    def boom() -> None:
        raise RuntimeError("sqs down")

    after_commit.on_commit(sync, boom, label="t")
    await greenlet_spawn(after_commit._run_callbacks, sync)


def test_perf_d02_a_sync_session_still_runs_callbacks_inline():
    sync = Session()
    seen: list[int] = []
    after_commit.on_commit(sync, lambda: seen.append(threading.get_ident()), label="t")
    after_commit._run_callbacks(sync)
    assert seen == [threading.get_ident()]


# -- REL-D12: no transaction across a model call --------------------------------


class _FakeSession:
    def __init__(self) -> None:
        self.info: dict = {}
        self.open = True
        self.commits = 0

    def in_transaction(self) -> bool:
        return self.open

    async def commit(self) -> None:
        self.commits += 1
        self.open = False


async def test_rel_d12_model_call_commits_only_an_opted_in_session():
    session = _FakeSession()
    await db.end_transaction_for_model_call()
    assert session.commits == 0

    async with db.commit_before_model_calls(session):
        await db.end_transaction_for_model_call()
        await db.end_transaction_for_model_call()  # nothing open: no second commit
    assert session.commits == 1

    session.open = True
    await db.end_transaction_for_model_call()  # outside the block again
    assert session.commits == 1


async def test_rel_d12_concurrent_model_calls_commit_once():
    import asyncio

    session = _FakeSession()
    async with db.commit_before_model_calls(session):
        await asyncio.gather(*(db.end_transaction_for_model_call() for _ in range(5)))
    assert session.commits == 1


async def test_rel_d12_invoke_llm_ends_the_transaction_first(monkeypatch):
    from app.services import llm_router

    order: list[str] = []

    async def ended() -> None:
        order.append("commit")

    async def inner(*_a, **_k) -> str:
        order.append("call")
        return "ok"

    monkeypatch.setattr(db, "end_transaction_for_model_call", ended)
    monkeypatch.setattr(llm_router, "_invoke_llm_inner", inner)
    assert await llm_router.invoke_llm("report_synthesis", [{"role": "user", "content": "x"}]) == "ok"
    assert order == ["commit", "call"]


@pytest.fixture
def memory_kv(monkeypatch):
    from app.core import kv

    store: dict[str, str] = {}

    async def set_if_absent(pk, value, ttl, sk=kv.NO_SUB):
        if pk in store:
            return False
        store[pk] = value
        return True

    async def delete_if(pk, expected, sk=kv.NO_SUB):
        if store.get(pk) == expected:
            del store[pk]
            return True
        return False

    monkeypatch.setattr(kv, "set_if_absent", set_if_absent)
    monkeypatch.setattr(kv, "delete_if", delete_if)
    return store


async def test_rel_d12_a_held_lease_refuses_a_second_run(memory_kv):
    from app.services import locks

    async with locks.lease(locks.SCORING, "link-1") as first:
        assert first is True
        async with locks.lease(locks.SCORING, "link-1") as second:
            assert second is False
        async with locks.lease(locks.SCORING, "link-2") as other:
            assert other is True
    assert memory_kv == {}


async def test_rel_d12_a_lease_is_released_when_the_run_raises(memory_kv):
    from app.services import locks

    with pytest.raises(RuntimeError):
        async with locks.lease(locks.MATCHING, "job-1"):
            raise RuntimeError("model down")
    assert await locks.try_lease(locks.MATCHING, "job-1") is not None


async def test_rel_d12_release_never_frees_another_holders_lease(memory_kv):
    from app.services import locks

    token = await locks.try_lease(locks.YUKTI_LINK, "l")
    await locks.release_lease(locks.YUKTI_LINK, "l", "someone-else")
    assert await locks.try_lease(locks.YUKTI_LINK, "l") is None
    await locks.release_lease(locks.YUKTI_LINK, "l", token)
    assert await locks.try_lease(locks.YUKTI_LINK, "l") is not None

"""Regression tests for wave 4, lane 8 (backend performance and reliability).

Each test names the finding it pins. None needs the database.
"""
from __future__ import annotations

import threading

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

"""The release's worker check: `pickready.release_check` through the real handler.

The release invokes the new `worker` and `worker-long` versions with an
SQS-shaped event naming this task. The handler answers a failed task with a
`batchItemFailures` entry, NOT a function error, so the release step must read
that list; both halves are pinned here.
"""
from __future__ import annotations

import asyncio
import json
import pathlib

import pytest

from app.workers import runtime
from app.workers.entrypoints import lambda_worker
from app.workers.registry import RLS_TENANT, Queue, resolve
from tests import comms_world

REPO = pathlib.Path(__file__).resolve().parents[2]

EVENT = {
    "Records": [
        {
            "messageId": "release-check",
            "body": json.dumps(
                {"run_id": "", "task": "pickready.release_check", "args": [], "kwargs": {}}
            ),
        }
    ]
}


def test_the_check_is_a_tenant_scoped_task_that_is_never_scheduled_or_tracked() -> None:
    from app.workers.schedule import SCHEDULE

    spec = resolve("pickready.release_check")
    assert (spec.rls, spec.queue, spec.container) == (RLS_TENANT, Queue.DATA_DUTIES, False)
    assert not [e for e in SCHEDULE if e.task == spec.name]
    # Writes nothing: the body has no statement but the SELECT 1.
    import inspect

    source = inspect.getsource(spec.fn)
    assert source.count("session.execute") == 1 and '"SELECT 1"' in source


def test_a_database_that_cannot_be_reached_is_reported_as_a_failed_message(monkeypatch) -> None:
    from contextlib import asynccontextmanager

    @asynccontextmanager
    async def refused(_tenant):
        raise ConnectionRefusedError("database down")
        yield  # pragma: no cover

    from app.workers import tasks_health

    monkeypatch.setattr(tasks_health, "_tenant_worker_session", refused)
    result = lambda_worker.lambda_handler(EVENT, None)
    assert result == {"batchItemFailures": [{"itemIdentifier": "release-check"}]}


def test_the_check_reaches_the_database_through_the_handler() -> None:
    if not asyncio.run(comms_world.reachable()):
        pytest.skip("no database reachable -- skipping the release check against Postgres")
    result = lambda_worker.lambda_handler(EVENT, None)
    assert result == {"batchItemFailures": []}
    assert runtime.get_settings().postgres_rls_app_role  # the session dropped to this role


def test_the_release_invokes_both_workers_and_reads_the_batch_failures() -> None:
    release = (REPO / ".github" / "workflows" / "release.yml").read_text(encoding="utf-8")
    smoke = release.split("- name: Smoke test the new versions directly", 1)[1].split("- name:", 1)[0]
    assert "pickready.release_check" in smoke
    for key in ("worker", "worker-long"):
        assert f'"$(fn {key} name)" "$(fn {key} version)"' in smoke, key
    assert "batchItemFailures" in smoke

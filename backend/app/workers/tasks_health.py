"""The release's worker check.

    pickready.release_check   SELECT 1 on a tenant-scoped session, writes nothing

The release invokes the new `worker` and `worker-long` versions directly with an
SQS-shaped event naming this task (`.github/workflows/release.yml`). It goes
through the same path a real message does (handler, registry, `run_task`, a
worker session built by the same engine code under the RLS role), so a function
that starts but cannot reach the database fails the release before `live` moves.
It is never dispatched or scheduled; the event carries no run id, so the ledger
is not touched either.

The queue is the one `worker-long` consumes; the direct invocation runs it on
`worker` too, because the handler resolves a task by name, not by queue.
"""
from __future__ import annotations

import uuid

from sqlalchemy import text

from app.workers.registry import Queue, task
from app.workers.runtime import _run, tenant_worker_session as _tenant_worker_session

#: A tenant that owns nothing. The session needs one id to bind to, and the check
#: reads no row, so none is looked up.
NO_TENANT = uuid.UUID(int=0)


@task(
    name="pickready.release_check",
    queue=Queue.DATA_DUTIES,
    rls="tenant",
    summary="Prove a worker function reaches the database under the RLS role",
)
def release_check() -> dict:
    async def _select_one() -> int:
        async with _tenant_worker_session(NO_TENANT) as session:
            return (await session.execute(text("SELECT 1"))).scalar_one()

    return {"database": _run(_select_one())}

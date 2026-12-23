"""The release's two worker checks.

    pickready.release_check      SELECT 1 on a tenant-scoped session, writes nothing
    pickready.ai_release_check   the live models write one invented sample, stored nowhere

The first: the release invokes the new `worker` and `worker-long` versions directly with an
SQS-shaped event naming this task (`.github/workflows/release.yml`). It goes
through the same path a real message does (handler, registry, `run_task`, a
worker session built by the same engine code under the RLS role), so a function
that starts but cannot reach the database fails the release before `live` moves.
It is never dispatched or scheduled; the event carries no run id, so the ledger
is not touched either.

The queue is the one `worker-long` consumes; the direct invocation runs it on
`worker` too, because the handler resolves a task by name, not by queue.

The second: `.github/workflows/ai-check.yml` sends the live `worker-long` one
message for each part of `app/scripts/release_samples.PARTS`, because the model
keys exist only there.
"""
from __future__ import annotations

import json
import logging
import time
import uuid

from sqlalchemy import text

from app.workers.registry import Queue, task
from app.workers.runtime import _run, tenant_worker_session as _tenant_worker_session

logger = logging.getLogger(__name__)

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

@task(
    name="pickready.ai_release_check",
    queue=Queue.DATA_DUTIES,
    max_attempts=1,
    rls="bypass",
    rls_reason="opens no database session: every input is invented and nothing is stored",
    summary="Prove the live models write a sound paper, review, project summary and narrative",
)
def ai_release_check(part: str) -> dict:
    from app.scripts import release_samples
    from app.services.vhint.text_rules import EM_DASH

    started = time.monotonic()
    checks, written = _run(release_samples.PARTS[part]())
    checks["no_em_dash"] = EM_DASH not in json.dumps(written, ensure_ascii=False, default=str)
    failed = [name for name, passed in checks.items() if not passed]
    # The workflow prints this line in a public log: the part, the names of the
    # checks and the seconds, never anything a model wrote.
    logger.info(
        "ai_release_check part=%s seconds=%d passed=%s failed=%s",
        part, time.monotonic() - started,
        ",".join(name for name in checks if name not in failed) or "none", ",".join(failed) or "none",
    )
    if failed:
        # Not a permanent failure: the worker must answer with batchItemFailures.
        raise RuntimeError(f"{part}: {', '.join(failed)}")
    return {"part": part, "checks": len(checks)}

"""One-off data backfills an operator starts from the queue, with no shell.

    pickready.backfill_resume_expected_pay   the expected pay each parsed resume states

Never scheduled: production has no shell, so the operator sends this task one
message once after the release (the worker resolves a task by name). It reads
and writes only the database, is idempotent, and logs counts, never a value.
"""
from __future__ import annotations

import logging

from sqlalchemy.ext.asyncio import async_sessionmaker

from app.core.db import new_engine
from app.workers.registry import Queue, task
from app.workers.runtime import _run

logger = logging.getLogger(__name__)


@task(
    name="pickready.backfill_resume_expected_pay",
    queue=Queue.DATA_DUTIES,
    max_attempts=1,
    rls="bypass",
    rls_reason="reads and writes `profiles`, a tenant-free table, across every candidate",
    summary="Store the expected pay each already-parsed resume states (stated_expected_pay)",
)
def backfill_resume_expected_pay() -> dict[str, int]:
    from app.scripts import backfill_resume_expected_pay as backfill

    async def _apply() -> tuple[int, int]:
        engine = new_engine(connect_args={"server_settings": {"app.bypass_rls": "on"}})
        try:
            return await backfill.backfill(apply=True, factory=async_sessionmaker(engine, expire_on_commit=False))
        finally:
            await engine.dispose()

    read, stored = _run(_apply())
    # Counts only: an expected pay is compensation and never reaches a log.
    logger.info("backfill_resume_expected_pay read=%d stored=%d", read, stored)
    return {"read": read, "stored": stored}

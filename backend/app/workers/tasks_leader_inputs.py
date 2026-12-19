"""The leader reminder sweep and the closed-role emails.

`workers/tasks.py` imports this module, and that import IS the registration.
"""
from __future__ import annotations

import logging
import uuid
from datetime import datetime, timezone

from app.workers.registry import Queue, task
from app.workers.runtime import (
    worker_session as _worker_session,
    _run,
)

logger = logging.getLogger(__name__)


@task(
    name="pickready.remind_job_leaders",
    queue=Queue.DATA_DUTIES,
    rls="bypass",
    rls_reason="a sweep: one run reads every tenant's rows",
)
def remind_job_leaders():
    """Remind each invited leader who has not answered, and mark late seats.

    One commit per reminder: the count, the stamp and the queued email land
    together, and a failure on one seat keeps the work done for the others.
    """
    from app.services.leadership import job_inputs

    async def _task() -> dict:
        now = datetime.now(timezone.utc)
        reminded = 0
        async with _worker_session() as session:
            overdue = await job_inputs.mark_overdue(session, now)
            await session.commit()
            for invite_id in await job_inputs.due_for_reminder(session, now):
                reminded += await job_inputs.remind(session, invite_id, now)
                await session.commit()
        logger.info("job_leaders.swept reminded=%d overdue=%d", reminded, overdue)
        return {"reminded": reminded, "overdue": overdue}

    return _run(_task())


@task(
    name="pickready.send_closure_emails",
    queue=Queue.MAIL,
    rls="bypass",
    rls_reason=(
        "reads the candidate rows, which a tenant session cannot see when an applicant "
        "is owned by another tenant or by none; every read is bound to one job"
    ),
    # Safe to retry: one dedupe key per application.
    max_attempts=3,
    backoff_seconds=5.0,
)
def send_closure_emails(job_id: str):
    """Tell every live applicant of one closed job that it has closed."""
    from app.services import closure_emails

    async def _task() -> dict:
        async with _worker_session() as session:
            queued = await closure_emails.queue_for_job(session, uuid.UUID(str(job_id)))
            await session.commit()
        logger.info("job_closure.emails_queued job_id=%s queued=%d", job_id, queued)
        return {"queued": queued}

    return _run(_task())

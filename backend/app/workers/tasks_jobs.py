"""The sweep over the job ledger: `pickready.sweep_background_jobs`.

Registered through `registry._load_tasks`. All of the logic is in
`workers/jobs.sweep`; this is only the task wrapper that opens the session and
supplies the real transport (`dispatch.redrive`).
"""
from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.assessment import AssessmentConversation, FunctionalSkillsReport
from app.services import entitlements
from app.workers import jobs
from app.workers.registry import Queue, task
from app.workers.runtime import _run, worker_session

logger = logging.getLogger(__name__)

#: A completed assessment this old with no report is reported (X-02).
UNGRADED_AFTER = timedelta(minutes=30)
#: Older rows are past paging for: without a bound one of them holds the alarm
#: on for ever and hides the next.
UNGRADED_LOOKBACK = timedelta(days=7)


async def count_ungraded_stale(session: AsyncSession) -> int:
    """Completed assessments with no report, asked of the TABLE (rule 8).

    A company that may not spend on AI work is left out: its reports are held
    on purpose until it tops up.
    """
    now = datetime.now(timezone.utc)
    conv, report = AssessmentConversation, FunctionalSkillsReport
    rows = await session.execute(
        select(conv.tenant_id, func.count())
        .outerjoin(report, report.job_candidate_link_id == conv.job_candidate_link_id)
        .where(
            report.id.is_(None),
            conv.completed_at < now - UNGRADED_AFTER,
            conv.completed_at > now - UNGRADED_LOOKBACK,
        )
        .group_by(conv.tenant_id)
    )
    total = 0
    for tenant_id, count in rows.all():
        if await entitlements.restriction_reason(
            session, tenant_id, entitlements.ACTION_BILLABLE_AI_WORK
        ) is None:
            total += count
    return total


@task(
    name="pickready.sweep_background_jobs",
    queue=Queue.DATA_DUTIES,
    rls="bypass",
    rls_reason="a sweep: one run reads every tenant's job rows",
)
def sweep_background_jobs():
    """Re-drive unstarted jobs, settle silent workers, purge old rows, and
    report completed assessments left ungraded (X-02). That check rides this
    sweep because it is the only one that runs by day.

    Idempotent: a row is leased before it is worked, the worker's own claim
    makes a double delivery harmless, and every bound ends in a stated failure
    class rather than a pending row.
    """
    from app.workers.dispatch import redrive

    async def _task():
        async with worker_session() as session:
            report = await jobs.sweep(session, redrive)
            if report.redriven or report.failed or report.purged:
                logger.info(
                    "job.sweep redriven=%d accepted=%d "
                    "failed=%d worker_lost=%d purged=%d",
                    report.redriven, report.accepted,
                    report.failed, report.lost, report.purged,
                )
            ungraded = await count_ungraded_stale(session)
            if ungraded:
                # The alarm's metric filter reads this prefix (assessment.tf).
                logger.warning("assessment.ungraded_stale count=%d", ungraded)

    _run(_task())

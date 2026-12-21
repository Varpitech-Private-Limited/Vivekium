"""Per-company limits on paid AI work (W-34, owner answer Q3 B, 2026-12-16).

Two limits, both settings, both asked in ONE place: the worker runtime calls
`admit` right after it claims a tracked job of a capped kind, before the task
body runs and before any model is paid for.

* A DAILY CAP on AI-scored items (`ai_daily_cap_per_company`, default 200).
  The day is the India calendar day: the window resets at midnight IST.
* A CAP ON SIMULTANEOUS JOBS (`ai_concurrent_jobs_per_company`): capped jobs
  of one company running at the same moment.

A job over either limit is DEFERRED, never dropped. Its `background_jobs` row
goes back to `queued` with `next_retry_at` set (the next IST midnight for the
daily cap, about a minute for the concurrency cap) and a `failure_class`
naming why, and the ledger sweep re-drives it when that time comes: a one-time
run of the sweep is scheduled for that moment, and the nightly run is the
backstop. The recruiter's job status reads
a plain sentence (`workers/jobs.public_view`), never a count.

THE TABLE IS THE COUNTER. Admitted jobs are the capped rows of the company
whose `started_at` falls in today's window; a deferral clears `started_at`, so
a deferred job is not counted. The count and the claim are serialised per
company by an advisory lock held to the commit, so two workers starting at
once cannot both take the last slot. The session is the worker's bypass
session (the ledger's own), and every query names the tenant explicitly.

shortcut: one job is one item; a matching run scores a whole job's applicants
as one item. Upgrade to per-link counting if a company's matching runs ever
need limiting on their own.
"""
from __future__ import annotations

import logging
import uuid
from datetime import datetime, time, timedelta, timezone

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.services import locks
from app.workers import jobs
from app.workers.schedule import schedule_once_after_commit

logger = logging.getLogger(__name__)

#: Paid AI work charged to a company's AI budget: resume scoring and matching.
#: Assessment scoring is NOT here: the company paid a credit for it, and a
#: candidate who finished must not wait a day for their report.
CAPPED_KINDS: frozenset[str] = frozenset(
    {
        "pickready.parse_resume",
        "pickready.yukti_score_profile",
        "pickready.run_matching",
    }
)


#: How long a job over the simultaneous-jobs cap waits before it is re-driven.
BUSY_WAIT = timedelta(seconds=60)

#: India Standard Time. No daylight saving, so a fixed offset is exact.
IST = timezone(timedelta(hours=5, minutes=30))

ADMITTED = "admitted"

#: The constant kinds as an SQL list (fixed strings, never user input).
_KINDS_SQL = "(" + ", ".join(f"'{kind}'" for kind in sorted(CAPPED_KINDS)) + ")"

_LOCK = "ai_caps.company"


def day_window(now: datetime) -> tuple[datetime, datetime]:
    """(start, end) of the IST calendar day holding `now`, as aware datetimes."""
    start = datetime.combine(now.astimezone(IST).date(), time(0), tzinfo=IST)
    return start, start + timedelta(days=1)


async def admit(session: AsyncSession, run_id: str, kind: str) -> str:
    """ADMITTED, or the deferral class written onto the job's row.

    Called only for a job the runtime has just CLAIMED. A job with no company
    (a candidate's own upload, a platform job) is always admitted.
    """
    if kind not in CAPPED_KINDS:
        return ADMITTED
    settings = get_settings()
    now = datetime.now(timezone.utc)
    tenant_id = (
        await session.execute(
            text("SELECT tenant_id FROM background_jobs WHERE id = :id"),
            {"id": str(run_id)},
        )
    ).scalar_one_or_none()
    # `superadmin_scope` pins the all-zero tenant and the column defaults to that
    # setting, so a candidate's own upload is stored under it, not as NULL.
    if tenant_id is None or tenant_id == uuid.UUID(int=0):
        return ADMITTED

    await locks.advisory_xact_lock(session, _LOCK, tenant_id)
    start, end = day_window(now)
    used_today, running = (
        await session.execute(
            text(
                "SELECT count(*) FILTER (WHERE started_at >= :start), "
                "       count(*) FILTER (WHERE state IN ('running', 'waiting_external')) "
                "  FROM background_jobs "
                " WHERE tenant_id = :tid AND kind IN " + _KINDS_SQL + " AND id <> :id"
            ),
            {"tid": str(tenant_id), "id": str(run_id), "start": start},
        )
    ).one()

    if used_today >= settings.ai_daily_cap_per_company:
        deferral, retry_at = jobs.DEFERRED_DAILY_CAP, end
    elif running >= settings.ai_concurrent_jobs_per_company:
        # Whole minutes, so jobs deferred together share one re-drive.
        retry_at = (now + BUSY_WAIT).replace(second=0, microsecond=0) + timedelta(minutes=1)
        deferral = jobs.DEFERRED_COMPANY_BUSY
    else:
        await session.commit()
        return ADMITTED

    # The nightly ledger sweep is the backstop; a one-time run of it at the
    # retry time is what makes the wait as short as stated. One per company
    # and retry time: the jobs deferred with this one share it.
    already = (
        await session.execute(
            text(
                "SELECT 1 FROM background_jobs WHERE tenant_id = :tid "
                "AND failure_class = :why AND next_retry_at = :retry_at "
                "AND state = 'queued' LIMIT 1"
            ),
            {"tid": str(tenant_id), "why": deferral, "retry_at": retry_at},
        )
    ).first()
    if already is None:
        schedule_once_after_commit(session, "pickready.sweep_background_jobs", retry_at)
    await session.execute(
        text(
            # Undo the claim: a deferral is neither an execution nor a failed
            # send, so it must not spend the sweep's retry bounds.
            "UPDATE background_jobs SET state = 'queued', started_at = NULL, "
            " heartbeat_at = NULL, next_retry_at = :retry_at, "
            " attempts = GREATEST(attempts - 1, 0), dispatch_attempts = 0, "
            " failure_class = :why, failure_detail = NULL, updated_at = :now "
            "WHERE id = :id"
        ),
        {"id": str(run_id), "retry_at": retry_at, "why": deferral, "now": now},
    )
    await session.commit()
    logger.warning(
        "ai_caps.deferred tenant_id=%s kind=%s run_id=%s reason=%s until=%s",
        tenant_id, kind, run_id, deferral, retry_at.isoformat(),
    )
    return deferral


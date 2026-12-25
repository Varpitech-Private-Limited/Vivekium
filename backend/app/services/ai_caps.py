"""Per-company limits on paid AI work (W-34, owner answer Q3 B, 2026-12-16).

Three limits, all settings. The worker runtime calls `admit` right after it
claims a tracked job of a capped kind, before the task body runs and before
any model is paid for.

* A DAILY CAP on AI-scored items (`ai_daily_cap_per_company`, default 200).
  The day is the India calendar day: the window resets at midnight IST.
* A CAP ON SIMULTANEOUS JOBS (`ai_concurrent_jobs_per_company`): capped jobs
  of one company running at the same moment.
* A DAILY BUDGET IN DOLLARS (`ai_daily_budget_usd_per_company`, Humalligence
  S5, 2026-12-26) over every paid model call, read from today's model-call
  traces (`agent_execution_traces`, agent_type 'model_call'), so it needs
  `AI_CALL_TRACES` on. `admit` checks it for the capped kinds; the router
  checks it before every other call (`check_spend`). Over it, background work
  is deferred to midnight IST the same way as the item cap: an admitted job by
  `admit`, any other tracked job by the runtime when the router raises
  `SpendCapDeferred`. A candidate's live interview turn and the scoring of a
  finished assessment are never refused: they log
  `ai.spend_cap_exceeded_live` and go on.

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

import asyncio
import contextlib
import contextvars
import logging
import time as clock
import uuid
from collections.abc import Iterator
from dataclasses import dataclass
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
    elif _budget_on() and await spend_today_usd(
        tenant_id, session=session, now=now
    ) >= settings.ai_daily_budget_usd_per_company:
        deferral, retry_at = jobs.DEFERRED_DAILY_CAP, end
    elif running >= settings.ai_concurrent_jobs_per_company:
        # Whole minutes, so jobs deferred together share one re-drive.
        retry_at = (now + BUSY_WAIT).replace(second=0, microsecond=0) + timedelta(minutes=1)
        deferral = jobs.DEFERRED_COMPANY_BUSY
    else:
        await session.commit()
        return ADMITTED
    return await _defer(session, run_id, kind, tenant_id, deferral, retry_at, now)


async def _defer(
    session: AsyncSession,
    run_id: str,
    kind: str,
    tenant_id: uuid.UUID,
    deferral: str,
    retry_at: datetime,
    now: datetime,
) -> str:
    """Put a claimed job back in the ledger with a retry time and a reason."""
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



# ── The daily dollar budget (Humalligence S5) ────────────────────────────────

#: Router task types that score an assessment the candidate has finished. The
#: company paid a credit for it and the candidate must not wait a day (W-34),
#: so over the budget these alert and go on.
SCORING_TASK_TYPES: frozenset[str] = frozenset(
    {
        "answer_evaluation",
        "answer_adjudication",
        "dimension_evaluation",
        "triangulation",
        "coding_quality_review",
        "report_synthesis",
        "remark_writing",
        "gap_probe_writing",
    }
)

#: Worker jobs that score or report on an assessment the candidate finished.
#: Every model and embedding call inside one is exempt from the budget, the
#: transcript's indexing and context prefixes included (W-34).
SCORING_JOB_KINDS: frozenset[str] = frozenset(
    {
        "pickready.run_functional_assessment",
        "pickready.generate_vhint_analysis",
        "pickready.generate_proctoring_report",
    }
)

#: The `background_jobs.resource_type` of a job on one application.
LINK_RESOURCE = "job_candidate_link"

#: The most a spend reading may take before it counts as nothing spent.
SPEND_READ_SECONDS = 2.0

#: How long one process trusts its reading of a company's spend today.
SPEND_CACHE_SECONDS = 60.0


@dataclass(frozen=True)
class RunningJob:
    """The tracked job the current code runs inside, set by the runtime."""

    run_id: str
    kind: str
    #: `admit` already weighed this job against the budget.
    admitted: bool


current_job: contextvars.ContextVar[RunningJob | None] = contextvars.ContextVar(
    "ai_caps_current_job", default=None
)
_live_turn: contextvars.ContextVar[bool] = contextvars.ContextVar(
    "ai_caps_live_turn", default=False
)

#: {(tenant, day start): (read at, usd)}. Per process; a short overshoot
#: between processes is the price of not reading the table on every call.
_spend_cache: dict[tuple[uuid.UUID, datetime], tuple[float, float]] = {}


@contextlib.contextmanager
def live_turn() -> Iterator[None]:
    """Mark the model calls inside as a candidate's live interview turn."""
    token = _live_turn.set(True)
    try:
        yield
    finally:
        _live_turn.reset(token)


def _budget_on() -> bool:
    settings = get_settings()
    return settings.ai_daily_budget_usd_per_company > 0 and settings.ai_call_traces


_SPEND_SQL = text(
    "SELECT coalesce(sum(cost_usd), 0) FROM agent_execution_traces "
    " WHERE agent_type = 'model_call' AND tenant_id = :tid "
    "   AND created_at >= :start AND created_at < :end"
)


async def spend_today_usd(
    tenant_id: uuid.UUID,
    *,
    session: AsyncSession | None = None,
    now: datetime | None = None,
) -> float:
    """The company's estimated model spend so far today (IST), cached briefly.

    Read through `session` when given (the ledger's bypass session names the
    tenant explicitly), otherwise through the trace module's own short session
    under `tenant_scope`. A failed or slow read falls back to this process's
    last reading for the same company and India day, however old (spend only
    grows within a day), and only with no reading at all counts as nothing
    spent; either way the degradation is logged. The budget must not become
    an outage, and it must not open up on a database blip either.
    """
    from app.core.db import tenant_scope  # noqa: PLC0415 -- import cycle
    from app.services.observability import trace  # noqa: PLC0415

    start, end = day_window(now or datetime.now(timezone.utc))
    key = (tenant_id, start)
    cached = _spend_cache.get(key)
    if cached is not None and clock.monotonic() - cached[0] < SPEND_CACHE_SECONDS:
        return cached[1]
    params = {"tid": str(tenant_id), "start": start, "end": end}
    try:
        if session is not None:
            usd = float((await session.execute(_SPEND_SQL, params)).scalar_one())
        else:
            async def _read() -> float:
                async with trace._trace_sessions()() as own:
                    async with own.begin():
                        async with tenant_scope(own, tenant_id):
                            return float((await own.execute(_SPEND_SQL, params)).scalar_one())

            # Bounded: this runs inside the caller's own deadline (review M3).
            usd = await asyncio.wait_for(_read(), SPEND_READ_SECONDS)
    except Exception as exc:  # noqa: BLE001 -- a budget read must not fail the work
        fallback = cached[1] if cached is not None else 0.0
        logger.warning(
            "ai.spend_read_failed tenant=%s err=%s using=%s usd=%.4f",
            tenant_id, type(exc).__name__, "stale" if cached is not None else "none", fallback,
        )
        return fallback
    _spend_cache[key] = (clock.monotonic(), usd)
    return usd


def note_spend(tenant_id: uuid.UUID | None, usd: float) -> None:
    """Add one finished call's estimate to this process's cached reading."""
    if tenant_id is None or usd <= 0:
        return
    start, _ = day_window(datetime.now(timezone.utc))
    cached = _spend_cache.get((tenant_id, start))
    if cached is not None:
        _spend_cache[(tenant_id, start)] = (cached[0], cached[1] + usd)


def clear_spend_cache() -> None:
    _spend_cache.clear()


async def check_spend(task_type: str, worst_case_usd: float, *, background_only: bool = False) -> None:
    """Refuse a call that would take the company over today's budget.

    Called by the router before every model call, with the call's worst-case
    cost. Over the budget: a live turn or the scoring of a finished assessment
    logs `ai.spend_cap_exceeded_live` and goes on; anything else raises
    `SpendCapDeferred`, which the worker runtime turns into a deferral to
    midnight IST for a tracked job (a request handler degrades, as it does on
    any `LLMUnavailableError`). A job `admit` already weighed goes on.
    """
    from app.config.llm_providers import is_interactive  # noqa: PLC0415
    from app.core.db import current_tenant_id  # noqa: PLC0415
    from app.services.llm_router import SpendCapDeferred  # noqa: PLC0415 -- import cycle

    if not _budget_on():
        return
    tenant_id = current_tenant_id()
    if tenant_id is None or tenant_id == uuid.UUID(int=0):
        return
    job = current_job.get()
    if job is not None and job.admitted:
        return
    if background_only and job is None:
        return
    budget = get_settings().ai_daily_budget_usd_per_company
    spent = await spend_today_usd(tenant_id)
    if spent + worst_case_usd <= budget:
        return
    scoring_job = job is not None and job.kind in SCORING_JOB_KINDS
    if _live_turn.get() or is_interactive(task_type) or task_type in SCORING_TASK_TYPES or scoring_job:
        logger.warning(
            "ai.spend_cap_exceeded_live tenant=%s task=%s spent_usd=%.4f budget_usd=%.2f",
            tenant_id, task_type, spent, budget,
        )
        return
    raise SpendCapDeferred(
        f"task_type={task_type} would take the company over today's AI budget; "
        f"deferred to midnight India time",
        tenant_id=tenant_id,
    )


async def job_attribution(
    session: AsyncSession, run_id: str
) -> tuple[uuid.UUID | None, uuid.UUID | None]:
    """(company, application) a tracked job's model calls are attributed to,
    from its own row: a bypass task has no `tenant_scope` to say so."""
    row = (
        await session.execute(
            text("SELECT tenant_id, resource_type, resource_id FROM background_jobs WHERE id = :id"),
            {"id": str(run_id)},
        )
    ).first()
    if row is None:
        return None, None
    tenant = row.tenant_id if row.tenant_id not in (None, uuid.UUID(int=0)) else None
    link = None
    if row.resource_type == LINK_RESOURCE and row.resource_id:
        try:
            link = uuid.UUID(str(row.resource_id))
        except ValueError:
            link = None
    return tenant, link


async def defer_for_spend(session: AsyncSession, run_id: str) -> str:
    """Defer a running tracked job whose model call met the budget."""
    row = (
        await session.execute(
            text("SELECT tenant_id, kind FROM background_jobs WHERE id = :id"),
            {"id": str(run_id)},
        )
    ).one()
    now = datetime.now(timezone.utc)
    return await _defer(
        session, run_id, row.kind, row.tenant_id, jobs.DEFERRED_DAILY_CAP, day_window(now)[1], now
    )

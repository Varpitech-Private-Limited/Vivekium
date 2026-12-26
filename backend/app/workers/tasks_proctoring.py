"""The proctoring tasks: the per-application report and the nightly reconciler.

Carved out of `workers/tasks.py` on 2026-09-24 (PLAN-p3 WP0) as a PURE MOVE:
task names, routes and retry policies are unchanged, and `workers/tasks.py`
imports this module so importing the registry still registers every task.
`pickready.purge_proctoring_events` stays in `workers/tasks.py`.
"""
from __future__ import annotations

import logging
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select

from app.workers.dispatch import dispatch, dispatch_after_commit
from app.workers.registry import Queue, task
from app.workers.runtime import (
    TaskContext,
    worker_session as _worker_session,
    _run,
)
from app.workers.schedule import schedule_once_after_commit

logger = logging.getLogger(__name__)

#: How far back and how many ended sessions without a report the nightly sweep
#: re-dispatches in one run. Bounded so a session whose report can never be
#: written (a deleted candidate, say) is not retried for ever, and so one sweep
#: cannot flood the queue after a long outage.
_REPORT_RETRY_WINDOW_DAYS = 7
_REPORT_RETRY_BATCH = 200


@task(
    name="pickready.generate_proctoring_report",
    queue=Queue.SCORING,
    rls="bypass",
    rls_reason=(
        "the report names the candidate: reads the candidate row, which a tenant "
        "session cannot see when a databank candidate owned by another tenant is linked"
        " to this job"
    ),
    max_attempts=2,
    backoff_seconds=5.0,
    bind=True,
)
def generate_proctoring_report(ctx: TaskContext, link_id: str):
    """Write the Proctoring Report for one application (proctoring spec 7).

    Idempotent: `report.generate` returns the existing row. A session still
    active whose conversation has completed is closed as completed here, on
    the conversation's own timestamp, because completion is decided by the
    assessment and the proctoring row merely records it. A session still
    active whose conversation has NOT completed is left alone and logged:
    the reconciler settles it later as abandoned, on the credit reconciler's
    clock, and reporting it now would date the report before the session
    ended.

    A run that fails before the reconciler would call the report overdue sets
    one run of the reconciler for that moment. A later failure sets none: the
    nightly reconciler orders those, so the retry cannot order itself again.
    """
    from app.models.assessment import AssessmentConversation
    from app.models.proctoring import (
        OUTCOME_ACTIVE,
        OUTCOME_COMPLETED,
        ProctoringSession,
    )
    from app.services.activity import events as ev
    from app.services.activity.stream import ActivityStream
    from app.services.proctoring import report as proctoring_report
    from app.services.proctoring.config import get_config
    from app.services.vhint import reading

    async def _task():
        try:
            await _write()
        except Exception:
            if ctx.attempt == 1:
                await _retry_once()
            raise

    async def _retry_once():
        async with _worker_session() as session:
            ended_at = await session.scalar(
                select(func.coalesce(ProctoringSession.ended_at, AssessmentConversation.completed_at))
                .join(
                    AssessmentConversation,
                    AssessmentConversation.id == ProctoringSession.conversation_id,
                )
                .where(ProctoringSession.job_candidate_link_id == uuid.UUID(str(link_id)))
            )
            if ended_at is None:
                return
            due = ended_at + timedelta(minutes=get_config().report_overdue_minutes)
            if due > datetime.now(timezone.utc):
                schedule_once_after_commit(
                    session, "pickready.reconcile_proctoring_sessions", due
                )
                await session.commit()

    async def _write():
        async with _worker_session() as session:
            ps = (
                await session.execute(
                    select(ProctoringSession).where(
                        ProctoringSession.job_candidate_link_id == uuid.UUID(str(link_id))
                    )
                )
            ).scalars().first()
            if ps is None:
                logger.info("proctoring.report_skipped no_session link_id=%s", link_id)
                return
            conversation = await session.get(AssessmentConversation, ps.conversation_id)
            if conversation is None:
                raise ValueError(f"proctoring session {ps.id} has no conversation")
            now = datetime.now(timezone.utc)
            if ps.outcome == OUTCOME_ACTIVE:
                if conversation.completed_at is None:
                    logger.warning(
                        "proctoring.report_deferred session_still_active session_id=%s",
                        ps.id,
                    )
                    return
                ps.outcome = OUTCOME_COMPLETED
                ps.ended_at = conversation.completed_at
                ps.updated_at = now
                await session.flush()
            # Published where the report screen follows the V-HINT writing, as
            # its own operation, so the screen shows this step before that one.
            key = reading.activity_key(ps.job_candidate_link_id)
            activity = ActivityStream(
                ev.TASK_SESSION_RECORD,
                operation_id=f"{key}:session:{ctx.run_id}",
                publish=lambda payload: ctx.publish(payload, run_id=key),
            )
            try:
                await proctoring_report.generate(session, ps, activity)
                # D9: the V-HINT Analysis needs this report and the graded one, and
                # is ordered by whichever commits last. `vhint.gate` decides.
                dispatch_after_commit(
                    session, "pickready.generate_vhint_analysis", args=[str(link_id)],
                    resource_type="job_candidate_link", resource_id=ps.job_candidate_link_id,
                    idempotent=True, tenant_id=ps.tenant_id,
                )
                await session.commit()
            except Exception:
                # A run that will be retried is not the end of the record.
                if ctx.is_final_attempt:
                    activity.fail()
                raise
            # A report that already existed was written by another run: saying
            # anything now would cover the V-HINT writing that run ordered.
            if activity.lines:
                activity.complete()
    _run(_task())


@task(
    name="pickready.reconcile_proctoring_sessions",
    queue=Queue.DATA_DUTIES,
    rls="bypass",
    rls_reason="a sweep: one run reads every tenant's rows",
)
def reconcile_proctoring_sessions():
    """Nightly: close the sessions nothing else will close, and report them.

    Also run once when a device pause opens and when a report run fails.

    Three states, and only three:

    1. The conversation completed but the session is still active. The report
       task was enqueued and lost (broker hiccup, worker restart). Re-enqueue
       it; it closes the session itself.
    2. The conversation never completed and the session has heard nothing for
       `credit_reconciliation.SETTLE_AFTER_HOURS`. The candidate closed the
       tab and did not return. The session is ended as `abandoned` and its
       report is enqueued. The clock is deliberately the credit reconciler's,
       so an assessment is never "abandoned" for proctoring while still
       "open" for billing, or the reverse.

    3. The session ENDED (completed, terminated, abandoned or a technical
       failure) more than `proctoring_report_overdue_minutes` ago and has no
       report: the report task was lost or failed after its retries. It is
       dispatched again. `report.generate` is idempotent and its insert is
       ON CONFLICT DO NOTHING, so a late report, or two racing, writes one row.
       Bounded to a recent window so an unreportable session is not retried for
       ever. Until it succeeds the V-HINT Analysis states that the report could
       not be produced yet (`report.load_state`), never that nothing happened.

    A technical failure is NOT decided here. It is decided at termination
    time by `ingestion.outcome_for_termination`, which has the reason in
    hand; re-reading it from a row later would be a second implementation.
    """
    from app.models.assessment import AssessmentConversation
    from app.models.proctoring import (
        OUTCOME_ABANDONED,
        OUTCOME_ACTIVE,
        ProctoringReport,
        ProctoringSession,
    )
    from app.services import credit_reconciliation
    from app.services.proctoring import ingestion as proctoring_ingestion
    from app.services.proctoring.config import get_config

    async def _task():
        async with _worker_session() as session:
            now = datetime.now(timezone.utc)
            cutoff = now - timedelta(hours=credit_reconciliation.SETTLE_AFTER_HOURS)
            rows = (
                await session.execute(
                    select(ProctoringSession).where(
                        ProctoringSession.outcome == OUTCOME_ACTIVE
                    )
                )
            ).scalars().all()
            completed = 0
            abandoned = 0
            for ps in rows:
                conversation = await session.get(AssessmentConversation, ps.conversation_id)
                if conversation is None:
                    continue
                if conversation.completed_at is not None:
                    dispatch(
                        "pickready.generate_proctoring_report",
                        args=[str(ps.job_candidate_link_id)],
                    )
                    completed += 1
                    continue
                last_heard = ps.last_heartbeat_at or ps.started_at or ps.consented_at
                if last_heard >= cutoff:
                    continue
                await proctoring_ingestion.end_session(
                    session, ps, outcome=OUTCOME_ABANDONED, reason_code=None, now=now
                )
                # After the commit below: a task started before it would read
                # the session as still active and defer.
                dispatch_after_commit(
                    session,
                    "pickready.generate_proctoring_report",
                    args=[str(ps.job_candidate_link_id)],
                )
                abandoned += 1
            overdue = now - timedelta(minutes=get_config().report_overdue_minutes)
            window = now - timedelta(days=_REPORT_RETRY_WINDOW_DAYS)
            unreported = (
                await session.execute(
                    select(ProctoringSession.job_candidate_link_id)
                    .outerjoin(
                        ProctoringReport,
                        ProctoringReport.proctoring_session_id == ProctoringSession.id,
                    )
                    .where(
                        ProctoringSession.outcome != OUTCOME_ACTIVE,
                        ProctoringSession.ended_at <= overdue,
                        ProctoringSession.ended_at >= window,
                        ProctoringReport.id.is_(None),
                    )
                    .order_by(ProctoringSession.ended_at.desc())
                    .limit(_REPORT_RETRY_BATCH)
                )
            ).scalars().all()
            for link_id in unreported:
                dispatch_after_commit(
                    session, "pickready.generate_proctoring_report", args=[str(link_id)]
                )
            await session.commit()
            if completed or abandoned or unreported:
                logger.info(
                    "proctoring.reconciled completed_requeued=%d "
                    "abandoned=%d report_redispatched=%d",
                    completed, abandoned, len(unreported),
                )
    _run(_task())

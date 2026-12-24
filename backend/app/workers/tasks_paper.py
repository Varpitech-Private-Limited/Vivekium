"""The assessment paper's tasks: close papers whose time is over, and review
their coding answers."""
from __future__ import annotations

import logging
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import select

from app.workers.dispatch import dispatch_after_commit
from app.workers.registry import Queue, task
from app.workers.runtime import (
    TaskContext,
    _run,
    resolve_tenant_id,
    tenant_worker_session,
    worker_session as _worker_session,
)

logger = logging.getLogger(__name__)

_BATCH = 200
#: A review still owed this long after the paper ended was lost, not late.
_REVIEW_LOST_AFTER = timedelta(hours=1)
#: What a resent review is given to finish, with its retries, before scoring
#: stops waiting for it. Closer to that moment than this, none is resent.
_REVIEW_TAKES = timedelta(hours=2)


@task(
    name="pickready.reconcile_assessment_papers",
    queue=Queue.DATA_DUTIES,
    rls="bypass",
    rls_reason="a sweep: one run reads every tenant's papers",
)
def reconcile_assessment_papers():
    """Submit every paper whose time is over, browser or no browser.

    Runs once at each paper's deadline (`assessment_paper.clock`), when
    proctoring ends a session, and nightly as the check behind both. Each paper
    is its own transaction under its row lock, so a candidate's own last
    request and this sweep never close it twice, and one bad paper does not
    hold up the others.
    """
    from app.models.assessment import AssessmentAnswer, AssessmentConversation
    from app.services.assessment_formats import types as question_types
    from app.services.assessment_paper import delivery
    from app.services.miti.paper import REVIEW_MAX_WAIT

    async def _task():
        now = datetime.now(timezone.utc)
        async with _worker_session() as session:
            due = await delivery.overdue(session, now=now, limit=_BATCH)
        closed = 0
        failed: list[uuid.UUID] = []
        for conversation_id in due:
            try:
                async with _worker_session() as session:
                    closed += await delivery.settle(session, conversation_id, now=now)
                    await session.commit()
            except Exception:  # noqa: BLE001 -- raised below, after the others are closed
                logger.exception("papers.settle_failed conversation_id=%s", conversation_id)
                failed.append(conversation_id)
        async with _worker_session() as session:
            lost = (
                await session.execute(
                    select(AssessmentConversation.job_candidate_link_id)
                    .join(
                        AssessmentAnswer,
                        AssessmentAnswer.conversation_id == AssessmentConversation.id,
                    )
                    .where(
                        AssessmentConversation.submit_reason.is_not(None),
                        AssessmentAnswer.question_type == question_types.CODING,
                        AssessmentAnswer.ai_evaluation_json.is_(None),
                        AssessmentAnswer.submitted_at < now - _REVIEW_LOST_AFTER,
                        AssessmentAnswer.submitted_at > now - REVIEW_MAX_WAIT + _REVIEW_TAKES,
                    )
                    .distinct()
                    .limit(_BATCH)
                )
            ).scalars().all()
            for link_id in lost:
                dispatch_after_commit(session, delivery.REVIEW_TASK, args=[str(link_id)])
            if len(due) == _BATCH and closed:
                dispatch_after_commit(session, "pickready.reconcile_assessment_papers")
            await session.commit()
        logger.info("papers.swept due=%d closed=%d reviews_resent=%d", len(due), closed, len(lost))
        if failed:
            raise RuntimeError(f"{len(failed)} of {len(due)} papers could not be closed")
        return {"due": len(due), "closed": closed, "reviews_resent": len(lost)}

    return _run(_task())


# shortcut: kept only to drain reviews owed by completed papers; remove once none is owed (REVIEW_MAX_WAIT 48h after release)
@task(
    name="pickready.review_paper_coding",
    queue=Queue.SCORING,
    rls="tenant",
    bind=True,
    max_attempts=3,
    backoff_seconds=30.0,
)
def review_paper_coding(ctx: TaskContext, link_id: str):
    """Review the coding answers of one ended paper, then ask for its grading.

    A review that cannot be written is retried; after the last attempt the
    answer is recorded as not assessed, so the grading never waits for ever
    and never reads a failure as a low grade.
    """
    from app.core.db import commit_before_model_calls
    from app.services import locks
    from app.services.assessment_paper import coding_review, delivery

    async def _task():
        tenant_id = await resolve_tenant_id("link", link_id)
        if tenant_id is None:
            logger.info("paper_coding.skipped no_application link_id=%s", link_id)
            return
        async with locks.lease(locks.PAPER_CODING, link_id) as acquired:
            if not acquired:
                return
            async with tenant_worker_session(tenant_id) as session:
                async with commit_before_model_calls(session):
                    complete = await coding_review.review_owed(
                        session, uuid.UUID(str(link_id)), last_attempt=ctx.is_final_attempt
                    )
                if not complete:
                    raise RuntimeError(f"a coding review of application {link_id} was not written")
                dispatch_after_commit(session, delivery.SCORE_TASK, args=[str(link_id)])
                await session.commit()

    return _run(_task())

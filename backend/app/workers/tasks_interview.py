"""The interview sweep: end every interview whose time is over."""
from __future__ import annotations

import logging
import uuid
from datetime import datetime, timezone

from app.workers.dispatch import dispatch_after_commit
from app.workers.registry import Queue, task
from app.workers.runtime import _run, worker_session as _worker_session

logger = logging.getLogger(__name__)

_BATCH = 200


@task(
    name="pickready.reconcile_interviews",
    queue=Queue.DATA_DUTIES,
    rls="bypass",
    rls_reason="a sweep: one run reads every tenant's interviews",
)
def reconcile_interviews():
    """End every interview whose time is over, browser or no browser, and
    every one whose next question never came or whose session proctoring ended.

    Runs once at each interview's deadline (`assessment_conversation.clock`),
    when proctoring ends a session, and nightly as the check behind both. Each
    interview is its own transaction under its row lock, so a candidate's own
    last request and this sweep never close it twice, and one bad row does not
    hold up the others.
    """
    from app.services.assessment_conversation import clock, turns

    async def _task():
        now = datetime.now(timezone.utc)
        async with _worker_session() as session:
            due = await turns.overdue(session, now=now, limit=_BATCH)
        closed = 0
        failed: list[uuid.UUID] = []
        for conversation_id in due:
            try:
                async with _worker_session() as session:
                    closed += await turns.settle(session, conversation_id, now=now)
                    await session.commit()
            except Exception:  # noqa: BLE001 -- raised below, after the others are closed
                logger.exception("interviews.settle_failed conversation_id=%s", conversation_id)
                failed.append(conversation_id)
        reviewed = await _close_voice_reviews(now)
        if len(due) == _BATCH and closed:
            async with _worker_session() as session:
                dispatch_after_commit(session, clock.SWEEP_TASK)
                await session.commit()
        logger.info("interviews.swept due=%d closed=%d voice_reviews_closed=%d", len(due), closed, reviewed)
        if failed:
            raise RuntimeError(f"{len(failed)} of {len(due)} interviews could not be closed")
        return {"due": len(due), "closed": closed}

    return _run(_task())


async def _close_voice_reviews(now: datetime) -> int:
    """Close every voice review an interview begun before 2027-01-01 left
    open: delete its voice, then ask for the grading that waited for it. One
    transaction each. No candidate waits on a review any more, so each ended
    interview is closed at the first sweep after the deploy (the deadline of
    any interview, or the nightly run), with no manual step."""
    from app.models.assessment import AssessmentConversation
    from app.services.assessment_conversation import turns, voice_audio

    async with _worker_session() as session:
        due = await voice_audio.due_reviews(session, limit=_BATCH)
    closed = 0
    for conversation_id in due:
        try:
            async with _worker_session() as session:
                conversation = await session.get(AssessmentConversation, conversation_id)
                if conversation is not None:
                    if await voice_audio.close_review(session, conversation, now=now):
                        dispatch_after_commit(
                            session, turns.SCORE_TASK, args=[str(conversation.job_candidate_link_id)]
                        )
                    await session.commit()
                    closed += 1
        except Exception:  # noqa: BLE001 -- the next sweep tries again; nothing was stamped
            logger.exception("voice.delete_failed conversation_id=%s", conversation_id)
    return closed

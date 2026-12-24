"""The interview's question tasks: prepare at invite, and write live one ahead.

Carved out of `workers/tasks.py` on 2026-09-24 (PLAN-p3 WP0); the 2026-12-20
incident changed how it holds the database (below). Since W-106 both tasks
call `services/assessment_conversation/generation`.
"""
from __future__ import annotations

import asyncio
import logging
import uuid
from datetime import datetime, timezone

from app.workers.registry import Queue, task
from app.workers.runtime import (
    worker_session as _worker_session,
    _run,
)

logger = logging.getLogger(__name__)

#: How long a live write keeps trying once the reserves are gone, before the
#: interview ends with `generation_failed`, and the wait between tries.
EXHAUSTED_FOR_SECONDS = 600.0
RETRY_AFTER_SECONDS = 15.0
WRITE_TASK = "pickready.write_interview_question"
#: The pause the engine opens while a candidate waits on a live question.
GENERATION_PAUSE = "generation"
#: Longer than one live write (`generation.LIVE_DEADLINE`) and its store.
LIVE_LEASE_SECONDS = 180


@task(
    name="pickready.generate_candidate_questions",
    # Planning and writing about half an interview takes minutes: the 15
    # minute worker, not the two minute one.
    queue=Queue.SCORING,
    rls="bypass",
    rls_reason="reads the candidate's tenant-free profile and resume",
    # ONE attempt. A failed run is recorded on the conversation and the
    # candidate's "Try again" dispatches another, which keeps what the failed
    # one wrote.
    max_attempts=1,
)
def generate_candidate_questions(link_id: str):
    """This candidate's interview plan, its prepared questions and two reserves.

    Dispatched after the invitation commits (and again by the start when the
    questions are missing). Idempotent (`generation.prepare`): an interview
    already started is never touched, and a plan written for the current
    contract is kept.

    NO TRANSACTION ACROSS A MODEL CALL (REL-D12). The run commits before every
    model call (`commit_before_model_calls`), so each question written stands
    on its own. The lease, not a database lock, keeps a second dispatch from
    paying for the same questions.

    A run that FAILS records `questions_failed_at` in its own transaction and
    re-raises, so the candidate sees a terminal state instead of "preparing".
    """
    from sqlalchemy import select

    from app.core.config import get_settings
    from app.core.db import commit_before_model_calls
    from app.models.assessment import AssessmentConversation
    from app.models.candidate import JobCandidateLink
    from app.models.job import Job
    from app.services import locks
    from app.services.assessment_conversation import generation
    from app.services.projects import gate as project_gate

    async def _prepare_once() -> None:
        async with _worker_session() as session:
            link = await session.get(JobCandidateLink, uuid.UUID(str(link_id)))
            if link is None:
                raise ValueError(f"Application {link_id} not found")
            job = await session.get(Job, link.job_id)
            if job is None:
                raise ValueError(f"Job {link.job_id} not found")
            conversation = (await session.execute(
                select(AssessmentConversation).where(AssessmentConversation.job_candidate_link_id == link.id)
            )).scalar_one_or_none()
            if conversation is None:
                raise LookupError(f"application {link_id} has no assessment invitation, so it has no questions to write")
            waiting = await project_gate.waiting_on(session, job, link.candidate_id)
            if waiting is not None:
                # S-30: the start asks again once the projects are parsed.
                logger.warning("interview.waiting_for_projects link_id=%s state=%s", link_id, waiting)
                return
            async with commit_before_model_calls(session):
                await generation.prepare(session, conversation)
            await session.commit()
            logger.info("interview.prepare_done link_id=%s", link_id)

    async def _task():
        try:
            async with locks.lease(
                locks.QUESTIONS, link_id, seconds=get_settings().assessment_question_lease_seconds
            ) as acquired:
                if acquired:
                    await _prepare_once()
        except Exception:
            async with _worker_session() as session:
                await generation.record_failure(
                    session, uuid.UUID(str(link_id)), at=datetime.now(timezone.utc)
                )
                await session.commit()
            raise
    _run(_task())


@task(
    name=WRITE_TASK,
    # A candidate is waiting on this question with their clock paused.
    queue=Queue.WAITING_PERSON,
    rls="bypass",
    rls_reason="reads the candidate's tenant-free profile and resume",
    # Retried by re-dispatch below, never by the runtime: the ten minute
    # window is counted on the conversation, across runs.
    max_attempts=1,
)
def write_interview_question(conversation_id: str, position: int):
    """Write one live position of the interview (`generation.write_live`).

    Dispatched after commit by the engine when the position before it is shown.
    Storing the question closes the conversation's open `generation` pause.
    With both reserves used and writing still failing, it tries again every
    `RETRY_AFTER_SECONDS` by re-dispatching itself; after
    `EXHAUSTED_FOR_SECONDS` of failure the interview is ended by the engine
    (`turns.end_for_generation_failure`), with no charge.
    """
    from app.core.db import commit_before_model_calls
    from app.models.assessment import AssessmentConversation
    from app.services import locks
    from app.services.assessment_conversation import generation, pauses, turns
    from app.workers.dispatch import dispatch_after_commit

    conversation_key = uuid.UUID(str(conversation_id))

    async def _write() -> bool:
        """True when the position holds a question; False when exhausted."""
        async with _worker_session() as session:
            conversation = await session.get(AssessmentConversation, conversation_key)
            if conversation is None or conversation.completed_at is not None:
                logger.info("interview.live_write_skipped conversation_id=%s", conversation_id)
                return True
            try:
                async with commit_before_model_calls(session):
                    await generation.write_live(session, conversation, int(position))
            except generation.GenerationExhausted:
                await session.rollback()
                logger.error("interview.generation_exhausted conversation_id=%s position=%s", conversation_id, position)
                return False
            await pauses.close_pause(
                session, conversation_key, GENERATION_PAUSE, at=datetime.now(timezone.utc)
            )
            await session.commit()
            return True

    async def _give_up_or_retry() -> None:
        await asyncio.sleep(RETRY_AFTER_SECONDS)
        async with _worker_session() as session:
            failing = await generation.failing_for(session, conversation_key, at=datetime.now(timezone.utc))
            if failing >= EXHAUSTED_FOR_SECONDS:
                conversation = await session.get(AssessmentConversation, conversation_key)
                await turns.end_for_generation_failure(session, conversation)
            else:
                dispatch_after_commit(session, WRITE_TASK, args=[conversation_id, int(position)])
            await session.commit()

    async def _task():
        async with locks.lease(
            locks.QUESTIONS, f"{conversation_id}:{position}", seconds=LIVE_LEASE_SECONDS
        ) as acquired:
            written = not acquired or await _write()
        # Outside the lease, so the run it re-dispatches can take it.
        if not written:
            await _give_up_or_retry()
    _run(_task())


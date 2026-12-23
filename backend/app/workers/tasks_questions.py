"""The per-candidate question generation task.

Carved out of `workers/tasks.py` on 2026-09-24 (PLAN-p3 WP0) as a PURE MOVE;
the 2026-12-20 incident changed how it holds the database (below).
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
    name="pickready.generate_candidate_questions",
    # Writing and checking a paper takes minutes: the 15 minute worker, not the
    # two minute one.
    queue=Queue.SCORING,
    rls="bypass",
    rls_reason="reads the candidate's tenant-free profile and resume",
    # ONE attempt. A failed run is recorded on the conversation and the
    # candidate's "Try again" dispatches another, which continues from what the
    # failed one confirmed.
    max_attempts=1,
)
def generate_candidate_questions(link_id: str):
    """This candidate's paper, written against the job's skills contract.

    Dispatched after the invitation commits (and again by the start when the
    questions are missing or were written against a different contract).
    Idempotent: a paper written for the current contract is kept, and so is any
    assessment already started, in whatever format it was written. An older
    format nobody started is replaced by a paper.

    NO TRANSACTION ACROSS A MODEL CALL (REL-D12). The run commits before every
    model call (`commit_before_model_calls`), keeps what each round confirmed,
    and writes the paper in a fresh short transaction at the end. On 2026-12-20
    a run that held one transaction across two minutes of model calls was killed
    by the cluster's idle-in-transaction timeout, and the candidate waited for
    ever. The lease,
    not a database lock, keeps a second dispatch from paying for the same set.

    A run that FAILS records `questions_failed_at` in its own transaction and
    re-raises, so the candidate sees a terminal state instead of "preparing".
    """
    from app.core.config import get_settings
    from app.core.db import commit_before_model_calls
    from app.models.candidate import JobCandidateLink
    from app.models.job import Job
    from app.services import locks
    from app.services.assessment_paper.generation import (
        generate_candidate_questions as _generate,
        record_failure,
    )
    from app.services.projects import gate as project_gate

    async def _generate_once() -> None:
        async with _worker_session() as session:
            link = await session.get(JobCandidateLink, uuid.UUID(str(link_id)))
            if link is None:
                raise ValueError(f"Application {link_id} not found")
            job = await session.get(Job, link.job_id)
            if job is None:
                raise ValueError(f"Job {link.job_id} not found")
            waiting = await project_gate.waiting_on(session, job, link.candidate_id)
            if waiting is not None:
                # S-30: the start asks again once the projects are parsed.
                logger.warning(
                    "assessment_paper.waiting_for_projects link_id=%s state=%s",
                    link_id, waiting,
                )
                return
            async with commit_before_model_calls(session):
                result = await _generate(session, job, link)
            await session.commit()
            logger.info(
                "assessment_paper.task_done link_id=%s count=%d created=%s",
                link_id, len(result.rows), result.created,
            )

    async def _task():
        try:
            async with locks.lease(
                locks.QUESTIONS, link_id, seconds=get_settings().assessment_question_lease_seconds
            ) as acquired:
                if acquired:
                    await _generate_once()
        except Exception:
            async with _worker_session() as session:
                await record_failure(
                    session, uuid.UUID(str(link_id)), at=datetime.now(timezone.utc)
                )
                await session.commit()
            raise
    _run(_task())

"""The assessment start gate (S-30).

On a technical job an assessment does not start, and its questions are not
written, until every project the candidate has given is parsed. With none
given nothing waits. A failed project blocks until the candidate retries or
removes it, which the portal always allows.
"""
from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.job import Job
from app.models.project import (
    EVIDENCE_READY_STATUSES,
    STATUS_PROCESSING,
    STATUS_SUBMITTED,
    CandidateProject,
)
from app.services.stem_classification import STEM

READING = "reading"
FAILED = "failed"

READING_LABEL = "Your project is still being read"
FAILED_DETAIL = (
    "A project you added could not be read. Open My Profile, then retry or "
    "remove that project, and start the assessment again."
)


async def waiting_on(session: AsyncSession, job: Job, candidate_id: uuid.UUID) -> str | None:
    """`None` when the assessment may go ahead, else why it waits."""
    if job.role_classification != STEM:
        return None
    statuses = set(
        (
            await session.execute(
                select(CandidateProject.status).where(
                    CandidateProject.candidate_id == candidate_id
                )
            )
        ).scalars()
    ) - EVIDENCE_READY_STATUSES
    if statuses - {STATUS_SUBMITTED, STATUS_PROCESSING}:
        return FAILED
    return READING if statuses else None


async def parsed_after(
    session: AsyncSession,
    job: Job,
    candidate_id: uuid.UUID,
    written_at: datetime,
    requested_at: datetime | None,
) -> bool:
    """Whether a project was parsed after the questions were written, so they
    do not know about it. A parse older than the last generation request has
    had its rewrite already, so one parse rewrites at most once."""
    if job.role_classification != STEM:
        return False
    latest = await session.scalar(
        select(func.max(CandidateProject.processed_at)).where(
            CandidateProject.candidate_id == candidate_id,
            CandidateProject.status.in_(sorted(EVIDENCE_READY_STATUSES)),
        )
    )
    return latest is not None and latest > max(written_at, requested_at or written_at)

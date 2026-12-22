"""The assessment waits for the candidate's projects (S-30; every kind of job
since W-93).

A paper is not written, and an assessment does not start, until every project
the candidate has given is read or removed. With none given nothing waits and
nothing is lost. A failed project blocks, with its reason, until the candidate
retries or removes it, which the portal always allows.

`paper_readiness` answers the whole question in one call: may this paper be
written now, and if one is written already, does it know the latest projects.
"""
from __future__ import annotations

import uuid
from dataclasses import dataclass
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

READY = "ready"
READING = "reading"
FAILED = "failed"

READING_LABEL = "Your project is still being read"
FAILED_DETAIL = (
    "A project you added could not be read. Open My Profile, then retry or "
    "remove that project, and start the assessment again."
)


@dataclass(frozen=True)
class PaperReadiness:
    #: READY, READING or FAILED.
    state: str
    #: What to tell the candidate while it is not READY.
    detail: str | None = None
    #: False when a project was read after the given paper was written, so the
    #: paper must be written again. True when no paper was given.
    knows_latest: bool = True

    @property
    def may_write(self) -> bool:
        return self.state == READY


async def paper_readiness(
    session: AsyncSession,
    job: Job,
    candidate_id: uuid.UUID,
    *,
    written_at: datetime | None = None,
    requested_at: datetime | None = None,
) -> PaperReadiness:
    waiting = await waiting_on(session, job, candidate_id)
    if waiting == FAILED:
        return PaperReadiness(FAILED, FAILED_DETAIL)
    if waiting == READING:
        return PaperReadiness(READING, READING_LABEL)
    stale = written_at is not None and await parsed_after(
        session, job, candidate_id, written_at, requested_at
    )
    return PaperReadiness(READY, knows_latest=not stale)


async def waiting_on(session: AsyncSession, job: Job, candidate_id: uuid.UUID) -> str | None:
    """`None` when the assessment may go ahead, else why it waits. The kind of
    job makes no difference."""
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
    """Whether a project was read after the questions were written, so they do
    not know about it. A reading older than the last generation request has had
    its rewrite already, so one reading rewrites at most once."""
    latest = await session.scalar(
        select(func.max(CandidateProject.processed_at)).where(
            CandidateProject.candidate_id == candidate_id,
            CandidateProject.status.in_(sorted(EVIDENCE_READY_STATUSES)),
        )
    )
    return latest is not None and latest > max(written_at, requested_at or written_at)

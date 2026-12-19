"""The hard gate: nothing about a job reaches a candidate before the company
confirms the role.

ONE question, asked of the table (`job_role_briefs.confirmed_at`), and every
path that shows a job to a candidate or writes to one about it asks it here:
publication and renewal, the public page, the portal board, apply, outreach,
recruiting email, the databank and assessment invitations, and interviews.
`email_outbox.queue_candidate_email` asks it again for every candidate email
that names a job, so a path added later cannot forget.
"""
from __future__ import annotations

import uuid
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy import exists, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.leader_inputs import JobRoleBrief

__all__ = [
    "NOT_CONFIRMED_DETAIL",
    "RoleNotConfirmed",
    "confirmed_clause",
    "is_confirmed",
    "require_confirmed",
]

NOT_CONFIRMED_DETAIL = (
    "Confirm the role first. Nothing about this job can reach a candidate until "
    "your company confirms the role on the job's Leaders tab."
)


class RoleNotConfirmed(HTTPException):
    """409 with the one sentence, for a route; loud in a worker."""

    def __init__(self) -> None:
        super().__init__(status_code=status.HTTP_409_CONFLICT, detail=NOT_CONFIRMED_DETAIL)


def confirmed_clause(job_id: Any) -> Any:
    """The gate as a predicate over a job id column or value."""
    return exists(
        select(JobRoleBrief.id).where(
            JobRoleBrief.job_id == job_id, JobRoleBrief.confirmed_at.is_not(None)
        )
    )


async def is_confirmed(session: AsyncSession, job_id: uuid.UUID) -> bool:
    return bool((await session.execute(select(confirmed_clause(job_id)))).scalar())


async def require_confirmed(session: AsyncSession, job_id: uuid.UUID) -> None:
    if not await is_confirmed(session, job_id):
        raise RoleNotConfirmed()

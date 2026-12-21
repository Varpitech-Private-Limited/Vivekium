"""Somebody who reaches every job, for a test about something else.

Who reaches which job is a real-table question, pinned by `test_job_access.py`.
These doubles answer it for suites whose session is a fake, or whose principal
is a made-up id with no row in `users`.
"""
from __future__ import annotations

import uuid

from app.models.enums import Role
from app.services import capabilities as caps
from app.services import job_access


def reach_every_job(monkeypatch) -> None:
    async def owner(session, user):  # noqa: ANN001
        return job_access.Access(
            user_id=uuid.UUID(str(user.user_id)), role=Role.client,
            account=frozenset(caps.PERMISSION_CATALOGUE),
        )

    async def found(session, user, params):  # noqa: ANN001
        return [uuid.uuid4()]

    monkeypatch.setattr(job_access, "load", owner)
    monkeypatch.setattr(job_access, "jobs_behind", found)

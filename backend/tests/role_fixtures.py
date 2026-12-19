"""A confirmed role, for a world whose job is already past the gate.

`services/leadership/role_gate` refuses every candidate-facing path until a
job's brief is confirmed. A suite about what happens AFTER that (applying,
inviting, mailing) seeds the confirmation the way migration 0153 backfilled it:
a confirmed brief with no text, which adds nothing to any assessment.
"""
from __future__ import annotations

import uuid

from sqlalchemy import text

from app.core.db import superadmin_scope


async def confirm_role(session, job_id: uuid.UUID | str) -> None:
    await session.execute(
        text(
            "INSERT INTO job_role_briefs (id, tenant_id, job_id, version, confirmed_at, note) "
            "SELECT gen_random_uuid(), tenant_id, id, 1, now(), 'seeded by a test' "
            "FROM jobs WHERE id = CAST(:j AS uuid)"
        ),
        {"j": str(job_id)},
    )


async def confirm_role_committed(factory, *job_ids: uuid.UUID | str) -> None:
    async with factory() as session:
        async with session.begin():
            async with superadmin_scope(session):
                for job_id in job_ids:
                    await confirm_role(session, job_id)


def assume_confirmed(monkeypatch) -> None:
    """For a suite with no database: the role is confirmed. The gate's own
    answers are tested on real rows in `test_job_leaders_api`."""
    from app.services.leadership import role_gate

    async def _yes(_session, _job_id) -> bool:
        return True

    monkeypatch.setattr(role_gate, "is_confirmed", _yes)

"""The ONE implementation of deleting a company, which ARCHIVES it (W-43).

Owner decision 2026-12-16 (register W-43, Q12 A), fixing SEC-D11 and X-01.
The old hard delete cascaded away the invoices and the payment ledger, released
the company's candidates to NULL tenant (readable by other companies) and
orphaned every stored file. Now nothing is removed from the database:

* the tenant row stays, with status `deleted`: hidden from every Provider list
  and lookup, its employer page gone, every open job closed (the job's own
  thirty day assessment purge then runs as for any closed job);
* every user of the company is disabled and their sessions end, so nobody can
  sign in to it again; unaccepted staff invitations are revoked;
* invoices, credit purchases, the ledger and billing transactions stay, so the
  GST records survive;
* candidates and profiles stay linked to this tenant, never NULL, so the
  candidate RLS shows them to no other company;
* the company's stored files (`object_keys` below) are erased `tenant_archive_object_retention_days` later by
  `pickready.erase_archived_tenant_objects` (`erase_objects` below), which asks
  the rows (they still exist) for the keys, deletes each with a HEAD check and
  retries until every one is confirmed gone.

Two callers: the Provider's `DELETE /admin/tenants/{id}` and the operator's
`app.scripts.cleanup_test_accounts`. There is no hard delete path.
"""
from __future__ import annotations

import logging
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import select, text, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.models.enums import UserStatus
from app.models.job import Job
from app.models.invite import StaffInvite
from app.models.tenant import TENANT_DELETED, Tenant
from app.models.user import User
from app.services import assessment_media_retention, auth_sessions, erasure, job_assessment_retention
from app.services.audit import audit

__all__ = ["archive_tenant", "erase_objects", "object_keys", "tenants_due_for_erasure"]

logger = logging.getLogger(__name__)

#: The audit action. A new word: the old `tenant_deleted` meant the row went.
ACTION_TENANT_ARCHIVED = "tenant_deleted_archived"
ACTION_TENANT_OBJECTS_ERASED = "tenant_objects_erased"

CLOSED_REASON = "The company's account was deleted."


async def archive_tenant(
    session: AsyncSession,
    tenant: Tenant,
    *,
    actor_user_id: uuid.UUID | None,
    metadata: dict[str, Any] | None = None,
) -> dict[str, int]:
    """Archive `tenant` inside the caller's transaction (bypass scope); what
    was locked or closed, by kind. Idempotent on an already deleted tenant."""
    now = datetime.now(timezone.utc)
    tenant_id = tenant.id
    done: dict[str, int] = {}

    users = (
        await session.execute(select(User).where(User.tenant_id == tenant_id))
    ).scalars().all()
    for user in users:
        user.status = UserStatus.disabled
    done["users_locked"] = len(users)
    invites = await session.execute(
        update(StaffInvite)
        .where(
            StaffInvite.tenant_id == tenant_id,
            StaffInvite.accepted_at.is_(None),
            StaffInvite.revoked_at.is_(None),
        )
        .values(revoked_at=now)
    )
    done["invites_revoked"] = invites.rowcount or 0

    open_jobs = (
        await session.execute(
            select(Job).where(Job.tenant_id == tenant_id, Job.closed_at.is_(None))
        )
    ).scalars().all()
    for job in open_jobs:
        await job_assessment_retention.close_posting(
            session, job, reason=CLOSED_REASON, at=now
        )
    done["jobs_closed"] = len(open_jobs)

    if tenant.status != TENANT_DELETED:
        tenant.status = TENANT_DELETED
        tenant.archived_at = now
        tenant.deleted_at = now
        tenant.is_public = False
        tenant.objects_erase_due_at = now + timedelta(
            days=get_settings().tenant_archive_object_retention_days
        )
    await session.flush()

    # Without this a locked-out person keeps working until the token expires.
    for user in users:
        await auth_sessions.revoke_all(user.id)

    await audit(
        session, tenant_id=tenant_id, actor_user_id=actor_user_id,
        action=ACTION_TENANT_ARCHIVED, target_type="tenant", target_id=tenant_id,
        metadata={
            "name": tenant.name,
            "domain": tenant.domain,
            "done": done,
            "objects_erase_due_at": tenant.objects_erase_due_at.isoformat(),
            **(metadata or {}),
        },
    )
    return done


async def tenants_due_for_erasure(
    session: AsyncSession, *, now: datetime | None = None, limit: int = 50
) -> list[Tenant]:
    """Deleted tenants past their due date whose files are not yet confirmed
    gone. Asks the table (rule 8). The session must be in a bypass scope."""
    moment = now or datetime.now(timezone.utc)
    return list(
        (
            await session.execute(
                select(Tenant)
                .where(
                    Tenant.status == TENANT_DELETED,
                    Tenant.objects_erase_due_at <= moment,
                    Tenant.objects_erased_at.is_(None),
                )
                .order_by(Tenant.objects_erase_due_at)
                .limit(limit)
            )
        ).scalars().all()
    )


async def object_keys(session: AsyncSession, tenant_id: uuid.UUID) -> list[dict[str, str]]:
    """Every stored object that is the COMPANY's: the resumes it sourced, its
    conversations' attachments and its jobs' recordings and KPI files.

    A candidate's own files are not listed: their verification documents (V-47),
    photo, project files, the resumes of anyone with an account, and anything
    held for another company. They go when the candidate deletes the profile."""
    found: list[dict[str, str]] = []
    resumes = await session.execute(
        text(
            "SELECT p.resume_public_id, p.resume_storage_provider, p.resume_url "
            "FROM profiles p JOIN candidates c ON c.id = p.candidate_id "
            "WHERE p.resume_public_id IS NOT NULL AND btrim(p.resume_public_id) <> '' "
            f"AND c.tenant_id = :tenant AND {erasure.COMPANY_RESUME}"
        ),
        {"tenant": str(tenant_id)},
    )
    found.extend(erasure.resume_entry(*row) for row in resumes.all())
    attachments = await session.execute(
        text(
            "SELECT object_key FROM conversation_attachments WHERE tenant_id = :t "
            "AND object_key IS NOT NULL AND btrim(object_key) <> ''"
        ),
        {"t": str(tenant_id)},
    )
    for (key,) in attachments.all():
        found.append({"key": str(key), "kind": erasure.KIND_CONVERSATION_ATTACHMENT})
    job_ids = (
        await session.execute(select(Job.id).where(Job.tenant_id == tenant_id))
    ).scalars().all()
    for job_id in job_ids:
        found.extend(await assessment_media_retention.object_keys_for_job(session, job_id))
    unique: dict[tuple[str, str], dict[str, str]] = {}
    for entry in found:
        unique.setdefault((entry["key"], entry["kind"]), entry)
    return list(unique.values())


async def erase_objects(session: AsyncSession, tenant: Tenant) -> bool:
    """One pass: delete every object that is the company's, HEAD-confirmed.
    True when all are gone (stamps `objects_erased_at`); otherwise records the
    failure class and leaves it for the next run. Never gives up. Does not
    commit."""
    entries = await object_keys(session, tenant.id)
    outcome = await erasure.delete_candidate_objects(session, entries)
    tenant.objects_erase_attempts = int(tenant.objects_erase_attempts or 0) + 1
    tenant.objects_erase_last_failure = outcome.failure
    finished = not outcome.remaining and outcome.failure is None
    if finished:
        tenant.objects_erased_at = datetime.now(timezone.utc)
        await audit(
            session, tenant_id=tenant.id, actor_user_id=None,
            action=ACTION_TENANT_OBJECTS_ERASED, target_type="tenant", target_id=tenant.id,
            metadata={"objects_deleted": outcome.deleted},
        )
    await session.flush()
    return finished

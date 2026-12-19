"""The email that tells an applicant a role has closed.

The Updates feed says it in the portal (`api/jobs._notify_applicants_of_closure`)
and this says it to somebody who does not open the portal. The same people, by
the same rule: live applications only, never somebody who already has an
outcome and never a sourced profile that did not apply.

Fixed copy, through `email_outbox`, one per application: the dedupe key makes a
retried run safe.
"""
from __future__ import annotations

import uuid

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.email_log import EMAIL_TYPE_APPLICATION_CLOSED
from app.services import email_outbox


async def queue_for_job(session: AsyncSession, job_id: uuid.UUID) -> int:
    """Queue one email per live application. The caller commits."""
    rows = (
        await session.execute(
            text(
                "SELECT l.id, l.tenant_id, l.candidate_id, c.email, c.full_name, "
                "       j.title, t.name AS company "
                "FROM job_candidate_links l "
                "JOIN candidates c ON c.id = l.candidate_id "
                "JOIN jobs j ON j.id = l.job_id "
                "JOIN tenants t ON t.id = l.tenant_id "
                "WHERE l.job_id = :jid AND j.closed_at IS NOT NULL "
                "  AND l.archived_at IS NULL "
                "  AND l.status NOT IN ('sourced', 'rejected', 'joined') "
                "  AND COALESCE(c.email, '') <> '' "
                "ORDER BY l.id"
            ),
            {"jid": str(job_id)},
        )
    ).mappings().all()
    queued = 0
    for row in rows:
        log = await email_outbox.queue_candidate_email(
            session,
            tenant_id=uuid.UUID(str(row["tenant_id"])),
            email_type=EMAIL_TYPE_APPLICATION_CLOSED,
            recipient_email=row["email"],
            candidate_id=uuid.UUID(str(row["candidate_id"])),
            job_id=job_id,
            link_id=uuid.UUID(str(row["id"])),
            subject=f"The {row['title']} role at {row['company']} has closed",
            body=(
                f"Hello {row['full_name'] or 'there'},\n\n"
                f"{row['company']} has closed the {row['title']} role you applied for. There is "
                "nothing more you need to do for this application.\n\n"
                "Thank you for the time you gave it. You can see your applications and other "
                "open roles on Vivekium.\n\n"
                f"Thank you,\n{row['company']}"
            ),
            generated_by_ai=False,
            edited_by_human=False,
            sent_by=None,
            dedupe_key=f"application_closed:{row['id']}",
            thread=False,
        )
        queued += log is not None
    return queued

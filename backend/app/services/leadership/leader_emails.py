"""The emails of "Hear the leaders" and "Set the results".

Fixed copy in one layout, never drafted by a model, and queued through
`email_outbox` (the one writer): the sweep repairs a lost send, the claim stops
a double one. None names a candidate, so none is threaded.

The link in an invitation is the leader's only credential, so these rows are
left out of the email list the team reads (`api/emails.list_email_log`).
"""
from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.models.email_log import (
    EMAIL_TYPE_LEADER_CONFLICT,
    EMAIL_TYPE_LEADER_INVITE,
    EMAIL_TYPE_LEADER_REMINDER,
    EMAIL_TYPE_LEADER_SUBMITTED,
    EMAIL_TYPE_ROLE_CONFIRMED,
)
from app.models.job import Job
from app.models.leader_inputs import LEADER_TYPE_LABELS, JobLeaderInvite
from app.models.tenant import Tenant
from app.models.user import User
from app.services import email_outbox
from app.services.leadership.brief import TOPIC_LABELS


def _layout(name: str, company: str, *paragraphs: str) -> str:
    return "\n\n".join([f"Hello {name},", *paragraphs, f"Thank you,\n{company}"])


def _day(moment: datetime) -> str:
    return f"{moment:%d %B %Y}"


def leader_url(token: str) -> str:
    return f"{get_settings().frontend_url.rstrip('/')}/leader/{token}"


def job_url(job_id: uuid.UUID) -> str:
    return f"{get_settings().frontend_url.rstrip('/')}/org/jobs/{job_id}?tab=leaders"


async def _company(session: AsyncSession, tenant_id: uuid.UUID) -> str:
    tenant = await session.get(Tenant, tenant_id)
    if tenant is None:
        raise LookupError(f"tenant {tenant_id} not found")
    return tenant.name


async def _queue(
    session: AsyncSession,
    job: Job,
    email_type: str,
    to: str,
    subject: str,
    body: str,
    *,
    dedupe_key: str,
    sent_by: uuid.UUID | None = None,
) -> None:
    await email_outbox.queue_candidate_email(
        session,
        tenant_id=job.tenant_id,
        email_type=email_type,
        recipient_email=to,
        candidate_id=None,
        job_id=job.id,
        link_id=None,
        subject=subject,
        body=body,
        generated_by_ai=False,
        edited_by_human=False,
        sent_by=sent_by,
        dedupe_key=dedupe_key,
        thread=False,
    )


async def send_invite(
    session: AsyncSession,
    job: Job,
    invite: JobLeaderInvite,
    token: str,
    *,
    sent_by: uuid.UUID | None,
) -> None:
    company = await _company(session, job.tenant_id)
    await _queue(
        session,
        job,
        EMAIL_TYPE_LEADER_INVITE,
        invite.email,
        f"Your input on the {job.title} role at {company}",
        _layout(
            invite.name,
            company,
            f"{company} is hiring for {job.title} and would like to hear from you as "
            f"{LEADER_TYPE_LABELS[invite.leader_type]} before the role goes any further: what "
            "the business needs, and what this person will be judged on.",
            f"Answer a few short questions here. There is no password:\n{leader_url(token)}",
            f"Please answer by {_day(invite.due_at)}. What you write is saved as you go, and "
            "you can change your answers until the company confirms the role. This link is "
            "yours alone, so please do not forward it.",
        ),
        sent_by=sent_by,
        dedupe_key=f"leader_invite:{invite.id}:{invite.token_version}",
    )


async def send_reminder(
    session: AsyncSession, job: Job, invite: JobLeaderInvite, token: str
) -> None:
    company = await _company(session, job.tenant_id)
    await _queue(
        session,
        job,
        EMAIL_TYPE_LEADER_REMINDER,
        invite.email,
        f"Reminder: your input on the {job.title} role",
        _layout(
            invite.name,
            company,
            f"{company} has not had your answers about the {job.title} role yet. Nothing goes "
            "to candidates until the role is confirmed, and your view is part of that.",
            f"Open your questions here:\n{leader_url(token)}",
            f"The answers were asked for by {_day(invite.due_at)}.",
        ),
        dedupe_key=f"leader_reminder:{invite.id}:{invite.reminder_count}",
    )


async def _inviter(session: AsyncSession, invite: JobLeaderInvite) -> User | None:
    return await session.get(User, invite.invited_by) if invite.invited_by else None


async def send_submitted(
    session: AsyncSession,
    job: Job,
    invite: JobLeaderInvite,
    *,
    version: int,
    conflict_topics: list[str],
) -> None:
    """Tell the person who invited them, and say so when leaders disagree."""
    staff = await _inviter(session, invite)
    if staff is None or not staff.email:
        return
    company = await _company(session, job.tenant_id)
    name = staff.full_name or "there"
    who = f"{invite.name} ({LEADER_TYPE_LABELS[invite.leader_type]})"
    did = "sent" if version == 1 else "changed"
    await _queue(
        session,
        job,
        EMAIL_TYPE_LEADER_SUBMITTED,
        staff.email,
        f"{invite.name} {did} their input on {job.title}",
        _layout(
            name,
            company,
            f"{who} has {did} their answers about the {job.title} role.",
            f"Read them on the job's Leaders tab:\n{job_url(job.id)}",
        ),
        dedupe_key=f"leader_submitted:{invite.id}:{version}",
    )
    if conflict_topics:
        topics = "\n".join(TOPIC_LABELS[topic] for topic in conflict_topics)
        await _queue(
            session,
            job,
            EMAIL_TYPE_LEADER_CONFLICT,
            staff.email,
            f"The leaders disagree on the {job.title} role",
            _layout(
                name,
                company,
                f"The leaders have given different answers about the {job.title} role on:\n{topics}",
                "The role cannot be confirmed until your company decides. Both answers are "
                f"side by side on the job's Leaders tab:\n{job_url(job.id)}",
            ),
            dedupe_key=f"leader_conflict:{invite.id}:{version}",
        )


async def send_role_confirmed(
    session: AsyncSession, job: Job, *, confirmed_by: uuid.UUID
) -> None:
    """Every invited leader, and whoever invited them, once each."""
    invites = (
        await session.execute(
            select(JobLeaderInvite).where(
                JobLeaderInvite.job_id == job.id, JobLeaderInvite.revoked_at.is_(None)
            )
        )
    ).scalars().all()
    people = {invite.email.casefold(): (invite.email, invite.name) for invite in invites}
    for invite in invites:
        staff = await _inviter(session, invite)
        if staff is not None and staff.email and staff.id != confirmed_by:
            people.setdefault(staff.email.casefold(), (staff.email, staff.full_name or "there"))
    company = await _company(session, job.tenant_id)
    for key, (email, name) in people.items():
        await _queue(
            session,
            job,
            EMAIL_TYPE_ROLE_CONFIRMED,
            email,
            f"The {job.title} role is confirmed",
            _layout(
                name,
                company,
                f"{company} has confirmed what the {job.title} role is for and what it will be "
                "judged on. The answers are now closed to changes.",
                "The team can publish the job and start inviting candidates.",
            ),
            dedupe_key=f"role_confirmed:{job.id}:{uuid.uuid5(job.id, key)}",
        )

"""Leader seats on one job: invitations, the guest's answers, the role brief.

THE LINK. `<invite id>.<version>.<mac>`, the mac keyed by the app's signing
secret. Only its SHA-256 is stored on the seat, and a reminder can still carry
the SAME link, because it is derived and not remembered. A resend raises the
version: the earlier link then answers 410, never 404, because its holder was
told it was theirs.

THE BRIEF is rebuilt in the same transaction as each submission
(`leadership/brief.consolidate`, no model call), as a new version. Everything
that changes the brief takes one advisory lock per job, so a submission and a
confirmation cannot interleave: either the confirmed brief holds the answer, or
the leader is told the role was confirmed.

CONFIRMED IS FINAL. The brief, the invitations and the answers close together.
"""
from __future__ import annotations

import hashlib
import hmac
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any, Mapping

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.models.invite import hash_invite_token
from app.models.job import Job
from app.models.leader_inputs import (
    STATUS_INVITED,
    STATUS_OPENED,
    STATUS_OVERDUE,
    STATUS_REVOKED,
    STATUS_SUBMITTED,
    JobLeaderInput,
    JobLeaderInvite,
    JobRoleBrief,
)
from app.models.tenant import Tenant
from app.services import locks
from app.services.audit import record_action
from app.services.leadership import brief as role_brief
from app.services.leadership import leader_emails, role_gate

#: One writer of a job's brief at a time.
LOCK = "leadership.role_brief"
#: How long after its due date a link still works.
GRACE_DAYS = 14
DEFAULT_DUE_DAYS = 7
MAX_DUE_DAYS = 90
MAX_REMINDERS = 3

MAX_ANSWER_CHARS = 2000
MIN_ANSWER_CHARS = 10
MAX_RESULTS = 5
MAX_RESULT_CHARS = 200

#: The question each topic asks.
QUESTIONS: dict[str, str] = {
    role_brief.BUSINESS_DIRECTION: (
        "Where is the business heading over the next year, and why does it need this role now?"
    ),
    role_brief.FUNCTION_MANDATE: (
        "What is this function responsible for, and what part of that will this role own?"
    ),
    role_brief.LEADERSHIP_EXPECTATIONS: (
        "How do you expect this person to work with the team, with other functions and with you?"
    ),
    role_brief.JUDGED_ON: (
        "What will this role be judged on? Write one point on each line, the most important first."
    ),
    role_brief.EXPECTED_RESULTS: (
        "What results do you expect, and how will you know each one has been reached?"
    ),
}
_COMPANY_LEADER = (
    role_brief.BUSINESS_DIRECTION,
    role_brief.LEADERSHIP_EXPECTATIONS,
    role_brief.JUDGED_ON,
    role_brief.EXPECTED_RESULTS,
)
_FUNCTION_LEADER = (
    role_brief.FUNCTION_MANDATE,
    role_brief.LEADERSHIP_EXPECTATIONS,
    role_brief.JUDGED_ON,
    role_brief.EXPECTED_RESULTS,
)
#: A leader is asked only what is theirs to answer; everyone says what the role
#: will be judged on and which results they expect.
TOPICS_FOR_TYPE: dict[str, tuple[str, ...]] = {
    "md": _COMPANY_LEADER,
    "ceo": _COMPANY_LEADER,
    "cxo": role_brief.TOPICS,
    "functional_head": _FUNCTION_LEADER,
    "hiring_manager": _FUNCTION_LEADER,
}

LINK_INVALID = "This link is not valid. Check that you opened the whole link from your email."
LINK_REPLACED = "This link was replaced by a newer one. Open the latest email you received."
LINK_REVOKED = "This invitation was withdrawn. Contact the person who invited you."
LINK_EXPIRED = "This link has expired. Ask the person who invited you to send a new one."
ROLE_ALREADY_CONFIRMED = "The role is confirmed, so its leader input is closed to changes."


class LeaderInputRefused(Exception):
    """A refusal with the status the route answers and the sentence it says."""

    def __init__(self, status_code: int, detail: str) -> None:
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail


@dataclass(frozen=True)
class Actor:
    user_id: uuid.UUID
    role: str


def _now() -> datetime:
    return datetime.now(timezone.utc)


# ── The link ─────────────────────────────────────────────────────────────────


def _token(invite_id: uuid.UUID, version: int) -> str:
    mac = hmac.new(
        get_settings().jwt_secret.encode(),
        f"leader-invite:{invite_id}:{version}".encode(),
        hashlib.sha256,
    ).hexdigest()
    return f"{invite_id.hex}.{version}.{mac}"


def token_for(invite: JobLeaderInvite) -> str:
    return _token(invite.id, invite.token_version)


async def _locked_row(session: AsyncSession, invite_id: uuid.UUID) -> JobLeaderInvite | None:
    return await session.get(
        JobLeaderInvite, invite_id, with_for_update=True, populate_existing=True
    )


async def resolve(
    session: AsyncSession, token: str, *, lock: bool = False
) -> JobLeaderInvite:
    """The seat behind a link, or the refusal its holder reads."""
    try:
        raw_id, raw_version, _mac = token.split(".")
        invite_id, version = uuid.UUID(hex=raw_id), int(raw_version)
    except ValueError as exc:
        raise LeaderInputRefused(404, LINK_INVALID) from exc
    invite = (
        await _locked_row(session, invite_id)
        if lock
        else await session.get(JobLeaderInvite, invite_id)
    )
    if invite is None:
        raise LeaderInputRefused(404, LINK_INVALID)
    if not hmac.compare_digest(hash_invite_token(token), invite.token_hash):
        ours = hash_invite_token(_token(invite_id, version))
        if version < invite.token_version and hmac.compare_digest(hash_invite_token(token), ours):
            raise LeaderInputRefused(410, LINK_REPLACED)
        raise LeaderInputRefused(404, LINK_INVALID)
    if invite.revoked_at is not None:
        raise LeaderInputRefused(410, LINK_REVOKED)
    if invite.expires_at <= _now():
        raise LeaderInputRefused(410, LINK_EXPIRED)
    return invite


# ── Answers ──────────────────────────────────────────────────────────────────


def _plain(value: Any, limit: int) -> str:
    text = str(value or "").replace(" \u2014 ", ", ").replace("\u2014", ", ")
    return text.strip()[:limit]


def clean_answers(leader_type: str, answers: Mapping[str, Any]) -> dict[str, Any]:
    """This leader's topics only, trimmed and bounded. Says nothing about
    whether they are complete: `answer_problems` does."""
    out: dict[str, Any] = {}
    for topic in TOPICS_FOR_TYPE[leader_type]:
        value = answers.get(topic)
        if topic == role_brief.EXPECTED_RESULTS:
            out[topic] = [
                {key: _plain(row.get(key), MAX_RESULT_CHARS) for key in ("outcome", "measure")}
                for row in (value or [])[:MAX_RESULTS]
            ]
        else:
            out[topic] = _plain(value, MAX_ANSWER_CHARS)
    return out


def answer_problems(leader_type: str, answers: Mapping[str, Any]) -> dict[str, str]:
    """{topic: what is wrong}, empty when the answers may be submitted."""
    problems: dict[str, str] = {}
    for topic in TOPICS_FOR_TYPE[leader_type]:
        value = answers[topic]
        if topic == role_brief.EXPECTED_RESULTS:
            if not value:
                problems[topic] = "Add at least one expected result."
            elif any(len(row["outcome"]) < 3 or not row["measure"] for row in value):
                problems[topic] = "Give each result and how you will know it has been reached."
        elif len(value) < MIN_ANSWER_CHARS:
            problems[topic] = "Please write a little more."
    return problems


# ── Reads ────────────────────────────────────────────────────────────────────


def status_of(invite: JobLeaderInvite) -> str:
    """Derived, so a seat is overdue the moment its date passes, not the next
    time the nightly task runs."""
    if invite.revoked_at is not None:
        return STATUS_REVOKED
    if invite.submitted_at is not None:
        return STATUS_SUBMITTED
    if invite.due_at <= _now():
        return STATUS_OVERDUE
    return STATUS_OPENED if invite.opened_at is not None else STATUS_INVITED


async def list_invites(session: AsyncSession, job_id: uuid.UUID) -> list[JobLeaderInvite]:
    return list(
        (
            await session.execute(
                select(JobLeaderInvite)
                .where(JobLeaderInvite.job_id == job_id)
                .order_by(JobLeaderInvite.created_at, JobLeaderInvite.id)
            )
        ).scalars()
    )


async def latest_brief(session: AsyncSession, job_id: uuid.UUID) -> JobRoleBrief | None:
    return (
        await session.execute(
            select(JobRoleBrief)
            .where(JobRoleBrief.job_id == job_id)
            .order_by(JobRoleBrief.version.desc())
            .limit(1)
        )
    ).scalar_one_or_none()


async def _latest_input(session: AsyncSession, invite_id: uuid.UUID) -> JobLeaderInput | None:
    return (
        await session.execute(
            select(JobLeaderInput)
            .where(JobLeaderInput.invite_id == invite_id)
            .order_by(JobLeaderInput.version.desc())
            .limit(1)
        )
    ).scalar_one_or_none()


# ── Writes: the company ──────────────────────────────────────────────────────


async def _open_for_changes(session: AsyncSession, job: Job) -> None:
    await locks.advisory_xact_lock(session, LOCK, job.id)
    if await role_gate.is_confirmed(session, job.id):
        raise LeaderInputRefused(409, ROLE_ALREADY_CONFIRMED)


async def _audit(
    session: AsyncSession, job: Job, action: str, actor: Actor | None, **metadata: Any
) -> None:
    await record_action(
        session,
        action=action,
        actor_user_id=actor.user_id if actor else None,
        actor_role=actor.role if actor else "leader_guest",
        tenant_id=job.tenant_id,
        resource_type="job",
        resource_id=job.id,
        job_id=job.id,
        correlation_id=job.correlation_id,
        metadata=metadata,
    )


def _set_due(invite: JobLeaderInvite, due_at: datetime | None) -> None:
    now = _now()
    due = due_at or now + timedelta(days=DEFAULT_DUE_DAYS)
    if due <= now:
        raise LeaderInputRefused(422, "Choose a due date in the future.")
    if due > now + timedelta(days=MAX_DUE_DAYS):
        raise LeaderInputRefused(422, f"Choose a due date within {MAX_DUE_DAYS} days.")
    invite.due_at = due
    invite.expires_at = due + timedelta(days=GRACE_DAYS)


async def _send_link(session: AsyncSession, job: Job, invite: JobLeaderInvite, actor: Actor) -> None:
    token = token_for(invite)
    invite.token_hash = hash_invite_token(token)
    session.add(invite)
    await session.flush()
    await leader_emails.send_invite(session, job, invite, token, sent_by=actor.user_id)


async def invite_leader(
    session: AsyncSession,
    job: Job,
    actor: Actor,
    *,
    leader_type: str,
    name: str,
    email: str,
    due_at: datetime | None = None,
) -> JobLeaderInvite:
    await _open_for_changes(session, job)
    taken = (
        await session.execute(
            select(JobLeaderInvite.id).where(
                JobLeaderInvite.job_id == job.id,
                func.lower(JobLeaderInvite.email) == email.lower(),
                JobLeaderInvite.revoked_at.is_(None),
            )
        )
    ).first()
    if taken is not None:
        raise LeaderInputRefused(
            409, f"{email} is already invited to this job. Resend the link instead."
        )
    invite = JobLeaderInvite(
        id=uuid.uuid4(),
        tenant_id=job.tenant_id,
        job_id=job.id,
        leader_type=leader_type,
        name=_plain(name, 200),
        email=email,
        token_version=1,
        status=STATUS_INVITED,
        reminder_count=0,
        invited_by=actor.user_id,
    )
    _set_due(invite, due_at)
    await _send_link(session, job, invite, actor)
    await _audit(
        session, job, "job_leader_invited", actor,
        invite_id=str(invite.id), leader_type=leader_type,
    )
    return invite


async def _seat(session: AsyncSession, job: Job, invite_id: uuid.UUID) -> JobLeaderInvite:
    invite = await _locked_row(session, invite_id)
    if invite is None or invite.job_id != job.id:
        raise LeaderInputRefused(404, "That invitation is not on this job.")
    if invite.revoked_at is not None:
        raise LeaderInputRefused(409, "This invitation was withdrawn. Invite the leader again.")
    return invite


async def resend(
    session: AsyncSession, job: Job, actor: Actor, invite_id: uuid.UUID
) -> JobLeaderInvite:
    """A new link by email. The earlier one stops working; the answers stay."""
    await _open_for_changes(session, job)
    invite = await _seat(session, job, invite_id)
    invite.token_version += 1
    if invite.due_at <= _now():
        _set_due(invite, None)
    invite.status = status_of(invite)
    await _send_link(session, job, invite, actor)
    await _audit(session, job, "job_leader_invite_resent", actor, invite_id=str(invite.id))
    return invite


async def set_due_date(
    session: AsyncSession, job: Job, actor: Actor, invite_id: uuid.UUID, due_at: datetime
) -> JobLeaderInvite:
    await _open_for_changes(session, job)
    invite = await _seat(session, job, invite_id)
    _set_due(invite, due_at)
    invite.status = status_of(invite)
    await session.flush()
    await _audit(
        session, job, "job_leader_due_date_set", actor,
        invite_id=str(invite.id), due_at=invite.due_at.isoformat(),
    )
    return invite


async def revoke(
    session: AsyncSession, job: Job, actor: Actor, invite_id: uuid.UUID
) -> JobLeaderInvite:
    """Withdraw a seat. What that leader said leaves the brief with them; the
    submissions themselves stay on record."""
    await _open_for_changes(session, job)
    invite = await _seat(session, job, invite_id)
    had_answers = invite.submitted_at is not None
    invite.revoked_at = _now()
    invite.status = STATUS_REVOKED
    await session.flush()
    if had_answers:
        await _rebuild_brief(session, job)
    await _audit(
        session, job, "job_leader_invite_revoked", actor,
        invite_id=str(invite.id), had_answers=had_answers,
    )
    return invite


# ── Writes: the brief ────────────────────────────────────────────────────────


async def _new_version(
    session: AsyncSession,
    job: Job,
    previous: JobRoleBrief | None,
    consolidated: dict[str, Any],
    conflicts: list[dict[str, Any]],
    *,
    edited_by: uuid.UUID | None = None,
) -> JobRoleBrief:
    row = JobRoleBrief(
        tenant_id=job.tenant_id,
        job_id=job.id,
        version=previous.version + 1 if previous else 1,
        consolidated_json=consolidated,
        conflicts_json=conflicts,
        edited_by=edited_by,
    )
    session.add(row)
    await session.flush()
    return row


async def _rebuild_brief(session: AsyncSession, job: Job) -> JobRoleBrief:
    """Caller holds the job's LOCK."""
    inputs = []
    for invite in await list_invites(session, job.id):
        latest = None if invite.revoked_at else await _latest_input(session, invite.id)
        if latest is not None:
            inputs.append(
                {
                    "invite_id": invite.id,
                    "name": invite.name,
                    "leader_type": invite.leader_type,
                    "answers": latest.answers_json,
                }
            )
    previous = await latest_brief(session, job.id)
    consolidated, conflicts = role_brief.consolidate(
        inputs, previous.consolidated_json if previous else None
    )
    return await _new_version(session, job, previous, consolidated, conflicts)


async def _current(session: AsyncSession, job: Job, version: int) -> JobRoleBrief | None:
    """The brief in force, only if it is the one the caller was reading: an
    answer that arrived meanwhile is a 409, never overwritten or waved through."""
    row = await latest_brief(session, job.id)
    if (row.version if row else 0) != version:
        raise LeaderInputRefused(
            409, "The brief changed while you were reading it. Review the latest answers first."
        )
    return row


async def edit_brief(
    session: AsyncSession, job: Job, actor: Actor, edits: Mapping[str, str], *, version: int
) -> JobRoleBrief:
    await _open_for_changes(session, job)
    previous = await _current(session, job, version)
    consolidated, conflicts = role_brief.apply_edits(
        previous.consolidated_json if previous else {},
        previous.conflicts_json if previous else [],
        {topic: _plain(text, role_brief.MAX_TOPIC_CHARS) for topic, text in edits.items()},
    )
    row = await _new_version(
        session, job, previous, consolidated, conflicts, edited_by=actor.user_id
    )
    await _audit(
        session, job, "job_role_brief_edited", actor, version=row.version, topics=sorted(edits)
    )
    return row


async def confirm_role(
    session: AsyncSession, job: Job, actor: Actor, *, version: int
) -> JobRoleBrief:
    """Open the gate, once, and carry the brief into the assessment."""
    from app.services.leadership import context  # noqa: PLC0415

    await _open_for_changes(session, job)
    row = await _current(session, job, version)
    missing = role_brief.missing_for_confirm(
        row.consolidated_json if row else {}, row.conflicts_json if row else []
    )
    if row is None or missing:
        raise LeaderInputRefused(
            409, "Before the role can be confirmed, " + "; ".join(missing) + "."
        )
    row.confirmed_at = _now()
    row.confirmed_by = actor.user_id
    await session.flush()
    await context.refresh_after_confirm(session, job)
    await leader_emails.send_role_confirmed(session, job, confirmed_by=actor.user_id)
    await _audit(session, job, "job_role_confirmed", actor, version=row.version)
    return row


# ── The guest ────────────────────────────────────────────────────────────────


async def mark_opened(session: AsyncSession, invite: JobLeaderInvite) -> None:
    if invite.opened_at is None:
        invite.opened_at = _now()
        invite.status = status_of(invite)
        await session.flush()


async def save_answers(
    session: AsyncSession, token: str, answers: Mapping[str, Any], *, submit: bool
) -> JobLeaderInvite:
    """Autosave a draft, or submit it as a new version."""
    invite = await resolve(session, token)
    job = await session.get(Job, invite.job_id)
    if job is None:
        raise LeaderInputRefused(404, LINK_INVALID)
    await _open_for_changes(session, job)
    # Read again now the lock is held: a resend or a withdrawal may have won it.
    invite = await resolve(session, token, lock=True)
    clean = clean_answers(invite.leader_type, answers)
    if not submit:
        invite.draft_json = clean
        await mark_opened(session, invite)
        await session.flush()
        return invite
    problems = answer_problems(invite.leader_type, clean)
    if problems:
        raise LeaderInputRefused(
            422, " ".join(f"{role_brief.TOPIC_LABELS[t]}: {p}" for t, p in problems.items())
        )
    latest = await _latest_input(session, invite.id)
    now = _now()
    version = latest.version + 1 if latest else 1
    session.add(
        JobLeaderInput(
            tenant_id=invite.tenant_id,
            job_id=invite.job_id,
            invite_id=invite.id,
            version=version,
            answers_json=clean,
            submitted_at=now,
        )
    )
    invite.draft_json = None
    invite.opened_at = invite.opened_at or now
    invite.submitted_at = now
    invite.status = STATUS_SUBMITTED
    await session.flush()
    row = await _rebuild_brief(session, job)
    topics = list(dict.fromkeys(str(c["topic"]) for c in row.conflicts_json))
    await leader_emails.send_submitted(
        session, job, invite, version=version, conflict_topics=topics
    )
    await _audit(
        session, job, "job_leader_input_submitted", None,
        invite_id=str(invite.id), version=version,
    )
    return invite


async def guest_view(session: AsyncSession, invite: JobLeaderInvite) -> dict[str, Any]:
    """Only what this seat's page shows: no other leader, and no brief."""
    job = await session.get(Job, invite.job_id)
    tenant = await session.get(Tenant, invite.tenant_id)
    if job is None or tenant is None:
        raise LeaderInputRefused(404, LINK_INVALID)
    latest = await _latest_input(session, invite.id)
    answers = invite.draft_json or (latest.answers_json if latest else {})
    return {
        "name": invite.name,
        "leader_type": invite.leader_type,
        "company_name": tenant.name,
        "job_title": job.title,
        "due_at": invite.due_at,
        "submitted_at": invite.submitted_at,
        "has_unsent_changes": invite.draft_json is not None,
        "role_confirmed": await role_gate.is_confirmed(session, job.id),
        "questions": [
            {"topic": t, "label": role_brief.TOPIC_LABELS[t], "question": QUESTIONS[t]}
            for t in TOPICS_FOR_TYPE[invite.leader_type]
        ],
        "answers": clean_answers(invite.leader_type, answers),
    }


# ── The nightly reminder ─────────────────────────────────────────────────────


async def due_for_reminder(session: AsyncSession, now: datetime) -> list[uuid.UUID]:
    """Unanswered live seats that have been quiet for the configured days."""
    quiet_since = now - timedelta(days=get_settings().leader_reminder_days)
    return list(
        (
            await session.execute(
                select(JobLeaderInvite.id)
                .join(Job, Job.id == JobLeaderInvite.job_id)
                .where(
                    JobLeaderInvite.submitted_at.is_(None),
                    JobLeaderInvite.revoked_at.is_(None),
                    JobLeaderInvite.expires_at > now,
                    JobLeaderInvite.reminder_count < MAX_REMINDERS,
                    func.coalesce(JobLeaderInvite.last_reminded_at, JobLeaderInvite.created_at)
                    <= quiet_since,
                    Job.archived_at.is_(None),
                    Job.closed_at.is_(None),
                    ~role_gate.confirmed_clause(JobLeaderInvite.job_id),
                )
                .order_by(JobLeaderInvite.created_at)
            )
        ).scalars()
    )


async def remind(session: AsyncSession, invite_id: uuid.UUID, now: datetime) -> bool:
    """Queue one reminder. The row lock and the re-check make two runs one email."""
    invite = await _locked_row(session, invite_id)
    if invite is None or invite.submitted_at is not None or invite.revoked_at is not None:
        return False
    quiet_since = now - timedelta(days=get_settings().leader_reminder_days)
    if invite.last_reminded_at is not None and invite.last_reminded_at > quiet_since:
        return False
    job = await session.get(Job, invite.job_id)
    if job is None:
        return False
    invite.reminder_count += 1
    invite.last_reminded_at = now
    await session.flush()
    await leader_emails.send_reminder(session, job, invite, token_for(invite))
    return True


async def mark_overdue(session: AsyncSession, now: datetime) -> int:
    rows = await session.execute(
        update(JobLeaderInvite)
        .where(
            JobLeaderInvite.status.in_((STATUS_INVITED, STATUS_OPENED)),
            JobLeaderInvite.due_at <= now,
        )
        .values(status=STATUS_OVERDUE)
        .returning(JobLeaderInvite.id)
    )
    return len(rows.all())

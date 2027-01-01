"""Inviting applicants to the assessment, and sending the invitation email.

PLAN-p3 WP1 (section 3.2). The one writer of `assessment_conversations` rows.

THE ROW IS THE INVITATION
-------------------------
An `assessment_conversations` row with `invitation_sent_at` stamped is what
lets a candidate open the assessment (`api/assessment_conversation`), what the
matrix lock counts as an issued contract, and what the credit reconciliation
settles. Applying creates none (Phase 6 removed the apply-time row, and
`tests/test_apply_creates_no_assessment.py` pins that nothing outside this
module writes one). Only a recruiter's invitation does, here, reached from
two routes: `select-candidates` (the batch) and the hand move to
`assessment_invited` on `change-status`, which used to write the stage with
no row at all and is an invitation of one now.

TWO PASSES, AND NOTHING IS WRITTEN UNTIL THE LAST
-------------------------------------------------
1. READ AND LOCK. The job and every ticked application, locked `FOR UPDATE`
   in id order. Two recruiters inviting the same candidate at once used to
   both see `applied`, both insert, and the second `apply_transition` raised
   `InvalidTransition` and 500'd its whole batch. Now the second waits for the
   first, reads `assessment_invited`, and skips that candidate with a reason.
   So is a candidate no matching run has taken in: the interview, the grade and
   the report all read the run's frozen inputs (`services/evaluation_cycles`),
   and there are none for them yet.
2. WRITE. The conversation row (with the AI Match word the candidate held at
   that moment), the stage change, and two dispatches AFTER the commit: the
   invitation email and the candidate's questions.

ONE ASSESSMENT EMAIL PER CANDIDATE PER JOB, EVER (build document 2026-12-27,
section 10). A candidate whose conversation row already carries
`invitation_sent_at` is skipped, whatever their stage, and there is no
reminder. One-time sign-in codes are not counted. When the email was not
delivered (owner 2026-12-30: bounced, failed, stuck or never written), it can
be sent again; and until the candidate has created an account the address can
be corrected and the email sent there, delivered or not (change document
2026-12-31, section 11): `resend_invitation`. A link sent to an address since
corrected opens nothing: `address_replaced`.

SENDING USES NO CREDITS. A credit is used only when a V-HINT Analysis is
ready; nothing here asks about the balance.

THE EMAIL IS DRAFTED BY A WORKER, NEVER BY THE CLICK
----------------------------------------------------
A batch of invitations is a row and a send per candidate, so the email stays
off the request: `pickready.send_assessment_invitation` drafts it from a
worker, through `email_outbox.queue_transition_email`, which
records the tenant's sender and dispatches the send after ITS commit. A lost
invoke is repaired by `credit_reconciliation.reconcile`, which asks the TABLE
for invited applications with no invitation email.

"""
from __future__ import annotations

import logging
import uuid
from dataclasses import dataclass, field
from typing import Any
from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select, text, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.candidate import Candidate, JobCandidateLink
from app.models.dual_mode import MODE_CONVERSATIONAL
from app.models.email_log import EMAIL_TYPE_ASSESSMENT_INVITATION
from app.models.enums import Role
from app.services import assessment_invite, candidate_identity, evaluation_cycles, job_posting
from app.services import hiring_pipeline as pipeline
from app.services.audit import audit
from app.services.yukti import projection
from app.workers.dispatch import dispatch_after_commit

logger = logging.getLogger(__name__)

#: Drafts and queues one invitation email (`workers/tasks_invitations.py`).
INVITATION_TASK = "pickready.send_assessment_invitation"
#: Writes this candidate's questions (`workers/tasks_questions.py`).
QUESTIONS_TASK = "pickready.generate_candidate_questions"

#: `jobs.assessment_status` once the skills are saved (`services/skills`).
#: Read by value here because `services/skills` imports the Sutra stack and an
#: invitation has no business loading it; `test_invite_batch_credits` pins
#: that the two agree.
READY_FOR_CANDIDATES = "ready_for_candidates"

NOT_READY_DETAIL = (
    "This job's skills are not saved yet. Save the skills on the job's setup "
    "screen before inviting candidates."
)
ALREADY_SENT_DETAIL = "The assessment email was already sent to this candidate for this job."
CLOSED_DETAIL = (
    "This job is closed, so nobody new can be invited to its assessment. Its "
    "assessment records are no longer available to the team, and a report "
    "written now could not be read."
)


class InvitationRefused(Exception):
    """The whole batch is refused and nothing was written. The route renders
    `detail` verbatim with `status_code`."""

    def __init__(self, status_code: int, detail: str) -> None:
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail


@dataclass(frozen=True)
class InviteResult:
    invited: tuple[uuid.UUID, ...]
    #: Applications that were not invited, each with the reason. Never
    #: silently dropped: a recruiter who ticked twenty boxes needs to know
    #: which three did not go out and why.
    skipped: tuple[dict, ...] = field(default_factory=tuple)
    #: The stage change written for each invited application, in `invited`
    #: order. The single-application route answers with it.
    transitions: tuple[pipeline.TransitionResult, ...] = field(default_factory=tuple)


async def invite_batch(
    session: AsyncSession,
    *,
    tenant_id: uuid.UUID,
    job_id: uuid.UUID,
    link_ids: list[uuid.UUID],
    actor_user_id: uuid.UUID,
    remarks: str | None = None,
    now: datetime | None = None,
) -> InviteResult:
    """Invite the ticked applicants of one job. See the module docstring.

    `remarks` is the recruiter's internal note, recorded on each history row
    (the "Move to" route passes it; the batch route has none).

    Raises `InvitationRefused` (404 job, 409 not ready, closed or past its 30
    days) BEFORE the first write, so a refusal leaves every application exactly
    as it was.
    """
    now = now or datetime.now(timezone.utc)

    # ── Pass 1: read and lock ────────────────────────────────────────────────
    job = (
        await session.execute(
            text(
                "SELECT id, tenant_id, assessment_grade, assessment_status, "
                "       closed_at, held_at, ratified_at, "
                "       posting_start_date, posting_end_date "
                "FROM jobs WHERE id = :jid"
            ),
            {"jid": str(job_id)},
        )
    ).mappings().first()
    # Explicit tenant check is defense in depth; RLS is the boundary.
    if job is None or str(job["tenant_id"]) != str(tenant_id):
        raise InvitationRefused(404, "Job not found")
    if job["closed_at"] is not None:
        raise InvitationRefused(409, CLOSED_DETAIL)
    # On hold, or past its 30 days: nothing new is sent (build document section 9).
    refused = job_posting.invitation_refusal(dict(job), now)
    if refused is not None:
        raise InvitationRefused(409, refused)
    if job["assessment_status"] != READY_FOR_CANDIDATES:
        raise InvitationRefused(409, NOT_READY_DETAIL)

    # The same application ticked twice is one application, invited once.
    requested = list(dict.fromkeys(link_ids))
    rows = (
        await session.execute(
            text(
                "SELECT l.id, l.tenant_id, l.job_id, l.status, l.evaluation_cycle_id, "
                "       l.yukti_status, l.yukti_pre_score, c.full_name, c.email, "
                "       ac.invitation_sent_at "
                "FROM job_candidate_links l "
                "JOIN candidates c ON c.id = l.candidate_id "
                "LEFT JOIN assessment_conversations ac "
                "  ON ac.job_candidate_link_id = l.id "
                "WHERE l.id = ANY(CAST(:ids AS uuid[])) "
                "ORDER BY l.id "
                "FOR UPDATE OF l"
            ),
            {"ids": [str(link_id) for link_id in requested]},
        )
    ).mappings().all()
    by_id = {
        uuid.UUID(str(row["id"])): row
        for row in rows
        if str(row["tenant_id"]) == str(tenant_id)
    }

    eligible: list[uuid.UUID] = []
    match_words: dict[uuid.UUID, str | None] = {}
    skipped: list[dict] = []
    for link_id in requested:
        row = by_id.get(link_id)
        if row is None:
            skipped.append({"link_id": str(link_id), "reason": "Application not found"})
            continue
        if str(row["job_id"]) != str(job_id):
            skipped.append(
                {"link_id": str(link_id), "reason": "Application belongs to another job"}
            )
            continue
        if row["invitation_sent_at"] is not None:
            skipped.append(
                {"link_id": str(link_id), "name": row["full_name"], "reason": ALREADY_SENT_DETAIL}
            )
            continue
        current = pipeline.normalize(row["status"])
        if current not in (pipeline.APPLIED, pipeline.SOURCED):
            # Re-inviting somebody already mid-assessment would restart their
            # clock and re-mail them; somebody rejected is not invited at all.
            skipped.append(
                {
                    "link_id": str(link_id),
                    "name": row["full_name"],
                    "reason": (
                        "Already at stage "
                        f"'{pipeline.STAGE_LABELS.get(current, current)}'"
                    ),
                }
            )
            continue
        if row["evaluation_cycle_id"] is None:
            skipped.append(
                {
                    "link_id": str(link_id),
                    "name": row["full_name"],
                    "reason": evaluation_cycles.NOT_MATCHED_DETAIL,
                }
            )
            continue
        if await candidate_identity.company_account_email(
            session, row["email"], tenant_id=tenant_id
        ):
            skipped.append(
                {
                    "link_id": str(link_id),
                    "name": row["full_name"],
                    "reason": candidate_identity.COMPANY_ACCOUNT_DETAIL,
                }
            )
            continue
        eligible.append(link_id)
        match_words[link_id] = projection.pre_grade_word(row["yukti_status"], row["yukti_pre_score"])

    # ── Pass 2: write, and dispatch after the commit ────────────────────────
    grade = job["assessment_grade"] or "non_managerial"
    transitions: list[pipeline.TransitionResult] = []
    for link_id in eligible:
        # ON CONFLICT covers a legacy row written at APPLY time before Phase 6
        # removed that (none in pilot, CONTRACT v3): it becomes an invitation
        # now, keeping its id, and takes the job's grade only if it was never
        # invited, so an invitation already sent keeps what it was sent with.
        await session.execute(
            text(
                """
                INSERT INTO assessment_conversations
                    (id, tenant_id, job_id, job_candidate_link_id, grade, status, mode,
                     next_question_index, invitation_sent_at, invited_by, ai_match_at_send,
                     created_at)
                VALUES
                    (gen_random_uuid(), :tid, :jid, :lid, :grade, 'active', :mode, 0,
                     :at, :actor, :match, :at)
                ON CONFLICT (job_candidate_link_id) DO UPDATE
                SET grade = CASE
                        WHEN assessment_conversations.invitation_sent_at IS NULL
                        THEN EXCLUDED.grade
                        ELSE assessment_conversations.grade
                    END,
                    invitation_sent_at = COALESCE(
                        assessment_conversations.invitation_sent_at,
                        EXCLUDED.invitation_sent_at
                    ),
                    invited_by = COALESCE(
                        assessment_conversations.invited_by, EXCLUDED.invited_by
                    ),
                    ai_match_at_send = COALESCE(
                        assessment_conversations.ai_match_at_send, EXCLUDED.ai_match_at_send
                    )
                """
            ),
            {
                "tid": str(tenant_id),
                "jid": str(job_id),
                "lid": str(link_id),
                "grade": grade,
                "mode": MODE_CONVERSATIONAL,
                "at": now,
                "actor": str(actor_user_id),
                "match": match_words[link_id],
            },
        )
        result = await pipeline.apply_transition(
            session,
            link_id=link_id,
            tenant_id=tenant_id,
            target=pipeline.ASSESSMENT_INVITED,
            actor_user_id=actor_user_id,
            remarks=remarks,
            now=now,
        )
        transitions.append(result)
        if result.email_type != EMAIL_TYPE_ASSESSMENT_INVITATION:
            # The stage's email is data in `hiring_pipeline.TRANSITION_EMAIL`.
            # If it ever changes, this batch must not quietly stop telling
            # people they were invited; it must fail and be looked at.
            raise RuntimeError(
                f"{pipeline.ASSESSMENT_INVITED} now sends {result.email_type!r}, "
                f"not {EMAIL_TYPE_ASSESSMENT_INVITATION!r}"
            )
        # Both AFTER the commit: a batch that rolls back mails nobody and
        # generates nothing. A lost invitation invoke is repaired by
        # `credit_reconciliation.reconcile`; lost question generation is
        # re-dispatched by the start route while questions are missing.
        dispatch_after_commit(
            session, INVITATION_TASK, args=[str(link_id), str(actor_user_id)]
        )
        dispatch_after_commit(session, QUESTIONS_TASK, args=[str(link_id)])

    await audit(
        session,
        tenant_id=tenant_id,
        actor_user_id=actor_user_id,
        action="assessment_invitations_sent",
        target_type="job",
        target_id=job_id,
        metadata={"invited": len(eligible), "skipped": len(skipped)},
    )
    return InviteResult(
        invited=tuple(eligible),
        skipped=tuple(skipped),
        transitions=tuple(transitions),
    )


async def send_invitation_email(
    session: AsyncSession,
    *,
    link_id: uuid.UUID,
    actor_user_id: uuid.UUID | None,
) -> dict:
    """Draft and queue the invitation email for one invited application.

    The body of `pickready.send_assessment_invitation`. Idempotent: an
    application that already has an invitation email (any status, including a
    row written before invitations carried a dedupe key) is not mailed again,
    and the outbox's unique key makes two concurrent runs one row. The caller
    COMMITS, and the commit is what dispatches the send.

    Returns a status the task logs. Skips are reasons, never errors: the
    application may have moved on (a recruiter rejected somebody in the
    seconds between the click and this run), and then an invitation would be
    a false promise.
    """
    from app.services import email_outbox  # noqa: PLC0415

    state = (
        await session.execute(
            text(
                "SELECT c.invitation_sent_at, c.completed_at, l.status "
                "FROM job_candidate_links l "
                "LEFT JOIN assessment_conversations c "
                "  ON c.job_candidate_link_id = l.id "
                "WHERE l.id = :lid"
            ),
            {"lid": str(link_id)},
        )
    ).mappings().first()
    if state is None:
        logger.warning("assessment_invitation.skipped link_id=%s reason=no_application", link_id)
        return {"status": "skipped", "reason": "application not found"}
    if state["invitation_sent_at"] is None:
        # Dispatched only after the invitation committed, so this is a
        # dispatch naming an application nobody invited.
        logger.warning("assessment_invitation.skipped link_id=%s reason=not_invited", link_id)
        return {"status": "skipped", "reason": "not invited"}
    if pipeline.normalize(state["status"]) != pipeline.ASSESSMENT_INVITED:
        logger.info(
            "assessment_invitation.skipped link_id=%s reason=moved_on status=%s",
            link_id,
            state["status"],
        )
        return {"status": "skipped", "reason": "application moved on"}
    already = (
        await session.execute(
            text(
                "SELECT 1 FROM email_log WHERE job_candidate_link_id = :lid "
                "AND email_type = :type LIMIT 1"
            ),
            {"lid": str(link_id), "type": EMAIL_TYPE_ASSESSMENT_INVITATION},
        )
    ).first()
    if already is not None:
        return {"status": "skipped", "reason": "already queued"}

    row = await email_outbox.queue_transition_email(
        session,
        link_id=link_id,
        email_type=EMAIL_TYPE_ASSESSMENT_INVITATION,
        sent_by=actor_user_id,
        dedupe_key=email_outbox.invitation_key(link_id),
    )
    if row is None:
        return {"status": "skipped", "reason": "no recipient or already queued"}
    return {"status": "queued", "email_log_id": str(row.id)}


async def invite_by_stage_move(
    session: AsyncSession,
    *,
    tenant_id: uuid.UUID,
    job_id: uuid.UUID,
    link_id: uuid.UUID,
    actor_user_id: uuid.UUID,
    actor_role: Role | str,
    remarks: str | None = None,
) -> pipeline.TransitionResult:
    """A hand "move to Assessment invitation sent" IS an invitation.

    The ONE implementation behind both stage controls, `api/pipeline.
    change_status` and `api/dashboard.move_stage`. Applied as a bare
    transition it wrote the stage with no `assessment_conversations` row
    (which IS the invitation): the candidate was mailed a link the start
    route refused, no credit was asked about, and `select-candidates` could
    never invite them afterwards because they were no longer at `applied`
    (PLAN-p3 WP1). The dashboard control was the second door with that
    defect until the stage 3 final sweeps (CONTRACT v8).

    Inviting takes the invitation's own capability, SEND_OUTREACH, on top of
    whatever the calling route requires: a person who may move a stage but
    not invite must not invite by this door. Every refusal is an
    `InvitationRefused` raised before the first write.
    """
    from app.services import capabilities as caps  # noqa: PLC0415
    from app.services import job_access, rbac  # noqa: PLC0415 -- rbac reaches the tool layer

    actor = rbac.Principal(user_id=actor_user_id, tenant_id=tenant_id, role=Role(actor_role))
    if not await job_access.allows(session, actor, caps.SEND_OUTREACH, job_id):
        raise InvitationRefused(403, f"Missing capability: {caps.SEND_OUTREACH}")
    invited = await invite_batch(
        session,
        tenant_id=tenant_id,
        job_id=job_id,
        link_ids=[link_id],
        actor_user_id=actor_user_id,
        remarks=remarks,
    )
    if not invited.transitions:
        raise InvitationRefused(409, invited.skipped[0]["reason"])
    return invited.transitions[0]


NOT_SENT_DETAIL = "No assessment email has been sent to this candidate yet."
REACHED_DETAIL = (
    "The email service accepted the assessment email for this candidate, so it "
    "cannot be sent again."
)
SENDING_DETAIL = (
    "The assessment email is still being sent. If it is not delivered, it can be "
    "sent again."
)
STARTED_DETAIL = "This candidate has already started the assessment."
ACCOUNT_DETAIL = (
    "This candidate has already created a Vivekium account with this email, so it "
    "can no longer be changed."
)
TAKEN_DETAIL = "Another candidate on this job already uses this email address."
NOT_OURS_DETAIL = "This candidate's application could not be changed by your company."
NOT_SENT_AGAIN_DETAIL = "There is no email address to send the assessment email to."
PROCESSING_DETAIL = "The email is being sent. Try again in a few minutes."
MOVED_ON_DETAIL = (
    "This candidate's application has moved on from the assessment invitation, so "
    "the email cannot be sent again."
)
ARCHIVED_DETAIL = "This candidate's application is archived, so the email cannot be sent again."
#: `email_log.error` on an earlier send a later one replaced; `claim` skips it.
SUPERSEDED_ERROR = "superseded by a later send"
TOO_SOON_DETAIL = (
    "The assessment email to this candidate was sent less than 10 minutes ago. "
    "Wait a few minutes before sending it again."
)

#: At most one send of the assessment email per application in this long.
RESEND_INTERVAL = timedelta(minutes=10)


def send_again_refusal(
    *, stage: str | None, archived_at: datetime | None, job: dict[str, Any], now: datetime | None = None
) -> str | None:
    """Why the assessment email may not be sent again for this application, or
    None: the same stage and job conditions as the first send. `job` carries
    `closed_at`, `held_at`, `ratified_at` and the posting dates. Pure; the row's
    `can_send_again` and `resend_invitation` both ask it."""
    if pipeline.normalize(stage) != pipeline.ASSESSMENT_INVITED:
        return MOVED_ON_DETAIL
    if archived_at is not None:
        return ARCHIVED_DETAIL
    if job.get("closed_at") is not None:
        return CLOSED_DETAIL
    return job_posting.invitation_refusal(job, now)


async def address_replaced(
    session: AsyncSession, link: JobCandidateLink, invited_email: str
) -> bool:
    """Whether the team corrected the application's address after a link was sent
    to `invited_email`. Every route that accepts an invitation token asks this
    before it says anything about the application."""
    address = link.assessment_email
    if address is None:
        candidate = await session.get(Candidate, link.candidate_id)
        address = candidate.email if candidate is not None else None
    return not assessment_invite.emails_match(invited_email, address)


async def _came_from(
    session: AsyncSession, *, tenant_id: uuid.UUID, link_id: uuid.UUID, candidate_id: uuid.UUID
) -> uuid.UUID | None:
    """The record an earlier correction moved this application from, when it now
    sits on a record that was there before it: somebody else's, perhaps."""
    came_from = (
        await session.execute(
            text(
                "SELECT metadata_json->>'from' FROM audit_log WHERE tenant_id = :t "
                "AND target_type = 'job_candidate_link' AND target_id = :l AND action = :a "
                "AND metadata_json->>'to' = :c ORDER BY at DESC LIMIT 1"
            ),
            {"t": tenant_id, "l": str(link_id), "c": str(candidate_id),
             "a": candidate_identity.ACTION_LINK_REHOMED},
        )
    ).scalar_one_or_none()
    return uuid.UUID(came_from) if came_from else None


async def _change_address(
    session: AsyncSession, *, tenant_id: uuid.UUID, link_id: uuid.UUID, candidate_id: uuid.UUID,
    ours: bool, address: str, actor_user_id: uuid.UUID,
) -> str:
    """Put the corrected address on the application, which nobody has signed in
    to. Returns where it is kept, for the audit entry.

    The application must sit on the record that carries the address, because
    signing in with an address opens that record. A record is corrected in place
    only when it is this company's, holds this application and no other, and was
    made for it; anything else on it may be about another person. Otherwise this
    application alone moves, with its resume, its mail and its job's threads, to the record that
    has the address, or to one with this person's own name and phone.

    The record it leaves is deleted when nothing is on it. When it joined a
    record that was there before, the one it leaves stays without an address, so
    that a second correction finds the person's own name again, and an erasure
    takes it with the record joined (`erasure.left_behind`)."""
    earlier = await session.get(Candidate, candidate_id)
    if earlier is None:
        raise InvitationRefused(409, NOT_OURS_DETAIL)
    target = await candidate_identity.find_canonical_by_email(session, address)
    if target is not None and target.id == candidate_id:
        # Back to the record's own address, after a correction kept on the
        # application (rows written before 2027-01-01).
        await session.execute(
            update(JobCandidateLink)
            .where(JobCandidateLink.id == link_id, JobCandidateLink.tenant_id == tenant_id)
            .values(assessment_email=None)
        )
        return "application"

    async def applications(record_id: uuid.UUID) -> int:
        return await session.scalar(
            select(func.count()).select_from(JobCandidateLink)
            .where(JobCandidateLink.candidate_id == record_id)
        ) or 0

    async def readdress(record_id: uuid.UUID, to: str | None) -> None:
        changed = await session.execute(
            update(Candidate)
            .where(
                Candidate.id == record_id, Candidate.tenant_id == tenant_id,
                Candidate.user_id.is_(None),
            )
            .values(email=to)
        )
        if changed.rowcount != 1:  # type: ignore[attr-defined]
            # Never send to the old address under the pretence of a correction.
            raise InvitationRefused(409, NOT_OURS_DETAIL)

    came_from = await _came_from(
        session, tenant_id=tenant_id, link_id=link_id, candidate_id=candidate_id
    )
    origin = await session.get(Candidate, came_from) if came_from else None
    alone = await applications(candidate_id) == 1
    if ours and came_from is None and alone and target is None:
        await readdress(candidate_id, address)
        return "candidate"

    joined = target is not None
    if target is None and origin is not None and origin.tenant_id == tenant_id and (
        origin.user_id is None and await applications(origin.id) == 0
    ):
        await readdress(origin.id, address)
        target = origin
    elif target is None:
        person = origin or earlier
        target = Candidate(
            tenant_id=tenant_id, email=address, full_name=person.full_name, phone=person.phone,
        )
        session.add(target)
        await session.flush()
    moved, resumes = await candidate_identity.move_company_rows(
        session, tenant_id=tenant_id, source_id=candidate_id, target_id=target.id,
        links=(JobCandidateLink.id == link_id,), everything=came_from is None and not joined,
    )
    if link_id not in moved:
        raise InvitationRefused(409, TAKEN_DETAIL)
    if target.main_profile_id is None and resumes:
        target.main_profile_id = max(resumes, key=lambda row: row.created_at).id
    await session.flush()
    if joined:
        await audit(
            session,
            tenant_id=tenant_id,
            actor_user_id=actor_user_id,
            action=candidate_identity.ACTION_LINK_REHOMED,
            target_type="job_candidate_link",
            target_id=link_id,
            metadata={"from": str(came_from or candidate_id), "to": str(target.id), "link": str(link_id)},
        )
    if ours and alone and came_from is None:
        if joined:
            await readdress(candidate_id, None)
        else:
            await candidate_identity.discard_emptied(session, candidate_id)
    return "application"


async def resend_invitation(
    session: AsyncSession,
    *,
    tenant_id: uuid.UUID,
    link_id: uuid.UUID,
    email: str,
    actor_user_id: uuid.UUID,
    now: datetime | None = None,
) -> None:
    """Send the assessment email again, to the same or a corrected address.

    Build document 2026-12-27, section 10 ("If the address was wrong and the
    email did not reach the candidate, the team can correct it and send it"),
    and the owner's order of 2026-12-30: "Email not delivered" can be sent
    again. To the SAME address: only when the latest assessment email reads not
    delivered (`job_candidates.invitation_email_state`: bounced, complaint,
    failed, stuck, or never written). To a CORRECTED address (change document
    2026-12-31, section 11): delivered or not, until somebody has created an
    account on the candidate record. Both: the candidate has not started, the
    stage and job still allow a send (`send_again_refusal`), and the last send
    was at least `RESEND_INTERVAL` ago.

    THE EARLIER LINK STOPS WORKING with the correction, because the token
    carries the address it was sent to (`address_replaced`).

    THE EARLIER SEND IS RETIRED FIRST. Every `queued` assessment email of the
    application, and any stuck in `processing` past `EMAIL_STUCK_AFTER`, is
    marked failed (`SUPERSEDED_ERROR`) in this transaction, so
    `email_outbox.claim` can never take it and the candidate gets one email.
    One still being sent refuses the send again.

    WHERE A CORRECTION IS KEPT: `_change_address`. A shared record (`tenant_id`
    NULL, the databank) is never changed by one company, so no other company's
    view of the person moves. The same address changes nothing and is sent to
    again. The application and the record are locked, so two clicks are one
    send and a sign-in waits for the correction. The caller commits; the commit
    dispatches the send.
    """
    from app.services import email_outbox  # noqa: PLC0415
    from app.services import job_candidates  # noqa: PLC0415

    now = now or datetime.now(timezone.utc)
    row = (
        await session.execute(
            text(
                "SELECT l.tenant_id, l.candidate_id, c.email, c.user_id, "
                "       c.tenant_id AS candidate_tenant_id, l.assessment_email, "
                "       l.status AS stage, l.archived_at, "
                "       j.closed_at, j.held_at, j.ratified_at, "
                "       j.posting_start_date, j.posting_end_date, "
                "       ac.invitation_sent_at, ac.started_at, "
                "       last.status AS last_status, last.created_at AS last_queued_at, "
                "       last.since AS last_since, last.recipient_email AS last_sent_to, "
                "       (SELECT count(*) FROM email_log e "
                "         WHERE e.job_candidate_link_id = l.id AND e.email_type = :type) AS sent "
                "FROM job_candidate_links l "
                "JOIN candidates c ON c.id = l.candidate_id "
                "JOIN jobs j ON j.id = l.job_id "
                "LEFT JOIN assessment_conversations ac ON ac.job_candidate_link_id = l.id "
                "LEFT JOIN LATERAL (SELECT e.status, e.created_at, e.recipient_email, "
                f"   {job_candidates.EMAIL_SINCE_SQL.format(e='e')} AS since FROM email_log e "
                "   WHERE e.job_candidate_link_id = l.id AND e.email_type = :type "
                "   ORDER BY e.created_at DESC, e.id DESC LIMIT 1) last ON TRUE "
                "WHERE l.id = :lid FOR UPDATE OF l, c"
            ),
            {"lid": str(link_id), "type": EMAIL_TYPE_ASSESSMENT_INVITATION},
        )
    ).mappings().first()
    if row is None or str(row["tenant_id"]) != str(tenant_id):
        raise InvitationRefused(404, "Application not found")
    if row["invitation_sent_at"] is None:
        raise InvitationRefused(409, NOT_SENT_DETAIL)
    if row["started_at"] is not None:
        raise InvitationRefused(409, STARTED_DETAIL)
    refused = send_again_refusal(
        stage=row["stage"],
        archived_at=row["archived_at"],
        job={
            name: row[name]
            for name in ("closed_at", "held_at", "ratified_at",
                         "posting_start_date", "posting_end_date")
        },
        now=now,
    )
    if refused is not None:
        raise InvitationRefused(409, refused)
    address = email.strip()
    changed_address = not assessment_invite.emails_match(
        address, row["assessment_email"] or row["email"]
    )
    if changed_address:
        if row["user_id"] is not None:
            raise InvitationRefused(409, ACCOUNT_DETAIL)
        if await candidate_identity.company_account_email(session, address, tenant_id=tenant_id):
            raise InvitationRefused(409, candidate_identity.COMPANY_ACCOUNT_DETAIL)
    state = job_candidates.invitation_email_state(
        status=row["last_status"],
        queued_at=row["last_since"],
        invited_at=row["invitation_sent_at"],
        now=now,
    )
    # One email to an address it reached. An address corrected since, here or on
    # another job of this company, has had none.
    if state == job_candidates.STATE_INVITED and assessment_invite.emails_match(
        address, row["last_sent_to"]
    ):
        raise InvitationRefused(409, REACHED_DETAIL)
    if state == job_candidates.STATE_SENDING:
        raise InvitationRefused(
            409, PROCESSING_DETAIL if row["last_status"] == "processing" else SENDING_DETAIL
        )
    if row["last_queued_at"] is not None and now - row["last_queued_at"] < RESEND_INTERVAL:
        raise InvitationRefused(429, TOO_SOON_DETAIL)
    kept_on = None
    if changed_address:
        kept_on = await _change_address(
            session,
            tenant_id=tenant_id,
            link_id=link_id,
            candidate_id=row["candidate_id"],
            ours=str(row["candidate_tenant_id"] or "") == str(tenant_id),
            actor_user_id=actor_user_id,
            address=address,
        )
    stuck_before = now - job_candidates.EMAIL_STUCK_AFTER
    since = job_candidates.EMAIL_SINCE_SQL.format(e="email_log")
    await session.execute(
        text(
            "UPDATE email_log SET status = 'failed', error = :error, failed_at = now() "
            "WHERE job_candidate_link_id = :lid AND email_type = :type "
            f"  AND (status = 'queued' OR (status = 'processing' AND {since} < :stuck))"
        ),
        {"error": SUPERSEDED_ERROR, "lid": str(link_id),
         "type": EMAIL_TYPE_ASSESSMENT_INVITATION, "stuck": stuck_before},
    )
    # Read AFTER the update: a claim that won the race to a queued row is
    # visible now, and a send in flight is never doubled.
    in_flight = (
        await session.execute(
            text(
                "SELECT 1 FROM email_log WHERE job_candidate_link_id = :lid "
                "AND email_type = :type AND status = 'processing' LIMIT 1"
            ),
            {"lid": str(link_id), "type": EMAIL_TYPE_ASSESSMENT_INVITATION},
        )
    ).first()
    if in_flight is not None:
        raise InvitationRefused(409, PROCESSING_DETAIL)
    queued = await email_outbox.queue_transition_email(
        session,
        link_id=link_id,
        email_type=EMAIL_TYPE_ASSESSMENT_INVITATION,
        sent_by=actor_user_id,
        # The first send's key is `invitation_key`; each send again is its own.
        dedupe_key=f"{email_outbox.invitation_key(link_id)}:again:{int(row['sent'])}",
    )
    if queued is None:
        # No address to send to: never answer "sent" for an email not queued.
        raise InvitationRefused(409, NOT_SENT_AGAIN_DETAIL)
    await audit(
        session,
        tenant_id=tenant_id,
        actor_user_id=actor_user_id,
        action="assessment_email_sent_again",
        target_type="job_candidate_link",
        target_id=link_id,
        metadata={
            "previous_status": row["last_status"],
            "address_changed": changed_address,
            "kept_on": kept_on,
        },
    )

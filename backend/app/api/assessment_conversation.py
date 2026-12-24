"""The candidate's side of the assessment: the invitation link, consent, turns, voice.

Carved out of `api/assessments.py` on 2026-09-24 (PLAN-p3 WP0), then rebuilt the
same day (PLAN-p3 WP3) around the conversation ENGINE in
`services/assessment_conversation/`: the routes resolve who is asking and which
turn they name, and the engine takes the answer. The staff side is
`api/assessment_reports.py` (PLAN-p5 WP5-F; `api/assessments.py` is gone);

WHAT CHANGED, IN ONE PLACE
--------------------------
- ONE MODE. The mode routes are gone; consent is one text (`GET/POST
  .../consent`).
- THE SERVER KEEPS THE TIME (Appendix B section 3). Every answer names its
  `turn_seq`; the deadline is computed from rows the server wrote; a late
  answer is replaced by what the server holds.
- NO EDITING. The answer-edit route is deleted; past exchanges come back
  read-only on every response.
- ONLY WHAT IS ALREADY STARTED (W-89). A conversation is resumed and finished
  here; preparing and starting a new assessment is `api/assessment_paper.py`.
- SPOKEN ANSWERS are streamed to Amazon Transcribe from the browser
  (`api/assessment_voice.py`); the answer arrives here as text.
- Work about a committed row is dispatched AFTER the commit.
"""
import logging
import uuid
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import (
    CurrentUser,
    get_candidate_db,
    get_current_candidate,
    get_optional_candidate,
    get_public_db,
)
from app.models.assessment import AssessmentConversation, CandidateQuestion
from app.models.candidate import JobCandidateLink
from app.models.dual_mode import MODE_CONVERSATIONAL, MODE_PAPER, AssessmentConsent
from app.models.job import Job
from app.models.tenant import Tenant
from app.models.vhint import JoinStayAnswers
from app.models.user import User
from app.schemas.assessment_conversation import (
    AssessmentConsentIn,
    ConsentStateOut,
    ConsentTermsOut,
    ConversationMessageIn,
    ConversationOut,
    DraftIn,
    HistoryEntryOut,
    InvitationResolveOut,
    JoinStayAnswerIn,
    TurnOut,
)
from app.schemas.assessments import QuestionOut
from app.services import (
    assessment_consent,
    assessment_invite,
    candidate_identity,
    cost_telemetry,
    job_posting,
    voice_stream,
)
from app.services.assessment_conversation import turns
from app.services.assessment_formats import types as question_types
from app.services.assessment_paper.delivery import require_open_job
# PROCTORING IS MANDATORY (proctoring-spec-doc.md, principle P4). The gate is
# this module's only import-time dependency on the proctoring package, so the
# scoring isolation the package promises stays visible in the import graph.
from app.services.proctoring import gate as proctoring_gate
from app.services.rate_limit import rate_limit
from app.services.vhint import join_stay
from app.services.skills import READY_FOR_CANDIDATES

logger = logging.getLogger(__name__)

router = APIRouter()

STATUS_PAUSED = "paused"

NOT_INVITED_DETAIL = (
    "This assessment is not open to you yet. The hiring team invites "
    "candidates individually, and you will be emailed if they invite you."
)
PAPER_DETAIL = "Open this assessment from its own page to begin or continue it."
RETIRED_MODE_DETAIL = (
    "This assessment was begun as a video interview, which is no longer "
    "offered, so it cannot continue here. Please contact the hiring team."
)


# ── The assessment invitation link (2026-08-11) ──────────────────────────────
#
# The email carries a signed token rather than a raw application id, and it
# lands on a PUBLIC page whose only job is to route. This endpoint is what that
# page asks. It is deliberately the one place that knows the order the checks
# run in, because the order is the whole design:
#
#   token validity -> is the application still real -> is anyone signed in ->
#   is it the RIGHT person -> is the posting window still open -> has this
#   already been submitted -> has the recruiter actually invited them
#
# Signature before world, identity before state. Checking "already submitted"
# before "wrong account" would tell a stranger holding the link whether a
# particular candidate had finished their assessment.

_INVITE_STATE_MESSAGES = {
    "expired": (
        "This assessment link has expired. Ask the hiring team to send a new "
        "invitation and it will work straight away."
    ),
    "invalid": (
        "This assessment link could not be read. It may have been broken by "
        "your email client, so try copying the whole address from the message."
    ),
    "window_closed": (
        "This job posting has closed, so the assessment is no longer open. "
        "Nothing you have already sent is lost."
    ),
    "not_invited": NOT_INVITED_DETAIL,
    "needs_auth": (
        "Sign in to your candidate account to open this assessment."
    ),
    "ready": "Your assessment is ready.",
    "in_progress": (
        "You have already started this assessment. Your saved answers are "
        "still there and you will pick up where you left off."
    ),
    "completed": (
        "You have already submitted this assessment. There is nothing more to "
        "answer."
    ),
    "gone": (
        "That application is no longer available. If you believe this is a "
        "mistake, reply to the invitation email and the hiring team can check."
    ),
}


def _invite_out(
    state: str,
    *,
    redirect_to: str | None = None,
    message: str | None = None,
    **extra: Any,
) -> InvitationResolveOut:
    return InvitationResolveOut(
        state=state,
        redirect_to=redirect_to,
        message=message or _INVITE_STATE_MESSAGES.get(state, "This link could not be opened."),
        **extra,
    )


# Abuse control, not authorization (services/rate_limit). This endpoint is
# unauthenticated and does real database work per call. 30/min is far above
# anyone clicking a link from an email, and well below what probing for valid
# tokens would need -- which is the only other reason to call it in volume.
@router.get("/invitations/{token}", response_model=InvitationResolveOut,
    dependencies=[Depends(rate_limit("assessment_invitation", limit=30, window=60))],
)
async def resolve_invitation(
    token: str,
    user: CurrentUser | None = Depends(get_optional_candidate),
    session: AsyncSession = Depends(get_public_db, scope="function"),
) -> InvitationResolveOut:
    """Resolve an emailed assessment link into exactly one next step.

    Answers 200 for every outcome, including the refusals. That is deliberate:
    the caller is a landing page that must render a specific explanation for
    each state, and a 401/404/410 would collapse five different situations into
    "something went wrong". The refusal is in the `state` field, and no state
    carries a `redirect_to` it has not earned.
    """
    try:
        payload = assessment_invite.verify(token)
    except assessment_invite.InviteTokenError as exc:
        return _invite_out(exc.reason)

    link_id = uuid.UUID(str(payload["link_id"]))
    invited_email = str(payload.get("email") or "")

    link = await session.get(JobCandidateLink, link_id)
    if link is None:
        return _invite_out("gone")
    job = await session.get(Job, link.job_id)
    if job is None:
        return _invite_out("gone")
    tenant = await session.get(Tenant, link.tenant_id)
    context = {
        "job_title": job.title,
        "company_name": tenant.name if tenant else None,
    }

    # Signed out. The page sends them to /login carrying this same URL as
    # `next`, so the candidate comes back HERE after signing in.
    if user is None:
        return _invite_out(
            "needs_auth",
            invited_email_masked=assessment_invite.mask_email(invited_email),
            **context,
        )

    account = await session.get(User, user.user_id)
    signed_in_email = account.email if account else None
    if not assessment_invite.emails_match(invited_email, signed_in_email):
        # Never silently attach the assessment to whoever happens to be signed
        # in. Both addresses are reported (one masked) because "wrong account"
        # with no way to tell which account is right is an unactionable error.
        return _invite_out(
            "wrong_account",
            invited_email_masked=assessment_invite.mask_email(invited_email),
            signed_in_email=signed_in_email,
            message=(
                "This invitation was sent to a different email address. Sign "
                "out and sign back in with the account it was sent to."
            ),
            **context,
        )

    conversation = (
        await session.execute(
            select(AssessmentConversation).where(
                AssessmentConversation.job_candidate_link_id == link.id
            )
        )
    ).scalars().first()

    # Already submitted wins over the window: a candidate who finished on the
    # last day should be shown their submission, not told the job has closed.
    if conversation is not None and (
        conversation.completed_at is not None or conversation.submit_reason is not None
    ):
        return _invite_out(
            "completed",
            redirect_to=f"/portal/applications?application={link.id}",
            **context,
        )

    if not job_posting.can_edit_application(
        applied_at=link.created_at,
        posting_start=job.posting_start_date,
        posting_end_date=job.posting_end_date,
        grace_period_end_date=job.grace_period_end_date,
    ):
        return _invite_out("window_closed", **context)

    if conversation is None or conversation.invitation_sent_at is None:
        return _invite_out("not_invited", **context)
    started = conversation.started_at is not None
    if not started and (job.closed_at or job.archived_at):
        return _invite_out("window_closed", **context)

    # REMOVED 2026-09-24: the six-month classification that explained a
    # returning candidate's earlier report. Nothing is portable between jobs, so
    # it only ever supplied a sentence, and its `except Exception` swallowed
    # every failure. `tests/test_retake_removed.py` keeps it gone.
    return _invite_out(
        "in_progress" if started else "ready",
        redirect_to=f"/portal/assessments/{link.id}",
        **context,
    )


# ── The unified candidate conversation ───────────────────────────────────────


async def _candidate_link(
    session: AsyncSession, user: CurrentUser, link_id: uuid.UUID
) -> tuple[JobCandidateLink, Job]:
    """The signed-in candidate's own application, on a job that is ready.

    The candidate is resolved by `candidate_identity`, the one resolver
    (`candidates.user_id`, never an email match at request time).
    """
    candidate_id = await candidate_identity.resolve_candidate_id(session, user.user_id)
    link = await session.get(JobCandidateLink, link_id)
    if candidate_id is None or link is None or link.candidate_id != candidate_id:
        raise HTTPException(status_code=404, detail="Application not found")
    job = await session.get(Job, link.job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")
    # The review gate: no candidate enters the conversation until the
    # recruiter has saved the skills.
    if job.assessment_status != READY_FOR_CANDIDATES:
        raise HTTPException(
            status_code=409,
            detail=(
                "This assessment is not open yet. The hiring team is still "
                "confirming how this role will be evaluated, and you will be "
                "emailed as soon as it is ready."
            ),
        )
    return link, job


def _question_out(row: CandidateQuestion) -> QuestionOut:
    """The prompt on screen as the candidate may see it: the format and the
    CANDIDATE VIEW of the payload. The answer key never crosses here;
    `candidate_view` is an allowlist per type."""
    return QuestionOut(
        id=row.id,
        question_type=row.question_type,
        payload=question_types.candidate_view(row.id, row.question_type, row.payload_json),
        time_allocation_seconds=row.time_allocation_seconds,
    )


async def _locked_conversation(
    session: AsyncSession, conversation_id: uuid.UUID
) -> AssessmentConversation:
    """The conversation, row-locked for this request.

    Every route that changes the turn takes the lock, so two requests naming
    the same turn (a double click, a retry racing the original) run one after
    the other and the second finds the turn already moved on.
    """
    conversation = (
        await session.execute(
            select(AssessmentConversation)
            .where(AssessmentConversation.id == conversation_id)
            .with_for_update()
        )
    ).scalars().first()
    if conversation is None:
        raise HTTPException(status_code=404, detail="Conversation not found")
    return conversation


async def _invited_conversation(
    session: AsyncSession, link: JobCandidateLink, *, lock: bool
) -> AssessmentConversation:
    """The conversation behind `link`, which IS the invitation, or a 403."""
    query = select(AssessmentConversation).where(
        AssessmentConversation.job_candidate_link_id == link.id
    )
    if lock:
        query = query.with_for_update()
    conversation = (await session.execute(query)).scalars().first()
    if conversation is None or conversation.invitation_sent_at is None:
        raise HTTPException(status_code=403, detail=NOT_INVITED_DETAIL)
    return conversation


async def _candidate_conversation(
    session: AsyncSession, user: CurrentUser, link_id: uuid.UUID
) -> tuple[JobCandidateLink, Job, AssessmentConversation]:
    """The invited conversation behind a candidate's link, or the refusal the
    start gives: the conversation row IS the invitation."""
    link, job = await _candidate_link(session, user, link_id)
    conversation = await _invited_conversation(session, link, lock=False)
    require_open_job(job, conversation)
    return link, job, conversation


def _refuse_retired_mode(conversation: AssessmentConversation) -> None:
    """A paper is answered on its own routes. A session BEGUN in the retired
    video interview mode cannot continue as a conversation: its records
    belong to the other mode. Migration 0123 moved every unstarted one; a
    started one can only be a row from before it."""
    if conversation.mode == MODE_PAPER:
        raise HTTPException(status_code=409, detail=PAPER_DETAIL)
    if conversation.mode != MODE_CONVERSATIONAL:
        raise HTTPException(status_code=409, detail=RETIRED_MODE_DETAIL)


async def _view(
    ctx: turns.TurnContext, *, answer_message_id: uuid.UUID | None = None
) -> ConversationOut:
    """The conversation as the candidate sees it NOW: the prompt on screen,
    its clock, and every past exchange read-only."""
    session = ctx.session
    conversation = ctx.conversation
    prompts = ctx.prompts
    now = datetime.now(timezone.utc)
    finished = turns.is_finished(conversation, prompts)
    clock = (
        await turns.turn_clock(session, conversation, now=now)
        if turns.has_open_turn(conversation, prompts)
        else None
    )
    if conversation.status in ("completed", "terminated"):
        view_status = conversation.status
    elif clock is not None and clock.paused:
        view_status = STATUS_PAUSED
    else:
        view_status = "active"
    index = conversation.next_question_index
    total = len(prompts)
    open_turn = clock is not None and conversation.status == "active"
    return ConversationOut(
        conversation_id=conversation.id,
        status=view_status,
        prompt=None if finished else turns.current_prompt_text(conversation, prompts),
        progress_label=(
            f"Question {index + 1} of {total}" if index < total else "Conversation complete"
        ),
        answered_questions=index,
        total_questions=total,
        is_reask=conversation.pending_kind == "reask",
        answer_message_id=answer_message_id,
        question=(
            _question_out(prompts[index].row)
            if not finished and conversation.pending_prompt is None and index < total
            else None
        ),
        turn_seq=conversation.turn_seq if open_turn else 0,
        turn=(
            TurnOut(
                kind=turns.turn_kind(conversation),
                allocation_seconds=clock.allocation_seconds,
                deadline_at=clock.deadline_at,
                server_now=now,
                paused=clock.paused,
                pause_reason=clock.pause_reason,
            )
            if open_turn and clock is not None
            else None
        ),
        voice_input_available=bool(
            open_turn and voice_stream.is_available() and turns.is_prose_turn(conversation, prompts)
        ),
        history=[
            HistoryEntryOut(question=question, answer=answer)
            for question, answer in await turns.history(session, conversation.id)
        ],
    )


async def _flush_cost(ctx: turns.TurnContext, tally: Any) -> None:
    """Everything this request spent, onto the application's cost record."""
    await cost_telemetry.flush(
        ctx.session,
        scope=cost_telemetry.AssessmentScope(
            tenant_id=ctx.job.tenant_id, job_id=ctx.job.id, link_id=ctx.link.id
        ),
        tally=tally,
        conversation_turns=ctx.submissions,
        questions_asked=ctx.conversation.next_question_index if ctx.submissions else None,
    )


# Abuse control and COST control, not authorization (services/rate_limit).
# Every turn invokes a model, so these are the most expensive candidate
# surfaces in the product; the ceilings sit well above a real assessment and
# well below a flood, per candidate.
@router.post(
    "/conversations/links/{link_id}/start",
    response_model=ConversationOut,
    dependencies=[Depends(rate_limit("assessment_start", limit=10, window=60))],
)
async def start_conversation(
    link_id: uuid.UUID,
    user: CurrentUser = Depends(get_current_candidate),
    session: AsyncSession = Depends(get_candidate_db, scope="function"),
) -> ConversationOut:
    """Come back to a conversation already STARTED. A new assessment is a paper
    (`api/assessment_paper.py`).

    In order: the invitation (the row IS the invitation), proctoring, the mode,
    consent. A turn that expired while the candidate was away is submitted by
    the server. A reload returns the SAME turn and the SAME clock.
    """
    tally = cost_telemetry.begin()
    link, job = await _candidate_link(session, user, link_id)
    conversation = await _invited_conversation(session, link, lock=True)
    if conversation.started_at is None or conversation.mode == MODE_PAPER:
        raise HTTPException(status_code=409, detail=PAPER_DETAIL)
    now = datetime.now(timezone.utc)
    proctoring_session = await proctoring_gate.require_active(session, conversation)
    _refuse_retired_mode(conversation)
    await assessment_consent.require_consent(session, conversation)

    rows = await turns.conversation_prompts(session, job, link)
    ctx = turns.TurnContext(
        session=session, job=job, link=link, conversation=conversation,
        prompts=turns.as_prompts(rows), proctoring_session=proctoring_session,
    )
    if turns.has_open_turn(conversation, ctx.prompts):
        clock = await turns.turn_clock(session, conversation, now=now)
        if clock is not None and clock.expired:
            await turns.submit_turn(
                ctx, await turns.expiry_submission(ctx, clock), clock=clock,
                server_timeout=True,
            )
    elif conversation.turn_seq == 0 and not turns.is_finished(conversation, ctx.prompts):
        if conversation.pending_prompt is None:
            await turns.write_next_question(ctx)
        await turns.open_turn(session, conversation, ctx.prompts)
    await _flush_cost(ctx, tally)
    return await _view(ctx)


@router.post(
    "/conversations/{conversation_id}/respond",
    response_model=ConversationOut,
    dependencies=[Depends(rate_limit("assessment_turn", limit=40, window=60))],
)
async def respond(
    conversation_id: uuid.UUID,
    body: ConversationMessageIn,
    user: CurrentUser = Depends(get_current_candidate),
    session: AsyncSession = Depends(get_candidate_db, scope="function"),
) -> ConversationOut:
    """Answer the turn on screen, and only that turn.

    A body naming any other turn is a 409 with nothing written. An answer
    arriving after the deadline plus the grace is IGNORED: the server submits
    what it holds for the turn (a transcribed spoken answer, else the draft
    saved in time, else nothing, which is an evidence gap).
    """
    tally = cost_telemetry.begin()
    conversation = await _locked_conversation(session, conversation_id)
    link, job = await _candidate_link(session, user, conversation.job_candidate_link_id)
    if conversation.status == "terminated":
        raise HTTPException(status_code=409, detail=proctoring_gate.SESSION_ENDED_DETAIL)
    _refuse_retired_mode(conversation)
    # Proctoring's one answer to "may this be answered now".
    proctoring_session = await proctoring_gate.require_answerable(session, conversation)
    prompts = turns.as_prompts(await turns.conversation_prompts(session, job, link))
    if turns.is_finished(conversation, prompts):
        raise HTTPException(status_code=409, detail=turns.COMPLETE_DETAIL)
    turns.require_turn(conversation, body.turn_seq)
    now = datetime.now(timezone.utc)
    clock = await turns.turn_clock(session, conversation, now=now)
    if clock is None:
        raise HTTPException(status_code=409, detail=turns.NO_OPEN_TURN_DETAIL)
    ctx = turns.TurnContext(
        session=session, job=job, link=link, conversation=conversation,
        prompts=prompts, proctoring_session=proctoring_session,
    )
    if clock.expired:
        submission = await turns.expiry_submission(ctx, clock)
    else:
        submission = turns.Submission(
            turn_seq=body.turn_seq,
            answer=body.answer,
            answer_payload=body.answer_payload,
            voice_answer_id=body.voice_answer_id,
            timed_out=body.timed_out,
            behaviour=body.behaviour,
        )
    message = await turns.submit_turn(ctx, submission, clock=clock, server_timeout=clock.expired)
    await _flush_cost(ctx, tally)
    return await _view(ctx, answer_message_id=message.id)


# REMOVED 2026-09-24: the route that rewrote the latest answer. Past answers
# are viewable and never editable (Appendix B section 3); `history` on every
# response is the read-only view.


@router.put(
    "/conversations/{conversation_id}/draft",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(rate_limit("assessment_draft", limit=20, window=60))],
)
async def save_draft(
    conversation_id: uuid.UUID,
    body: DraftIn,
    user: CurrentUser = Depends(get_current_candidate),
    session: AsyncSession = Depends(get_candidate_db, scope="function"),
) -> Response:
    """Keep the candidate's unsent answer for the turn on screen.

    Only for the current turn and only while it is still open: a draft saved
    after the deadline plus the grace is refused, so the one the server
    submits at expiry is one the candidate wrote in time.
    """
    conversation = await _locked_conversation(session, conversation_id)
    link, job = await _candidate_link(session, user, conversation.job_candidate_link_id)
    if conversation.status != "active":
        raise HTTPException(status_code=409, detail=turns.COMPLETE_DETAIL)
    await proctoring_gate.require_answerable(session, conversation)
    prompts = turns.as_prompts(await turns.conversation_prompts(session, job, link))
    if turns.is_finished(conversation, prompts):
        raise HTTPException(status_code=409, detail=turns.COMPLETE_DETAIL)
    turns.require_turn(conversation, body.turn_seq)
    now = datetime.now(timezone.utc)
    clock = await turns.turn_clock(session, conversation, now=now)
    if clock is None:
        raise HTTPException(status_code=409, detail=turns.NO_OPEN_TURN_DETAIL)
    if clock.expired:
        raise HTTPException(status_code=409, detail=turns.TURN_EXPIRED_DETAIL)
    conversation.draft_answer_json = {
        "answer": body.answer,
        "answer_payload": body.answer_payload,
    }
    conversation.draft_turn_seq = body.turn_seq
    conversation.draft_saved_at = now
    await session.flush()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ── Consent: one text, one mode ──────────────────────────────────────────────
#
# REMOVED 2026-09-24 with the video interview mode (Appendix B section 1):
# `GET/POST /conversations/links/{id}/mode`, `_mode_frozen` and `_mode_state`.
# There is one assessment mode and one consent text.


def _consent_state(
    consent: AssessmentConsent | None, conversation: AssessmentConversation
) -> ConsentStateOut:
    from app.services import report_access  # noqa: PLC0415

    terms = assessment_consent.shown_terms(conversation, consent)
    choice = consent.report_download if consent is not None else None
    return ConsentStateOut(
        # Before the start an earlier wording is asked again (W-96).
        consented=consent is not None and (
            conversation.started_at is not None or assessment_consent.covers_sharing(consent)
        ),
        report_download=report_access.CONSENT_WORDS.get(choice or ""),
        consent=ConsentTermsOut(
            text=terms.text,
            statements=list(terms.statements),
            consent_version=terms.consent_version,
            privacy_policy_version=terms.privacy_policy_version,
            terms_version=terms.terms_version,
        ),
    )


@router.get("/conversations/links/{link_id}/consent", response_model=ConsentStateOut)
async def get_assessment_consent(
    link_id: uuid.UUID,
    user: CurrentUser = Depends(get_current_candidate),
    session: AsyncSession = Depends(get_candidate_db, scope="function"),
) -> ConsentStateOut:
    """The consent terms exactly as the server will stamp them (after the
    start, as it stamped them), and whether this session has accepted them (spec 3.2: the wording is configuration, so
    the client renders what it is given and holds no copy of its own)."""
    _link, _job, conversation = await _candidate_conversation(session, user, link_id)
    consent = await assessment_consent.find_consent(session, conversation.id)
    return _consent_state(consent, conversation)


@router.post("/conversations/links/{link_id}/consent", response_model=ConsentStateOut)
async def accept_assessment_consent(
    link_id: uuid.UUID,
    body: AssessmentConsentIn,
    user: CurrentUser = Depends(get_current_candidate),
    session: AsyncSession = Depends(get_candidate_db, scope="function"),
) -> ConsentStateOut:
    """Record the candidate's acceptance (3.4). Only acceptance is recorded;
    a decline stores nothing. Idempotent per session. One tick, which the
    server requires."""
    link, _job, conversation = await _candidate_conversation(session, user, link_id)
    consent = await assessment_consent.record_consent(
        session,
        conversation,
        candidate_id=link.candidate_id,
        agreed=body.agreed,
    )
    return _consent_state(consent, conversation)


# ── Join and Stay: the candidate's questions (spec section 18.4, V-56) ───────
#
# A step after consent and before the timed questions: untimed, unproctored,
# never graded by Miti, every question skippable. The employer's inputs (the
# horizon, the needed-by date, the role offer) never cross these routes.


async def _join_stay_row(
    session: AsyncSession, link: JobCandidateLink, *, lock: bool = False
) -> JoinStayAnswers | None:
    query = select(JoinStayAnswers).where(JoinStayAnswers.job_candidate_link_id == link.id)
    if lock:
        query = query.with_for_update()
    return (await session.execute(query)).scalars().first()


def _join_stay_state(
    row: JoinStayAnswers | None, conversation: AssessmentConversation
) -> dict[str, Any]:
    finished = row is not None and row.finished_at is not None
    return {
        "intro": join_stay.INTRO,
        "questions": join_stay.questions(),
        "answers": dict(row.answers_json or {}) if row is not None else {},
        "finished": finished,
        # Never a hard gate: once the clock runs the candidate is never
        # interrupted (build decision 1).
        "due": not finished and conversation.started_at is None,
    }


def _refuse_when_complete(conversation: AssessmentConversation) -> None:
    if conversation.completed_at is not None or conversation.status in ("completed", "terminated"):
        raise HTTPException(
            status_code=409, detail="The assessment is complete. These answers can no longer change."
        )


async def _join_stay_row_for_write(
    session: AsyncSession, link: JobCandidateLink
) -> JoinStayAnswers:
    row = await _join_stay_row(session, link, lock=True)
    if row is None:
        row = JoinStayAnswers(
            tenant_id=link.tenant_id, job_id=link.job_id, job_candidate_link_id=link.id,
            answers_json={},
        )
        session.add(row)
    return row


@router.get("/conversations/links/{link_id}/join-stay")
async def get_join_stay(
    link_id: uuid.UUID,
    user: CurrentUser = Depends(get_current_candidate),
    session: AsyncSession = Depends(get_candidate_db, scope="function"),
) -> dict[str, Any]:
    """The questions, the candidate's own answers so far, and whether the step
    is due."""
    link, _job, conversation = await _candidate_conversation(session, user, link_id)
    return _join_stay_state(await _join_stay_row(session, link), conversation)


@router.put("/conversations/links/{link_id}/join-stay")
async def save_join_stay_answer(
    link_id: uuid.UUID,
    body: JoinStayAnswerIn,
    user: CurrentUser = Depends(get_current_candidate),
    session: AsyncSession = Depends(get_candidate_db, scope="function"),
) -> dict[str, Any]:
    """Save one answer, or a skip. Free text is stored with any sentence on a
    protected topic removed (V-57)."""
    link, _job, conversation = await _candidate_conversation(session, user, link_id)
    _refuse_when_complete(conversation)
    try:
        cleaned = join_stay.clean_answer(body.key, body.answer)
    except join_stay.JoinStayRefused as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None
    row = await _join_stay_row_for_write(session, link)
    row.answers_json = {**(row.answers_json or {}), body.key: cleaned}
    row.updated_at = datetime.now(timezone.utc)
    await session.flush()
    return _join_stay_state(row, conversation)


@router.post("/conversations/links/{link_id}/join-stay/finish")
async def finish_join_stay(
    link_id: uuid.UUID,
    user: CurrentUser = Depends(get_current_candidate),
    session: AsyncSession = Depends(get_candidate_db, scope="function"),
) -> dict[str, Any]:
    """Close the step. Unanswered questions stay unanswered, never guessed."""
    link, _job, conversation = await _candidate_conversation(session, user, link_id)
    row = await _join_stay_row_for_write(session, link)
    if row.finished_at is None:
        row.finished_at = datetime.now(timezone.utc)
        row.updated_at = row.finished_at
    await session.flush()
    return _join_stay_state(row, conversation)

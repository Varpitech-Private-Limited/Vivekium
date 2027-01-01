"""The candidate's side of the interview: the invitation link, consent,
readiness, the turns and the draft (design section 5).

The routes resolve who is asking (their own application, or a 404) and take
the row lock on the conversation; the engine in
`services/assessment_conversation/turns.py` decides everything else. Every
interview route answers with the same `InterviewOut`. The streaming voice
routes are `api/assessment_voice.py`. Work about a committed row is dispatched
AFTER the commit.
"""
import logging
import uuid
from datetime import datetime, timezone
from typing import Any, Awaitable, TypeVar

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel, ConfigDict, Field
from fastapi.responses import JSONResponse, StreamingResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import (
    CurrentUser,
    candidate_transaction,
    get_candidate_db,
    get_current_candidate,
    get_optional_candidate,
    get_public_db,
)
from app.core.db import tenant_attribution
from app.models.assessment import AssessmentConversation
from app.models.candidate import JobCandidateLink
from app.models.dual_mode import AssessmentConsent
from app.models.job import Job
from app.models.tenant import Tenant
from app.models.vhint import JobVHintSettings, JoinStayAnswers
from app.models.user import User
from app.schemas.assessment_conversation import (
    AssessmentConsentIn,
    ConsentStateOut,
    ConsentTermsOut,
    DraftIn,
    InterviewAnswerIn,
    InterviewOut,
    InvitationResolveOut,
    JoinStayAnswerIn,
    ReadinessOut,
    ReadyIn,
)
from app.services import (
    assessment_consent,
    assessment_invitations,
    assessment_invite,
    browser_policy,
    candidate_identity,
    cost_telemetry,
    job_posting,
)
from app.services.assessment_conversation import restart, resume_code, turns, voice_audio
from app.services.rate_limit import rate_limit
from app.services.vhint import join_stay
from app.services.skills import READY_FOR_CANDIDATES

logger = logging.getLogger(__name__)

router = APIRouter()
T = TypeVar("T")

NOT_INVITED_DETAIL = (
    "This assessment is not open to you yet. The hiring team invites "
    "candidates individually, and you will be emailed if they invite you."
)
UNSUPPORTED_BROWSER_DETAIL = {
    "code": "unsupported_browser",
    "message": (
        "This interview works on a desktop or laptop computer in Google Chrome or "
        "Microsoft Edge. Please open your invitation there."
    ),
}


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
    "replaced": (
        "If you are expecting an assessment, "
        "please open the latest email from the hiring team."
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
    # The team corrected the address after this link was sent: it opens nothing
    # and names nobody, whoever is signed in.
    if await assessment_invitations.address_replaced(session, link, invited_email):
        return _invite_out("replaced")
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
            # For the sign-in and sign-up forms to fill in, in a body and never
            # in a URL. It tells the holder nothing new: a JWT's payload is
            # readable, and the address is the one the link was mailed to.
            invited_email=invited_email,
            **context,
        )

    account = await session.get(User, user.user_id)
    signed_in_email = account.email if account else None
    if account is None or not assessment_invite.emails_match(invited_email, signed_in_email):
        # Never silently attach the assessment to whoever happens to be signed
        # in. Both addresses are reported (one masked) because "wrong account"
        # with no way to tell which account is right is an unactionable error.
        return _invite_out(
            "wrong_account",
            invited_email_masked=assessment_invite.mask_email(invited_email),
            signed_in_email=signed_in_email,
            message=(
                "This invitation was sent to a different email address. Sign "
                "out, then sign in with that address. If your Vivekium account "
                "uses another email, ask the hiring team to change the email on "
                "the invitation to the one you sign in with."
            ),
            **context,
        )

    # The holder of the signed link, signed in with the address it was mailed
    # to, owns this application even when the account has another record (a
    # password account Firebase has not verified links to nothing by email).
    # From here on `link` is the application this person has on the job.
    opened = await candidate_identity.claim_invited_link(session, account, link)
    if opened is None:
        return _invite_out("gone", **context)
    link = opened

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


# ── The interview ────────────────────────────────────────────────────────────


async def _candidate_link(
    session: AsyncSession, user: CurrentUser, link_id: uuid.UUID
) -> tuple[JobCandidateLink, Job]:
    """The signed-in candidate's own application, on a job that is ready.

    The candidate is resolved by `candidate_identity`, the one resolver
    (`candidates.user_id`, never an email match at request time). Anybody
    else's application, in any tenant, is a 404.
    """
    candidate_id = await candidate_identity.resolve_candidate_id(session, user.user_id)
    link = await session.get(JobCandidateLink, link_id)
    if candidate_id is None or link is None or link.candidate_id != candidate_id:
        raise HTTPException(status_code=404, detail="Application not found")
    job = await session.get(Job, link.job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")
    # The review gate: no candidate enters until the recruiter saved the skills.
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
    session: AsyncSession, user: CurrentUser, link_id: uuid.UUID, request: Request | None = None
) -> tuple[JobCandidateLink, Job, AssessmentConversation]:
    """The invited conversation behind a candidate's link, locked. Consent
    comes first in the flow, so an assessment of an older format is reset
    here before anything is recorded against it (`restart`). With `request`,
    an unsupported browser is refused first."""
    link, job = await _candidate_link(session, user, link_id)
    conversation = await _invited_conversation(session, link, lock=True)
    if request is not None:
        _require_supported_browser(request)
    await restart.reset_if_older(session, conversation, link, now=datetime.now(timezone.utc))
    turns.require_open_job(job, conversation)
    return link, job, conversation


async def _interview_by_link(
    session: AsyncSession, user: CurrentUser, link_id: uuid.UUID, request: Request | None = None
) -> turns.Interview:
    link, job = await _candidate_link(session, user, link_id)
    conversation = await _invited_conversation(session, link, lock=True)
    if request is not None:
        _require_supported_browser(request)
    return await turns.open_interview(session, job=job, link=link, conversation=conversation)


async def _interview_by_id(
    session: AsyncSession, user: CurrentUser, conversation_id: uuid.UUID,
    *, now: datetime | None = None,
) -> turns.Interview:
    """The conversation, row-locked, when it is the caller's own; else 404.
    Ownership is part of the locking query, so nobody can hold a lock on a
    conversation that is not theirs. Two requests naming one turn (a double
    click, a retry) run one after the other and the second finds the turn
    moved on."""
    candidate_id = await candidate_identity.resolve_candidate_id(session, user.user_id)
    conversation = None if candidate_id is None else (
        await session.execute(
            select(AssessmentConversation)
            .join(JobCandidateLink, JobCandidateLink.id == AssessmentConversation.job_candidate_link_id)
            .where(AssessmentConversation.id == conversation_id, JobCandidateLink.candidate_id == candidate_id)
            .with_for_update(of=AssessmentConversation)
        )
    ).scalars().first()
    if conversation is None:
        raise HTTPException(status_code=404, detail="Conversation not found")
    link, job = await _candidate_link(session, user, conversation.job_candidate_link_id)
    return await turns.open_interview(session, job=job, link=link, conversation=conversation, now=now)


def _require_supported_browser(request: Request) -> None:
    """Desktop Chrome or Edge only; anything else is refused before anything
    is recorded (`browser_policy`)."""
    headers = request.headers
    if not browser_policy.is_supported_browser(
        headers.get("user-agent"), headers.get("sec-ch-ua"), headers.get("sec-ch-ua-mobile")
    ):
        raise HTTPException(status_code=422, detail=UNSUPPORTED_BROWSER_DETAIL)


async def _committed(call: Awaitable[T]) -> T | JSONResponse:
    """The route's work, with a refusal RETURNED rather than raised, so what
    the request already did commits: an interview closed on open (time up, a
    session ended), a preparation asked for. Every refusal in the engine comes
    before the answer is written."""
    try:
        return await call
    except HTTPException as exc:
        return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})


@router.get(
    "/conversations/links/{link_id}/readiness",
    response_model=ReadinessOut,
    dependencies=[Depends(rate_limit("assessment_readiness", limit=60, window=60))],
)
async def interview_readiness(
    link_id: uuid.UUID,
    user: CurrentUser = Depends(get_current_candidate),
    session: AsyncSession = Depends(get_candidate_db, scope="function"),
) -> ReadinessOut:
    """Whether the interview can start. Asks for the questions when nobody has."""
    iv = await _interview_by_link(session, user, link_id)
    state, message = await turns.readiness(iv)
    return ReadinessOut(state=state, message=message)


# Abuse control and COST control, not authorization (services/rate_limit). A
# waiting interview polls `start` every three seconds, which this allows.
@router.post(
    "/conversations/links/{link_id}/start",
    response_model=InterviewOut,
    dependencies=[Depends(rate_limit("assessment_start", limit=40, window=60))],
)
async def start_interview(
    link_id: uuid.UUID,
    request: Request,
    user: CurrentUser = Depends(get_current_candidate),
    session: AsyncSession = Depends(get_candidate_db, scope="function"),
) -> dict[str, Any] | JSONResponse:
    """Start the interview, or come back to it. A reload returns the same
    prompt, draft and clock; a wait for the next question is polled here
    (every three seconds, inside the limit)."""
    iv = await _interview_by_link(session, user, link_id, request)
    started = await _committed(turns.start(iv))
    if isinstance(started, JSONResponse):
        return started
    state, message = started
    if state not in (turns.IN_PROGRESS, turns.FINISHED):
        # Returned, not raised: a preparation this start asked for commits.
        return JSONResponse(status_code=409, content={"detail": message or turns.PREPARING_DETAIL})
    return await turns.view(iv)


@router.post(
    "/conversations/{conversation_id}/respond",
    response_model=InterviewOut,
    dependencies=[Depends(rate_limit("assessment_turn", limit=40, window=60))],
)
async def respond(
    conversation_id: uuid.UUID,
    body: InterviewAnswerIn,
    request: Request,
    user: CurrentUser = Depends(get_current_candidate),
    session: AsyncSession = Depends(get_candidate_db, scope="function"),
) -> dict[str, Any] | JSONResponse | StreamingResponse:
    """Answer the prompt on screen, and only that one. A stale `turn_seq` is
    a 409 with nothing written; an answer after the deadline and its grace is
    a 409 and is not recorded.

    IN TWO PHASES, so no row lock, transaction or connection is held while
    the classifier reads (REL-D12). Phase one validates the turn under the
    lock and stashes the answer; the lock is released and the classifier runs;
    phase two locks again, re-checks that the same prompt is on screen (else
    409, nothing written) and records it. Phase one also claims the turn
    (`turns.claim_turn`), so of several requests for one turn only one is
    judged and written; the others are a 409 with no model call."""
    tally = cost_telemetry.begin()
    iv = await _interview_by_id(session, user, conversation_id)
    taken = await _committed(turns.take_answer(
        iv, turn_seq=body.turn_seq, answer=body.answer, input_kind=body.input,
    ))
    if isinstance(taken, JSONResponse):
        return taken
    try:
        await session.commit()
        # A candidate route has no tenant_scope: the classifier's spend and
        # trace are the conversation's company's (review M1).
        with tenant_attribution(iv.job.tenant_id):
            judged, degradations = await turns.judge_answer(taken)
        # Phase two: a new transaction that reads the conversation afresh
        # under its lock. What it opens (closing a finished interview, say)
        # commits with a refusal too, and so does what the classifier cost.
        async with candidate_transaction(after=session) as fresh:
            iv = await _interview_by_id(fresh, user, conversation_id, now=taken.now)
            refused = await _committed(turns.apply_answer(
                iv, taken, judged, degradations, behaviour=body.behaviour,
            ))
            await cost_telemetry.flush(
                fresh,
                scope=cost_telemetry.AssessmentScope(
                    tenant_id=iv.job.tenant_id, job_id=iv.job.id, link_id=iv.link.id
                ),
                tally=tally,
                conversation_turns=0 if isinstance(refused, JSONResponse) else 1,
                questions_asked=iv.conversation.next_question_index,
            )
            if isinstance(refused, JSONResponse):
                return refused
            view = await turns.view(iv)
    finally:
        await turns.release_turn(taken)
    if turns.wants_stream(request.headers.get("accept")):
        # The committed view, its newest checked question first in chunks.
        shown = InterviewOut.model_validate(view).model_dump(mode="json")
        return StreamingResponse(turns.stream_view(shown), media_type=turns.STREAM_MEDIA_TYPE)
    return view


@router.put(
    "/conversations/{conversation_id}/draft",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(rate_limit("assessment_draft", limit=30, window=60))],
)
async def save_draft(
    conversation_id: uuid.UUID,
    body: DraftIn,
    user: CurrentUser = Depends(get_current_candidate),
    session: AsyncSession = Depends(get_candidate_db, scope="function"),
) -> Response:
    """Keep the unsent answer for the prompt on screen."""
    iv = await _interview_by_id(session, user, conversation_id)
    refused = await _committed(turns.save_draft(iv, turn_seq=body.turn_seq, answer=body.answer))
    if isinstance(refused, JSONResponse):
        return refused
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/conversations/{conversation_id}/ready",
    response_model=InterviewOut,
    dependencies=[Depends(rate_limit("assessment_ready", limit=30, window=60))],
)
async def ready(
    conversation_id: uuid.UUID,
    body: ReadyIn,
    user: CurrentUser = Depends(get_current_candidate),
    session: AsyncSession = Depends(get_candidate_db, scope="function"),
) -> dict[str, Any] | JSONResponse:
    """The candidate pressed Ready: the question on screen opens and its time
    starts (Final Build Document section 5). A stale `turn_seq` is a 409."""
    iv = await _interview_by_id(session, user, conversation_id)
    refused = await _committed(turns.mark_ready(iv, turn_seq=body.turn_seq))
    if isinstance(refused, JSONResponse):
        return refused
    return await turns.view(iv)


# ── Coming back after a lost connection (section 5, "Lost internet") ─────────


class ResumeCodeIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: str = Field(min_length=6, max_length=6, pattern=r"^[0-9]{6}$")


@router.post(
    "/conversations/{conversation_id}/resume-code",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(rate_limit("assessment_resume_code", limit=5, window=600, fail_closed=True))],
)
async def send_resume_code(
    conversation_id: uuid.UUID,
    user: CurrentUser = Depends(get_current_candidate),
    session: AsyncSession = Depends(get_candidate_db, scope="function"),
) -> Response:
    """Email a new one-time code to the candidate's own address."""
    await _interview_by_id(session, user, conversation_id)
    account = await session.get(User, user.user_id)
    if account is None or not account.email:
        raise HTTPException(status_code=409, detail="This account has no email address to send a code to.")
    await resume_code.send(session, conversation_id=conversation_id, user_id=user.user_id, email=account.email)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/conversations/{conversation_id}/resume-code/verify",
    response_model=InterviewOut,
    dependencies=[Depends(rate_limit("assessment_resume_verify", limit=20, window=600, fail_closed=True))],
)
async def verify_resume_code(
    conversation_id: uuid.UUID,
    body: ResumeCodeIn,
    user: CurrentUser = Depends(get_current_candidate),
    session: AsyncSession = Depends(get_candidate_db, scope="function"),
) -> dict[str, Any] | JSONResponse:
    """A right code lets the interview carry on."""
    iv = await _interview_by_id(session, user, conversation_id)
    refused = await _committed(resume_code.verify(conversation_id=conversation_id, user_id=user.user_id, code=body.code))
    if isinstance(refused, JSONResponse):
        return refused
    return await turns.view(iv)


# ── The review of spoken answers, then the deletion of the voice ─────────────


@router.get(
    "/conversations/{conversation_id}/voice-review",
    dependencies=[Depends(rate_limit("assessment_voice_review", limit=60, window=60))],
)
async def get_voice_review(
    conversation_id: uuid.UUID,
    user: CurrentUser = Depends(get_current_candidate),
    session: AsyncSession = Depends(get_candidate_db, scope="function"),
) -> dict[str, Any]:
    """The candidate's own spoken text, read only, and the deletion record's
    sentence once the voice is deleted."""
    iv = await _interview_by_id(session, user, conversation_id)
    return await voice_audio.review_view(session, iv.conversation, now=iv.now)


@router.post(
    "/conversations/{conversation_id}/voice-review/lines/{line}",
    response_model=None,
    dependencies=[Depends(rate_limit("assessment_voice_recheck", limit=30, window=600))],
)
async def recheck_voice_line(
    conversation_id: uuid.UUID,
    line: int,
    user: CurrentUser = Depends(get_current_candidate),
    session: AsyncSession = Depends(get_candidate_db, scope="function"),
) -> dict[str, Any] | JSONResponse:
    """Mark a line "Heard wrongly": it is changed into text once more."""
    iv = await _interview_by_id(session, user, conversation_id)
    refused = await _committed(voice_audio.request_recheck(session, iv.conversation, line=line, now=iv.now))
    if isinstance(refused, JSONResponse):
        return refused
    return await voice_audio.review_view(session, iv.conversation, now=iv.now)


@router.post(
    "/conversations/{conversation_id}/voice-review/done",
    response_model=None,
    dependencies=[Depends(rate_limit("assessment_voice_done", limit=10, window=600))],
)
async def finish_voice_review(
    conversation_id: uuid.UUID,
    user: CurrentUser = Depends(get_current_candidate),
    session: AsyncSession = Depends(get_candidate_db, scope="function"),
) -> dict[str, Any] | JSONResponse:
    """The candidate has checked the text: the voice is deleted now."""
    iv = await _interview_by_id(session, user, conversation_id)
    refused = await _committed(voice_audio.finish_review(session, iv.conversation, now=iv.now))
    if isinstance(refused, JSONResponse):
        return refused
    return await voice_audio.review_view(session, iv.conversation, now=iv.now)


# ── Consent: one text ────────────────────────────────────────────────────────


def _consent_state(
    consent: AssessmentConsent | None, conversation: AssessmentConversation
) -> ConsentStateOut:
    terms = assessment_consent.shown_terms(conversation, consent)
    return ConsentStateOut(
        # Before the start an earlier version is asked again (W-96, W-106).
        consented=consent is not None and (
            conversation.started_at is not None or assessment_consent.is_current(consent)
        ),
        consent=ConsentTermsOut(
            text=terms.text,
            statements=list(terms.statements),
            checkbox_label=terms.checkbox_label,
            voice_checkbox_label=terms.voice_checkbox_label,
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
    start, as it stamped them), and whether they are accepted. The wording is
    configuration, so the client renders what it is given."""
    _link, _job, conversation = await _candidate_conversation(session, user, link_id)
    consent = await assessment_consent.find_consent(session, conversation.id)
    return _consent_state(consent, conversation)


@router.post("/conversations/links/{link_id}/consent", response_model=ConsentStateOut)
async def accept_assessment_consent(
    link_id: uuid.UUID,
    body: AssessmentConsentIn,
    request: Request,
    user: CurrentUser = Depends(get_current_candidate),
    session: AsyncSession = Depends(get_candidate_db, scope="function"),
) -> ConsentStateOut:
    """Record the candidate's acceptance. Only acceptance is recorded; a
    decline stores nothing. Idempotent. The server requires the tick, and a
    phone or a browser other than desktop Chrome or Edge is refused first."""
    link, _job, conversation = await _candidate_conversation(session, user, link_id, request)
    consent = await assessment_consent.record_consent(
        session,
        conversation,
        candidate_id=link.candidate_id,
        agreed=body.agreed,
        voice_agreed=body.voice_agreed,
    )
    return _consent_state(consent, conversation)


# ── Join and Stay: the candidate's questions (build document section 6) ──────
#
# Never graded by Miti, every question skippable. The only employer input that
# crosses these routes is the number of years in "stay for 3 years"; the
# needed-by date and the role offer never do. The coverage engine schedules
# the same questions (`join_stay.questions`) and stores answers through
# `join_stay.clean_answer`, as these routes do.


async def _join_stay_row(
    session: AsyncSession, link: JobCandidateLink, *, lock: bool = False
) -> JoinStayAnswers | None:
    query = select(JoinStayAnswers).where(JoinStayAnswers.job_candidate_link_id == link.id)
    if lock:
        query = query.with_for_update()
    return (await session.execute(query)).scalars().first()


async def _horizon(session: AsyncSession, link: JobCandidateLink) -> int | None:
    """The employer's expected years, for "What must be true for you to stay
    for 3 years?". Only the number crosses; no other employer input does."""
    inputs = (
        await session.execute(
            select(JobVHintSettings.join_stay_json).where(JobVHintSettings.job_id == link.job_id)
        )
    ).scalar()
    return (inputs or {}).get("stay_horizon_years")


def _join_stay_state(
    row: JoinStayAnswers | None, conversation: AssessmentConversation, horizon: int | None
) -> dict[str, Any]:
    finished = row is not None and row.finished_at is not None
    return {
        "intro": join_stay.INTRO,
        "questions": join_stay.questions(horizon),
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
    return _join_stay_state(
        await _join_stay_row(session, link), conversation, await _horizon(session, link)
    )


@router.put("/conversations/links/{link_id}/join-stay")
async def save_join_stay_answer(
    link_id: uuid.UUID,
    body: JoinStayAnswerIn,
    user: CurrentUser = Depends(get_current_candidate),
    session: AsyncSession = Depends(get_candidate_db, scope="function"),
) -> dict[str, Any]:
    """Save one answer, or a skip. The explanation is stored with any sentence
    on a protected topic and any name removed (section 6)."""
    link, _job, conversation = await _candidate_conversation(session, user, link_id)
    _refuse_when_complete(conversation)
    try:
        cleaned = join_stay.clean_answer(
            body.key, body.answer.model_dump(exclude_none=True) if body.answer else None
        )
    except join_stay.JoinStayRefused as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None
    row = await _join_stay_row_for_write(session, link)
    row.answers_json = {**(row.answers_json or {}), body.key: cleaned}
    row.updated_at = datetime.now(timezone.utc)
    await session.flush()
    return _join_stay_state(row, conversation, await _horizon(session, link))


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
    return _join_stay_state(row, conversation, await _horizon(session, link))

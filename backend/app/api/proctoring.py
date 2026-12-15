"""Proctoring routes (proctoring-spec-doc.md sections 5, 8 and 9).

Candidate routes: the session, its events, its heartbeat and the
acknowledgement of a warning. Each one proves the caller is the candidate the
application belongs to before it reads a row: the signed-in person is resolved
to their candidate record by `services/candidate_identity`, the one resolver,
and the application must be theirs. Two staff routes: the recruiter's continue
or stop on an exam held after the third attempt (P-33, `decide_profile`), and
the report, served to a recruiter who may view the review screen; both answers 404 for a link outside the
tenant rather than 403, because a cross-tenant read must not confirm the row
exists, and answers 410 once the job's assessment records are withheld by its
closure (`job_assessment_retention.require_readable`), exactly as the V-HINT
Analysis, the transcript and the recording do.

WHAT THIS MODULE DOES NOT DO. It decides nothing. Every rule (which path an
event takes, whether a warning is issued, whether the session ends) lives in
`services/proctoring/ingestion.py`; every threshold in `config.py`. A route
here loads rows, checks ownership, hands off and maps three exceptions to
status codes: an ended session is 409, an over-limit browser is 429, an
unreachable state store is 503. The last one is deliberate: a proctoring decision
that could not be made must never read as "nothing happened".
"""
from __future__ import annotations

import logging
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import (
    CurrentUser,
    get_candidate_db,
    get_current_candidate,
    get_tenant_db,
    require_capability,
)
from app.models.assessment import AssessmentConversation
from app.models.assessment_pause import AssessmentPause
from app.models.candidate import Candidate, JobCandidateLink
from app.models.job import Job
from app.models.proctoring import OUTCOME_ACTIVE, ProctoringEvent, ProctoringSession
from app.schemas.proctoring import (
    DecisionIn,
    DecisionOut,
    EventBatchIn,
    HeldAssessmentOut,
    HeartbeatIn,
    HeartbeatOut,
    IngestOut,
    ProctoringConfigOut,
    ProctoringReportOut,
    SessionCreateIn,
    SessionOut,
    WarningAckOut,
)
from app.services import candidate_identity, job_assessment_retention
from app.services.assessment_conversation import pauses as assessment_pauses
from app.services.audit import audit
from app.services import capabilities as caps
from app.services import department_access
from app.services.assessment_conversation import turns as assessment_turns
from app.services.proctoring import catalog
from app.services.proctoring import gate as proctoring_gate
from app.services.proctoring import hold as proctoring_hold
from app.services.proctoring import ingestion, phrasing
from app.services.proctoring import report as proctoring_report
from app.services.proctoring import state as proctoring_state
from app.services.proctoring.config import client_config, get_config

logger = logging.getLogger(__name__)

router = APIRouter()

#: The chunk types the browser's MediaRecorder produces and the analysis
#: service decodes in memory.

STATE_UNAVAILABLE_DETAIL = (
    "Monitoring could not be recorded just now. Your answers are safe; the "
    "page will retry."
)


def _now() -> datetime:
    return datetime.now(timezone.utc)


async def _candidate_link(
    session: AsyncSession, user: CurrentUser, link_id: uuid.UUID
) -> tuple[JobCandidateLink, Job]:
    """The application, only if it belongs to the signed-in candidate."""
    candidate_id = await candidate_identity.resolve_candidate_id(session, user.user_id)
    link = await session.get(JobCandidateLink, link_id)
    if candidate_id is None or link is None or link.candidate_id != candidate_id:
        raise HTTPException(status_code=404, detail="Application not found")
    job = await session.get(Job, link.job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")
    return link, job


async def _candidate_session(
    session: AsyncSession, user: CurrentUser, session_id: uuid.UUID
) -> tuple[ProctoringSession, Job]:
    ps = await session.get(ProctoringSession, session_id)
    if ps is None:
        raise HTTPException(status_code=404, detail="Monitoring session not found")
    _link, job = await _candidate_link(session, user, ps.job_candidate_link_id)
    return ps, job


def _state_unavailable(exc: proctoring_state.StateUnavailable) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        detail=STATE_UNAVAILABLE_DETAIL,
        headers={"Retry-After": "5"},
    )


async def _session_out(
    session: AsyncSession, ps: ProctoringSession, job: Job
) -> SessionOut:
    config = get_config()
    pause = await ingestion.pause_out(session, ps)
    if pause is None:  # pragma: no cover - both callers return only active sessions
        raise RuntimeError(f"proctoring session {ps.id} ended while being described")
    return SessionOut(
        session_id=ps.id,
        conversation_id=ps.conversation_id,
        status=ps.outcome,
        warnings_used=ps.warnings_used,
        max_warnings=config.max_warnings,
        consented_at=ps.consented_at,
        config=client_config(),
        pause=pause,
        hold=await proctoring_hold.hold_out(session, ps),
    )


@router.get("/config", response_model=ProctoringConfigOut)
async def get_client_config(
    _user: CurrentUser = Depends(get_current_candidate),
) -> ProctoringConfigOut:
    """The browser-side thresholds and the rules the candidate is shown before
    starting, both from the same object the server enforces."""
    config = get_config()
    return ProctoringConfigOut(
        config=client_config(),
        max_warnings=config.max_warnings,
        candidate_rules=phrasing.candidate_rules(config),
    )


@router.post("/links/{link_id}/session", response_model=SessionOut)
async def create_session(
    link_id: uuid.UUID,
    body: SessionCreateIn,
    user: CurrentUser = Depends(get_current_candidate),
    session: AsyncSession = Depends(get_candidate_db),
) -> SessionOut:
    """Record consent and open the proctoring session (sections 8.1, 8.2).

    Idempotent: an existing active session for this conversation is returned
    with its context refreshed, so a reload of the consent
    page does not open a second session or reset the warning count.
    """
    link, job = await _candidate_link(session, user, link_id)
    conversation = (
        await session.execute(
            select(AssessmentConversation).where(
                AssessmentConversation.job_candidate_link_id == link.id
            )
        )
    ).scalars().first()
    if conversation is None or conversation.invitation_sent_at is None:
        raise HTTPException(
            status_code=403,
            detail=(
                "This assessment is not open to you yet. The hiring team invites "
                "candidates individually, and you will be emailed if they invite you."
            ),
        )
    if not body.system_check.all_passed:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "Every system check has to pass before the assessment can begin. "
                "Fix the checks that failed and try again."
            ),
        )
    now = _now()
    config = get_config()
    existing = await proctoring_gate.load_for_conversation(session, conversation.id)
    if existing is not None:
        if existing.outcome != OUTCOME_ACTIVE:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=proctoring_gate.SESSION_ENDED_DETAIL,
            )
        existing.device_context = body.device_context.model_dump()
        existing.system_check = body.system_check.model_dump()
        existing.updated_at = now
        await session.flush()
        return await _session_out(session, existing, job)
    ps = ProctoringSession(
        tenant_id=link.tenant_id,
        conversation_id=conversation.id,
        job_candidate_link_id=link.id,
        candidate_id=link.candidate_id,
        job_id=job.id,
        consented_at=now,
        started_at=now,
        outcome=OUTCOME_ACTIVE,
        warnings_used=0,
        device_context=body.device_context.model_dump(),
        system_check=body.system_check.model_dump(),
        last_heartbeat_at=now,
        updated_at=now,
    )
    session.add(ps)
    await session.flush()
    logger.info(
        "proctoring.session_created session_id=%s link_id=%s",
        ps.id, link.id,
    )
    return await _session_out(session, ps, job)


@router.post("/sessions/{session_id}/events", response_model=IngestOut)
async def post_events(
    session_id: uuid.UUID,
    body: EventBatchIn,
    user: CurrentUser = Depends(get_current_candidate),
    session: AsyncSession = Depends(get_candidate_db),
) -> IngestOut:
    ps, _job = await _candidate_session(session, user, session_id)
    try:
        return await ingestion.ingest(session, ps, body, now=_now())
    except ingestion.SessionEnded:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail=proctoring_gate.SESSION_ENDED_DETAIL
        )
    except ingestion.RateLimited:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many monitoring events were sent in one minute.",
            headers={"Retry-After": "60"},
        )
    except proctoring_state.StateUnavailable as exc:
        raise _state_unavailable(exc) from exc


@router.post("/sessions/{session_id}/heartbeat", response_model=HeartbeatOut)
async def post_heartbeat(
    session_id: uuid.UUID,
    body: HeartbeatIn,
    user: CurrentUser = Depends(get_current_candidate),
    session: AsyncSession = Depends(get_candidate_db),
) -> HeartbeatOut:
    ps, _job = await _candidate_session(session, user, session_id)
    try:
        return await ingestion.heartbeat(
            session, ps,
            monitoring=body.monitoring.model_dump(),
            now=_now(),
        )
    except proctoring_state.StateUnavailable as exc:
        raise _state_unavailable(exc) from exc


@router.post("/sessions/{session_id}/warnings/ack", response_model=WarningAckOut)
async def acknowledge_warning(
    session_id: uuid.UUID,
    user: CurrentUser = Depends(get_current_candidate),
    session: AsyncSession = Depends(get_candidate_db),
) -> WarningAckOut:
    """The candidate dismissed the warning on their screen; their clock runs
    again (PLAN-p3 3.7). Idempotent: the browser retries a lost reply, and a
    warning whose pause already reached its cap has nothing left to close."""
    ps, _job = await _candidate_session(session, user, session_id)
    resumed = await ingestion.acknowledge_warning(session, ps, now=_now())
    await session.flush()
    return WarningAckOut(resumed=resumed)


async def _staff_link(
    session: AsyncSession, user: CurrentUser, link_id: uuid.UUID, *, not_found: str
) -> tuple[JobCandidateLink, Job]:
    """The application in this tenant and the caller's department scope, or a
    404 that does not confirm the row exists."""
    link = await session.get(JobCandidateLink, link_id)
    if link is None or link.tenant_id != user.tenant_id:
        raise HTTPException(status_code=404, detail=not_found)
    job = await session.get(Job, link.job_id)
    if job is None or not department_access.in_scope(
        # The department boundary (spec 2.11), before any other gate.
        await department_access.department_scope(session, user),
        job.department_id,
    ):
        raise HTTPException(status_code=404, detail=not_found)
    return link, job


@router.get("/jobs/{job_id}/held", response_model=list[HeldAssessmentOut])
async def list_held_assessments(
    job_id: uuid.UUID,
    user: CurrentUser = Depends(require_capability(caps.DECIDE_PROFILE)),
    session: AsyncSession = Depends(get_tenant_db),
) -> list[HeldAssessmentOut]:
    """This job's assessments held for a decision (P-33), oldest first."""
    job = await session.get(Job, job_id)
    if job is None or job.tenant_id != user.tenant_id or not department_access.in_scope(
        await department_access.department_scope(session, user), job.department_id
    ):
        raise HTTPException(status_code=404, detail="Job not found")
    rows = await session.execute(
        select(
            ProctoringSession.job_candidate_link_id,
            Candidate.full_name,
            AssessmentPause.started_at,
        )
        .join(
            AssessmentPause,
            AssessmentPause.conversation_id == ProctoringSession.conversation_id,
        )
        .outerjoin(Candidate, Candidate.id == ProctoringSession.candidate_id)
        .where(
            ProctoringSession.job_id == job.id,
            ProctoringSession.outcome == OUTCOME_ACTIVE,
            AssessmentPause.reason == assessment_pauses.PAUSE_RECRUITER_DECISION,
            AssessmentPause.ended_at.is_(None),
        )
        .order_by(AssessmentPause.started_at)
    )
    return [
        HeldAssessmentOut(link_id=link_id, candidate_name=name, held_since=since)
        for link_id, name, since in rows
    ]


@router.post("/links/{link_id}/hold", response_model=DecisionOut)
async def decide_held_assessment(
    link_id: uuid.UUID,
    body: DecisionIn,
    user: CurrentUser = Depends(require_capability(caps.DECIDE_PROFILE)),
    session: AsyncSession = Depends(get_tenant_db),
) -> DecisionOut:
    """The recruiter's continue or stop on an exam held after the third
    malpractice attempt (P-33). 409 when nothing is waiting for a decision,
    so two recruiters pressing different buttons produce one decision."""
    link, _job = await _staff_link(session, user, link_id, not_found="Assessment not found")
    ps = (
        await session.execute(
            select(ProctoringSession).where(ProctoringSession.job_candidate_link_id == link.id)
        )
    ).scalars().first()
    if ps is None:
        raise HTTPException(status_code=404, detail="Assessment not found")
    try:
        message = await proctoring_hold.decide(
            session, ps, body.decision,
            actor_user_id=user.user_id, now=_now(),
            enqueue=ingestion.enqueue_after_commit(session),
        )
    except proctoring_hold.NotHeld:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This assessment is not waiting for a decision.",
        )
    await audit(
        session,
        tenant_id=user.tenant_id,
        actor_user_id=user.user_id,
        action="proctoring_hold_decided",
        target_type="job_candidate_link",
        target_id=link.id,
        metadata={"decision": body.decision},
    )
    return DecisionOut(decision=body.decision, message=message)


@router.get("/links/{link_id}/report", response_model=ProctoringReportOut)
async def get_proctoring_report(
    link_id: uuid.UUID,
    user: CurrentUser = Depends(require_capability(caps.VIEW_REVIEW_SCREEN)),
    session: AsyncSession = Depends(get_tenant_db),
) -> ProctoringReportOut:
    """The report on its own. It is also joined onto the V-HINT Analysis by
    `api/assessments.get_report`; this route exists for the review screen to
    show it before, or without, the V-HINT Analysis.

    The closure gate runs AFTER the tenant check and BEFORE the report is
    loaded: a refusal that read the row first has already read what it was
    refusing to show. The report is part of the job's assessment record, so a
    closed job withholds it exactly as it withholds the V-HINT Analysis."""
    link, job = await _staff_link(session, user, link_id, not_found="Report not found")
    await job_assessment_retention.require_readable(session, user, job)
    report = await proctoring_report.load_report_out(session, link.id)
    if report is None:
        raise HTTPException(status_code=404, detail="The proctoring report is not ready")
    return report

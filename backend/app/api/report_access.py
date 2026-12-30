"""The access panel and the BGV section of a V-HINT Analysis, and the
candidate's side of the download consent (V-12, V-13; Phase 4 steps 5 and 6).

The candidate has no withdraw route (W-106): consent is withdrawn through
Vivekium support, as the assessment terms say. Support records it on the
platform route below, gated by `handle_support_threads` (the platform support
capability, a GLOBAL permission row since migration 0093).

Employer routes read with `view_candidate_reports`, ask for a download with
`download_reports`, and answer 404 for a job the caller does not reach. The
panel shows no report content, only the choice, the dates and the words, so
it stays readable while a closed job's download window runs (V-21).

Candidate routes act on the signed-in candidate's own application only.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import (
    CurrentUser,
    get_candidate_db,
    get_current_candidate,
    get_superadmin_db,
    get_tenant_db,
    require_capability,
    require_platform_capability,
)
from app.models.candidate import JobCandidateLink
from app.models.job import Job
from app.services import (
    assessment_consent,
    audit,
    bgv_runs,
    bgv_workflow,
    candidate_identity,
    job_access,
    job_assessment_retention,
    report_access,
    retention_period,
)
from app.services import capabilities as caps

router = APIRouter()

ACTION_REQUESTED = "report_access.requested"
ACTION_WITHDRAWN = "report_access.withdrawn"
ACTION_ANSWERED = "report_access.request_answered"


class AccessRequestIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    #: The undertaking tick (spec section 11). Required to be true.
    undertaking: bool = False


class RequestAnswerIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    accept: bool


async def _employer_link(
    session: AsyncSession, user: CurrentUser, link_id: uuid.UUID
) -> JobCandidateLink:
    link = await session.get(JobCandidateLink, link_id)
    if link is None or link.tenant_id != user.tenant_id:
        raise HTTPException(status_code=404, detail="Application not found")
    await job_access.require_link(
        session, user, link.id, detail="Application not found"
    )
    return link


async def _candidate_link(
    session: AsyncSession, user: CurrentUser, link_id: uuid.UUID
) -> tuple[JobCandidateLink, uuid.UUID]:
    candidate_id = await candidate_identity.resolve_candidate_id(session, user.user_id)
    link = await session.get(JobCandidateLink, link_id)
    if candidate_id is None or link is None or link.candidate_id != candidate_id:
        raise HTTPException(status_code=404, detail="Application not found")
    return link, candidate_id


async def _panel(session: AsyncSession, link_id: uuid.UUID) -> dict:
    facts = await report_access.load_facts(session, link_id)
    return report_access.panel(facts, datetime.now(timezone.utc))


async def _bgv_section(
    session: AsyncSession, user: CurrentUser, link: JobCandidateLink
) -> dict | None:
    """The findings, the state alone, or nothing: three separate permissions."""
    access = await job_access.load(session, user)
    if access.allows(caps.VIEW_BGV_FINDINGS, link.job_id):
        await bgv_workflow.record_findings_read(
            session, user, candidate_id=link.candidate_id, job_id=link.job_id
        )
        return await bgv_runs.section(session, link.id)
    if access.allows(caps.VIEW_BGV, link.job_id):
        return await bgv_runs.section(session, link.id) | {"employers": []}
    return None


async def _employer_view(
    session: AsyncSession, user: CurrentUser, link: JobCandidateLink
) -> dict:
    """The panel stays readable through the download window (V-21). The BGV
    section is report content, so the closure gate withholds it."""
    job = await session.get(Job, link.job_id)
    try:
        await job_assessment_retention.require_readable(session, user, job)
        section = await _bgv_section(session, user, link)
    except HTTPException as refused:
        if refused.status_code != 410:
            raise
        section = None
    return {
        **await _panel(session, link.id),
        "bgv": section,
        # The read-only Consent box: how long the company may keep the records (B3).
        "retention": await retention_period.consent_box(session, link.id),
    }


@router.get("/links/{link_id}")
async def access_panel(
    link_id: uuid.UUID,
    user: CurrentUser = Depends(require_capability(caps.VIEW_CANDIDATE_REPORTS)),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> dict:
    """The access panel and the BGV section, in words and dates."""
    link = await _employer_link(session, user, link_id)
    return await _employer_view(session, user, link)


@router.post("/links/{link_id}/request")
async def request_download(
    link_id: uuid.UUID,
    body: AccessRequestIn,
    user: CurrentUser = Depends(require_capability(caps.DOWNLOAD_REPORTS)),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> dict:
    """Ask a candidate who did not consent, or withdrew, to allow download,
    with the undertaking ticked. One request per choice; silence is a decline."""
    link = await _employer_link(session, user, link_id)
    await report_access.send_request(
        session,
        link_id=link.id,
        tenant_id=user.tenant_id,
        user_id=user.user_id,
        undertaking=body.undertaking,
    )
    await audit.record_action(
        session,
        action=ACTION_REQUESTED,
        actor_user_id=user.user_id,
        actor_role=getattr(user.role, "value", user.role),
        tenant_id=user.tenant_id,
        resource_type="job_candidate_link",
        resource_id=link.id,
        job_id=link.job_id,
        application_id=link.id,
        candidate_id=link.candidate_id,
        metadata={"undertaking": True},
    )
    return await _employer_view(session, user, link)


@router.get("/me/links/{link_id}")
async def my_access(
    link_id: uuid.UUID,
    user: CurrentUser = Depends(get_current_candidate),
    session: AsyncSession = Depends(get_candidate_db, scope="function"),
) -> dict:
    """The candidate's own choice, any employer request waiting for an answer,
    and the previous HRs still to reply (the follow-up prompt, V-12)."""
    link, _candidate = await _candidate_link(session, user, link_id)
    row = await report_access.consent_row(session, link.id)
    follow_ups = await bgv_runs.follow_ups(session, link.id)
    return {
        "report_download": report_access.CONSENT_WORDS.get(
            (row.report_download if row else None) or ""
        ),
        "tick_text": assessment_consent.SHARING_TEXT,
        "employer_request": report_access.REQUEST_WORDS.get(
            (row.access_request_status if row else None) or ""
        ),
        "undertaking": report_access.UNDERTAKING_TEXT,
        "bgv_follow_up": {
            "prompt": bgv_runs.FOLLOW_UP_TEXT if follow_ups else None,
            "employers": follow_ups,
        },
    }


@router.post("/staff/tenants/{tenant_id}/links/{link_id}/withdraw")
async def staff_withdraw(
    tenant_id: uuid.UUID,
    link_id: uuid.UUID,
    user: CurrentUser = Depends(require_platform_capability(caps.HANDLE_SUPPORT_THREADS)),
    session: AsyncSession = Depends(get_superadmin_db, scope="function"),
) -> dict:
    """Vivekium support records a candidate's withdrawal of the download
    consent. Takes effect at once. An application of another company than the
    one named is 404."""
    link = await session.get(JobCandidateLink, link_id)
    if link is None or link.tenant_id != tenant_id:
        raise HTTPException(status_code=404, detail="Application not found")
    row = await report_access.withdraw(session, link_id=link.id, candidate_id=link.candidate_id)
    await audit.record_action(
        session,
        action=ACTION_WITHDRAWN,
        actor_user_id=user.user_id,
        actor_role=getattr(user.role, "value", user.role),
        tenant_id=link.tenant_id,
        resource_type="job_candidate_link",
        resource_id=link.id,
        job_id=link.job_id,
        application_id=link.id,
        candidate_id=link.candidate_id,
        metadata={"recorded_by": "support"},
    )
    return {"report_download": report_access.CONSENT_WORDS[row.report_download]}


@router.post("/me/links/{link_id}/request")
async def answer_request(
    link_id: uuid.UUID,
    body: RequestAnswerIn,
    user: CurrentUser = Depends(get_current_candidate),
    session: AsyncSession = Depends(get_candidate_db, scope="function"),
) -> dict:
    """Accept or decline the employer's download request."""
    link, candidate_id = await _candidate_link(session, user, link_id)
    await report_access.answer_request(
        session, link_id=link.id, candidate_id=candidate_id, accept=body.accept
    )
    await audit.record_action(
        session,
        action=ACTION_ANSWERED,
        actor_user_id=user.user_id,
        actor_role="candidate",
        tenant_id=link.tenant_id,
        resource_type="job_candidate_link",
        resource_id=link.id,
        job_id=link.job_id,
        application_id=link.id,
        candidate_id=candidate_id,
        metadata={"accepted": body.accept},
    )
    return await my_access(link_id, user, session)

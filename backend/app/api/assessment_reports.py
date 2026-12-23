"""The assessment's read routes: the report it was graded into, its citations and
the recruiter's transcript (PLAN-p5 WP5-F, the Vivekium release).

Moved here from `api/assessments.py` with every URL byte-identical: this
router is mounted under the same `/api/v2/assessments` prefix, so a report link
already sitting in somebody's inbox still resolves. The one download is
`GET /vhint/links/{link_id}/pdf` (`api/vhint.py`); nothing here is a file.

TWO READS ARE AUDITED, each in the ONE insert `record_action` makes inside
the request's transaction: the transcript (the candidate's raw answers) and
the citation view (which resolves report statements back to those answers).
The on-screen report is not audited per open; it is the reading surface a
reviewer works from.

The route paths still say `assessments` and `reports`; the user-visible names
are Tatva Assessment and V-HINT Analysis, and a route is quoted in already-issued
links, so the path is not renamed.
"""
import logging
import uuid

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import (
    CurrentUser,
    get_tenant_db,
    require_capability,
)
from app.models.assessment import FunctionalSkillsReport
from app.models.candidate import Candidate, JobCandidateLink
from app.models.job import Job
from app.schemas.assessments import (
    FunctionalReportOut,
    ReportCitationsOut,
    TranscriptOut,
)
from app.services import job_access
from app.services import audit
from app.services import capabilities as caps
from app.services import (
    assessment_transcript,
    job_assessment_retention,
    report_access,
    vhint_view,
)

logger = logging.getLogger(__name__)

router = APIRouter()


# ── The job-closure gate ─────────────────────────────────────────────────────


async def _require_assessment_records_readable(
    session: AsyncSession, user: CurrentUser, link: JobCandidateLink
) -> None:
    """THE JOB-CLOSURE ACCESS GATE (change request 22, 2026-09-22).

    Closing a job no longer deletes its assessment data on the spot; it
    WITHHOLDS it for thirty days and then a sweep deletes it. That makes
    inaccessibility something the read path has to enforce rather than
    something the absence of a row enforced for free, so every staff-facing
    read of a report, a PDF or a transcript asks here.

    Called AFTER the tenant check and BEFORE the artifact is loaded, the
    ordering `services/tools` states: a refusal that ran the handler first has
    already read the row it was refusing to show.

    The CANDIDATE's own routes deliberately do not call this. The employer
    closing a requisition withholds the record from the employer; it was never
    a reason to take a person's own assessment away from them.
    """
    job = await session.get(Job, link.job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")
    await job_assessment_retention.require_readable(session, user, job)


async def _application_in_tenant(
    session: AsyncSession, user: CurrentUser, link_id: uuid.UUID, *, not_found: str
) -> JobCandidateLink:
    """The application, or 404, then the closure gate (410), then the consent to
    share it (403, W-96). Cross-tenant reads answer 404, never 403."""
    link = await _application_in_scope(session, user, link_id, not_found=not_found)
    await _require_assessment_records_readable(session, user, link)
    report_access.enforce((await report_access.load_sharing(session, link.id)).read)
    return link


async def _application_in_scope(
    session: AsyncSession, user: CurrentUser, link_id: uuid.UUID, *, not_found: str
) -> JobCandidateLink:
    """The application, or 404: the tenant and department checks, no closure
    gate. The PDF route applies its own (V-21)."""
    link = await session.get(JobCandidateLink, link_id)
    if link is None or link.tenant_id != user.tenant_id:
        raise HTTPException(status_code=404, detail=not_found)
    # A report from a job outside the caller's reach answers like one in
    # another tenant, BEFORE the closure gate so a 410 cannot confirm it.
    await job_access.require_link(
        session, user, link.id, detail=not_found
    )
    return link


async def _report_for(
    session: AsyncSession, link: JobCandidateLink
) -> FunctionalSkillsReport:
    report = await vhint_view.load_report(session, link.id)
    if report is None:
        raise HTTPException(status_code=404, detail=vhint_view.REPORT_NOT_READY)
    return report


def _actor_role(user: CurrentUser) -> str | None:
    return getattr(user.role, "value", user.role)


async def record_transcript_read(
    session: AsyncSession, user: CurrentUser, link: JobCandidateLink, request: Request,
    **metadata: int,
) -> None:
    """The candidate's questions and answers were handed to this reader."""
    await audit.record_action(
        session,
        action=audit.ASSESSMENT_TRANSCRIPT_VIEWED,
        actor_user_id=user.user_id,
        actor_role=_actor_role(user),
        tenant_id=user.tenant_id,
        resource_type="job_candidate_link",
        resource_id=link.id,
        job_id=link.job_id,
        application_id=link.id,
        candidate_id=link.candidate_id,
        request_method=request.method,
        request_path=request.url.path,
        metadata=metadata or None,
    )


# ── The V-HINT Analysis ─────────────────────────────────────────────────────────


@router.get("/reports/links/{link_id}", response_model=FunctionalReportOut)
async def get_report(
    link_id: uuid.UUID,
    user: CurrentUser = Depends(require_capability(caps.VIEW_DETAILED_ANALYSIS)),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> FunctionalReportOut:
    link = await _application_in_tenant(session, user, link_id, not_found="Report not found")
    report = await _report_for(session, link)
    return await vhint_view.report_out(session, link, report)


@router.get("/reports/links/{link_id}/citations", response_model=ReportCitationsOut)
async def get_report_citations(
    link_id: uuid.UUID,
    request: Request,
    user: CurrentUser = Depends(require_capability(caps.VIEW_DETAILED_ANALYSIS)),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> ReportCitationsOut:
    """What each statement of the V-HINT Analysis rests on: the question asked,
    the answer given, the passage read, resolved at READ time from the stored
    trail's locators and scoped to this application alone.

    The same capability as the report and the transcript: someone who may
    read the grade may read the evidence for it. Words and the candidate's own
    text only; no id, no locator and no position crosses this boundary. A
    report written before the trail existed answers `trail_available: false`.
    """
    from app.services.siddhi import trail as siddhi_trail  # noqa: PLC0415

    link = await _application_in_tenant(session, user, link_id, not_found="Report not found")
    report = await _report_for(session, link)
    # A cited passage may come from this application's own transcript chunks
    # or from the resume it was sent with, and from nowhere else.
    sources = {
        source
        for source in (link.id, link.profile_id, link.yukti_profile_id)
        if source is not None
    }
    view = await siddhi_trail.citation_view(
        session,
        report.gap_analysis_json,
        link_id=link.id,
        chunk_source_ids=sources,
    )
    await audit.record_action(
        session,
        action=audit.REPORT_CITATIONS_VIEWED,
        actor_user_id=user.user_id,
        actor_role=_actor_role(user),
        tenant_id=user.tenant_id,
        resource_type="functional_skills_report",
        resource_id=report.id,
        job_id=link.job_id,
        application_id=link.id,
        candidate_id=link.candidate_id,
        request_method=request.method,
        request_path=request.url.path,
    )
    return ReportCitationsOut.model_validate(view)


# ── Report immutability ──────────────────────────────────────────────────────
# A generated report is a permanent record: it is what a hiring decision was
# made from. There is no edit or delete affordance in the UI, the database
# refuses an UPDATE (migration 0130), and these handlers make the API say so.
#
# Declaring them is deliberate. Without a registered handler, FastAPI answers a
# DELETE on this path with 405 Method Not Allowed, which reads as "the route
# does not do that yet" rather than "this is forbidden by design".

_IMMUTABLE_DETAIL = (
    "V-HINT Analyses are immutable. A report records the assessment a hiring "
    "decision was made from, so it is never edited or deleted."
)


# ── The recruiter's view of what was asked and answered ──────────────────────
#
# A report states a grade. This is the evidence behind it, and until 2026-08-06
# the only way to read it was a psql session against `assessment_messages`.
#
# WHY IT IS SHAPED THIS WAY, given it has to hold for a long time:
#
#   * PAIRED SERVER-SIDE. `assessment_messages` stores speakers in sequence,
#     which is the right shape to write and the wrong shape to read. Pairing in
#     the client means every client re-implements the follow-up and re-ask rules
#     (a probe shares its parent's question_key and is NOT a new question), and
#     they will drift. It is done once, here, by the module that owns those rules.
#
#   * PAGINATED FROM DAY ONE. A non-managerial interview is 45 base questions
#     plus up to 15 probes: 120 messages, several of them long. Returning all of
#     it grows without bound as grades get longer and is the kind of endpoint
#     that works fine until the first CXO pipeline with 200 candidates.
#
#   * KEYED ON THE LINK, not on the report. The transcript exists the moment the
#     candidate answers question one; the report does not exist until they
#     finish. A recruiter chasing a stalled assessment needs the former, and
#     hanging this off the report would make exactly that case unreachable.
#
#   * CRITERION RESOLVED, NOT LEAKED. Each exchange carries the skill or
#     competency it was filed under, as a WORD. That is what makes a transcript
#     readable as evidence. No score, no rubric and no required level crosses
#     this boundary -- the rubric is internal scoring machinery, and the
#     no-numbers rule covers this response like every other.

#: Bounded so one request cannot ask for an entire tenant's interview history.
#: 200 comfortably holds the longest single interview the product can produce
#: (28 base questions at non-managerial, plus follow-ups), so the common case is
#: one page. Left at 200 rather than lowered with the question counts: the bound
#: exists to stop an unbounded read, and a historic 45-question interview must
#: still page the same way.
TRANSCRIPT_MAX_LIMIT = 200
TRANSCRIPT_DEFAULT_LIMIT = 100


@router.get("/transcripts/links/{link_id}", response_model=TranscriptOut)
async def get_transcript(
    link_id: uuid.UUID,
    request: Request,
    limit: int = TRANSCRIPT_DEFAULT_LIMIT,
    offset: int = 0,
    user: CurrentUser = Depends(require_capability(caps.VIEW_DETAILED_ANALYSIS)),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> TranscriptOut:
    """Every question this candidate was asked and every answer they gave.

    Gated on `view_review_screen`, the same capability that opens the report:
    someone who may read the grade may read the evidence for it, and someone who
    may not read the grade certainly may not read the candidate's raw answers.
    """
    limit = max(1, min(TRANSCRIPT_MAX_LIMIT, limit))
    offset = max(0, offset)

    link = await _application_in_tenant(
        session, user, link_id, not_found="Application not found"
    )
    # AUDITED after the gates and before anything is read: a refused request
    # read nothing, and every request that reaches here reads the answers.
    await record_transcript_read(session, user, link, request, offset=offset, limit=limit)
    conversation = await assessment_transcript.conversation_for(session, link.id)
    candidate_name = (
        await session.execute(select(Candidate.full_name).where(Candidate.id == link.candidate_id))
    ).scalar_one_or_none()
    job_title = (
        await session.execute(select(Job.title).where(Job.id == link.job_id))
    ).scalar_one_or_none()

    if conversation is None:
        # Invited but never opened, or not invited at all. An empty transcript
        # is the correct answer and a 404 is not: the recruiter asked a
        # reasonable question about a real application and "nothing yet" is the
        # true answer to it.
        return TranscriptOut(
            job_candidate_link_id=link.id,
            candidate_name=candidate_name,
            job_title=job_title,
            status="not_started",
            exchanges=[],
            total=0,
            limit=limit,
            offset=offset,
        )

    exchanges = await assessment_transcript.load(session, link, conversation)
    total = len(exchanges)
    return TranscriptOut(
        job_candidate_link_id=link.id,
        candidate_name=candidate_name,
        job_title=job_title,
        status=conversation.status,
        completed_at=conversation.completed_at,
        exchanges=exchanges[offset : offset + limit],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.patch("/reports/links/{link_id}", status_code=status.HTTP_403_FORBIDDEN)
async def patch_report_forbidden(link_id: uuid.UUID) -> None:
    raise HTTPException(status_code=403, detail=_IMMUTABLE_DETAIL)


@router.put("/reports/links/{link_id}", status_code=status.HTTP_403_FORBIDDEN)
async def put_report_forbidden(link_id: uuid.UUID) -> None:
    raise HTTPException(status_code=403, detail=_IMMUTABLE_DETAIL)


@router.delete("/reports/links/{link_id}", status_code=status.HTTP_403_FORBIDDEN)
async def delete_report_forbidden(link_id: uuid.UUID) -> None:
    raise HTTPException(status_code=403, detail=_IMMUTABLE_DETAIL)

"""Job endpoints: create a draft, edit its JD, publish, and the posting lifecycle.

THE FLOW (CONTRACT v10, 2026-09-28): JD, then Skills, then the Final Job
Posting, then Publish. Create Job saves a DRAFT, always, and asks Sutra for a
skills draft from its JD after the commit. The JD has one edit path
(`PATCH /jobs/{id}/jd`). The job goes live only through
`POST /jobs/{id}/publish`, which needs the JD, saved skills and, where the
company asks for one, an approved requisition. PUBLICATION locks the JD, the
title, the experience band, the grade and the skills
(`assessment_contract.freeze_at_publish`); every edit of a locked field answers
409 with the frozen sentence. A published job is valid for 30 days, with no
Extend; Hold and Close never stop the count, and after the 30 days the job is
activated as a new job (`services/job_lifecycle`, build document section 9).

The multi-level approval chain (the hand-off to the Hiring Manager, submit,
approve and the approvals list) and the second JD writer (`PUT /jobs/{id}/jd`)
are DELETED: none had a caller, and one left the canonical document stale.
"""
import logging
import time
import uuid
from collections.abc import Awaitable, Callable
from datetime import datetime, timezone

from fastapi import (
    APIRouter, Depends, Form, HTTPException, Query, status,
)
from sqlalchemy import or_, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from app.api.deps import (
    CurrentUser,
    get_current_user,
    get_public_db,
    get_tenant_db,
    require_capability,
    tenant_transaction,
)
from app.core import cache
from app.core.config import get_settings
from app.models.candidate import (
    SOURCE_TYPE_DATABANK,
    Candidate,
    JobCandidateLink,
    Profile,
)
from app.models.billing import (
    CONSUMPTION_SUBUNITS,
    EVENT_OLD_PROFILE_REVIEW,
    OldProfileReview,
)
from app.models.company import Company
from app.models.enums import JobStatus, LinkSource
from app.models.job import REPORTING_TO_OPTIONS, Job
from app.models.tenant import Tenant
from app.schemas.evaluation_readiness import Readiness
from app.schemas.jobs import (
    AssessmentDisputeIn,
    AssessmentRetentionOut,
    CompensationIn,
    DatabankInviteIn,
    DatabankInviteOut,
    DatabankInviteResultOut,
    DatabankReadingOut,
    DatabankReadingsOut,
    DatabankUploadOut,
    DatabankUploadResultOut,
    JDGenerateIn,
    JDGenerateOut,
    JDMarkdownIn,
    JobCloseIn,
    JobCreateIn,
    JobDetailOut,
    JobOut,
    JobPatchIn,
    PublicJobOut,
    PublishJobOut,
    ReportingToOptionsOut,
    ReviewProfileOut,
)
from app.schemas.ranking import (
    CompareOut,
    CompareRowOut,
    InvitableOut,
    RankedCandidateOut,
    RankedCandidatesOut,
)
from uuid import uuid4 as _uuid4

from app.services import ai_writer
from app.services import approval_fsm as fsm
from app.services import assessment_contract
from app.services import capabilities as caps
from app.services import company_logo
from app.services import credits
from app.services import department_access
from app.services import departments
from app.services import evaluation_readiness
from app.services import hiring_approvals
from app.services import job_access
from app.services import job_assessment_retention
from app.services import jd_generation
from app.services import job_candidates
from app.services import job_lifecycle
from app.services import job_posting
from app.services import intelligence_events, intelligence_requisitions
from app.services import job_team
from app.services import locks
from app.services import candidate_identity
from app.services import candidate_updates
from app.services import hiring_pipeline
from app.services import rbac
from app.services import resume_parsing
from app.services import skills
from app.services import status_hygiene
from app.services import telemetry_events
from app.services.audit import audit, record_action
from app.services.projects import reading
from app.services.rate_limit import rate_limit
from app.services.leadership import context as leadership_context
from app.services.vhint import job_settings as vhint_job_settings
from app.services.vhint import spec as vhint_spec
from app.workers.dispatch import dispatch_after_commit
from app.workers.schedule import schedule_once_after_commit

logger = logging.getLogger(__name__)


async def invalidate_public_job(job_id: uuid.UUID) -> None:
    """Drop the cached public application page for one job.

    Called from every path that changes what an applicant would read: the JD
    edits, publish, hold, close, archive and restore. The author must see their own
    change immediately; everyone else is bounded by the 10-minute TTL.

    Editing the COMPANY profile also changes what a job with NULL sections
    renders (they read through to the live profile). That is deliberately left
    to the TTL rather than fanned out over every job in the tenant: a company
    profile edit is rare, and invalidating hundreds of keys inside a request
    would trade a slow read for a slow write.
    """
    await cache.invalidate(cache.key("public-job", job_id))


router = APIRouter()

#: Hard ceiling on one Upload Candidate Data Bank request (client spec:
#: "At once 25 resumes/Candidates can be uploaded"). A 26th file is refused
#: outright rather than silently truncated, because a recruiter who drags 40
#: files and gets a cheerful 200 will never notice the 15 that vanished.
MAX_DATABANK_FILES = 25

#: How long one batch may read files. The request itself ends at 120 seconds,
#: and storing the last file and committing need the rest.
DATABANK_SECONDS = 75.0
NOT_REACHED = "Not read yet, because this batch ran out of time. Upload this file again."


def public_job_url(job_id: uuid.UUID) -> str:
    """The public application link (FR-3.4): app.vivekium.com/apply/{job_uuid}.

    The base comes from settings.frontend_url (env-driven — set it to
    https://app.vivekium.com in production; it defaults to http://localhost:3000 in
    dev). The frontend serves the public application page at /apply/{job_uuid}
    (a bare root catch-all was deliberately avoided), so the link points there."""
    base = get_settings().frontend_url.rstrip("/")
    return f"{base}/apply/{job_id}"


def live_job_url(job: Job) -> str | None:
    """The public link while it opens, and None where `GET /jobs/public/{id}`
    answers 404: never published, archived, closed, or past its 30 days."""
    if job.ratified_at is None or job.archived_at is not None:
        return None
    if not job_posting.public_link_active(
        job.posting_start_date, job.posting_end_date, closed_at=job.closed_at
    ):
        return None
    return public_job_url(job.id)


def _apply_posting_window(out: JobOut, job: Job) -> JobOut:
    """Attach the read-time posting lifecycle (spec §2.1).

    `posting_status` is computed on every read rather than stored, because it
    depends on `now()` — a cached value is wrong the moment the window rolls
    over. See services/job_posting for the rule and migration 0018 for why it
    cannot be a generated column.

    A job that was never published has no window: the column defaults to the
    creation time, and reporting it told a recruiter their draft was live.
    """
    validity = job_posting.validity(job)
    out.validity_state = validity.state
    out.validity_sentence = validity.sentence
    if job.ratified_at is None:
        out.posting_start_date = None
        out.posting_end_date = None
        out.grace_period_end_date = None
        return out
    window = job_posting.describe(job)
    out.posting_start_date = window.posting_start_date
    out.posting_end_date = window.posting_end_date
    out.grace_period_end_date = window.grace_period_end_date
    out.posting_status = window.posting_status
    out.days_until_posting_ends = window.days_until_posting_ends
    out.days_until_grace_ends = window.days_until_grace_ends
    out.posting_summary = window.summary()
    out.closed_at = window.closed_at
    out.closed_reason = window.closed_reason
    return out


def _attach_public_url(out: JobOut, job: Job) -> JobOut:
    """Set BOTH public-link fields from the one builder.

    `public_url` is the established name; `public_application_url` is the name
    the 2026-07-28 spec asks for and the one the copy-link popup reads. They
    are always the same string, computed once, so they cannot drift.
    """
    out.public_url = out.public_application_url = live_job_url(job)
    return out


def jd_markdown_for(job: Job) -> str:
    """The canonical JD document for one job, never empty for a real JD.

    `jd_markdown` is authoritative. A job created before migration 0022 has
    none, so the document is RENDERED from its per-section `jd_json` on read
    rather than showing the candidate a blank page. The rendering is not
    written back: the recruiter's first explicit save is what makes it real.
    """
    from app.services import jd_generation

    stored = (job.jd_markdown or "").strip()
    if stored:
        return stored
    return jd_generation.render_jd_markdown(
        job.jd_json or {},
        min_years=job.experience_min_years,
        max_years=job.experience_max_years,
    ).strip()


def _with_public_url(job: Job) -> JobOut:
    """JobOut carrying the public link when (and only when) the job is
    published (ratified_at set), plus its posting window."""
    out = JobOut.model_validate(job)
    out.jd_markdown = jd_markdown_for(job) or None
    _attach_public_url(out, job)
    return _apply_posting_window(out, job)


# ── Company-narrative JD sections (spec §3.1/§3.2) ───────────────────────────
# About Company / Work Life / Benefits live in two layers:
#   * the COMPANY PROFILE, edited once on Company Portal -> Profile, and
#   * a PER-JOB override, edited in place on the job page.
# A job snapshots the company values at creation. Editing them on the job sets
# the override and never writes back to the company; editing the company later
# reaches future jobs only. A job created before migration 0016 has all three
# NULL and therefore reads through to the live company profile — that read-
# through is what stops the upgrade blanking existing JDs.

_JD_SECTIONS: tuple[str, ...] = ("about_company", "work_life", "benefits")


async def _company_sections(
    session: AsyncSession, tenant_id: uuid.UUID
) -> dict[str, str | None]:
    """The tenant's company-wide section defaults."""
    company = (
        await session.execute(select(Company).where(Company.tenant_id == tenant_id))
    ).scalars().first()
    if company is None:
        return {key: None for key in _JD_SECTIONS}
    return {
        "about_company": company.about_company,
        "work_life": company.work_life,
        # `benefits_text` is the Profile field; the legacy `benefits` column on
        # companies belongs to the Company Profile record.
        "benefits": company.benefits_text,
    }


def resolve_jd_sections(
    job: Job, company_sections: dict[str, str | None]
) -> tuple[dict[str, str | None], list[str]]:
    """Resolve the three sections for one job.

    Returns (resolved values, names the JOB overrides). A section is treated as
    overridden only when the job holds a non-empty value — a job storing "" is
    an override to *nothing*, which is not the same as never having set one,
    but rendering an empty heading helps nobody, so it reads through too.

    Pure and side-effect free; unit-tested in tests/test_jobs.py.
    """
    resolved: dict[str, str | None] = {}
    overridden: list[str] = []
    for key in _JD_SECTIONS:
        own = getattr(job, key, None)
        if own is not None and str(own).strip():
            resolved[key] = own
            overridden.append(key)
        else:
            resolved[key] = company_sections.get(key)
    return resolved, overridden


_FACT_FIELDS: tuple[str, ...] = ("pay_min_inr", "pay_max_inr", "work_mode", "work_location")


def _attach_facts(out: JobDetailOut | PublicJobOut, job: Job, *, show_pay: bool = True) -> None:
    """Compensation and location from the V-HINT settings, the one store.
    `show_pay=False` leaves the pay out, as the V-HINT panel does for anyone
    who may not edit the job's settings; the published JD always shows it."""
    row = job.vhint_settings
    for name in _FACT_FIELDS:
        setattr(out, name, getattr(row, name) if row is not None else None)
    if not show_pay:
        out.pay_min_inr = out.pay_max_inr = None


async def _save_requisition(
    session: AsyncSession, job: Job, user: CurrentUser, body: intelligence_requisitions.RequisitionIn
) -> None:
    try:
        await intelligence_requisitions.save(session, job.id, body, actor_user_id=user.user_id)
    except intelligence_requisitions.RequisitionConflict as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from None
    except intelligence_requisitions.RequisitionRefused as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None


async def _may_edit_settings(session: AsyncSession, user: CurrentUser, job: Job) -> bool:
    from app.api.job_setup import _decide, _resource  # noqa: PLC0415  (job_setup imports this module)

    return (await _decide(session, user, caps.EDIT_JOB_PHILOSOPHY, await _resource(session, job))).allowed


async def _write_level_and_facts(
    session: AsyncSession,
    job: Job,
    user: CurrentUser,
    body: JobCreateIn | JobPatchIn,
    *,
    gate: bool = True,
) -> None:
    """Write the level and the facts the body SENT through the V-HINT settings'
    one writer (which also derives the assessment grade). A refusal is a 422
    with the writer's sentence; a locked level change is refused there (it
    needs a reason, which the V-HINT panel asks for)."""
    sent = body.model_fields_set
    level = body.grade if "grade" in sent else None
    fields = {name: getattr(body, name) for name in _FACT_FIELDS if name in sent}
    if level is not None:
        fields["job_grade"] = level
    if not fields:
        return
    # The same gate as the V-HINT settings route: the level and the pay are
    # job settings, and editing the description does not grant them.
    if gate and not await _may_edit_settings(session, user, job):
        raise HTTPException(status_code=403, detail="You may not change this job's level, pay or location")
    change = vhint_job_settings.SettingsInput(**fields)
    try:
        await vhint_job_settings.save(session, job=job, user_id=user.user_id, change=change)
    except vhint_job_settings.SettingsRefused as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None
    await session.flush()
    await session.refresh(job, ["vhint_settings"])


async def _job_detail_out(session: AsyncSession, job: Job, user: CurrentUser) -> JobDetailOut:
    """JobDetailOut with the public URL and the resolved narrative sections."""
    out = JobDetailOut.model_validate(job)
    show_pay = await _may_edit_settings(session, user, job)
    _attach_facts(out, job, show_pay=show_pay)
    if show_pay:
        out.requisition = await intelligence_requisitions.stated(session, job.id)
    out.jd_markdown = jd_markdown_for(job) or None
    _attach_public_url(out, job)
    _apply_posting_window(out, job)
    resolved, overridden = resolve_jd_sections(
        job, await _company_sections(session, job.tenant_id)
    )
    out.about_company = resolved["about_company"]
    out.work_life = resolved["work_life"]
    out.benefits = resolved["benefits"]
    out.overridden_sections = overridden
    out.same_details_as_earlier = await job_lifecycle.same_details_as_earlier(session, job)
    return out


#: Once approved, the requisition is HR's record.
REQUISITION_REFUSAL = "Only HR may change an approved requisition"


async def _may_edit_requisition(session: AsyncSession, user: CurrentUser, job_id: uuid.UUID) -> bool:
    """Whoever writes the job states its requisition while it is a draft; after
    approval only HR (`manage_intelligence_configuration`) changes it."""
    access = await job_access.load(session, user)
    if access.allows(caps.MANAGE_INTELLIGENCE_CONFIGURATION, job_id):
        return True
    if await intelligence_requisitions.is_approved(session, job_id):
        return False
    return access.allows(caps.EDIT_JOB_DESCRIPTION, job_id)


def _can_see_pre_ratified(access: job_access.Access) -> bool:
    """# ASSUMPTION: visibility of pre-ratified jobs is capability-derived,
    not role-derived (claude.md rule 3). Whoever may create a job or publish a
    draft must be able to read it before it is published, and so must everybody
    on that job's team; anyone else sees a job only once ratified (FR-3.4)."""
    return access.holds(caps.CREATE_JOB) or access.holds(caps.PUBLISH_JOB)


async def _get_visible_job(
    session: AsyncSession, user: CurrentUser, job_id: uuid.UUID
) -> Job:
    job = await session.get(Job, job_id)
    if job is None or job.tenant_id != user.tenant_id:  # defense in depth; RLS is the boundary
        raise HTTPException(status_code=404, detail="Job not found")
    # A job outside this person's reach answers like one in another tenant.
    await job_access.require_job(session, user, job_id)
    # Terminal/HR-visibility marker is ratified_at, NOT the status value: a job
    # pending at an active "ratified" level also carries status ratified.
    access = await job_access.load(session, user)
    if (
        job.ratified_at is None
        and job_id not in access.assignments
        and not _can_see_pre_ratified(access)
    ):
        raise HTTPException(status_code=404, detail="Job not found")
    return job


async def _may_add_departments(session: AsyncSession, user: CurrentUser) -> bool:
    return await rbac.has_capability(
        session, user.tenant_id, user.role, caps.MANAGE_DEPARTMENTS, user.user_id
    )


async def _require_credit(session: AsyncSession, tenant_id: uuid.UUID) -> None:
    """The one gate on starting a new job, before any work.

    The credit gate (spec §11) is checked at the MOMENT of creation and nowhere
    else: a job created while the pool had credit stays created if the pool
    later empties. Loud and immediate, with the way out named: spec §11 is
    explicit that there is no silent failure and no degraded mode here. It is
    `entitlements.restriction_reason`'s answer, the one place a credit gate
    is worded.

    An empty Company Profile refuses nothing here (W-92): only Run AI Matching
    waits for the company's inputs (`services/evaluation_readiness`).
    """
    from app.services import entitlements  # noqa: PLC0415

    refused = await entitlements.restriction_reason(
        session, tenant_id, entitlements.ACTION_CREATE_JOB
    )
    if refused is not None:
        raise HTTPException(
            status_code=status.HTTP_402_PAYMENT_REQUIRED, detail=refused
        )


@router.post("", response_model=JobOut, status_code=status.HTTP_201_CREATED)
async def create_job(
    body: JobCreateIn,
    user: CurrentUser = Depends(require_capability(caps.CREATE_JOB)),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> JobOut:
    """Create a job as a DRAFT. Publishing is `POST /jobs/{id}/publish`.

    ALWAYS A DRAFT (Vivekium release). `publish` used to default to True and
    went live under CREATE_JOB alone, skipping the publish gate, the JD index
    and the lifecycle: every live job on pilot reached PUBLISHED that way with
    no skills anyone had saved. A body still sending `publish: true` is a 422
    naming the new flow (`schemas.jobs.JobCreateIn`), loud during the rolling
    deploy rather than a silently mislabelled draft.

    THE CREATOR IS ON THE TEAM, in their own role (`job_team.assign_creator`):
    somebody without company-wide reach would otherwise not see the job they
    just made. Active colleagues named on the form join it too
    (`job_team.sync_named`).

    THE SKILLS DRAFT STARTS HERE (CONTRACT v10). The JD is its one required
    input, so Sutra's draft is dispatched after the commit
    (`skills.after_jd_saved`); a rolled-back create dispatches nothing, and
    a JD too thin to draft from is recorded as the draft's state rather than
    refused, because the job itself was created correctly. Matching starts at
    publication.
    """
    await _require_credit(session, user.tenant_id)

    # Snapshot the company's narrative sections onto the job (spec §3.2). An
    # explicit value in the create body wins; otherwise the company profile
    # seeds it. Snapshotting — rather than always reading through — is what
    # lets a later company-profile edit leave published JDs alone.
    company_sections = await _company_sections(session, user.tenant_id)
    seeded = {
        key: (
            getattr(body, key)
            if getattr(body, key, None) is not None
            else company_sections.get(key)
        )
        for key in _JD_SECTIONS
    }
    from app.services import jd_generation

    # The document is canonical: the sections are derived from it so
    # `jd_json.skills` can never contradict what the candidate reads. The
    # schema has already refused a document that is only headings.
    document = jd_generation.strip_em_dashes(body.jd_markdown.strip())
    jd_sections = jd_generation.parse_jd_markdown(document)
    # The document has no reporting line of its own, so the parse leaves it
    # empty; the recruiter's choice from the Create Job form is stored beside
    # the derived sections rather than dropped.
    jd_sections["reporting_to"] = (
        jd_generation.strip_em_dashes((body.reporting_to or "").strip()) or None
    )

    # ── STEM / Non-STEM classification (Master Directive Part 3) ────────────
    # The AI flow passes `jd_draft_id`, and the job inherits the result that
    # was locked to the RAW AI-generated JD at generation time — the recruiter
    # edits between generate and create change nothing (Rule 3). The manual
    # path (a typed JD, no draft) is classified here, once, on the document as
    # first submitted; later PATCH edits never re-trigger it.
    from app.models.job import JDDraft
    from app.services import stem_classification

    draft = None
    if body.jd_draft_id is not None:
        draft = await session.get(JDDraft, body.jd_draft_id)
        if draft is not None and draft.tenant_id != user.tenant_id:
            draft = None  # RLS already blocks this read; keep the guard anyway
    if draft is not None:
        role_classification = draft.role_classification
        classification_confidence = draft.classification_confidence
        classification_signals = list(draft.classification_signals or [])
        classification_tentative = bool(draft.tentative or draft.engine_error)
        raw_jd_text = draft.raw_jd_text
    else:
        classified = stem_classification.classify_safe(document, body.title)
        role_classification = classified.classification
        classification_confidence = classified.confidence
        classification_signals = classified.explanation
        classification_tentative = bool(classified.tentative or classified.engine_error)
        raw_jd_text = document or None

    job = Job(
        tenant_id=user.tenant_id,
        title=body.title,
        requirement_period=body.requirement_period,
        jd_json=jd_sections,
        jd_markdown=document,
        role_classification=role_classification,
        classification_confidence=classification_confidence,
        classification_signals=classification_signals,
        classification_tentative=classification_tentative,
        credit_cost_per_report=stem_classification.credit_cost(role_classification),
        raw_jd_text=raw_jd_text,
        experience_min_years=body.experience_min_years,
        experience_max_years=body.experience_max_years,
        status=JobStatus.draft,
        created_by=user.user_id,
        about_company=seeded["about_company"],
        work_life=seeded["work_life"],
        benefits=seeded["benefits"],
        # Derived from the job level (written to the V-HINT settings below).
        # It locks with the skills at publication, see `patch_job`.
        assessment_grade=vhint_spec.ASSESSMENT_GRADE_FOR_LEVEL[body.grade],
        hiring_team_json=[member.model_dump(mode="json") for member in body.hiring_team],
        assessment_status="questions_pending_review",
        # RBAC 17's first state, written rather than left to the column default.
        # A row whose lifecycle_state is NULL is refused every state-gated
        # capability by `rbac._state_rules`, which is the safe direction and
        # also an unhelpful one for a job that was just created correctly.
        lifecycle_state=hiring_pipeline.JobLifecycleState.DRAFT.value,
        # spec-doc6 4.1: ONE correlation id, issued at job creation, traceable
        # through Sutra, Yukti, Vaada, Miti and Siddhi, and present on
        # every audit row and log line for that flow. Issued here because this
        # is where the flow starts; nothing rewrites it afterwards.
        correlation_id=f"job-{_uuid4().hex}",
    )
    # The department, through its one writer, BEFORE the insert, so the row is
    # never written outside a department-scoped creator's own department.
    await departments.assign_job_department(
        session,
        job,
        department_id=body.department_id,
        name=body.department,
        scope=await department_access.department_scope(session, user),
        may_add=await _may_add_departments(session, user),
    )
    session.add(job)
    await session.flush()
    await _write_level_and_facts(session, job, user, body, gate=False)  # owner W-61: the recruiter who creates the job states its pay and location; later edits are gated and the settings lock at the hiring manager's confirmation

    if body.requisition is not None:
        await _save_requisition(session, job, user, body.requisition)

    # Master Directive Part 2 section 5.1: EV_REQ_CREATED, emitted the moment
    # the requisition exists. Never allowed to fail the create (emit swallows).
    await telemetry_events.emit(
        session,
        tenant_id=user.tenant_id,
        event_code=telemetry_events.EV_REQ_CREATED,
        job_id=job.id,
        actor_user_id=user.user_id,
        correlation_id=job.correlation_id,
        payload={
            "title": body.title,
            "department": job.department,
            "grade": body.grade,
            "role_classification": role_classification,
        },
    )

    await job_team.assign_creator(session, job, user)
    await job_team.sync_named(session, job, user)
    await skills.after_jd_saved(session, job, actor_user_id=user.user_id)
    await record_action(
        session,
        action="job_created",
        actor_user_id=user.user_id,
        actor_role=user.role.value,
        tenant_id=user.tenant_id,
        resource_type="job",
        resource_id=job.id,
        job_id=job.id,
        correlation_id=job.correlation_id,
        new_state={"lifecycle_state": job.lifecycle_state},
        metadata={"title": body.title, "grade": body.grade},
    )
    # Load the GENERATED posting-window columns before serialising, so the
    # serialiser never triggers a lazy load in the wrong greenlet.
    await session.refresh(job)
    out = _with_public_url(job)
    if body.requisition is not None:
        out.requisition = await intelligence_requisitions.stated(session, job.id)
    return out


# ── Create Job form data + the unified JD document (2026-07-28) ──────────────

@router.get("/reporting-to-options", response_model=ReportingToOptionsOut)
async def reporting_to_options(
    _user: CurrentUser = Depends(get_current_user),
) -> ReportingToOptionsOut:
    """The "Reporting to" dropdown.

    A stable ordered list plus the "Others" escape hatch, served from the API
    so the UI does not carry a second copy that drifts. The STORED value stays
    a free string: whatever the recruiter picked, or whatever they typed under
    Others. A company with an unusual reporting title is never forced into
    somebody else's taxonomy.

    Declared BEFORE `/{job_id}` so the literal path is matched first; FastAPI
    resolves routes in declaration order and `reporting-to-options` would
    otherwise be parsed as a job UUID and 422.
    """
    return ReportingToOptionsOut(options=list(REPORTING_TO_OPTIONS))


@router.patch("/{job_id}/jd", response_model=JobDetailOut)
async def save_jd_markdown(
    job_id: uuid.UUID,
    body: JDMarkdownIn,
    user: CurrentUser = Depends(require_capability(caps.EDIT_JOB_DESCRIPTION)),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> JobDetailOut:
    """Save an edit of the unified JD document. The ONE JD edit path.

    `PATCH /jobs/{id}` no longer takes the JD and `PUT /jobs/{id}/jd` is
    deleted (Vivekium release): three writers of one text is the shape rule 5
    forbids, and the PUT left the document stale. Available at ANY time,
    before or after publish. The client asked for an
    explicit, always-visible Edit button: an AI draft has to be editable
    before it goes live, and a live posting with a typo should be fixable
    without unpublishing the role. The edit is audited every time, so the
    document's history is recoverable even though only the latest text is
    stored.

    The document is canonical, so `jd_json` is re-derived from it here. That is
    what keeps the matching pipeline, the technical question generator and the
    public apply page reading the same words the candidate reads.

    LOCKED AT PUBLICATION (build document section 9): once published, the
    document is what every candidate reads and is assessed against, so an edit
    is a 409 with the frozen sentence. Asked under the skills advisory lock,
    the lock publication's freeze takes, so an edit and a publication never
    interleave. A change made before publishing is recorded with its person
    (`job_lifecycle.record_changes_before_publish`).

    SKILLS FROM THE JD: when the job has no skill row of any kind, the save
    asks Sutra for a draft after the commit (`skills.after_jd_saved`). A JD
    edit never re-drafts skills that exist.
    """
    from app.services import jd_generation

    job = await _get_visible_job(session, user, job_id)
    await _require_not_frozen(session, job)
    before = await job_lifecycle.facts(session, job.id)
    document = jd_generation.strip_em_dashes(body.jd_markdown.strip())
    previous_length = len((job.jd_markdown or "").strip())

    job.jd_markdown = document
    sections = jd_generation.parse_jd_markdown(document)
    # `reporting_to` is not a section of the document, so re-deriving would
    # erase the value Create Job stored; it is carried across instead.
    sections["reporting_to"] = (job.jd_json or {}).get("reporting_to")
    job.jd_json = sections
    await session.flush()
    await audit(
        session,
        tenant_id=user.tenant_id,
        actor_user_id=user.user_id,
        action="job_jd_document_edited",
        target_type="job",
        target_id=job.id,
        metadata={
            "published": job.ratified_at is not None,
            "previous_length": previous_length,
            "new_length": len(document),
        },
    )
    await intelligence_requisitions.record_changes(session, job.id, actor_user_id=user.user_id)
    await job_lifecycle.record_changes_before_publish(session, job, before, actor_user_id=user.user_id)
    await skills.after_jd_saved(session, job, actor_user_id=user.user_id)
    await invalidate_public_job(job.id)
    return await _job_detail_out(session, job, user)


@router.post("/{job_id}/publish", response_model=PublishJobOut)
async def publish_job(
    job_id: uuid.UUID,
    user: CurrentUser = Depends(require_capability(caps.PUBLISH_JOB)),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> PublishJobOut:
    """Publish a drafted job and hand back its public application link.

    The ONLY way a job goes live (Vivekium release). Refused, each with a 409
    naming the fix: an archived job, a job already live (re-stamping
    `posting_start_date` would quietly restart the fixed 30-day window), a
    job missing any setup step: the JD and the saved skills
    (`_publication_blocked` names every missing one, in order), and a job
    whose requisition approval the company requires or somebody asked for
    and that is not approved (`hiring_approvals.publication_refusal`).

    PUBLICATION LOCKS THE JOB (build document section 9) and starts its 30
    days. The screen asks for confirmation before calling this.

    Matching and the JD index are dispatched AFTER the commit, so a publish
    that rolls back starts nothing.

    AUTHORIZATION IS RBAC 3's WHOLE CHAIN, run here rather than as a route
    dependency for one reason: the lifecycle refusal. A job whose skills were
    never saved is still DRAFT, and `publish_requires_finalized` answered it
    with a bare "Not permitted", which sends a recruiter to ask somebody else
    what is wrong. Tenant, ceiling, grant and assignment scope still refuse
    first and exactly as before; only a caller who passes all of them and is
    stopped by the STATE is told which setup steps are missing.

    The response carries `public_application_url`, the absolute link the copy
    popup shows for pasting into LinkedIn, Naukri or an email.
    """
    resource = await rbac.load_job_resource(session, job_id)
    if resource is None:
        raise HTTPException(status_code=404, detail="Not found")
    # The SKILLS lock first, the one every skills, JD and grade edit takes, so
    # every gate below reads committed state an edit cannot change under it.
    await locks.advisory_xact_lock(session, locks.SKILLS, job_id)
    decision = await rbac.authorize(
        session,
        rbac.Principal(user_id=user.user_id, tenant_id=user.tenant_id, role=user.role),
        caps.PUBLISH_JOB,
        resource,
    )
    job = None
    if decision.reason == "publish_requires_finalized":
        job = await _get_visible_job(session, user, job_id)
        if job.ratified_at is None and job.archived_at is None:
            blocked = await _publication_blocked(session, job)
            if blocked:
                raise HTTPException(status_code=409, detail=blocked)
    rbac.raise_for(decision, caps.PUBLISH_JOB)
    job = job or await _get_visible_job(session, user, job_id)
    await session.refresh(job)
    if job.archived_at is not None:
        raise HTTPException(
            status_code=409, detail="Restore this job before publishing it."
        )
    if job.ratified_at is not None:
        raise HTTPException(status_code=409, detail="This job is already published.")
    # ── RBAC 21: publication waits for every setup step, asked of the TABLES.
    #
    # TWO CHECKS, AND BOTH ARE LOAD-BEARING. The authorization above has
    # already refused any state earlier than FINALIZED, which only Save Skills
    # writes. This second check asks the rows themselves, because a lifecycle
    # state is a stamp like any other and a timestamp is not evidence that
    # work happened (rule 8).
    blocked = await _publication_blocked(
        session, job
    ) or await hiring_approvals.publication_refusal(session, job)
    if blocked:
        raise HTTPException(status_code=409, detail=blocked)

    previous_state = job.lifecycle_state
    # The job LOCKS as it is published, in this transaction (build document
    # section 9): every candidate answers for exactly the same job.
    try:
        await assessment_contract.freeze_at_publish(
            session, job, actor_user_id=user.user_id, actor_role=user.role.value
        )
    except assessment_contract.ContractNotReady as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from None
    await fsm.apply_direct_publish(session, job)
    # The 30 days run from publication, never from when the draft was created.
    if job.ratified_at is not None:
        job.posting_start_date = job.ratified_at
    # RBAC 17: FINALIZED -> PUBLISHED. Written here rather than inferred from
    # `ratified_at`, because 21 requires publication to RECORD the publishing
    # user, the timestamp, the published version and the job identifier, and a
    # derived state records none of them.
    job.lifecycle_state = hiring_pipeline.JobLifecycleState.PUBLISHED.value
    await session.flush()
    # Publishing moves `posting_start_date`, which regenerates the two derived
    # window columns in the database.
    await session.refresh(job)
    # The approval moment, the baseline and the position slots, unless an
    # approval step already recorded them.
    await intelligence_requisitions.approve(session, job.id, actor_user_id=user.user_id)
    await job_lifecycle.record(session, job, job_lifecycle.PUBLISHED, actor_user_id=user.user_id)
    # Only the agreed results stay: the file and text they came from go now.
    await vhint_job_settings.discard_result_sources(await vhint_job_settings.get(session, job.id))
    await invalidate_public_job(job.id)
    # The credits hook point: a report's credit cost is fixed when the job is
    # published (the credits lane adds the call here).
    # Every column in ONE insert (the 2026-09-20 audit_log rule).
    await record_action(
        session,
        action="job_published",
        actor_user_id=user.user_id,
        actor_role=user.role.value,
        tenant_id=user.tenant_id,
        resource_type="job",
        resource_id=job.id,
        job_id=job.id,
        correlation_id=job.correlation_id,
        previous_state={"lifecycle_state": previous_state},
        new_state={"lifecycle_state": job.lifecycle_state},
        metadata={
            "title": job.title,
            "public_url": public_job_url(job.id),
            # RBAC 21's four required facts. The publishing user and the
            # timestamp are the audit row's own columns.
            "published_version": job.criteria_version,
            "job_identifier": str(job.id),
        },
    )
    # Both AFTER the commit: a publish that rolls back must start nothing. AI
    # Matching starts now if the job's evaluation inputs are complete and waits
    # quietly if not; publishing never does.
    await evaluation_readiness.wake(session, job.tenant_id)
    # The JD is public and final at this point, so it becomes retrievable
    # (RPN-AI-UP-001 W2.1). At publish rather than at draft save: a draft is
    # edited repeatedly, and indexing every intermediate state would re-embed a
    # document nobody can apply to yet. `index_document` is incremental by
    # content hash, so a later edit re-embeds only the paragraphs that moved.
    dispatch_after_commit(session, "pickready.index_document", args=["jd", str(job.id)])

    out = PublishJobOut.model_validate(job)
    out.jd_markdown = jd_markdown_for(job) or None
    _attach_public_url(out, job)
    _apply_posting_window(out, job)
    # `_attach_public_url` only fills the link for a live, unarchived job, which
    # is exactly what we just made this one, so it is never blank here.
    out.public_application_url = out.public_application_url or public_job_url(job.id)
    return out


#: The setup steps publication waits for, in the order the job page walks
#: them. Each is the sentence the checklist and the 409 both render.
PUBLISH_STEP_JD = "write and save the job description"
PUBLISH_STEP_SKILLS = "save the skills"
PUBLISH_STEP_RESULTS = "confirm the five agreed results"


async def publication_missing_steps(session: AsyncSession, job: Job) -> list[str]:
    """Every setup step still missing before `job` may be published, in order.

    Asked of the TABLES, never of the lifecycle: the JD from the document
    itself, and the skills from the saved stamp AND the hidden context
    (`assessment_contract.skills_saved`), so "publishable" and "freezable"
    can never disagree. Leadership Intelligence is never a step: it shapes
    ranking and the assessment, not whether a job may go live (W-54).
    """
    missing: list[str] = []
    if not jd_generation.has_publishable_jd(job):
        missing.append(PUBLISH_STEP_JD)
    if not await assessment_contract.skills_saved(session, job.id):
        missing.append(PUBLISH_STEP_SKILLS)
    if await vhint_job_settings.agreed_results_refusal(session, job):
        missing.append(PUBLISH_STEP_RESULTS)
    return missing


async def _publication_blocked(session: AsyncSession, job: Job) -> str | None:
    """RBAC 21's precondition as ONE sentence naming EVERY missing step.

    None when nothing blocks. Naming all of them rather than the first is the
    2026-09-23 lesson: telling somebody about the first of three means three
    round trips.
    """
    missing = await publication_missing_steps(session, job)
    if not missing:
        return None
    if len(missing) == 1:
        steps = missing[0]
    else:
        steps = ", ".join(missing[:-1]) + " and " + missing[-1]
    return f"Before this job can be published, {steps}."


@router.post("/{job_id}/close", response_model=JobOut)
async def close_job(
    job_id: uuid.UUID,
    body: JobCloseIn,
    user: CurrentUser = Depends(require_capability(caps.CLOSE_JOB)),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> JobOut:
    """Workflow Gate 8: stop the posting because the requirement was met.

    The 30 days are the LONGEST a posting runs, never the shortest. A client
    who fills the role on day 18 says so here, and from that instant the public
    link 404s, the job leaves every candidate's board and no new application is
    accepted.

    SUPERSEDED IN PART, 2026-09-18 (vivekium C5, owner-ruled final): this
    docstring used to promise "the reports ... continue exactly as before".
    They do not. Closing the job now PERMANENTLY ERASES its assessment data,
    the V-HINT analyses, the Tatva scores and the transcripts, because Stage B
    consent item 3 told every assessed candidate exactly that would happen.
    `erasure.job_closure_erasure` says precisely what goes and what stays
    (the ranked list, the pipeline history, the billing record and the
    consent records all remain). THERE IS NO REOPEN, so this deletion is as
    final as the closure itself; the confirmation UI must say so.

    SUPERSEDED AGAIN, 2026-09-22 (change request 22, owner ruling), and the
    part that reverses is WHEN. Closure no longer deletes anything. It
    WITHHOLDS: the employer and the recruiter lose access at this instant, the
    data is retained for thirty days, and
    `pickready.purge_closed_job_assessments` deletes it permanently at the end
    of that window. The owner's reason is this docstring's own next paragraph:
    there is no reopen, so an immediate irreversible delete left a misclick, a
    wrong job id and a dispute raised the following week with nothing to
    examine. The candidate's promise is unchanged and still kept, which is why
    the window has a hard end rather than an operator's discretion.
    `services/job_assessment_retention` owns the whole lifecycle, the access
    gate and the dispute path.

    WHY IT IS `publish_job` AND NOT A NEW CAPABILITY. Opening a posting to the
    public and closing it again are the same authority over the same thing, and
    a capability with no seeding migration is half a change (the product has
    shipped that mistake once and every dashboard control answered 403 for a
    whole phase). Whoever may publish this job may close it.

    REMOVING THE CLOSE (build document section 9). Within the job's 30 days
    `POST /jobs/{id}/remove-close` continues the same job with the days it has
    left, and its withheld records are readable again. After the 30 days the
    job can only be activated as a new job. Closing never stops the 30 days.
    """
    job = await _get_visible_job(session, user, job_id)
    if job.closed_at is not None:
        raise HTTPException(
            status_code=409,
            detail=(
                "This job is already closed. Closing it again would restamp "
                "the moment it stopped taking applications."
            ),
        )
    if job.ratified_at is None:
        raise HTTPException(
            status_code=409,
            detail=(
                "This job has never been published, so there is no posting to "
                "close. Archive the draft instead."
            ),
        )
    reason = (body.reason or "").strip() or None
    # The closure STARTS the clock, in the same transaction, so a close that
    # rolls back schedules nothing and a close that commits can never leave
    # the data reachable.
    await job_assessment_retention.close_posting(
        session, job, reason=reason, at=datetime.now(timezone.utc)
    )
    await invalidate_public_job(job.id)
    await audit(
        session,
        tenant_id=user.tenant_id,
        actor_user_id=user.user_id,
        action=job_assessment_retention.ACTION_PENDING_DELETION,
        target_type="job",
        target_id=job.id,
        metadata=job_assessment_retention.describe(job).as_json(),
    )
    await audit(
        session,
        tenant_id=user.tenant_id,
        actor_user_id=user.user_id,
        action="job_closed",
        target_type="job",
        target_id=job.id,
        metadata={
            "title": job.title,
            "closed_at": job.closed_at.isoformat(),
            # Recorded because "why did this requisition stop" is the question
            # the audit log exists to answer, and the client typed the answer.
            "reason": reason,
        },
    )
    await job_lifecycle.record(session, job, job_lifecycle.CLOSED, actor_user_id=user.user_id)
    await _notify_applicants_of_closure(session, job)
    dispatch_after_commit(session, "pickready.send_closure_emails", args=[str(job.id)])
    logger.info("jobs.closed job_id=%s by=%s", job.id, user.user_id)
    return _with_public_url(job)


async def _lifecycle(
    call: Callable[..., Awaitable[None]], session: AsyncSession, job: Job, user: CurrentUser
) -> JobOut:
    try:
        await call(session, job, actor_user_id=user.user_id)
    except job_lifecycle.LifecycleRefused as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from None
    await invalidate_public_job(job.id)
    await session.refresh(job)
    return _with_public_url(job)


@router.post("/{job_id}/put-on-hold", response_model=JobOut)
async def hold_job(
    job_id: uuid.UUID,
    user: CurrentUser = Depends(require_capability(caps.CLOSE_JOB)),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> JobOut:
    """Put the job on hold. A candidate who has not started cannot start and
    nothing new is sent; one already taking it can finish. The 30 days go on."""
    job = await _get_visible_job(session, user, job_id)
    return await _lifecycle(job_lifecycle.hold, session, job, user)


@router.post("/{job_id}/remove-hold", response_model=JobOut)
async def remove_job_hold(
    job_id: uuid.UUID,
    user: CurrentUser = Depends(require_capability(caps.CLOSE_JOB)),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> JobOut:
    """Within the 30 days the same job continues with the days it has left.
    After them, 409 with the sentence that offers Activate as new job."""
    job = await _get_visible_job(session, user, job_id)
    return await _lifecycle(job_lifecycle.remove_hold, session, job, user)


@router.post("/{job_id}/remove-close", response_model=JobOut)
async def remove_job_close(
    job_id: uuid.UUID,
    user: CurrentUser = Depends(require_capability(caps.CLOSE_JOB)),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> JobOut:
    """Within the 30 days the same closed job continues with the days it has
    left. After them, 409 with the sentence that offers Activate as new job."""
    job = await _get_visible_job(session, user, job_id)
    return await _lifecycle(job_lifecycle.remove_close, session, job, user)


@router.post("/{job_id}/activate-as-new", response_model=JobOut, status_code=status.HTTP_201_CREATED)
async def activate_job_as_new(
    job_id: uuid.UUID,
    user: CurrentUser = Depends(require_capability(caps.CREATE_JOB)),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> JobOut:
    """After its 30 days, copy the job into a new draft with a new reference,
    linked to it, carrying its candidates. The team may change it before
    publishing it for a fresh 30 days. Needs `create_job` and authority over
    the earlier job (`close_job` or `manage_job_team` on it); a new job needs
    credit to start, as Create Job does."""
    job = await _get_visible_job(session, user, job_id)
    # Authority over the EARLIER job, not only the right to create one.
    if not (
        await job_access.allows(session, user, caps.CLOSE_JOB, job.id)
        or await job_access.allows(session, user, caps.MANAGE_JOB_TEAM, job.id)
    ):
        raise HTTPException(
            status_code=403, detail="You may not activate this job as a new job."
        )
    await _require_credit(session, user.tenant_id)
    try:
        successor = await job_lifecycle.activate_as_new(session, job, actor=user)
    except job_lifecycle.LifecycleRefused as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from None
    except job_team.TeamRefused as exc:
        raise HTTPException(status_code=403, detail=exc.detail) from None
    await record_action(
        session,
        action="job_activated_as_new",
        actor_user_id=user.user_id,
        actor_role=user.role.value,
        tenant_id=user.tenant_id,
        resource_type="job",
        resource_id=successor.id,
        job_id=successor.id,
        correlation_id=successor.correlation_id,
        new_state={"lifecycle_state": successor.lifecycle_state},
        metadata={"earlier_job_id": str(job.id)},
    )
    return _with_public_url(successor)


async def _notify_applicants_of_closure(session: AsyncSession, job: Job) -> None:
    """Tell everyone with a live application that the role has closed.

    They applied and are now waiting for an answer that is not coming through
    the usual route. Leaving them to work it out from a link that stopped
    working is the exact silence the Updates feed exists to end.

    THREE EXCLUSIONS, ALL DELIBERATE. Archived links are not live applications.
    Terminal ones (`rejected`, `joined`) have already had their outcome, and a
    closure notice after a rejection reads as a second rejection. `sourced`
    rows never applied, so there is nothing for them to be told the end of --
    and telling somebody a role closed when they did not know it was open is
    only confusing.

    One statement rather than a row-by-row loop: a popular posting has hundreds
    of applicants and this runs inside the request that closed the job.
    """
    from app.services import candidate_updates  # noqa: PLC0415

    template = candidate_updates.TEMPLATES[candidate_updates.JOB_CLOSED]
    tenant_name = (
        await session.execute(select(Tenant.name).where(Tenant.id == job.tenant_id))
    ).scalar_one_or_none()
    body = template.body.format(
        job=job.title or "this role",
        company=tenant_name or "the hiring team",
        link_id="",
        job_id="",
    )
    await session.execute(
        text(
            """
            INSERT INTO candidate_updates
                (id, candidate_id, tenant_id, job_id, job_candidate_link_id,
                 kind, title, body, link_path, emailed)
            SELECT gen_random_uuid(), l.candidate_id, l.tenant_id, l.job_id,
                   l.id, :kind, :title, :body,
                   '/portal/applications?application=' || l.id::text,
                   COALESCE(c.email, '') <> ''
              FROM job_candidate_links l
              JOIN candidates c ON c.id = l.candidate_id
             WHERE l.job_id = :job_id
               AND l.archived_at IS NULL
               AND l.status NOT IN ('sourced', 'rejected', 'joined')
            """
        ),
        {
            "kind": template.kind,
            "title": template.title,
            "body": body,
            "job_id": str(job.id),
        },
    )


def _retention_out(job: Job) -> AssessmentRetentionOut:
    """One serializer for all three retention routes.

    The refusal sentence travels from `job_assessment_retention` rather than
    being written here, so the screen, the 410 body and the gate can never
    disagree about what a closed job's records are: one author, the rule
    `components/permission-notice.tsx` already follows on the other side.
    """
    state = job_assessment_retention.describe(job)
    return AssessmentRetentionOut(
        state=state.state,
        closed_at=state.closed_at,
        purge_due_at=state.purge_due_at,
        purged_at=state.purged_at,
        dispute_open=state.dispute_open,
        days_remaining=state.days_remaining,
        message=state.message(),
        dispute_reason=(
            job.assessment_dispute_reason if state.dispute_open else None
        ),
    )


@router.get(
    "/{job_id}/assessment-retention", response_model=AssessmentRetentionOut
)
async def assessment_retention(
    job_id: uuid.UUID,
    user: CurrentUser = Depends(require_capability(caps.VIEW_REVIEW_SCREEN)),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> AssessmentRetentionOut:
    """Where this job's assessment data is in its thirty day lifecycle.

    Readable by anyone who may open the review screen, DELIBERATELY WIDER than
    the dispute capability that can act on it. A recruiter who clicks into a
    closed job and finds the report gone has to be told what happened and by
    when it can still be recovered; answering that question only to the person
    who can already recover it would leave everybody else with a 410 and no
    explanation, which is the exact silence the Updates feed exists to end.

    It carries no candidate detail and no count of assessed people, only
    dates. See `AssessmentRetentionOut`.
    """
    job = await _get_visible_job(session, user, job_id)
    return _retention_out(job)


@router.post(
    "/{job_id}/assessment-dispute", response_model=AssessmentRetentionOut
)
async def open_assessment_dispute(
    job_id: uuid.UUID,
    body: AssessmentDisputeIn,
    user: CurrentUser = Depends(
        require_capability(caps.RETRIEVE_DISPUTED_ASSESSMENT)
    ),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> AssessmentRetentionOut:
    """THE DISPUTE PATH: the one way back into a closed job's assessment data.

    It is an UNLOCK rather than a second reader, and that is rule 5 doing the
    design. A dispute endpoint that returned the report itself would be a
    second V-HINT serializer, a second transcript pager and a second set of
    no-numbers decisions, and the day the two disagreed the recruiter and the
    disputing party would be reading different documents about the same
    person. Instead this records the dispute on the job, and the existing
    report, PDF and transcript routes answer again for a caller who holds this
    capability, through the one gate in
    `job_assessment_retention.require_readable`.

    IT DOES NOT EXTEND THE THIRTY DAYS. The window is a promise made to the
    candidate as well as to the employer, and a dispute that could push the
    deletion out would let an unresolved argument keep a person's assessment
    alive indefinitely. A dispute opened on day twenty nine has one day, and
    the response says so in `days_remaining`.

    Refused once the data is gone, with the server's own sentence: offering to
    open a dispute over records that no longer exist would be a control that
    can only ever disappoint.
    """
    job = await _get_visible_job(session, user, job_id)
    state = job_assessment_retention.describe(job)
    if state.state == job_assessment_retention.STATE_LIVE:
        raise HTTPException(
            status_code=409,
            detail=(
                "This job is still open, so its assessment records are "
                "available in the normal way."
            ),
        )
    if not state.retrievable:
        raise HTTPException(status_code=status.HTTP_410_GONE, detail=state.message())
    previous = _retention_out(job).model_dump(mode="json")
    now = datetime.now(timezone.utc)
    job.assessment_dispute_opened_at = now
    job.assessment_dispute_opened_by = user.user_id
    job.assessment_dispute_reason = body.reason
    await session.flush()
    await record_action(
        session,
        action=job_assessment_retention.ACTION_DISPUTE_OPENED,
        actor_user_id=user.user_id,
        actor_role=user.role.value,
        tenant_id=user.tenant_id,
        resource_type="job",
        resource_id=job.id,
        job_id=job.id,
        previous_state=previous,
        new_state=_retention_out(job).model_dump(mode="json"),
        # The opener's own words, recorded with the act rather than beside it.
        metadata={"reason": body.reason},
    )
    logger.info(
        "jobs.assessment_dispute_opened job_id=%s by=%s", job.id, user.user_id
    )
    return _retention_out(job)


@router.delete(
    "/{job_id}/assessment-dispute", response_model=AssessmentRetentionOut
)
async def close_assessment_dispute(
    job_id: uuid.UUID,
    user: CurrentUser = Depends(
        require_capability(caps.RETRIEVE_DISPUTED_ASSESSMENT)
    ),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> AssessmentRetentionOut:
    """Lock the records again once the dispute is settled.

    Exists because the unlock otherwise runs to the end of the window by
    default, and an access grant nobody can hand back is one people stop
    treating as exceptional. Closing a dispute that is not open is a no-op
    rather than a 409: the end state the caller asked for is the end state
    they get, and refusing it would only encourage a retry loop.
    """
    job = await _get_visible_job(session, user, job_id)
    if job.assessment_dispute_opened_at is None:
        return _retention_out(job)
    previous = _retention_out(job).model_dump(mode="json")
    job.assessment_dispute_opened_at = None
    job.assessment_dispute_opened_by = None
    # The reason is KEPT. It is why the records were read, and clearing it
    # would leave the audit trail as the only place a reviewer could find out,
    # which is exactly why the columns exist in the first place.
    await session.flush()
    await record_action(
        session,
        action=job_assessment_retention.ACTION_DISPUTE_CLOSED,
        actor_user_id=user.user_id,
        actor_role=user.role.value,
        tenant_id=user.tenant_id,
        resource_type="job",
        resource_id=job.id,
        job_id=job.id,
        previous_state=previous,
        new_state=_retention_out(job).model_dump(mode="json"),
    )
    logger.info(
        "jobs.assessment_dispute_closed job_id=%s by=%s", job.id, user.user_id
    )
    return _retention_out(job)


@router.get(
    "/setup/status-hygiene",
    response_model=status_hygiene.StatusHygieneSummary,
)
async def status_hygiene_precheck(
    user: CurrentUser = Depends(require_capability(caps.CREATE_JOB)),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> status_hygiene.StatusHygieneSummary:
    """Operational Hygiene pre-check for new Job Setup.

    Provenance: add-features-specdoc (2026-09-05), "Operational Hygiene".
    Lists this tenant's earlier jobs (closed, or past their posting window)
    that still carry applications in a non-terminal pipeline stage, so the
    Create Job screen can remind the team to finish deciding them.

    DELIBERATELY ADVISORY. The locked owner decision is a strong reminder and
    never a hard block: an urgent hire must not stall on unrelated old-job
    cleanup. Nothing here is wired into POST /jobs as a gate, and nothing may
    be -- a non-empty summary changes what the recruiter is TOLD, never what
    they may do. Behind CREATE_JOB because it exists solely to precede that
    action, and inventing a new capability for a read the creator already
    implies would be a seeding migration for nothing.
    """
    return await status_hygiene.unresolved_summary(
        session,
        user.tenant_id,
        scope=await job_access.scope(session, user, caps.VIEW_COMPANY_JOBS),
    )


@router.post("/{job_id}/archive", response_model=JobOut)
async def archive_job(
    job_id: uuid.UUID,
    user: CurrentUser = Depends(require_capability(caps.DELETE_JOB)),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> JobOut:
    """Safely close a job without deleting applications or audit history."""
    job = await _get_visible_job(session, user, job_id)
    if job.archived_at is None:
        job.archived_at = datetime.now(timezone.utc)
        await session.flush()
        await vhint_job_settings.clear_pasted_results(session, job.id)
        await intelligence_events.on_job_stopped(
            session, job.id, intelligence_requisitions.SLOT_JOB_ARCHIVED, actor_user_id=user.user_id
        )
        # Video of an assessment nobody started is not kept (O-C1).
        schedule_once_after_commit(session, "pickready.purge_assessment_media", job.archived_at)
        await invalidate_public_job(job.id)
        await audit(
            session,
            tenant_id=user.tenant_id,
            actor_user_id=user.user_id,
            action="job_archived",
            target_type="job",
            target_id=job.id,
        )
    return _with_public_url(job)


@router.post("/{job_id}/restore", response_model=JobOut)
async def restore_job(
    job_id: uuid.UUID,
    user: CurrentUser = Depends(require_capability(caps.DELETE_JOB)),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> JobOut:
    job = await _get_visible_job(session, user, job_id)
    if job.archived_at is not None:
        job.archived_at = None
        await session.flush()
        if job.closed_at is None:
            await intelligence_requisitions.reopen(
                session, job.id, actor_user_id=user.user_id, reason="The job was restored"
            )
            await intelligence_events.on_restored(session, job_id=job.id)
        await invalidate_public_job(job.id)
        await audit(
            session,
            tenant_id=user.tenant_id,
            actor_user_id=user.user_id,
            action="job_restored",
            target_type="job",
            target_id=job.id,
        )
    return _with_public_url(job)


@router.get("", response_model=list[JobOut])
async def list_jobs(
    include_archived: bool = Query(default=False),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=100, ge=1, le=200),
    user: CurrentUser = Depends(require_capability(caps.VIEW_COMPANY_JOBS)),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> list[JobOut]:
    """One page of the tenant's jobs, newest first.

    Bounded rather than 25-by-default: this list is what the Jobs page renders
    in full and what the job pickers elsewhere in the portal read, so a hard 25
    would silently hide jobs from a dropdown. 100 keeps the response small while
    staying above any realistic single-screen need, and `skip` is there for the
    customers who outgrow it.
    """
    scope = await job_access.scope(session, user, caps.VIEW_COMPANY_JOBS)
    stmt = (
        select(Job)
        .where(
            Job.tenant_id == user.tenant_id,
            scope.clause(Job),
        )
        # `id` makes the order total so a page boundary cannot drop a job that
        # shares a created_at with its neighbour.
        .order_by(Job.created_at.desc(), Job.id)
        .offset(skip)
        .limit(limit)
    )
    if not include_archived:
        stmt = stmt.where(Job.archived_at.is_(None))
    access = await job_access.load(session, user)
    if not _can_see_pre_ratified(access):  # FR-3.4 (terminal marker)
        stmt = stmt.where(or_(Job.ratified_at.isnot(None), Job.id.in_(access.assignments)))
    rows = (await session.execute(stmt)).scalars().all()
    return [_with_public_url(j) for j in rows]


@router.get("/{job_id}/evaluation-readiness", response_model=Readiness)
async def get_evaluation_readiness(
    job_id: uuid.UUID,
    user: CurrentUser = Depends(require_capability(caps.VIEW_COMPANY_JOBS)),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> Readiness:
    """What AI Matching still needs on this job, checked now. Reads only."""
    return await evaluation_readiness.check(
        session, await _get_visible_job(session, user, job_id)
    )


@router.get("/{job_id}", response_model=JobDetailOut)
async def get_job(
    job_id: uuid.UUID,
    user: CurrentUser = Depends(require_capability(caps.VIEW_COMPANY_JOBS)),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> JobDetailOut:
    """Full JD for the job detail page, including the three narrative sections
    resolved through the per-job override -> company profile chain (spec §3.1)."""
    job = await _get_visible_job(session, user, job_id)
    return await _job_detail_out(session, job, user)


#: The metadata fields locked with the JD at publication (build document
#: section 9): what a candidate applied to, and the grade that decides every
#: candidate's question budget. Everything else on `PATCH /jobs/{id}`
#: (the company narrative, the proctoring policy, the department and the
#: requirement period) stays editable.
FROZEN_METADATA_FIELDS: tuple[str, ...] = (
    "title",
    "experience_min_years",
    "experience_max_years",
    "grade",
)


async def _require_not_frozen(session: AsyncSession, job: Job) -> None:
    """409 with the frozen sentence when the job is frozen. Nothing written.

    Takes the SKILLS advisory lock first, the lock publication's freeze takes,
    so the answer cannot go stale before the caller's write: either the
    freeze lands after this write, and the snapshot carries it, or it landed
    before, and the write is refused.
    """
    await locks.advisory_xact_lock(session, locks.SKILLS, job.id)
    try:
        await assessment_contract.require_unlocked(session, job.id)
    except assessment_contract.SkillsLocked as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=exc.detail) from exc


def _frozen_changes(job: Job, body: JobPatchIn) -> list[str]:
    """The frozen fields this PATCH would CHANGE. A value equal to the current
    one is not a change and is not refused."""
    current = {
        "title": job.title,
        "experience_min_years": job.experience_min_years,
        "experience_max_years": job.experience_max_years,
        "grade": job.assessment_grade,
    }
    sent = body.model_fields_set
    # The frozen thing is the assessment grade the level implies: Entry Level
    # to Junior changes no candidate's question budget.
    asked = {
        name: getattr(body, name) for name in FROZEN_METADATA_FIELDS if name in sent
    }
    if asked.get("grade") is not None:
        asked["grade"] = vhint_spec.ASSESSMENT_GRADE_FOR_LEVEL[asked["grade"]]
    return [
        name
        for name, value in asked.items()
        if not (name in ("title", "grade") and value is None)
        and value != current[name]
    ]


@router.patch("/{job_id}", response_model=JobDetailOut)
async def patch_job(
    job_id: uuid.UUID,
    body: JobPatchIn,
    user: CurrentUser = Depends(require_capability(caps.EDIT_JOB_DESCRIPTION)),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> JobDetailOut:
    """Partial edit of a job's METADATA from the job page (spec §3.1).

    True PATCH semantics: a field the caller did not send is untouched. For the
    three narrative sections that distinction carries meaning: sending
    `about_company: null` CLEARS the per-job override so the job falls back to
    the company profile, which is different from not mentioning the field.
    `model_fields_set` is what separates them.

    The JD itself is NOT edited here: `PATCH /jobs/{id}/jd` is its one path.

    LOCKED AT PUBLICATION (build document section 9): the title, the
    experience band and the grade are what a candidate applied to, and the
    grade decides every candidate's question budget, so once the job is
    published a CHANGE to any of them is a 409 with the frozen sentence, asked
    of the snapshot TABLE under the lock publication's freeze takes. A value equal to the
    current one is not a change. The company narrative, the proctoring policy,
    the department and the requirement period stay editable.
    """
    job = await _get_visible_job(session, user, job_id)
    sent = body.model_fields_set

    if _frozen_changes(job, body):
        await _require_not_frozen(session, job)
    before = await job_lifecycle.facts(session, job.id)

    if "title" in sent and body.title is not None:
        job.title = body.title
    if "department" in sent or "department_id" in sent:
        await departments.assign_job_department(
            session,
            job,
            department_id=body.department_id,
            name=body.department,
            scope=await department_access.department_scope(session, user),
            may_add=await _may_add_departments(session, user),
        )
    if "requirement_period" in sent:
        job.requirement_period = body.requirement_period
    for field in ("experience_min_years", "experience_max_years"):
        if field in sent:
            setattr(job, field, getattr(body, field))
    await _write_level_and_facts(session, job, user, body)
    if "hiring_team" in sent:
        job.hiring_team_json = [
            member.model_dump(mode="json") for member in (body.hiring_team or [])
        ]
        await job_team.sync_named(session, job, user)
    for key in _JD_SECTIONS:
        if key in sent:
            setattr(job, key, getattr(body, key))

    await session.flush()
    if body.requisition is not None:
        if not await _may_edit_requisition(session, user, job.id):
            raise HTTPException(status_code=403, detail=REQUISITION_REFUSAL)
        await _save_requisition(session, job, user, body.requisition)
    else:
        await intelligence_requisitions.record_changes(session, job.id, actor_user_id=user.user_id)
    await job_lifecycle.record_changes_before_publish(session, job, before, actor_user_id=user.user_id)
    await audit(
        session,
        tenant_id=user.tenant_id,
        actor_user_id=user.user_id,
        action="job_patched",
        target_type="job",
        target_id=job.id,
        metadata={"fields": sorted(sent), "grade": job.assessment_grade},
    )
    await invalidate_public_job(job.id)
    return await _job_detail_out(session, job, user)


@router.get("/{job_id}/candidates", response_model=RankedCandidatesOut)
async def list_job_candidates(
    job_id: uuid.UUID,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=job_candidates.PAGE_SIZE, ge=1, le=job_candidates.MAX_PAGE_SIZE),
    include_archived: bool = Query(default=False),
    profile_age: str | None = Query(
        default=None,
        pattern="^(old|new)$",
        description="Narrow to Old Profiles (applied before the current posting window) or New Profiles.",
    ),
    source_type: str | None = Query(
        default=None,
        pattern="^(applied|sourced|databank)$",
        description="Narrow to one Type of Procurement.",
    ),
    stage: str | None = Query(
        default=None,
        alias="status",
        description="Narrow to one pipeline stage (a status from the pipeline order).",
    ),
    ai_match: str | None = Query(
        default=None,
        description="Narrow to one AI Match grade word.",
    ),
    search: str | None = Query(
        default=None,
        max_length=100,
        description="Narrow to candidates whose name contains this text (the header search's link).",
    ),
    user: CurrentUser = Depends(require_capability(caps.VIEW_REVIEW_SCREEN)),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> RankedCandidatesOut:
    """The Candidates list (build document 2026-12-27, section 10): one row per
    person, seven columns in words, ten to a page.

    Finished V-HINT Analyses first by their Overall Analysis grade, then the
    candidates under process, then those not invited by AI Match, then name
    and id: a TOTAL order, so page boundaries stay stable. No number appears
    in the response (D3). `under_process` is counted over the whole job.
    """
    from app.services import hiring_pipeline, rating

    if stage is not None and stage not in hiring_pipeline.PIPELINE_ORDER:
        raise HTTPException(status_code=422, detail="Unknown pipeline stage.")
    if ai_match is not None and ai_match not in rating.GRADES:
        raise HTTPException(status_code=422, detail="Unknown AI Match grade.")
    access = await job_access.load(session, user)
    grades_visible = access.allows(caps.VIEW_CANDIDATE_RATINGS, job_id)
    if ai_match is not None and not grades_visible:
        # A filter answers "who has this grade" as plainly as the column does.
        raise HTTPException(
            status_code=403, detail=f"Missing capability: {caps.VIEW_CANDIDATE_RATINGS}"
        )
    job = await _get_visible_job(session, user, job_id)
    result = await job_candidates.ranked_candidates(
        session,
        job.id,
        page=page,
        page_size=page_size,
        include_archived=include_archived,
        profile_age_filter=profile_age,
        source_type_filter=source_type,
        status_filter=stage,
        grade_filter=ai_match,
        name_filter=search,
        grades_visible=grades_visible,
    )
    return RankedCandidatesOut(
        job_id=job.id,
        results=[RankedCandidateOut.model_validate(row) for row in result.rows],
        total=result.total,
        page=result.page,
        page_size=result.page_size,
        total_pages=result.total_pages,
        has_next=result.has_next,
        has_previous=result.has_previous,
        range_start=result.range_start,
        range_end=result.range_end,
        under_process=result.under_process,
    )


@router.get("/{job_id}/candidates/invitable", response_model=InvitableOut)
async def invitable_candidates(
    job_id: uuid.UUID,
    user: CurrentUser = Depends(require_capability(caps.SEND_OUTREACH)),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> InvitableOut:
    """Send assessments' Select all: every candidate the email can go to, best
    AI Match first. Ids only."""
    job = await _get_visible_job(session, user, job_id)
    await job_access.require_route(session, user, caps.SEND_OUTREACH, {"job_id": job.id})
    return InvitableOut(link_ids=await job_candidates.invitable_link_ids(session, job.id))


@router.get("/{job_id}/candidates/compare", response_model=CompareOut)
async def compare_candidates(
    job_id: uuid.UUID,
    link_ids: list[uuid.UUID] = Query(default=[]),
    user: CurrentUser = Depends(require_capability(caps.VIEW_CANDIDATE_REPORTS)),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> CompareOut:
    """Compare 2 to 10 finished V-HINT Analyses (section 10): name, Overall
    Analysis grade and the main reason, Very High to Low then by name. No
    total, rank or "best candidate". Uses no credits."""
    job = await _get_visible_job(session, user, job_id)
    await job_access.require_route(session, user, caps.VIEW_CANDIDATE_REPORTS, {"job_id": job.id})
    try:
        rows = await job_candidates.compare(session, job.id, link_ids)
    except job_candidates.CompareRefused as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None
    return CompareOut(results=[CompareRowOut.model_validate(row) for row in rows])


@router.post("/{job_id}/candidates/{link_id}/review", response_model=ReviewProfileOut)
async def review_profile(
    job_id: uuid.UUID,
    link_id: uuid.UUID,
    user: CurrentUser = Depends(require_capability(caps.VIEW_REVIEW_SCREEN)),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> ReviewProfileOut:
    """Record that a recruiter opened a candidate's detail view.

    This is the precise trigger the credit spec asks for (§3.2): the FIRST time
    a recruiter opens an OLD Profile — one carried over from a previous posting
    window — costs a bulk-rate 3 sub-units (20 reviews per credit). Opening a
    New Profile costs nothing; opening the same Old Profile again costs nothing,
    because `old_profile_reviews` is UNIQUE on (link, reviewer) and 20-per-credit
    only means anything if a re-read is free.

    Moving an Old Profile into a live assessment is NOT this event — that goes
    through the invitation route and is charged at the standard rate, exactly
    like a fresh candidate.
    """
    job = await _get_visible_job(session, user, job_id)
    row = (
        await session.execute(
            select(JobCandidateLink).where(
                JobCandidateLink.id == link_id,
                JobCandidateLink.job_id == job.id,
                JobCandidateLink.tenant_id == user.tenant_id,
            )
        )
    ).scalars().first()
    if row is None:
        raise HTTPException(status_code=404, detail="Application not found")

    age = job_candidates.profile_age(row.created_at, job.posting_start_date, job.ratified_at)
    if age != job_candidates.PROFILE_AGE_OLD:
        return ReviewProfileOut(profile_age=age, charged=False, subunits_charged=0)

    marker = OldProfileReview(
        tenant_id=user.tenant_id, job_candidate_link_id=row.id, reviewer_user_id=user.user_id
    )
    try:
        async with session.begin_nested():
            session.add(marker)
            await session.flush()
    except IntegrityError:
        # This reviewer has opened this profile before. Already paid for.
        return ReviewProfileOut(profile_age=age, charged=False, subunits_charged=0)

    # The old-profile rate is FLAT across STEM and non-STEM (Part 5 §2.1 only
    # differentiates full and partial reports); the classification is passed
    # for the ledger's audit trail, not the price.
    charged = await credits.consume(
        session,
        tenant_id=user.tenant_id,
        event_type=EVENT_OLD_PROFILE_REVIEW,
        idempotency_key=f"old-profile-review:{row.id}:{user.user_id}",
        job_candidate_link_id=row.id,
        metadata={"job_id": str(job.id)},
        role_classification=job.role_classification,
    )
    return ReviewProfileOut(
        profile_age=age,
        charged=charged,
        subunits_charged=CONSUMPTION_SUBUNITS[EVENT_OLD_PROFILE_REVIEW] if charged else 0,
    )


@router.put("/{job_id}/compensation", response_model=JobDetailOut)
async def set_compensation(
    job_id: uuid.UUID,
    body: CompensationIn,
    user: CurrentUser = Depends(require_capability(caps.ADD_COMPENSATION)),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> JobDetailOut:
    """HR adds compensation post-ratification (FR-4.1)."""
    job = await _get_visible_job(session, user, job_id)
    if job.ratified_at is None:
        raise HTTPException(status_code=409, detail="Compensation is added after ratification (FR-4.1)")
    job.compensation_json = body.compensation
    await session.flush()
    await audit(session, tenant_id=user.tenant_id, actor_user_id=user.user_id,
                action="job_compensation_set", target_type="job", target_id=job.id)
    return await _job_detail_out(session, job, user)


# ── AI JD generation (FR-3.3 Path A) ─────────────────────────────────────────

@router.post("/generate-jd", response_model=JDGenerateOut)
async def generate_jd(
    body: JDGenerateIn,
    user: CurrentUser = Depends(require_capability(caps.CREATE_JOB)),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> JDGenerateOut:
    """Draft the unified JD document from the recruiter's brief (FR-3.3).

    Returns ONE Markdown document, `jd_markdown`, with seven fixed sections,
    plus `jd`, the per-section projection parsed straight back out of it. The
    recruiter edits the document and only then publishes.

    The pre-2026-07-28 top-level section keys are still emitted (see
    JDGenerateOut), so a client that has not been rebuilt keeps working.

    The generator itself degrades rather than failing: an outage produces a
    template document the recruiter can edit. What CANNOT be degraded here is
    not reaching the generator at all, which is answered 503, because an empty
    draft returned for an unreachable agent would present "we could not ask"
    as "this is what it wrote".

    THE CREDIT GATE RUNS FIRST (Vivekium release). It used to run only at
    `POST /jobs`, AFTER the model had already been paid to write a draft the
    recruiter could then never save. It is asked here BEFORE the writer is
    reached, with the same sentence.
    """
    await ai_writer.require_capacity(user.tenant_id)
    await _require_credit(session, user.tenant_id)
    brief = {
        "title": body.title,
        "skills": body.skill_list(),
        "duties": body.duties,
        "experience_min_years": body.experience_min_years,
        "experience_max_years": body.experience_max_years,
        "grade": body.grade,
        "reporting_to": body.reporting_to,
        "department": body.department,
    }
    # No transaction or connection is held while the model writes (REL-D12):
    # the reads commit, the model is asked, and the draft is written in a new
    # transaction under the company's scope, where the credit is asked again.
    # Private input the public text must never repeat; never sent to the model.
    private = await leadership_context.private_statements(session, user.tenant_id)
    await session.commit()
    try:
        generated = await jd_generation.generate_jd_document(brief, private)
    except jd_generation.PrivateInputInPublicText as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None
    async with tenant_transaction(user, after=session) as fresh:
        await _require_credit(fresh, user.tenant_id)
        return await _record_jd_draft(fresh, user, body, generated)


async def _record_jd_draft(
    session: AsyncSession, user: CurrentUser, body: JDGenerateIn, generated: dict
) -> JDGenerateOut:
    """The drafted JD's classification, its `jd_drafts` row and its audit."""
    # ── STEM classification, at THIS moment (Master Directive Part 3 §3) ────
    # Runs on the raw AI draft before the recruiter sees it, is persisted
    # server-side, and is what the created job inherits. The recruiter's later
    # edits never re-trigger it (Rule 3), and nothing the client sends can
    # change it (Rule 2) — job creation references the row by id only.
    from app.models.job import JDDraft
    from app.services import stem_classification

    result = stem_classification.classify_safe(generated["jd_markdown"], body.title)
    draft = JDDraft(
        tenant_id=user.tenant_id,
        created_by=user.user_id,
        title=body.title,
        raw_jd_text=generated["jd_markdown"],
        role_classification=result.classification,
        classification_confidence=result.confidence,
        stem_score=result.stem_score,
        classification_signals=result.explanation,
        tentative=result.tentative,
        engine_error=result.engine_error,
    )
    session.add(draft)
    await session.flush()

    await audit(session, tenant_id=user.tenant_id, actor_user_id=user.user_id,
                action="job_jd_generated", target_type="job", target_id=None,
                metadata={
                    "title": body.title,
                    "generated_by_ai": generated.get("generated_by_ai", True),
                    "experience_min_years": body.experience_min_years,
                    "experience_max_years": body.experience_max_years,
                    "jd_draft_id": str(draft.id),
                    "role_classification": result.classification,
                    "classification_confidence": result.confidence,
                    "classification_tentative": result.tentative,
                    "classification_engine_error": result.engine_error,
                })
    return JDGenerateOut(
        jd_markdown=generated["jd_markdown"],
        jd=generated["jd"],
        generated_by_ai=bool(generated.get("generated_by_ai", True)),
        jd_draft_id=draft.id,
        role_classification=result.classification,
        credit_cost_per_report=float(result.credit_cost_per_report),
    )


# ── Upload Candidate Data Bank (2026-07-28) ──────────────────────────────────

def _placeholder_email(job_id: uuid.UUID, sha_or_name: str) -> str:
    """A stable, obviously-fake address for a resume that carries no email.

    Rejecting the file would be worse: the resume is still a real candidate the
    recruiter wants ranked, and an unreachable address is a data-quality
    problem a human can fix later. The row is flagged `identified: false` in
    the response so it is visible rather than silent. The local part is derived
    from the file's content hash, so re-uploading the same file finds the same
    candidate instead of creating a duplicate every time.
    """
    token = "".join(ch for ch in sha_or_name.lower() if ch.isalnum())[:24] or "unknown"
    return f"{_PLACEHOLDER_LOCAL_PREFIX}{job_id.hex[:8]}.{token}{PLACEHOLDER_EMAIL_DOMAIN}"


#: The two halves of a placeholder address, as constants, because the
#: invitation route has to RECOGNISE one. Mailing `@placeholder.invalid` sends
#: nothing, bounces nowhere, and writes an `email_log` row claiming a candidate
#: was contacted -- so the recruiter would be told the invitation went out and
#: would never hear back, with nothing anywhere explaining why.
_PLACEHOLDER_LOCAL_PREFIX = "databank+"
PLACEHOLDER_EMAIL_DOMAIN = "@placeholder.invalid"


def is_placeholder_email(email: str | None) -> bool:
    """True when this address was invented for a resume that carried none."""
    return bool(email) and str(email).endswith(PLACEHOLDER_EMAIL_DOMAIN)


async def _store_one_databank_resume(
    session: AsyncSession,
    user: CurrentUser,
    job: Job,
    upload_id: uuid.UUID,
    reader: reading.Reader,
) -> DatabankUploadResultOut:
    """Link one resume, uploaded straight to storage and checked on arrival
    (rebuild phase 3, task 3.7), to the job. Never raises."""
    from app.services import direct_uploads, object_storage, resume_parsing, resume_storage

    try:
        verified = await direct_uploads.claim(upload_id, kind="sourced-resume", user=user)
    except HTTPException as exc:
        return DatabankUploadResultOut(
            filename="resume", ok=False, error=_detail_message(exc)
        )
    filename = verified.filename
    asset = resume_storage.asset_from_upload(verified)
    try:
        data = await run_in_threadpool(object_storage.get_bytes, verified.key)
    except object_storage.ObjectStorageError:
        return DatabankUploadResultOut(
            filename=filename, ok=False,
            error="This file could not be read back from storage. Please retry it.",
        )

    # Cheap, local identity read so a candidate row can exist NOW. The real
    # parse (LLM extraction + embedding) is still a background task and still runs
    # afterwards; nothing slow happens in this request (claude.md rule 4).
    try:
        identity = await run_in_threadpool(
            resume_parsing.extract_contact_identity, data, filename, reader
        )
    except reading.DocumentRefused as exc:
        return DatabankUploadResultOut(filename=filename, ok=False, error=str(exc))
    email = identity.get("email")
    identified = bool(email)
    if not identified:
        email = _placeholder_email(job.id, verified.sha256)

    candidate = await candidate_identity.find_canonical_by_email(session, email)
    if candidate is None:
        candidate = Candidate(
            tenant_id=user.tenant_id,
            email=email,
            full_name=identity.get("full_name"),
            phone=identity.get("phone"),
        )
        session.add(candidate)
        await session.flush()
    elif (
        not candidate.full_name
        and identity.get("full_name")
        # Never write onto a record this tenant does not own (SEC-A06).
        and candidate.tenant_id == user.tenant_id
    ):
        candidate.full_name = identity["full_name"]

    existing = (
        await session.execute(
            select(JobCandidateLink).where(
                JobCandidateLink.job_id == job.id,
                JobCandidateLink.candidate_id == candidate.id,
            )
        )
    ).scalars().first()
    if existing is not None:
        return DatabankUploadResultOut(
            filename=filename, ok=False, email=email, identified=identified,
            candidate_id=candidate.id,
            error="This candidate is already linked to this job.",
        )

    profile = Profile(candidate_id=candidate.id, source_tenant_id=user.tenant_id)
    resume_storage.apply_resume_asset(profile, asset)
    session.add(profile)
    await session.flush()
    if candidate.main_profile_id is None:
        candidate.main_profile_id = profile.id

    link = JobCandidateLink(
        tenant_id=user.tenant_id,
        job_id=job.id,
        candidate_id=candidate.id,
        profile_id=profile.id,
        # `source` is the older retrieval marker; `source_type` is the
        # procurement tag the job page renders. Both say databank here.
        source=LinkSource.databank,
        source_type=SOURCE_TYPE_DATABANK,
    )
    # Gate 5. NOT `applied`: the recruiter moved a file out of their own
    # databank, and the person has not read this job, wanted it, or answered a
    # single question about their notice period. `sourced` has exactly one
    # forward edge, `applied`, which the candidate takes themselves in the
    # portal, so nothing here can invite them to an assessment or shortlist
    # them by mistake. `start_sourced` also writes the history row this path
    # used to skip (audit Part 1 #5).
    await hiring_pipeline.start_sourced(
        session,
        link,
        actor_user_id=user.user_id,
        remarks="Uploaded to the job from the recruitment team's databank",
    )
    # Master Directive Part 2 section 5.1: EV_PROFILE_SUBMIT for a profile
    # entering the pipeline via the databank upload path.
    await telemetry_events.emit(
        session,
        tenant_id=user.tenant_id,
        event_code=telemetry_events.EV_PROFILE_SUBMIT,
        job_id=job.id,
        candidate_id=candidate.id,
        job_candidate_link_id=link.id,
        actor_user_id=user.user_id,
        correlation_id=job.correlation_id,
        payload={"source": SOURCE_TYPE_DATABANK},
    )
    return DatabankUploadResultOut(
        filename=filename, ok=True, email=email, identified=identified,
        candidate_id=candidate.id, profile_id=profile.id, link_id=link.id,
    )


def _detail_message(exc: HTTPException) -> str:
    """Flatten resume_storage's {message, retryable} detail into one string."""
    detail = exc.detail
    if isinstance(detail, dict):
        return str(detail.get("message") or "This file could not be stored.")
    return str(detail)


@router.post(
    "/{job_id}/candidates/databank",
    response_model=DatabankUploadOut,
    status_code=status.HTTP_201_CREATED,
)
async def upload_databank_candidates(
    job_id: uuid.UUID,
    upload_ids: list[uuid.UUID] = Form(...),
    user: CurrentUser = Depends(require_capability(caps.UPLOAD_RESUMES)),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> DatabankUploadOut:
    """Upload Candidate Data Bank: up to 25 resumes in one request.

    PARTIAL SUCCESS IS THE CONTRACT. Each file is handled on its own, inside
    its own savepoint, and every file gets a result row, so one corrupt PDF
    costs the recruiter that one file and not the other 24: a file that fails
    after writing a row rolls back its own rows and leaves the others and the
    request transaction intact. Nothing here parses a resume inline: each
    accepted file enqueues the existing `parse_resume` task AFTER the commit,
    so no parse can start on a row the request then rolls back. The parse
    dispatches `pickready.yukti_score_profile`, which reads that one link
    against the job's saved skills; a job-wide AI Matching run here would
    re-read every other candidate on the job to rank the new ones.

    Databank candidates go through IDENTICAL AI parsing, embedding, matching
    and assessment to applied and sourced candidates. `source_type` is a tag
    for display and filtering; no behaviour anywhere branches on it.

    (claude.md rule 7 still holds and is untouched: it exempts databank
    profiles from the EMPLOYER VERIFICATION flow, which keys off `source`, and
    the questionnaire it once named no longer exists.)

    Gated on the existing UPLOAD_RESUMES capability, which all three flat staff
    roles already hold. No new capability is invented for this.
    """
    job = await _get_visible_job(session, user, job_id)
    if job.archived_at is not None:
        raise HTTPException(
            status_code=409, detail="Restore this job before uploading candidates."
        )

    if not upload_ids:
        raise HTTPException(status_code=400, detail="Select at least one resume file.")
    if len(upload_ids) > MAX_DATABANK_FILES:
        # Refused whole, before a single byte is stored: a truncated batch that
        # reports success is worse than an honest rejection.
        raise HTTPException(
            status_code=400,
            detail=(
                f"Upload up to {MAX_DATABANK_FILES} resumes at a time. "
                f"You selected {len(upload_ids)}."
            ),
        )

    results: list[DatabankUploadResultOut] = []
    deadline = time.monotonic() + DATABANK_SECONDS
    with reading.Reader(deadline=deadline) as reader:  # one process for the whole batch
        for upload_id in upload_ids:
            if time.monotonic() >= deadline:
                results.append(
                    DatabankUploadResultOut(filename="resume", ok=False, error=NOT_REACHED)
                )
                continue
            try:
                async with session.begin_nested():
                    results.append(
                        await _store_one_databank_resume(
                            session, user, job, upload_id, reader
                        )
                    )
            except Exception as exc:  # noqa: BLE001 -- one bad file, not a failed batch
                logger.warning(
                    "databank.file_failed job_id=%s upload_id=%s error=%s",
                    job_id, upload_id, type(exc).__name__,
                )
                results.append(
                    DatabankUploadResultOut(
                        filename="resume",
                        ok=False,
                        error="This file could not be processed. Please retry it.",
                    )
                )

    created = [r for r in results if r.ok]
    for result in created:
        dispatch_after_commit(
            session, "pickready.parse_resume", args=[str(result.profile_id)]
        )

    await audit(
        session,
        tenant_id=user.tenant_id,
        actor_user_id=user.user_id,
        action="databank_candidates_uploaded",
        target_type="job",
        target_id=job.id,
        metadata={
            "received": len(upload_ids),
            "created": len(created),
            "failed": len(results) - len(created),
        },
    )
    return DatabankUploadOut(
        job_id=job.id,
        received=len(upload_ids),
        created=len(created),
        failed=len(results) - len(created),
        results=results,
    )


@router.get(
    "/{job_id}/candidates/databank/reading",
    response_model=DatabankReadingsOut,
    response_model_exclude_none=True,
)
async def databank_reading(
    job_id: uuid.UUID,
    profile_id: list[uuid.UUID] = Query(default=[], max_length=MAX_DATABANK_FILES),
    user: CurrentUser = Depends(require_capability(caps.UPLOAD_RESUMES)),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> DatabankReadingsOut:
    """What the AI is doing with each resume just uploaded to this job.

    Polled by the upload screen until every reading has ended. Only resumes
    linked to THIS job are answered, so a profile id from elsewhere reads as
    nothing rather than as somebody else's resume.
    """
    job = await _get_visible_job(session, user, job_id)
    linked = set(
        (
            await session.execute(
                select(JobCandidateLink.profile_id).where(
                    JobCandidateLink.job_id == job.id,
                    JobCandidateLink.profile_id.in_(profile_id),
                )
            )
        ).scalars()
    ) if profile_id else set()
    return DatabankReadingsOut(
        readings=[
            DatabankReadingOut(
                profile_id=pid, activity=await resume_parsing.reading_activity(pid)
            )
            for pid in dict.fromkeys(profile_id)
            if pid in linked
        ]
    )


@router.post(
    "/{job_id}/candidates/databank/invite",
    response_model=DatabankInviteOut,
    status_code=status.HTTP_202_ACCEPTED,
)
async def invite_databank_candidates(
    job_id: uuid.UUID,
    body: DatabankInviteIn,
    user: CurrentUser = Depends(require_capability(caps.SEND_OUTREACH)),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> DatabankInviteOut:
    """Workflow section 12: ask sourced candidates to sign in and apply.

    WHAT THIS DOES NOT DO, AND THAT IS THE POINT. It does not move anybody into
    the pipeline, create an application, or start an assessment. Gate 5 says a
    databank candidate is not an applicant until they complete the flow
    themselves, so all this does is send an email. The link goes to the public
    application page for this job; the candidate signs in, finishes their
    profile, answers the mandatory fields and applies, exactly like anybody who
    found the role on their own.

    That is also why there is no invitation STATE. The candidate's stage stays
    `sourced` until they apply, and `email_log` already records who was written
    to, when, and with what copy -- a second stage meaning "we emailed them"
    would be a stage nothing can leave except by the same edge, and it would
    let a recruiter mistake having sent an email for having got a reply.

    Every skip is REPORTED. A batch that silently drops the unreachable rows
    tells the recruiter twenty invitations went out when eleven did.
    """
    job = await _get_visible_job(session, user, job_id)
    window = job_posting.describe(job)
    if not window.is_active:
        # The link in the mail would 404. Sending it anyway is worse than
        # refusing: the candidate acts on it, fails, and blames themselves.
        raise HTTPException(
            status_code=409,
            detail=(
                "This job is not open to applications right now, so an "
                "invitation would link to a page the candidate cannot use."
            ),
        )

    rows = (
        await session.execute(
            select(JobCandidateLink, Candidate)
            .join(Candidate, Candidate.id == JobCandidateLink.candidate_id)
            .where(
                JobCandidateLink.job_id == job.id,
                JobCandidateLink.id.in_(body.link_ids),
            )
        )
    ).all()
    by_id = {link.id: (link, candidate) for link, candidate in rows}

    tenant = await session.get(Tenant, job.tenant_id)
    company_name = tenant.name if tenant else "our team"
    application_link = public_job_url(job.id)

    results: list[DatabankInviteResultOut] = []
    queued: list[uuid.UUID] = []
    for link_id in body.link_ids:
        found = by_id.get(link_id)
        if found is None:
            results.append(
                DatabankInviteResultOut(
                    link_id=link_id,
                    invited=False,
                    reason="This candidate is not on this job.",
                )
            )
            continue
        link, candidate = found
        if link.status != hiring_pipeline.SOURCED:
            results.append(
                DatabankInviteResultOut(
                    link_id=link_id,
                    invited=False,
                    candidate_name=candidate.full_name,
                    reason=(
                        "This candidate has already applied, so there is "
                        "nothing to invite them to."
                    ),
                )
            )
            continue
        if is_placeholder_email(candidate.email) or not candidate.email:
            results.append(
                DatabankInviteResultOut(
                    link_id=link_id,
                    invited=False,
                    candidate_name=candidate.full_name,
                    reason=(
                        "No email address was found on this resume, so there "
                        "is nowhere to send the invitation. Add one on the "
                        "candidate before inviting them."
                    ),
                )
            )
            continue

        if await candidate_identity.company_account_email(
            session, candidate.email, tenant_id=job.tenant_id
        ):
            results.append(
                DatabankInviteResultOut(
                    link_id=link_id,
                    invited=False,
                    candidate_name=candidate.full_name,
                    reason=candidate_identity.COMPANY_ACCOUNT_DETAIL,
                )
            )
            continue

        log_id = await _queue_databank_invitation(
            session,
            user,
            job=job,
            link=link,
            candidate=candidate,
            company_name=company_name,
            application_link=application_link,
        )
        queued.append(log_id)
        results.append(
            DatabankInviteResultOut(
                link_id=link_id,
                invited=True,
                candidate_name=candidate.full_name,
            )
        )

    await audit(
        session,
        tenant_id=user.tenant_id,
        actor_user_id=user.user_id,
        action="databank_candidates_invited",
        target_type="job",
        target_id=job.id,
        metadata={
            "requested": len(body.link_ids),
            "invited": len(queued),
            "skipped": len(body.link_ids) - len(queued),
        },
    )
    return DatabankInviteOut(
        job_id=job.id,
        requested=len(body.link_ids),
        invited=len(queued),
        skipped=len(body.link_ids) - len(queued),
        results=results,
    )


async def _queue_databank_invitation(
    session: AsyncSession,
    user: CurrentUser,
    *,
    job: Job,
    link: JobCandidateLink,
    candidate: Candidate,
    company_name: str,
    application_link: str,
) -> uuid.UUID:
    """Draft one invitation and queue it through the one outbox writer.

    `email_outbox.queue_candidate_email` records the `email_log` row, threads
    it into the tenant's conversation with the candidate (a person sent it),
    resolves the tenant's default sender and dispatches the send AFTER the
    commit, so a rolled-back request sends nothing. It is NOT keyed to a
    status change, because no status changes.
    """
    from app.models.email_log import EMAIL_TYPE_DATABANK_INVITATION  # noqa: PLC0415
    from app.services import email_outbox, lifecycle_email  # noqa: PLC0415

    draft = lifecycle_email.draft(
        EMAIL_TYPE_DATABANK_INVITATION,
        {
            "candidate_name": candidate.full_name or "Sir or Madam",
            "job_title": job.title,
            "company_name": company_name,
            "application_link": application_link,
        },
    )
    log = await email_outbox.queue_candidate_email(
        session,
        tenant_id=job.tenant_id,
        email_type=EMAIL_TYPE_DATABANK_INVITATION,
        recipient_email=candidate.email,
        candidate_id=candidate.id,
        job_id=job.id,
        link_id=link.id,
        subject=draft["subject"],
        body=draft["body"],
        generated_by_ai=draft["generated_by_ai"],
        edited_by_human=False,
        sent_by=user.user_id,
        candidate_name=candidate.full_name,
    )
    if log is None:
        # No dedupe key is passed, so the insert cannot be skipped as a
        # duplicate; None here means the outbox contract changed underneath.
        raise RuntimeError(
            f"the databank invitation for link {link.id} was not queued"
        )
    # The Updates feed. This is the ONE kind that exists for a candidate with
    # no application, which is exactly the person most likely to miss the
    # email: they have never heard of us, so our address has no history in
    # their inbox and every spam filter is against us.
    await candidate_updates.record(
        session,
        kind=candidate_updates.INVITED_TO_APPLY,
        candidate_id=candidate.id,
        tenant_id=job.tenant_id,
        job_id=job.id,
        link_id=link.id,
        job_title=job.title,
        company_name=company_name,
        emailed=True,
    )
    return log.id


# ── Public (unauthenticated) published-job read (FR-3.4) ─────────────────────

@router.get(
    "/public/{job_id}",
    response_model=PublicJobOut,
    # Per address: unauthenticated, so the only caller identity is the IP.
    dependencies=[Depends(rate_limit("public_job", limit=30, window=60))],
)
async def get_public_job(
    job_id: uuid.UUID,
    session: AsyncSession = Depends(get_public_db, scope="function"),
) -> PublicJobOut:
    """Canonical PUBLIC read of a published job — powers the open application
    page reached via app.vivekium.com/apply/{job_uuid}. Unauthenticated, but ONLY returns
    PUBLISHED jobs (`ratified_at` set) and ONLY public fields (title, JD,
    company name) — no internal ATS data leaks. 404 for any unpublished or
    unknown id (never reveal existence).

    Cached for 10 minutes. This is the highest-volume read in the product — a
    job link pasted into LinkedIn is fetched by everyone who scrolls past it —
    and every hit otherwise costs a job read, a tenant read, a company-profile
    read and a markdown render. The write paths (JD edit, publish, archive)
    invalidate it, so the author sees their own change at once.

    Only the SUCCESSFUL payload is cached. A 404 is never stored: the two ways
    to get one are "not published yet" and "window just closed", and both flip
    on a schedule that a stale negative entry would fight with.
    """
    cache_key = cache.key("public-job", job_id)
    cached = await cache.get(cache_key)
    if cached is not None:
        return PublicJobOut.model_validate(cached)

    job = await session.get(Job, job_id)
    if (
        job is None
        or job.ratified_at is None
        or job.archived_at is not None
    ):
        raise HTTPException(status_code=404, detail="Job not found")
    # Spec Rule 2: an externally shared link (Naukri, LinkedIn, a forwarded
    # email) works for the 30-day active window and 404s afterwards — including
    # throughout the grace period, which is scoped to people who already
    # applied and grants nothing to an anonymous visitor.
    if not job_posting.public_link_active(
        job.posting_start_date, job.posting_end_date, closed_at=job.closed_at
    ):
        raise HTTPException(
            status_code=404, detail="This job posting has expired"
        )
    company = (
        await session.execute(
            select(Tenant.name, Tenant.logo_sha256).where(Tenant.id == job.tenant_id)
        )
    ).first()
    out = PublicJobOut.model_validate(job)
    _attach_facts(out, job)
    out.company_name = company.name if company else None
    out.company_logo_url = company_logo.public_path(
        job.tenant_id, company.logo_sha256 if company else None
    )
    # The unified document is what the candidate reads. A job written before
    # 2026-07-28 has none stored, so one is rendered from its sections rather
    # than showing an applicant a blank description.
    out.jd_markdown = jd_markdown_for(job) or None
    resolved, _ = resolve_jd_sections(
        job, await _company_sections(session, job.tenant_id)
    )
    out.about_company = resolved["about_company"]
    out.work_life = resolved["work_life"]
    out.benefits = resolved["benefits"]
    await cache.set(cache_key, out.model_dump(mode="json"), ttl=cache.TTL_JOB_DESCRIPTION)
    return out

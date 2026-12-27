"""Job setup: the setup checklist, the posting preview and the Skills step.

Mounted under `/api/v2/assessments`, the prefix these URLs always had.
The Tatva matrix editor (`/framework` and its six siblings) and the Matching
category editor are DELETED (Vivekium release, owner decision D1); the Skills
step replaces both, over `services/skills`, and what a candidate is assessed
against is `services/assessment_contract`.

AUTHORIZATION, ROUTE BY ROUTE, AND WHY IT IS NOT ONE DEPENDENCY
---------------------------------------------------------------
Every bucket of a job's skills is written under its OWN capability
(`capabilities.SKILL_BUCKET_CAPABILITY`), and which bucket a write touches is
in the BODY (an add) or on the ROW (a rename, a move, a remove). A route
dependency cannot see either, so the skills writes carry a flat gate as their
dependency (`require_capability(VIEW_COMPANY_JOBS)`: may this person work on
jobs at all) and then run RBAC 3's WHOLE chain in the handler through
`_require`, the SAME `rbac.authorize` call every other job route uses: tenant,
the 24 ceiling (the Recruiter's NEVER cells), the grant, assignment scope, and
the lifecycle rules, including `skills_locked`.

* add, paste: the target bucket's capability.
* rename, remove: the capability of the bucket the skill is in.
* move: the source AND the target bucket's capability.
* draft: all three bucket capabilities, because a draft writes all three.
* save: `finalize_role_definition` AND all three bucket capabilities.

The read routes use `require_capability(VIEW_COMPANY_JOBS)`, the flat question
every sibling read of a job asks (tenant boundary by RLS and `_staff_job`), and
resolve `can_edit` / `can_save` for
THIS person on THIS job with the same `_decide` calls the writes enforce with,
so the screen and the API cannot disagree.

A FROZEN JOB ANSWERS 409 WITH THE FROZEN SENTENCE, NOT 403
----------------------------------------------------------
Once the job is published, the JD and the skills are the contract (build
document section 9; the first genuine application until 2026-12-28). `rbac` refuses the
skill capabilities with reason `skills_locked`, and `_require` turns exactly
that reason into 409 with the frozen sentence
(`assessment_contract.FROZEN_DETAIL`, dated): a freeze is a STATE of the job,
not a permission the person lacks, and "Not permitted" would send them to ask
an administrator for a grant nobody can give. The services re-check inside
the skills advisory lock, because a publication can land between the
decision and the write.

THE FINAL JOB POSTING
---------------------
`GET /jobs/{id}/posting-preview` is what the candidate-facing posting says,
for the recruiter before publishing: the JD and the company narrative. Never
the Must-have, Nice-to-have and Behavioural skills: they are the hiring team's own
working (owner 2026-12-20, W-56), and what a candidate reads
about skills is what the JD says.
"""
from __future__ import annotations

import logging
import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import CurrentUser, get_tenant_db, require_capability
from app.models.assessment import JobCompetency
from app.models.job import Job
from app.schemas.assessments import (
    JobSetupOut,
    PostingPreviewOut,
    SkillAddIn,
    SkillBucketPermissionsOut,
    SkillBucketsOut,
    SkillBulkAddIn,
    SkillOut,
    SkillPatchIn,
    SkillsDraftIn,
    SkillsOut,
)
from app.services import (
    assessment_contract,
    evaluation_readiness,
    hiring_approvals,
    jd_generation,
    job_access,
    rbac,
    skills,
)
from app.services import capabilities as caps
from app.services.hiring import pipeline_halt

logger = logging.getLogger(__name__)

router = APIRouter()


# ── Shared helpers ───────────────────────────────────────────────────────────


async def _staff_job(session: AsyncSession, user: CurrentUser, job_id: uuid.UUID) -> Job:
    job = await session.get(Job, job_id)
    if job is None or job.tenant_id != user.tenant_id:
        raise HTTPException(status_code=404, detail="Job not found")
    await job_access.require_job(session, user, job.id)
    return job


def _principal(user: CurrentUser) -> rbac.Principal:
    return rbac.Principal(user_id=user.user_id, tenant_id=user.tenant_id, role=user.role)


async def _resource(session: AsyncSession, job: Job) -> rbac.Resource:
    resource = await rbac.load_job_resource(session, job.id)
    if resource is None:
        raise HTTPException(status_code=404, detail="Job not found")
    return resource


async def _decide(
    session: AsyncSession, user: CurrentUser, capability: str, resource: rbac.Resource
) -> rbac.Authorization:
    return await rbac.authorize(session, _principal(user), capability, resource)


async def _require(
    session: AsyncSession, user: CurrentUser, capability: str, resource: rbac.Resource
) -> None:
    """RBAC 3's whole chain for one capability, with the lock answered as 409."""
    decision = await _decide(session, user, capability, resource)
    if decision.reason == "skills_locked":
        detail = await assessment_contract.frozen_reason(
            session, uuid.UUID(str(resource.job_id))
        )
        if detail is None:
            # `rbac` read a snapshot that this read cannot see: the two answers
            # come from one table in one transaction, so this is a defect.
            raise RuntimeError(f"job {resource.job_id} is locked with no readable snapshot")
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=detail)
    rbac.raise_for(decision, capability)


def _bucket_capability(bucket: str) -> str:
    capability = caps.SKILL_BUCKET_CAPABILITY.get(bucket)
    if capability is None:
        raise HTTPException(status_code=422, detail=f"{bucket!r} is not a skills bucket.")
    return capability


async def _skill_row(session: AsyncSession, job: Job, skill_id: uuid.UUID) -> JobCompetency:
    """The active skill on THIS job, or the same 404 the service would give."""
    row = await session.get(JobCompetency, skill_id)
    if row is None or row.job_id != job.id or not row.is_active:
        raise HTTPException(status_code=404, detail="That skill is not on this job.")
    return row


def _skills_error(exc: Exception) -> HTTPException:
    """One mapping for every refusal the skills service raises.

    Each `SkillsError` carries its own status and a sentence the reviewer
    reads verbatim. A frozen job is 409 with the dated frozen sentence. A halted pipeline stage
    is 503 naming the stage (`pipeline_halt.http_detail`), because an operator
    kill switch is not the reviewer's doing and not something they can fix by
    editing.
    """
    if isinstance(exc, skills.SkillsError):
        return HTTPException(status_code=exc.http_status, detail=exc.detail)
    if isinstance(exc, assessment_contract.SkillsLocked):
        return HTTPException(status_code=status.HTTP_409_CONFLICT, detail=exc.detail)
    if isinstance(exc, pipeline_halt.PipelineHalted):
        return HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=pipeline_halt.http_detail(exc),
        )
    raise TypeError(f"not a skills refusal: {type(exc).__name__}")


_SKILLS_REFUSALS = (
    skills.SkillsError,
    assessment_contract.SkillsLocked,
    pipeline_halt.PipelineHalted,
)


async def _skills_out(session: AsyncSession, user: CurrentUser, job: Job) -> SkillsOut:
    """The Skills step for THIS person on THIS job. Names and states only."""
    view = await skills.view(session, job)
    resource = await _resource(session, job)
    can_edit = {
        bucket: (await _decide(session, user, capability, resource)).allowed
        for bucket, capability in caps.SKILL_BUCKET_CAPABILITY.items()
    }
    can_finalize = (
        await _decide(session, user, caps.FINALIZE_ROLE_DEFINITION, resource)
    ).allowed
    return SkillsOut(
        job_id=job.id,
        draft_status=view.draft_status,
        draft_error=view.draft_error,
        saved=view.saved,
        locked=view.locked,
        max_per_bucket=view.max_per_bucket,
        human_authored_names=list(view.human_authored_names),
        blocking_reason=view.blocking_reason,
        buckets=SkillBucketsOut(
            **{
                bucket: [
                    SkillOut(
                        id=entry.id,
                        name=entry.name,
                        source=entry.source,
                    )
                    for entry in view.buckets.get(bucket, ())
                ]
                for bucket in skills.BUCKETS
            }
        ),
        can_edit=SkillBucketPermissionsOut(**can_edit),
        can_save=can_finalize and all(can_edit.values()),
        frozen_reason=view.frozen_reason,
        draft_blocked_reason=view.draft_blocked_reason,
    )


async def _after_skills_write(job: Job) -> None:
    """The public posting shows the SAVED skills, so any write that can change
    them (or un-save them) drops the cached public page. Everyone but the
    author is bounded by the page's TTL anyway; this is so the author sees
    their own change at once, the rule every other posting edit follows."""
    from app.api.jobs import invalidate_public_job  # noqa: PLC0415

    await invalidate_public_job(job.id)


# ── The setup checklist ──────────────────────────────────────────────────────


@router.get("/jobs/{job_id}/setup", response_model=JobSetupOut)
async def get_job_setup(
    job_id: uuid.UUID,
    user: CurrentUser = Depends(require_capability(caps.VIEW_COMPANY_JOBS)),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> JobSetupOut:
    """Where a job stands on its way to publication and to candidates.

    READS ONLY. The retired setup GET dispatched a matrix compile from a read,
    before the commit; nothing here writes or dispatches. A lost skills
    draft READS as failed (derived, never written), and
    `pickready.reconcile_job_setup` is what repairs a lost draft.
    """
    # Imported here: `api.jobs` owns the publish gate and imports nothing from
    # this module, and the one sentence the checklist and the 409 both show
    # must come from the one function that decides it.
    from app.api.jobs import _publication_blocked  # noqa: PLC0415

    job = await _staff_job(session, user, job_id)
    draft_status, _draft_error = skills.effective_draft_state(job)
    frozen_at = await assessment_contract.frozen_since(session, job.id)
    frozen = frozen_at is not None
    published = job.ratified_at is not None
    return JobSetupOut(
        job_id=job.id,
        jd_ready=jd_generation.has_publishable_jd(job),
        skills_draft_status=draft_status,
        skills_saved=await assessment_contract.skills_saved(session, job.id),
        skills_locked=frozen,
        grade_locked=frozen,
        published=published,
        ready_for_candidates=job.assessment_status == skills.READY_FOR_CANDIDATES,
        publish_blocked_reason=(
            None if published else (
                await _publication_blocked(session, job)
                or await hiring_approvals.publication_refusal(session, job)
            )
        ),
        frozen=frozen,
        frozen_at=frozen_at,
        frozen_reason=(
            assessment_contract.frozen_detail(frozen_at) if frozen_at is not None else None
        ),
    )


def experience_band(low: int | None, high: int | None) -> str | None:
    """The experience band in the words the posting prints, or None.

    Years of experience are a requirement of the role, not an assessment
    signal, so the number is printed the way the JD itself prints it.
    """
    if low is not None and high is not None:
        return f"{low} to {high} years"
    if low is not None:
        return f"at least {low} years"
    if high is not None:
        return f"up to {high} years"
    return None


@router.get("/jobs/{job_id}/posting-preview", response_model=PostingPreviewOut)
async def get_posting_preview(
    job_id: uuid.UUID,
    user: CurrentUser = Depends(require_capability(caps.VIEW_COMPANY_JOBS)),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> PostingPreviewOut:
    """The Final Job Posting as the candidate will read it (CONTRACT v10).

    READS ONLY, and carries no skill matrix (W-56): `skills_saved` says only
    whether the hiring team has finished its own.
    """
    # Imported here for the reason `get_job_setup` gives.
    from app.api.jobs import (  # noqa: PLC0415
        _company_sections,
        _publication_blocked,
        jd_markdown_for,
        live_job_url,
        resolve_jd_sections,
    )
    from app.models.tenant import Tenant  # noqa: PLC0415

    job = await _staff_job(session, user, job_id)
    resolved, _overridden = resolve_jd_sections(
        job, await _company_sections(session, job.tenant_id)
    )
    tenant = await session.get(Tenant, job.tenant_id)
    frozen_at = await assessment_contract.frozen_since(session, job.id)
    published = job.ratified_at is not None
    return PostingPreviewOut(
        job_id=job.id,
        title=job.title,
        department=job.department,
        job_level=job.job_level,
        pay_min_inr=job.vhint_settings.pay_min_inr if job.vhint_settings else None,
        pay_max_inr=job.vhint_settings.pay_max_inr if job.vhint_settings else None,
        work_mode=job.vhint_settings.work_mode if job.vhint_settings else None,
        work_location=job.vhint_settings.work_location if job.vhint_settings else None,
        experience_band=experience_band(job.experience_min_years, job.experience_max_years),
        jd_markdown=jd_markdown_for(job) or None,
        company_name=tenant.name if tenant is not None else None,
        about_company=resolved["about_company"],
        work_life=resolved["work_life"],
        benefits=resolved["benefits"],
        skills_saved=await assessment_contract.skills_saved(session, job.id),
        published=published,
        public_application_url=live_job_url(job),
        publish_blocked_reason=(
            None if published else (
                await _publication_blocked(session, job)
                or await hiring_approvals.publication_refusal(session, job)
            )
        ),
        frozen=frozen_at is not None,
        frozen_at=frozen_at,
        frozen_reason=(
            assessment_contract.frozen_detail(frozen_at) if frozen_at is not None else None
        ),
    )



# ── The Skills step ──────────────────────────────────────────────────────────


@router.get("/jobs/{job_id}/skills", response_model=SkillsOut)
async def get_skills(
    job_id: uuid.UUID,
    user: CurrentUser = Depends(require_capability(caps.VIEW_COMPANY_JOBS)),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> SkillsOut:
    job = await _staff_job(session, user, job_id)
    return await _skills_out(session, user, job)


@router.post("/jobs/{job_id}/skills", response_model=SkillsOut)
async def add_skill(
    job_id: uuid.UUID,
    body: SkillAddIn,
    user: CurrentUser = Depends(require_capability(caps.VIEW_COMPANY_JOBS)),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> SkillsOut:
    """Add one skill to a bucket. Re-adding a removed name revives its row;
    adding a name that is already there changes nothing."""
    job = await _staff_job(session, user, job_id)
    await _require(session, user, _bucket_capability(body.bucket), await _resource(session, job))
    try:
        await skills.add(session, job, body.bucket, body.name, actor_user_id=user.user_id)
    except _SKILLS_REFUSALS as exc:
        raise _skills_error(exc) from exc
    await _after_skills_write(job)
    await evaluation_readiness.wake(session, user.tenant_id)
    return await _skills_out(session, user, job)


@router.post("/jobs/{job_id}/skills/bulk", response_model=SkillsOut)
async def add_skills_bulk(
    job_id: uuid.UUID,
    body: SkillBulkAddIn,
    user: CurrentUser = Depends(require_capability(caps.VIEW_COMPANY_JOBS)),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> SkillsOut:
    """"Paste a list". All or nothing against the limit: a paste that would
    take the bucket past its limit is refused whole, naming how many fit."""
    job = await _staff_job(session, user, job_id)
    await _require(session, user, _bucket_capability(body.bucket), await _resource(session, job))
    try:
        await skills.add_many(
            session, job, body.bucket, body.names, actor_user_id=user.user_id
        )
    except _SKILLS_REFUSALS as exc:
        raise _skills_error(exc) from exc
    await _after_skills_write(job)
    await evaluation_readiness.wake(session, user.tenant_id)
    return await _skills_out(session, user, job)


@router.patch("/jobs/{job_id}/skills/{skill_id}", response_model=SkillsOut)
async def edit_skill(
    job_id: uuid.UUID,
    skill_id: uuid.UUID,
    body: SkillPatchIn,
    user: CurrentUser = Depends(require_capability(caps.VIEW_COMPANY_JOBS)),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> SkillsOut:
    """Rename a skill, move it to another bucket, or both (rename first).

    A move needs the capability of BOTH buckets: taking a skill out of
    Must-have is as much an edit of Must-have as adding one to it.
    """
    if body.name is None and body.bucket is None:
        raise HTTPException(status_code=422, detail="Send a new name, a new bucket, or both.")
    job = await _staff_job(session, user, job_id)
    row = await _skill_row(session, job, skill_id)
    resource = await _resource(session, job)
    await _require(session, user, _bucket_capability(row.category), resource)
    if body.bucket is not None and body.bucket != row.category:
        await _require(session, user, _bucket_capability(body.bucket), resource)
    try:
        if body.name is not None:
            row = await skills.rename(
                session, job, skill_id, body.name, actor_user_id=user.user_id
            )
        if body.bucket is not None:
            await skills.move(session, job, row.id, body.bucket, actor_user_id=user.user_id)
    except _SKILLS_REFUSALS as exc:
        raise _skills_error(exc) from exc
    await _after_skills_write(job)
    await evaluation_readiness.wake(session, user.tenant_id)
    return await _skills_out(session, user, job)


@router.delete("/jobs/{job_id}/skills/{skill_id}", response_model=SkillsOut)
async def remove_skill(
    job_id: uuid.UUID,
    skill_id: uuid.UUID,
    user: CurrentUser = Depends(require_capability(caps.VIEW_COMPANY_JOBS)),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> SkillsOut:
    """Soft delete: an issued candidate question may reference the row."""
    job = await _staff_job(session, user, job_id)
    row = await _skill_row(session, job, skill_id)
    await _require(session, user, _bucket_capability(row.category), await _resource(session, job))
    try:
        await skills.remove(session, job, skill_id, actor_user_id=user.user_id)
    except _SKILLS_REFUSALS as exc:
        raise _skills_error(exc) from exc
    await _after_skills_write(job)
    await evaluation_readiness.wake(session, user.tenant_id)
    return await _skills_out(session, user, job)


@router.post(
    "/jobs/{job_id}/skills/draft",
    response_model=SkillsOut,
    status_code=status.HTTP_202_ACCEPTED,
)
async def draft_skills(
    job_id: uuid.UUID,
    body: SkillsDraftIn,
    user: CurrentUser = Depends(require_capability(caps.VIEW_COMPANY_JOBS)),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> SkillsOut:
    """The "Draft skills" action: ASK Sutra for a draft (or a redraft). The
    model runs in `pickready.draft_job_skills`, dispatched after the commit;
    the answer is 202 with the skills in the `drafting` state.

    Drafted from the JD (CONTRACT v10); a JD too thin to draft from is a 409 with the fixed sentence. A
    redraft over skills the team wrote is a 409 naming them unless
    `confirm_overwrite` is sent: the UI asks, and nothing is ever re-drafted
    silently. A frozen job is a 409 with the frozen sentence.
    """
    job = await _staff_job(session, user, job_id)
    resource = await _resource(session, job)
    for capability in caps.SKILL_BUCKET_CAPABILITY.values():
        await _require(session, user, capability, resource)
    try:
        await skills.request_draft(
            session, job, requested_by=user.user_id, confirm_overwrite=body.confirm_overwrite
        )
    except _SKILLS_REFUSALS as exc:
        raise _skills_error(exc) from exc
    await _after_skills_write(job)
    await evaluation_readiness.wake(session, user.tenant_id)
    return await _skills_out(session, user, job)


@router.post("/jobs/{job_id}/skills/save", response_model=SkillsOut)
async def save_skills(
    job_id: uuid.UUID,
    user: CurrentUser = Depends(require_capability(caps.FINALIZE_ROLE_DEFINITION)),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> SkillsOut:
    """Save the skills: ONE Sutra call writes the hidden context, then one
    transaction writes it all (`skills.save`).

    Refusals, each a sentence rendered verbatim: 503 when the writer is
    unavailable (it names NO skill, because an outage is not a badly written
    skill, and nothing changed), 422 naming EVERY problem or every skill the
    writer could not describe, 409 when the skills changed during the save or
    are locked. The one recorded exception to rule 4: the context must land in
    the same transaction as the human's save, bounded by the interactive tier.
    """
    job = await _staff_job(session, user, job_id)
    resource = await _resource(session, job)
    await _require(session, user, caps.FINALIZE_ROLE_DEFINITION, resource)
    for capability in caps.SKILL_BUCKET_CAPABILITY.values():
        await _require(session, user, capability, resource)
    refusal = await hiring_approvals.framework_refusal(session, job, saving_skills=True)
    if refusal is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=refusal)
    try:
        await skills.save(
            session, job, actor_user_id=user.user_id, actor_role=user.role.value
        )
    except _SKILLS_REFUSALS as exc:
        raise _skills_error(exc) from exc
    await _after_skills_write(job)
    await evaluation_readiness.wake(session, user.tenant_id)
    return await _skills_out(session, user, job)


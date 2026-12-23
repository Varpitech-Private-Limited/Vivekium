"""V-HINT Analysis routes: job settings and lock, the candidate list, the
report and the hiring manager's decision (docs/spec/V_HINT_ANALYSIS.md).

Settings and the lock are the hiring manager's `edit_job_philosophy`
(HM-controlled, never a Recruiter's, and not part of the skills freeze). On a job
with no Hiring Manager a holder of `complete_evaluation_inputs` completes them,
and the lock records for whom. Reading
the analysis (`view_candidate_reports`), downloading it (`download_reports`),
its background verification section (`view_bgv_findings`) and the hiring
recommendation (`submit_hiring_recommendation`) are separate permissions.

Every response is words. Pay amounts appear only as the employer's own
requirement (to people who may set it) and the candidate's own stated facts.
"""
from __future__ import annotations

import re
import uuid
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from app.api.assessment_reports import (
    _application_in_scope,
    _application_in_tenant,
    _require_assessment_records_readable,
)
from app.api.deps import CurrentUser, get_tenant_db, require_capability
from app.api.job_setup import _decide, _require, _resource, _staff_job
from app.models.assessment import FunctionalSkillsReport
from app.models.candidate import Candidate, JobCandidateLink
from app.models.job import Job
from app.models.tenant import Tenant
from app.models.vhint import VHintAnalysis, VHintDecision
from app.services import capabilities as caps
from app.services import evaluation_readiness, intelligence_events, intelligence_requisitions
from app.services import (
    audit,
    bgv_runs,
    bgv_workflow,
    direct_uploads,
    hiring_approvals,
    job_access,
    job_assessment_retention,
    job_team,
    rating,
    report_access,
)
from app.services.siddhi import delivery
from app.services.vhint import job_settings, join_stay, pdf, spec
from app.services.vhint.text_rules import EM_DASH, SHORT_SECTIONS, word_count
from app.workers.dispatch import dispatch_after_commit

router = APIRouter()

NOT_READY = "The V-HINT Analysis is not ready yet."
HELD_MESSAGE = (
    "A person with integrity review authority must record a decision on this "
    "candidate before this download is available."
)

BGV_WITHHELD = "Verification findings are not included in this copy."

#: The decision each recommendation agrees with; any other needs a reason.
_AGREES = {
    "Proceed": spec.DECISION_PROCEED,
    "Proceed with focus areas": spec.DECISION_PROCEED,
    "Hold": spec.DECISION_HOLD,
    "Do not proceed": spec.DECISION_DO_NOT_PROCEED,
}


class SettingsIn(BaseModel):
    job_grade: str | None = None
    outcomes: list[dict[str, Any]] | None = None
    pay_min_inr: int | None = None
    pay_max_inr: int | None = None
    joining_window_days: int | None = None
    work_mode: str | None = None
    work_location: str | None = None
    #: Join and Stay manager inputs (V-55): a partial patch, merged.
    join_stay: dict[str, Any] | None = None
    reason: str | None = None


class KpiFileIn(BaseModel):
    upload_id: uuid.UUID


class DecisionIn(BaseModel):
    decision: str
    reason: str | None = None


#: The Hiring Manager's permission, or the administrator's to complete an input
#: for a seat nobody holds. `_editable_job` decides which one applies here.
_may_edit_settings = require_capability(caps.EDIT_JOB_PHILOSOPHY, caps.COMPLETE_EVALUATION_INPUTS)


async def _settings_out(session: AsyncSession, user: CurrentUser, job: Job) -> dict[str, Any]:
    can_edit = await _stands_in(session, user, job) or (
        await _decide(session, user, caps.EDIT_JOB_PHILOSOPHY, await _resource(session, job))
    ).allowed
    view = job_settings.as_view(await job_settings.get(session, job.id))
    if not can_edit:
        view["pay_min_inr"] = view["pay_max_inr"] = None
        # The buy-out limit is money, shown only to people who may see pay.
        view["join_stay"] = view["join_stay"] | {"notice_buyout_limit_inr": None}
    return view | {"job_title": job.title, "can_edit": can_edit}


async def _reanalyse(session: AsyncSession, job_id: uuid.UUID) -> None:
    for link_id in await job_settings.undecided_links(session, job_id):
        dispatch_after_commit(
            session, "pickready.generate_vhint_analysis", args=[str(link_id)],
            resource_type="job_candidate_link", resource_id=link_id, idempotent=True,
        )


async def _editable_job(session: AsyncSession, user: CurrentUser, job_id: uuid.UUID) -> Job:
    job = await _staff_job(session, user, job_id)
    # Adding a Hiring Manager takes this lock too, so standing in ends the
    # moment somebody holds the seat, not when the page is next loaded.
    await job_team.lock(session, job.id)
    if not await _stands_in(session, user, job):
        await _require(session, user, caps.EDIT_JOB_PHILOSOPHY, await _resource(session, job))
    return job


async def _editing_as(session: AsyncSession, user: CurrentUser, job: Job) -> str:
    """The permission a reader of the task this person started must hold."""
    if await _stands_in(session, user, job):
        return caps.COMPLETE_EVALUATION_INPUTS
    return caps.EDIT_JOB_PHILOSOPHY


async def _stands_in(session: AsyncSession, user: CurrentUser, job: Job) -> bool:
    """An administrator completing these settings on a job with no Hiring Manager
    (W-92), until they are locked.

    It stands in for being ASSIGNED to the job, and for nothing else: whoever the
    role, the company, their own account or this job refuses the settings is
    refused here too.
    """
    row = await job_settings.get(session, job.id)
    if row is not None and row.locked_at is not None:
        return False
    if await job_team.active_holders(session, job.id, job_settings.HIRING_MANAGER):
        return False
    if (await job_access.load(session, user)).refuses(caps.EDIT_JOB_PHILOSOPHY, job.id):
        return False
    return (
        await _decide(
            session, user, caps.COMPLETE_EVALUATION_INPUTS, await _resource(session, job)
        )
    ).allowed


@router.get("/jobs/{job_id}/settings")
async def get_settings(
    job_id: uuid.UUID,
    user: CurrentUser = Depends(require_capability(caps.VIEW_COMPANY_JOBS)),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> dict[str, Any]:
    return await _settings_out(session, user, await _staff_job(session, user, job_id))


@router.put("/jobs/{job_id}/settings")
async def put_settings(
    job_id: uuid.UUID,
    body: SettingsIn,
    user: CurrentUser = Depends(_may_edit_settings),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> dict[str, Any]:
    job = await _editable_job(session, user, job_id)
    sent = body.model_dump(exclude_unset=True)
    try:
        if sent.get("outcomes", []) is None:
            sent.pop("outcomes")
        _, versioned = await job_settings.save(
            session, job=job, user_id=user.user_id,
            change=job_settings.SettingsInput(**sent),
        )
    except job_settings.SettingsRefused as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None
    await session.flush()
    await intelligence_requisitions.record_changes(
        session, job.id, actor_user_id=user.user_id, reason=body.reason
    )
    if versioned:
        await _reanalyse(session, job.id)
    await evaluation_readiness.wake(session, user.tenant_id)
    return await _settings_out(session, user, job)


@router.post("/jobs/{job_id}/settings/lock")
async def lock_settings(
    job_id: uuid.UUID,
    user: CurrentUser = Depends(_may_edit_settings),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> dict[str, Any]:
    job = await _editable_job(session, user, job_id)
    refusal = await hiring_approvals.framework_refusal(session, job, saving_skills=False)
    if refusal is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=refusal)
    try:
        await job_settings.lock(session, job=job, user_id=user.user_id)
    except job_settings.SettingsRefused as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from None
    await _reanalyse(session, job.id)
    await evaluation_readiness.wake(session, user.tenant_id)
    return await _settings_out(session, user, job)


@router.post("/jobs/{job_id}/settings/suggest-outcomes", status_code=status.HTTP_202_ACCEPTED)
async def suggest_outcomes(
    job_id: uuid.UUID,
    user: CurrentUser = Depends(_may_edit_settings),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> dict[str, str]:
    job = await _editable_job(session, user, job_id)
    row = await job_settings.get(session, job.id)
    if row is None or row.job_grade is None:
        raise HTTPException(status_code=409, detail="Save the job level first.")
    if row.locked_at is not None:
        raise HTTPException(status_code=409, detail="The settings are already locked.")
    handle = dispatch_after_commit(
        session, "pickready.suggest_vhint_outcomes", args=[str(job.id)],
        resource_type="job", resource_id=job.id,
        required_capability=await _editing_as(session, user, job), owner_user_id=user.user_id,
        idempotent=True,
    )
    return {"task_id": str(handle.id)}


@router.post("/jobs/{job_id}/settings/kpi-file", status_code=status.HTTP_202_ACCEPTED)
async def attach_kpi_file(
    job_id: uuid.UUID,
    body: KpiFileIn,
    user: CurrentUser = Depends(_may_edit_settings),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> dict[str, str]:
    """Attach the job's KPIs or KRAs (spec section 6, step 2): the outcome
    suggestion condenses the file to five, and the lock deletes it."""
    job = await _editable_job(session, user, job_id)
    row = await job_settings.get(session, job.id)
    if row is None or row.job_grade is None:
        raise HTTPException(status_code=409, detail="Save the job level first.")
    if row.locked_at is not None:
        raise HTTPException(status_code=409, detail="The settings are already locked.")
    upload = await direct_uploads.claim(body.upload_id, kind="kpi-file", user=user)
    if row.kpi_file_key not in (None, upload.key):
        await job_settings.discard_kpi_file(row)
    row.kpi_file_key = upload.key
    await session.flush()
    return await suggest_outcomes(job_id, user, session)


@router.post("/jobs/{job_id}/settings/suggest-join-stay", status_code=status.HTTP_202_ACCEPTED)
async def suggest_join_stay(
    job_id: uuid.UUID,
    user: CurrentUser = Depends(_may_edit_settings),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> dict[str, str]:
    """Suggest the six role offer levels and examples of an unlocked job
    (spec section 18.3). The hiring manager edits them before the lock."""
    job = await _editable_job(session, user, job_id)
    row = await job_settings.get(session, job.id)
    if row is not None and row.locked_at is not None:
        raise HTTPException(status_code=409, detail="The settings are already locked.")
    handle = dispatch_after_commit(
        session, "pickready.suggest_vhint_join_stay", args=[str(job.id)],
        resource_type="job", resource_id=job.id,
        required_capability=await _editing_as(session, user, job), owner_user_id=user.user_id,
        idempotent=True,
    )
    return {"task_id": str(handle.id)}


@router.get("/jobs/{job_id}/analyses")
async def list_analyses(
    job_id: uuid.UUID,
    user: CurrentUser = Depends(require_capability(caps.VIEW_CANDIDATE_REPORTS)),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> list[dict[str, Any]]:
    """The candidate list: the Overall phrase and four grade words, best
    phrase first. One row per application, its newest analysis."""
    job = await _staff_job(session, user, job_id)
    await job_assessment_retention.require_readable(session, user, job)
    rows = (
        await session.execute(
            select(VHintAnalysis, Candidate.full_name)
            .join(JobCandidateLink, JobCandidateLink.id == VHintAnalysis.job_candidate_link_id)
            .join(Candidate, Candidate.id == JobCandidateLink.candidate_id)
            .where(VHintAnalysis.job_id == job.id)
            .order_by(VHintAnalysis.settings_version.desc())
        )
    ).all()
    decided = dict(
        (
            await session.execute(
                select(VHintDecision.job_candidate_link_id, VHintDecision.decision)
                .where(VHintDecision.job_id == job.id)
                .order_by(VHintDecision.created_at)
            )
        ).all()
    )
    latest: dict[uuid.UUID, dict[str, Any]] = {}
    for analysis, name in rows:
        latest.setdefault(
            analysis.job_candidate_link_id,
            {
                "link_id": str(analysis.job_candidate_link_id),
                "candidate_name": name,
                "phrase": analysis.overall_phrase,
                "grades": {
                    key: analysis.content_json["parameters"][key]["grade"]
                    for key in spec.PARAMETER_KEYS
                },
                "decision": decided.get(analysis.job_candidate_link_id),
            },
        )
    return sorted(
        latest.values(),
        key=lambda r: (rating.GRADES.index(r["phrase"]), r["candidate_name"] or ""),
    )


async def _latest(session: AsyncSession, link: JobCandidateLink) -> VHintAnalysis:
    analysis = (
        await session.execute(
            select(VHintAnalysis)
            .where(VHintAnalysis.job_candidate_link_id == link.id)
            .order_by(VHintAnalysis.settings_version.desc())
            .limit(1)
        )
    ).scalars().first()
    if analysis is None:
        raise HTTPException(status_code=404, detail=NOT_READY)
    return analysis


def _without_detail(content: dict[str, Any]) -> dict[str, Any]:
    """The Analysis for somebody who may read the report and not the detailed
    analysis: the grades, the summaries and the facts. The candidate's answers,
    the evidence, the sub-parameters, the outcomes and the questions written
    from them are `view_detailed_analysis`, as on `api/assessment_reports`."""
    kept = {
        key: {
            "label": block["label"], "grade": block["grade"], "emphasis": block["emphasis"],
            "summary": block["summary"], "probes": [],
        }
        for key, block in content["parameters"].items()
    }
    out = content | {
        "overall": content["overall"] | {"first_questions": []},
        "parameters": kept,
        "qa": {},
        "proof": {"attached": bool(content["proof"].get("attached")), "note": None},
    }
    if SHORT_SECTIONS in content:
        # Only the texts this reader is shown: the detail is not named either.
        out[SHORT_SECTIONS] = [
            location for location in content[SHORT_SECTIONS]
            if ".sub." not in location and ".outcomes." not in location
        ]
    section = content.get(join_stay.SECTION_KEY)
    if section is not None:
        out[join_stay.SECTION_KEY] = section | {
            "stay": section["stay"]
            | {"own_words": None, "drivers": [], "tenure": [], "next_round_questions": []}
        }
    return out


async def _report_out(
    session: AsyncSession, user: CurrentUser, link: JobCandidateLink, analysis: VHintAnalysis
) -> dict[str, Any]:
    job = await session.get(Job, link.job_id)
    decision = (
        await session.execute(
            select(VHintDecision)
            .where(VHintDecision.job_candidate_link_id == link.id)
            .order_by(VHintDecision.created_at.desc())
            .limit(1)
        )
    ).scalars().first()
    can_decide = (
        await _decide(session, user, caps.SUBMIT_HIRING_RECOMMENDATION, await _resource(session, job))
    ).allowed
    recorded = None if decision is None else {
        "choice": decision.decision,
        "reason": decision.reason,
        "at": decision.created_at.isoformat(),
    }
    access = await job_access.load(session, user)
    if not access.allows(caps.VIEW_CANDIDATE_REPORTS, link.job_id):
        # Somebody who may give a recommendation and not read the Analysis gets
        # back what they recorded, and nothing of the report.
        return {"job_id": str(link.job_id), "decision": recorded, "can_decide": can_decide}
    content = dict(analysis.content_json)
    if not access.allows(caps.VIEW_DETAILED_ANALYSIS, link.job_id):
        content = _without_detail(content)
    findings = await job_access.allows(session, user, caps.VIEW_BGV_FINDINGS, link.job_id)
    if content.get(join_stay.SECTION_KEY) is not None:
        # Tenure tags are resolved now: the analysis row is insert-only and a
        # BGV confirmation can arrive later (build decision 7).
        content[join_stay.SECTION_KEY] = join_stay.resolve_tenure_sources(
            content[join_stay.SECTION_KEY],
            # "Confirmed by employer" is a verification finding.
            await bgv_runs.section(session, link.id) if findings else None,
        )
    return content | {
        "job_id": str(link.job_id),
        "lock_status": spec.LOCKED,
        "date": analysis.created_at.date().isoformat(),
        "decision": recorded,
        "can_decide": can_decide,
    }


@router.get("/links/{link_id}")
async def get_analysis(
    link_id: uuid.UUID,
    user: CurrentUser = Depends(require_capability(caps.VIEW_CANDIDATE_REPORTS)),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> dict[str, Any]:
    link = await _application_in_tenant(session, user, link_id, not_found=NOT_READY)
    return await _report_out(session, user, link, await _latest(session, link))


async def _download(
    session: AsyncSession,
    user: CurrentUser,
    request: Request,
    link_id: uuid.UUID,
    *,
    document: str,
) -> Response:
    """One file leaving the product: the department check, the consent and
    window rules (V-13, V-21), the integrity gate, the bytes, then the row.

    An application with the download tick follows its own window, which stays
    open for the 30 days after closure. One without it keeps the closure
    withholding and the earlier consent rule, as the report it was written
    from does.
    """
    link = await _application_in_scope(session, user, link_id, not_found=NOT_READY)
    if not await report_access.governs(session, link.id):
        await _require_assessment_records_readable(session, user, link)
    candidate = await session.get(Candidate, link.candidate_id)
    await report_access.require_download(session, link.id, candidate)
    analysis = await _latest(session, link)
    source = await session.get(FunctionalSkillsReport, analysis.source_report_id)
    if source is None:
        raise HTTPException(status_code=404, detail=NOT_READY)
    try:
        clearance = await delivery.gate_delivery(session, source)
    except delivery.DeliveryBlocked:
        raise HTTPException(status.HTTP_409_CONFLICT, detail=HELD_MESSAGE) from None
    report = await _report_out(session, user, link, analysis)
    tenant = await session.get(Tenant, link.tenant_id)
    words = {
        "tenant_name": (tenant.name if tenant else None) or "Vivekium customer",
        "generated_at": datetime.now(timezone.utc),
    }
    if document == "analysis":
        if await job_access.allows(session, user, caps.VIEW_BGV_FINDINGS, link.job_id):
            section = await bgv_runs.section(session, link.id)
            await bgv_workflow.record_findings_read(
                session, user, candidate_id=link.candidate_id, job_id=link.job_id
            )
        else:
            section = {"state": BGV_WITHHELD, "employers": []}
        payload = await run_in_threadpool(pdf.render_analysis_pdf, report, section, **words)
    else:
        payload = await run_in_threadpool(pdf.render_qa_pdf, report, **words)
    # Written only once the bytes exist: a refused or failed render downloaded
    # nothing.
    await audit.record_action(
        session,
        action=audit.VHINT_PDF_DOWNLOADED,
        actor_user_id=user.user_id,
        actor_role=getattr(user.role, "value", user.role),
        tenant_id=user.tenant_id,
        resource_type="vhint_analysis",
        resource_id=analysis.id,
        job_id=link.job_id,
        application_id=link.id,
        candidate_id=link.candidate_id,
        request_method=request.method,
        request_path=request.url.path,
        metadata={"document": document, "gate": clearance.as_dict()},
    )
    name = report["candidate"].get("name") or "candidate"
    safe_name = re.sub(r"[^A-Za-z0-9_-]+", "-", name).strip("-") or "candidate"
    return Response(
        content=payload,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="v-hint-{document}-{safe_name}.pdf"',
            "Cache-Control": "private, no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.get("/links/{link_id}/pdf")
async def download_analysis_pdf(
    link_id: uuid.UUID,
    request: Request,
    user: CurrentUser = Depends(require_capability(caps.DOWNLOAD_REPORTS)),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> Response:
    """The Analysis, holding what this reader sees on the page: the detail and
    the BGV section each only for those who may read them."""
    await job_access.require_route(
        session, user, caps.VIEW_CANDIDATE_REPORTS, {"link_id": link_id}
    )
    return await _download(session, user, request, link_id, document="analysis")


@router.get("/links/{link_id}/qa-pdf")
async def download_qa_pdf(
    link_id: uuid.UUID,
    request: Request,
    user: CurrentUser = Depends(require_capability(caps.DOWNLOAD_REPORTS)),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> Response:
    """The Q and A report: each answer with its V-HINT remark. The answers are
    the detailed analysis, so a copy of them needs both permissions."""
    for needed in (caps.VIEW_CANDIDATE_REPORTS, caps.VIEW_DETAILED_ANALYSIS):
        await job_access.require_route(session, user, needed, {"link_id": link_id})
    return await _download(session, user, request, link_id, document="qa")


@router.post("/links/{link_id}/manager-decision")
async def record_decision(
    link_id: uuid.UUID,
    body: DecisionIn,
    user: CurrentUser = Depends(require_capability(caps.SUBMIT_HIRING_RECOMMENDATION)),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> dict[str, Any]:
    """The hiring manager's own decision, appended to the log. It never
    changes the analysis (spec section 10)."""
    link = await _application_in_tenant(session, user, link_id, not_found=NOT_READY)
    job = await session.get(Job, link.job_id)
    await _require(session, user, caps.SUBMIT_HIRING_RECOMMENDATION, await _resource(session, job))
    analysis = await _latest(session, link)
    if body.decision not in spec.DECISIONS:
        raise HTTPException(status_code=422, detail="Choose one of the listed decisions.")
    reason = (body.reason or "").strip() or None
    if reason is None and not await job_access.allows(
        session, user, caps.VIEW_CANDIDATE_REPORTS, link.job_id
    ):
        # Asked every time: asking only on a difference would tell somebody who
        # may not read the Analysis what it recommends.
        raise HTTPException(status_code=422, detail="Give a short reason for your decision.")
    if reason is None and _AGREES[analysis.recommendation] != body.decision:
        raise HTTPException(
            status_code=422,
            detail="This differs from the V-HINT recommendation. Give a short reason.",
        )
    if reason and (word_count(reason) > spec.DECISION_REASON_WORD_LIMIT or EM_DASH in reason):
        raise HTTPException(
            status_code=422,
            detail=f"Keep the reason to {spec.DECISION_REASON_WORD_LIMIT} words, without a long dash.",
        )
    session.add(
        VHintDecision(
            tenant_id=link.tenant_id,
            job_id=link.job_id,
            job_candidate_link_id=link.id,
            analysis_id=analysis.id,
            report_version=analysis.report_version,
            recommendation=analysis.recommendation,
            decision=body.decision,
            reason=reason,
            decided_by=user.user_id,
        )
    )
    await session.flush()
    await intelligence_events.on_assessment_decision(session, link_id=link.id, user_id=user.user_id)
    return await _report_out(session, user, link, analysis)

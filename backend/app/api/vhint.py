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
import unicodedata
import uuid
from typing import Any
from urllib.parse import quote

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel
from sqlalchemy import exists, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from app.api.assessment_reports import (
    _application_in_scope,
    _application_in_tenant,
    _require_assessment_records_readable,
    record_transcript_read,
)
from app.api.deps import CurrentUser, get_tenant_db, require_capability
from app.api.job_setup import _decide, _require, _resource, _staff_job
from app.models.assessment import AssessmentConversation, FunctionalSkillsReport
from app.models.candidate import Candidate, JobCandidateLink
from app.models.job import Job
from app.models.vhint import VHintAnalysis, VHintDecision
from app.schemas.vhint_report_v14 import DecisionOut, ReportStateOut, VHintReportOut
from app.services import capabilities as caps
from app.services import (
    evaluation_cycles,
    evaluation_readiness,
    intelligence_events,
    intelligence_requisitions,
)
from app.services import assessment_report_status as report_status
from app.services import (
    audit,
    bgv_workflow,
    department_access,
    direct_uploads,
    hiring_approvals,
    job_access,
    job_assessment_retention,
    job_team,
    rbac,
    report_access,
)
from app.services.audit import audit as write_audit
from app.services.vhint import earlier, gate, grades, job_settings, reading, spec
from app.workers import jobs as job_ledger
from app.services.vhint.text_rules import EM_DASH, word_count
from app.workers.dispatch import dispatch_after_commit

router = APIRouter()

NOT_READY = "The V-HINT Analysis is not ready yet."
REPORT_FAILED = "Report failed"
#: Section 10: these need no reason; Not shortlisted always gives one.
_NO_REASON_NEEDED = (spec.DECISION_SHORTLIST, spec.DECISION_HOLD)


class SettingsIn(BaseModel):
    job_grade: str | None = None
    outcomes: list[dict[str, Any]] | None = None
    pay_min_inr: int | None = None
    pay_max_inr: int | None = None
    #: The most above the budget this job may pay (migration 0181).
    pay_limit_inr: int | None = None
    joining_window_days: int | None = None
    work_mode: str | None = None
    work_location: str | None = None
    #: Join and Stay manager inputs (V-55): a partial patch, merged.
    join_stay: dict[str, Any] | None = None
    ai_skills_importance: str | None = None
    #: Pasted KRAs, KPIs, OKRs or a blank appraisal sheet ("" clears it).
    pasted_results: str | None = None
    results_confirmed: bool | None = None
    grades_agreed: bool | None = None
    leaders_disagree: bool | None = None
    leaders_settled: str | None = None
    reason: str | None = None


class LevelSuggestionIn(BaseModel):
    title: str = ""
    duties: str = ""
    reporting_to: str = ""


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
        view["pay_min_inr"] = view["pay_max_inr"] = view["pay_limit_inr"] = None
        # The buy-out limit is money, shown only to people who may see pay.
        view["join_stay"] = view["join_stay"] | {"notice_buyout_limit_inr": None}
    # The leaders' own words go only to people who may read leadership input,
    # as on the leadership pages; everybody else learns whether it is settled.
    may_read_leaders = await _may_read_leaders(session, user)
    disagreement = view["leaders_disagreement"]
    if disagreement is not None and not may_read_leaders:
        view["leaders_disagreement"] = {
            "statements": [], "settled": None, "is_settled": bool(disagreement.get("settled")),
        }
    elif disagreement is not None:
        view["leaders_disagreement"] = disagreement | {"is_settled": bool(disagreement.get("settled"))}
    view["leaders"] = await job_settings.leader_statements(session, job) if may_read_leaders else []
    return view | {"job_title": job.title, "can_edit": can_edit, "can_read_leaders": may_read_leaders}


async def _may_read_leaders(session: AsyncSession, user: CurrentUser) -> bool:
    """`view_leadership_intelligence`, company-wide as the leadership read is
    (`require_organisation_wide`): a department-scoped grant never reads it."""
    return await rbac.has_capability(
        session, user.tenant_id, user.role, caps.VIEW_LEADERSHIP_INTELLIGENCE, user.user_id
    ) and await department_access.department_scope(session, user) is None


async def _reanalyse(session: AsyncSession, job_id: uuid.UUID) -> None:
    for link_id in await evaluation_cycles.links_to_analyse_again(session, job_id):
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


@router.post("/level-suggestion")
async def level_suggestion(
    body: LevelSuggestionIn,
    user: CurrentUser = Depends(require_capability(caps.CREATE_JOB)),
) -> dict[str, str | None]:
    """The level the duties and the reporting line suggest while a job is
    created, by fixed rules. None when the rules do not decide: once the job is
    saved a model is asked, and the job's settings show its suggestion."""
    level = job_settings.suggest_level(
        title=body.title[:255], duties=body.duties[:6000], reporting_to=body.reporting_to[:255]
    )
    return {
        "suggested_level": level,
        "definition": job_settings.LEVEL_DEFINITIONS.get(level or ""),
    }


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
    if ("leaders_disagree" in sent or "leaders_settled" in sent) and not await _may_read_leaders(
        session, user
    ):
        # Recording a disagreement copies the leaders' words into the settings.
        raise HTTPException(
            status_code=403, detail="Only people who may read leadership input record this."
        )
    try:
        if sent.get("outcomes", []) is None:
            sent.pop("outcomes")
        for name in ("results_confirmed", "grades_agreed", "leaders_disagree", "leaders_settled"):
            if sent.get(name, False) is None:
                sent.pop(name)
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
    # Every save is recorded with its person, date and the parts it named (build
    # document 2026-12-27, section 15: information not saved cannot be recovered).
    await write_audit(
        session, tenant_id=user.tenant_id, actor_user_id=user.user_id, action="job_settings_saved",
        target_type="job", target_id=job.id, metadata={"fields": sorted(sent)},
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


def _grade_words(version: str, summary: Any, stored: Any) -> dict[str, str]:
    """The four part grades, keyed by part. A report written before 5.0 has
    its words renamed as the owner ordered (item 4)."""
    if version == spec.REPORT_VERSION:
        return {part["key"]: part["grade"] for part in summary["parts"]}
    blocks = stored if isinstance(stored, list) else [stored[key] for key in spec.PARAMETER_KEYS]
    keys = [key for key, *_ in spec.REPORT_PARAMETERS]
    return {key: earlier.word(block["grade"]) for key, block in zip(keys, blocks)}


def _overall_word(version: str, phrase: str) -> str:
    return phrase if version == spec.REPORT_VERSION else earlier.word(phrase)


@router.get("/jobs/{job_id}/analyses")
async def list_analyses(
    job_id: uuid.UUID,
    user: CurrentUser = Depends(require_capability(caps.VIEW_CANDIDATE_REPORTS)),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> list[dict[str, Any]]:
    """The candidate list: the Overall Analysis grade and the four part grades,
    best first. One row per application, its newest analysis. A finished
    assessment still without one follows, with its status ("Report being
    written", "Report failed") and sentence and no grades."""
    job = await _staff_job(session, user, job_id)
    await job_assessment_retention.require_readable(session, user, job)
    # The newest analysis per application, chosen in SQL, and only the columns
    # the list shows: never the whole `content_json` of every version.
    rows = (
        await session.execute(
            select(
                VHintAnalysis.job_candidate_link_id,
                Candidate.full_name,
                VHintAnalysis.overall_phrase,
                VHintAnalysis.report_version,
                VHintAnalysis.content_json["summary"],
                VHintAnalysis.content_json["parameters"],
            )
            .join(JobCandidateLink, JobCandidateLink.id == VHintAnalysis.job_candidate_link_id)
            .join(Candidate, Candidate.id == JobCandidateLink.candidate_id)
            .where(VHintAnalysis.job_id == job.id)
            .distinct(VHintAnalysis.job_candidate_link_id)
            .order_by(VHintAnalysis.job_candidate_link_id, VHintAnalysis.settings_version.desc())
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
    # An analysis that may not be opened is not summarised here either.
    closed = await report_access.closed_links(session, job.id)
    latest = [
        {
            "link_id": str(link_id),
            "candidate_name": name,
            "status": report_status.REPORT_AVAILABLE,
            "detail": None,
            "phrase": _overall_word(version, phrase),
            "grades": _grade_words(version, summary, parameters),
            "decision": decided.get(link_id),
        }
        for link_id, name, phrase, version, summary, parameters in rows
        if link_id not in closed
    ]
    return sorted(
        latest,
        key=lambda r: (grades.ALL_GRADES.index(r["phrase"]), r["candidate_name"] or ""),
    ) + await _awaiting_analysis(session, job.id, closed)


async def _awaiting_analysis(
    session: AsyncSession, job_id: uuid.UUID, closed: set[uuid.UUID]
) -> list[dict[str, Any]]:
    """The finished assessments of this job with no Analysis yet, in the words
    the candidates table gives them: the same `reading.standing` and
    `vhint_status`, so the two never disagree about a row."""
    link = JobCandidateLink.id
    found = (
        await session.execute(
            select(link, Candidate.full_name)
            .join(Candidate, Candidate.id == JobCandidateLink.candidate_id)
            .where(
                JobCandidateLink.job_id == job_id,
                ~exists().where(VHintAnalysis.job_candidate_link_id == link),
                # Finished as the candidates table reads it: a graded report, or
                # the one conversation completed or ended.
                or_(
                    exists().where(FunctionalSkillsReport.job_candidate_link_id == link),
                    exists().where(
                        AssessmentConversation.job_candidate_link_id == link,
                        or_(
                            AssessmentConversation.status == "completed",
                            AssessmentConversation.submit_reason.is_not(None),
                        ),
                    ),
                ),
            )
            .order_by(Candidate.full_name)
        )
    ).all()
    finished = [(link_id, name) for link_id, name in found if link_id not in closed]
    stands = await reading.standing(session, [link_id for link_id, _ in finished])
    awaiting = []
    for link_id, name in finished:
        facts = stands.of(link_id)
        word, detail = report_status.vhint_status(
            opens=facts["report_opens"], finished=True, given_up=facts["report_given_up"]
        )
        if facts["report_given_up"]:
            word = REPORT_FAILED
        # An earlier report that opens without an Analysis is not listed here.
        if word != report_status.REPORT_AVAILABLE:
            awaiting.append({
                "link_id": str(link_id), "candidate_name": name, "status": word,
                "detail": detail, "phrase": None, "grades": None, "decision": None,
            })
    return awaiting


async def _not_ready(session: AsyncSession, link: JobCandidateLink) -> HTTPException:
    """404 with what the report is waiting for, never a bare "not found"."""
    standing = await reading.state(session, link)
    return HTTPException(
        status_code=404, detail=" ".join([standing["message"], *standing["waiting_for"]])
    )


async def _latest(session: AsyncSession, link: JobCandidateLink) -> VHintAnalysis:
    analysis = await reading.latest_analysis(session, link.id)
    if analysis is None:
        raise await _not_ready(session, link)
    return analysis


async def _load(
    session: AsyncSession, user: CurrentUser, link: JobCandidateLink, request: Request
) -> reading.Loaded:
    """The report as this reader may see it, on screen and in the file, and the
    audit rows of what it hands over. Every route that returns the report comes
    through here; one that fails afterwards rolls the rows back with it."""
    access = await job_access.load(session, user)
    findings = access.allows(caps.VIEW_BGV_FINDINGS, link.job_id)
    loaded = await reading.load(
        session, link,
        detail=access.allows(caps.VIEW_DETAILED_ANALYSIS, link.job_id), findings=findings,
    )
    if loaded is None:
        raise await _not_ready(session, link)
    if findings and loaded.report.background.employers:
        await bgv_workflow.record_findings_read(
            session, user, candidate_id=link.candidate_id, job_id=link.job_id
        )
    if loaded.report.questions_answers.items:
        await record_transcript_read(session, user, link, request)
    return loaded


async def _decision_out(
    session: AsyncSession, user: CurrentUser, link: JobCandidateLink, *, analysed: bool
) -> dict[str, Any]:
    """A decision is recorded against an analysis, so a report older than the
    V-HINT Analysis offers none."""
    decision = (
        await session.execute(
            select(VHintDecision)
            .where(VHintDecision.job_candidate_link_id == link.id)
            .order_by(VHintDecision.created_at.desc())
            .limit(1)
        )
    ).scalars().first()
    job = await session.get(Job, link.job_id)
    may = await _decide(
        session, user, caps.SUBMIT_HIRING_RECOMMENDATION, await _resource(session, job)
    )
    return {
        "job_id": str(link.job_id),
        "decision": None if decision is None else {
            "choice": decision.decision,
            "reason": decision.reason,
            "at": decision.created_at.isoformat(),
        },
        "can_decide": analysed and may.allowed,
    }


# `exclude_unset`: a report stored before a field existed (the AI interview's
# transcript fields, the conduct note) is served exactly as it was stored.
@router.get("/links/{link_id}", response_model=VHintReportOut, response_model_exclude_unset=True)
async def get_analysis(
    link_id: uuid.UUID,
    request: Request,
    user: CurrentUser = Depends(require_capability(caps.VIEW_CANDIDATE_REPORTS)),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> dict[str, Any]:
    """The V-HINT Analysis report of every application that has one, in the one shape."""
    link = await _application_in_tenant(session, user, link_id, not_found=NOT_READY)
    loaded = await _load(session, user, link, request)
    return loaded.report.model_dump(exclude_unset=True) | await _decision_out(
        session, user, link, analysed=loaded.analysis is not None
    )


@router.get(
    "/links/{link_id}/state", response_model=ReportStateOut, response_model_exclude_none=True
)
async def get_report_state(
    link_id: uuid.UUID,
    user: CurrentUser = Depends(require_capability(caps.VIEW_CANDIDATE_REPORTS)),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> dict[str, Any]:
    """Where the report stands: ready, being written, failed, or what it waits
    for. A failed report says so and, to a reader who may order it again,
    offers Try again."""
    link = await _application_in_tenant(session, user, link_id, not_found=NOT_READY)
    standing = await reading.state(session, link)
    if standing["state"] == reading.STATE_FAILED:
        standing["can_retry"] = await job_access.allows(
            session, user, caps.TRIGGER_MATCHING, link.job_id
        )
    return standing


@router.post(
    "/links/{link_id}/retry", response_model=ReportStateOut, response_model_exclude_none=True,
    status_code=status.HTTP_202_ACCEPTED,
)
async def retry_analysis(
    link_id: uuid.UUID,
    user: CurrentUser = Depends(require_capability(caps.TRIGGER_MATCHING)),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> dict[str, Any]:
    """Try again (item 1): write a failed V-HINT Analysis once more, after the
    commit. Idempotent: a report that is ready, already being written, or still
    waiting for its parts is left as it is and its state returned. Ordering it
    uses no credit; a credit is used only when a report is ready."""
    link = await _application_in_tenant(session, user, link_id, not_found=NOT_READY)
    await job_access.require_route(session, user, caps.VIEW_CANDIDATE_REPORTS, {"link_id": link.id})
    standing = await reading.state(session, link)
    if standing["state"] != reading.STATE_FAILED or await job_ledger.has_active(
        session, "job_candidate_link", link.id
    ):
        return standing
    dispatch_after_commit(
        session, gate.TASK, args=[str(link.id)],
        resource_type="job_candidate_link", resource_id=link.id, idempotent=True,
        tenant_id=link.tenant_id,
    )
    await audit.record_action(
        session,
        action=audit.VHINT_RETRY_ORDERED,
        actor_user_id=user.user_id,
        actor_role=getattr(user.role, "value", user.role),
        tenant_id=user.tenant_id,
        resource_type="job_candidate_link",
        resource_id=link.id,
        job_id=link.job_id,
        application_id=link.id,
        candidate_id=link.candidate_id,
    )
    return {"state": reading.STATE_BEING_WRITTEN, "message": reading.WRITING_MESSAGE, "waiting_for": []}


def _file_name(loaded: reading.Loaded) -> tuple[str, str]:
    """(the file name, its plain ASCII form for old clients)."""
    header = loaded.report.header

    def name(candidate: str) -> str:
        parts = (candidate, header.job_reference, f"{loaded.written_at:%Y%m%d}")
        return "_".join(("Vivekium_VHINT", *(re.sub(r"[^\w-]+", "-", p).strip("-") for p in parts)))

    full = loaded.report.candidate.name[:80]
    # A name in another script has no ASCII form; its reference stands for it.
    plain = unicodedata.normalize("NFKD", full).encode("ascii", "ignore").decode().strip()
    return (
        f"{name(unicodedata.normalize('NFC', full))}.pdf",
        f"{name(plain if re.search('[A-Za-z]', plain) else header.candidate_reference)}.pdf",
    )


@router.get("/links/{link_id}/pdf")
async def download_analysis_pdf(
    link_id: uuid.UUID,
    request: Request,
    user: CurrentUser = Depends(require_capability(caps.DOWNLOAD_REPORTS)),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> Response:
    """The one file: the whole report, holding what this reader sees on the
    page. Open as soon as the report is ready (W-95, W-96): the department
    check, the candidate's consent, the bytes, then the row.

    An application with a recorded download choice follows its own window,
    which stays open for the 30 days after closure (V-21). One without it
    keeps the closure withholding and the earlier consent rule.
    """
    await job_access.require_route(
        session, user, caps.VIEW_CANDIDATE_REPORTS, {"link_id": link_id}
    )
    link = await _application_in_scope(session, user, link_id, not_found=NOT_READY)
    if not await report_access.governs(session, link.id):
        await _require_assessment_records_readable(session, user, link)
    report_access.enforce((await report_access.load_sharing(session, link.id)).download)
    loaded = await _load(session, user, link, request)
    from app.services.vhint import pdf  # imported here: reportlab costs cold start

    payload = await run_in_threadpool(pdf.render, loaded.report)
    # Written only once the bytes exist: a refused or failed render downloaded
    # nothing.
    await audit.record_action(
        session,
        action=audit.VHINT_PDF_DOWNLOADED,
        actor_user_id=user.user_id,
        actor_role=getattr(user.role, "value", user.role),
        tenant_id=user.tenant_id,
        resource_type="vhint_analysis" if loaded.analysis is not None
        else "functional_skills_report",
        resource_id=loaded.source_id,
        job_id=link.job_id,
        application_id=link.id,
        candidate_id=link.candidate_id,
        request_method=request.method,
        request_path=request.url.path,
    )
    name, plain = _file_name(loaded)
    return Response(
        content=payload,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f"attachment; filename=\"{plain}\"; filename*=UTF-8''{quote(name)}",
            "Cache-Control": "private, no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.post(
    "/links/{link_id}/manager-decision", response_model=VHintReportOut | DecisionOut,
    response_model_exclude_unset=True,
)
async def record_decision(
    link_id: uuid.UUID,
    body: DecisionIn,
    request: Request,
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
        raise HTTPException(status_code=422, detail="Choose Shortlist, Hold or Not shortlisted.")
    reason = (body.reason or "").strip() or None
    if reason is None and body.decision not in _NO_REASON_NEEDED:
        raise HTTPException(status_code=422, detail="Give a short reason for Not shortlisted.")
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
            recommendation=spec.NO_RECOMMENDATION,
            decision=body.decision,
            reason=reason,
            decided_by=user.user_id,
        )
    )
    await session.flush()
    await intelligence_events.on_assessment_decision(session, link_id=link.id, user_id=user.user_id)
    recorded = await _decision_out(session, user, link, analysed=True)
    if not await job_access.allows(session, user, caps.VIEW_CANDIDATE_REPORTS, link.job_id):
        # Somebody who may give a recommendation and not read the Analysis gets
        # back what they recorded, and nothing of the report.
        return recorded
    return (await _load(session, user, link, request)).report.model_dump(exclude_unset=True) | recorded

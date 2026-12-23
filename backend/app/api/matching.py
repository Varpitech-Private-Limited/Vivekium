"""AI Matching endpoints. The run itself is always the dispatched
`pickready.run_matching` task, never inline (claude.md rule 4).

Two routes, and what was deleted (Vivekium release, Phase 2)
------------------------------------------------------------
* `POST /matching/jobs/{job_id}/run` starts a run and answers its task id.
* `GET /matching/jobs/{job_id}/tasks/{task_id}` reports that run's progress.

The UNSCOPED task-status route (the task id alone, with no job in the path)
is DELETED, because it had no tenant check at all: the run-status record in Redis is keyed by the task id alone
(`workers/status`), so any holder of `trigger_matching` in any tenant could read
any other tenant's run by its id. The replacement is keyed by the job AND
proves the task was started for that job in the caller's tenant, by reading the
`matching_triggered` audit row the run route writes in the same transaction as
the dispatch. The per-job RESULTS route is DELETED too: nothing called it, it ordered by the retired `match_score`, and it serialized the
retired per-category comments. The ranked table is `GET /jobs/{job_id}/candidates`.
"""
import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import JSONResponse
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import CurrentUser, get_tenant_db, require_capability
from app.models.candidate import JobCandidateLink
from app.models.job import Job
from app.schemas.matching import (
    ActivityOut,
    MatchingStageOut,
    MatchingTaskStatusOut,
    NotReadyOut,
    RunMatchingIn,
    RunMatchingOut,
)
from app.services import capabilities as caps
from app.services import evaluation_readiness
from app.services import job_access
from app.services import matching_progress
from app.workers import status as task_status

router = APIRouter()

#: The refusals, server-authored so the job page renders them verbatim.
DETAIL_ARCHIVED = "Restore this job before running AI Matching."
DETAIL_CLOSED = "This job is closed, so AI Matching no longer runs on it."
DETAIL_TASK_NOT_FOUND = "No AI Matching run with that id was started for this job."


async def _get_job(session: AsyncSession, user: CurrentUser, job_id: uuid.UUID) -> Job:
    job = await session.get(Job, job_id)
    if job is None or job.tenant_id != user.tenant_id:  # defense in depth; RLS is the boundary
        raise HTTPException(status_code=404, detail="Job not found")
    await job_access.require_job(session, user, job.id)
    return job


@router.post(
    "/jobs/{job_id}/run",
    response_model=RunMatchingOut,
    status_code=status.HTTP_202_ACCEPTED,
    responses={status.HTTP_409_CONFLICT: {"model": NotReadyOut}},
)
async def run_matching(
    job_id: uuid.UUID,
    body: RunMatchingIn | None = None,
    user: CurrentUser = Depends(require_capability(caps.TRIGGER_MATCHING)),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> RunMatchingOut | JSONResponse:
    """Start AI Matching for one job.

    Refused, with a sentence the page shows as written, for an archived or a
    closed job; and, with the checklist beside the sentence, while any
    evaluation input is missing (`evaluation_readiness.start_run`, which asks
    again under the job's lock whatever the page last showed). `new_cycle` asks
    for the inputs to be frozen again after they changed.

    The dispatch happens AFTER this transaction commits: a run started before
    the audit row existed could be polled before the task-status route could
    prove who started it, and a request that rolls back must start nothing. Two
    people pressing at once get the same task id.
    """
    job = await _get_job(session, user, job_id)
    if job.archived_at is not None:
        raise HTTPException(status_code=409, detail=DETAIL_ARCHIVED)
    if job.closed_at is not None:
        raise HTTPException(status_code=409, detail=DETAIL_CLOSED)
    try:
        task_id = await evaluation_readiness.start_run(
            session, job, actor_user_id=user.user_id,
            new_cycle=body is not None and body.new_cycle,
        )
    except evaluation_readiness.NotReady as refused:
        return JSONResponse(
            status_code=status.HTTP_409_CONFLICT,
            content=NotReadyOut(
                detail=refused.detail, readiness=refused.readiness
            ).model_dump(mode="json"),
        )
    candidate_count = (
        await session.execute(
            select(func.count(JobCandidateLink.id)).where(
                JobCandidateLink.job_id == job.id
            )
        )
    ).scalar_one()
    return RunMatchingOut(job_id=job.id, task_id=task_id, candidate_count=candidate_count)


@router.get("/jobs/{job_id}/tasks/{task_id}", response_model=MatchingTaskStatusOut)
async def matching_task_status(
    job_id: uuid.UUID,
    task_id: str,
    user: CurrentUser = Depends(require_capability(caps.TRIGGER_MATCHING)),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> MatchingTaskStatusOut:
    """The stage list the job page renders inline while a run is under way.

    404 unless the job is visible to the caller AND the run route recorded
    starting `task_id` for it in the caller's tenant. Never 403: a refusal
    that confirmed the id exists would itself tell one tenant about another's
    run.

    `result.payload` is what the run last published. While the run is in the
    PROGRESS state it is the live stage payload; on SUCCESS it is the task's
    return value, which `pickready.run_matching` makes its FINAL stage payload
    so a finished run keeps its stages and its degraded flag rather than
    redrawing as an all-pending plan. On FAILURE it is empty with the
    exception CLASS NAME recorded beside it, because rendering an exception as
    stages would put a traceback on a recruiter's screen. A run nothing has
    picked up yet returns the full list in `pending`, so the page draws the
    plan immediately.
    """
    job = await _get_job(session, user, job_id)
    if not await evaluation_readiness.was_started_for(session, job, task_id):
        raise HTTPException(status_code=404, detail=DETAIL_TASK_NOT_FOUND)
    result = await task_status.read(task_id)
    info = (
        result.payload
        if result.state in (task_status.STATE_PROGRESS, task_status.STATE_SUCCESS)
        else None
    )
    payload = (
        info
        if isinstance(info, dict) and isinstance(info.get("stages"), list)
        else matching_progress.empty_payload(operation_id=task_id)
    )
    activity = payload.get("activity")
    reasons = payload.get("degraded_reasons")
    return MatchingTaskStatusOut(
        task_id=task_id,
        state=result.state,
        done=result.done,
        stages=[MatchingStageOut(**stage) for stage in payload["stages"]],
        candidate_count=int(payload.get("candidate_count") or 0),
        scored_count=int(payload.get("scored_count") or 0),
        # The activity block travels in the SAME payload as the stages, so the
        # two can never be read a poll apart from each other.
        activity=ActivityOut(**activity) if isinstance(activity, dict) else None,
        # Server-written sentences saying what this run could not do (the
        # embedding service was down, some candidates could not be assessed).
        degraded=bool(payload.get("degraded")),
        degraded_reasons=[str(r) for r in reasons] if isinstance(reasons, list) else [],
    )

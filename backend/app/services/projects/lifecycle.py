"""The execution lifecycle of a candidate project: claim, heartbeat, bounded failure.

`pipeline.process_project` turns a submission into evidence. This module owns
the part around it that a lost or repeated dispatch exposes (2026-11-01):

- CLAIM. Two deliveries of one project (a Lambda redelivery, a sweep re-drive
  beside a slow start) must not both run the pipeline. `claim` moves
  `submitted` to `processing` with one conditional UPDATE, and a `processing`
  row with a fresh `updated_at` belongs to a live worker, so the second
  delivery stands down. `updated_at` IS the heartbeat: the task body touches it
  while it works, so a `processing` row whose `updated_at` has gone quiet is a
  lost worker and may be claimed again. A reading that takes its worker down
  every time leaves nothing else behind, so `claim` counts the lost runs on the
  row and ends the project at the bound (2026-12-23).
- A TRANSIENT FETCH FAILURE IS RECORDED, NOT LOST. `RepositoryUnavailable`
  escapes the pipeline by design, and the escape rolled back the pipeline's
  own writes, so a project whose repository could not be read stayed
  `submitted` with nothing on the row for ever (live, 2026-10-31: three
  projects, twelve failed runs, no change on any row). `record_fetch_failure`
  counts the failure on the row and, at the bound, ends the project as
  `failed_extraction` with a sentence the candidate can act on. A run in which
  the reader read no file at all is counted the same way and tried again at
  once: a busy worker is no verdict on the files.
- A STUCK PROJECT HAS AN END. `fail_stuck` is what the intake sweep does after
  its re-dispatches have not moved a row.

Every status_detail here is read by a candidate: plain words, no internals.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import and_, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.candidate import JobCandidateLink
from app.models.job import Job
from app.models.project import (
    STATUS_FAILED_EXTRACTION,
    STATUS_PROCESSING,
    STATUS_SUBMITTED,
    CandidateProject,
)
from app.workers import jobs
from app.workers.dispatch import dispatch_after_commit, dispatch_once_after_commit

#: A `processing` row untouched for this long has lost its worker. The job
#: ledger's own figures, so the queue's next delivery finds both of them free.
LEASE = timedelta(seconds=jobs.STALE_HEARTBEAT)
#: How often the task body touches `updated_at` while it works.
HEARTBEAT_SECONDS = jobs.HEARTBEAT_INTERVAL
#: Failed attempts to get or read the files before the project is ended.
MAX_FETCH_FAILURES = 4
#: Runs whose worker was lost before the project is ended. The queue delivers a
#: message five times, so the delivery that ends it still comes.
MAX_LOST_RUNS = 3
#: Intake-sweep re-dispatches of a project that never reached a result.
MAX_STUCK_REDISPATCHES = 5
#: A `submitted` row older than this has had its dispatch lost.
STUCK_AFTER = timedelta(minutes=30)

DETAIL_RETRYING = (
    "We could not get your project files just now. We will try again shortly."
)
DETAIL_READING_AGAIN = (
    "We could not read your project files just now. We will try again shortly."
)
DETAIL_REPOSITORY_GAVE_UP = (
    "We could not reach your repository after several tries. Check that the "
    "link is correct and the repository is public, then try again."
)
DETAIL_UPLOAD_GAVE_UP = (
    "We could not open your uploaded file after several tries. Try again, or "
    "remove this project and upload it once more."
)
DETAIL_READING_GAVE_UP = (
    "We could not read the files of this project after several tries. Try "
    "again, or remove this project and add another copy."
)
DETAIL_STUCK = (
    "Reading this project did not finish after several tries. Try again, or "
    "remove this project and add another copy."
)
DETAIL_CRASHED = (
    "Something went wrong on our side while reading this project. Please try again."
)

CLAIMED = "claimed"
BUSY = "busy"
ENDED = "ended"
PASS_THROUGH = "pass"
MISSING = "missing"


def _now() -> datetime:
    return datetime.now(timezone.utc)


async def claim(session: AsyncSession, project_id: uuid.UUID) -> str:
    """Take the project for this worker, or learn that another worker has it.

    Returns CLAIMED, BUSY (a live worker holds it), MISSING, ENDED (it took down
    `MAX_LOST_RUNS` workers, so it is now failed), or PASS_THROUGH for
    every other status, which the pipeline already handles by its own rules (a
    processed project returns at once, a partial one completes its AI stage).
    Reads columns, not the entity, so the identity map holds no stale status.
    """
    current = (
        await session.execute(
            select(CandidateProject.status).where(CandidateProject.id == project_id)
        )
    ).scalar_one_or_none()
    if current is None:
        return MISSING
    if current not in (STATUS_SUBMITTED, STATUS_PROCESSING):
        return PASS_THROUGH
    now = _now()
    claimed = (
        await session.execute(
            update(CandidateProject)
            .where(
                CandidateProject.id == project_id,
                or_(
                    CandidateProject.status == STATUS_SUBMITTED,
                    and_(
                        CandidateProject.status == STATUS_PROCESSING,
                        or_(
                            CandidateProject.updated_at.is_(None),
                            CandidateProject.updated_at < now - LEASE,
                        ),
                    ),
                ),
            )
            .values(
                status=STATUS_PROCESSING,
                status_detail="Getting your project files.",
                updated_at=now,
            )
            .returning(CandidateProject.id)
        )
    ).first()
    verdict = CLAIMED if claimed is not None else BUSY
    if verdict == CLAIMED and current == STATUS_PROCESSING:
        project = await session.get(CandidateProject, project_id, populate_existing=True)
        lost = int((project.telemetry_json or {}).get("lost_runs", 0)) + 1
        project.telemetry_json = {**(project.telemetry_json or {}), "lost_runs": lost}
        if lost >= MAX_LOST_RUNS:
            fail_stuck(project)
            verdict = ENDED
    await session.commit()
    return verdict


async def touch(session: AsyncSession, project_id: uuid.UUID) -> None:
    """The heartbeat: only a row still `processing` is touched."""
    await session.execute(
        update(CandidateProject)
        .where(
            CandidateProject.id == project_id,
            CandidateProject.status == STATUS_PROCESSING,
        )
        .values(updated_at=_now())
    )
    await session.commit()


async def record_fetch_failure(
    session: AsyncSession, project_id: uuid.UUID, *, nothing_read: bool = False
) -> bool:
    """Count a failure to get the files on the row, or with `nothing_read` to
    read any of them. True when it ended the project.

    The caller has rolled the pipeline's session back; this re-reads the row.
    Below the bound the project returns to `submitted` with a sentence saying it
    will be tried again; at the bound it is `failed_extraction`, which the sweep
    does not retry and the candidate can resubmit from. A reading is tried again
    as a new job: the sweep comes only at night, and an assessment may wait.
    """
    project = (
        await session.execute(
            select(CandidateProject)
            .where(CandidateProject.id == project_id)
            .execution_options(populate_existing=True)
        )
    ).scalar_one_or_none()
    if project is None:
        return False
    telemetry = dict(project.telemetry_json or {})
    failures = int(telemetry.get("fetch_failures", 0)) + 1
    telemetry["fetch_failures"] = failures
    project.telemetry_json = telemetry
    project.updated_at = _now()
    ended = failures >= MAX_FETCH_FAILURES
    if ended:
        project.status = STATUS_FAILED_EXTRACTION
        project.failure_code = "nothing_read" if nothing_read else "source_unavailable"
        project.status_detail = (
            DETAIL_READING_GAVE_UP if nothing_read
            else DETAIL_REPOSITORY_GAVE_UP if project.repository_url
            else DETAIL_UPLOAD_GAVE_UP
        )
    else:
        project.status = STATUS_SUBMITTED
        project.status_detail = DETAIL_READING_AGAIN if nothing_read else DETAIL_RETRYING
        if nothing_read:
            dispatch_after_commit(
                session, "pickready.process_candidate_project", args=[str(project_id)],
                resource_type="candidate_project", resource_id=project_id, idempotent=True,
            )
    await session.commit()
    return ended


async def record_crash(session: AsyncSession, project_id: uuid.UUID) -> None:
    """An error nobody expected, put on the row. Without this the project stays
    `processing`, and the candidate waits an hour for the sweep to notice. The
    first crash is tried again by the task's own retry; the second ends it. A
    project already read keeps its evidence and only its summary is missing."""
    project = (
        await session.execute(
            select(CandidateProject)
            .where(CandidateProject.id == project_id)
            .execution_options(populate_existing=True)
        )
    ).scalar_one_or_none()
    if project is None or project.status != STATUS_PROCESSING:
        return
    telemetry = dict(project.telemetry_json or {})
    telemetry["crashes"] = int(telemetry.get("crashes", 0)) + 1
    project.telemetry_json = telemetry
    project.updated_at = _now()
    if telemetry["crashes"] >= 2:
        project.status = STATUS_FAILED_EXTRACTION
        project.failure_code = "reading_crashed"
        project.status_detail = DETAIL_CRASHED
    else:
        project.status = STATUS_SUBMITTED
        project.status_detail = DETAIL_RETRYING
    await session.commit()


async def refresh_matching(session: AsyncSession, candidate_id: uuid.UUID) -> int:
    """Ask AI Matching to read this person again for every live application,
    because a project was read or removed. After the commit, and at most one
    waiting run for each profile. Returns how many were asked for."""
    profile_ids = (
        await session.execute(
            select(JobCandidateLink.profile_id)
            .join(Job, Job.id == JobCandidateLink.job_id)
            .where(
                JobCandidateLink.candidate_id == candidate_id,
                JobCandidateLink.profile_id.is_not(None),
                JobCandidateLink.archived_at.is_(None),
                Job.closed_at.is_(None),
                Job.archived_at.is_(None),
            )
            .distinct()
        )
    ).scalars().all()
    for profile_id in profile_ids:
        await dispatch_once_after_commit(
            session,
            "pickready.yukti_score_profile",
            dedupe_key=f"yukti_score_profile:{profile_id}",
            args=[str(profile_id)],
            resource_type="profile",
            resource_id=profile_id,
        )
    return len(profile_ids)


def start_again(project: CandidateProject) -> None:
    """The candidate asked for another try: every counted failure is forgiven,
    or a project that used up its tries would fail again at the first hiccup."""
    counted = {
        "fetch_failures", "lost_runs", "sweep_redispatches", "crashes", "interpretation_runs",
    }
    project.telemetry_json = {
        key: value for key, value in (project.telemetry_json or {}).items() if key not in counted
    }
    project.status = STATUS_SUBMITTED
    project.failure_code = None
    project.status_detail = "Waiting to be read again."
    project.updated_at = _now()


def is_stuck(project: CandidateProject, now: datetime) -> bool:
    """A `submitted` row past `STUCK_AFTER`, or a `processing` row that lost its heartbeat."""
    if project.status == STATUS_SUBMITTED:
        return project.created_at < now - STUCK_AFTER
    if project.status == STATUS_PROCESSING:
        beat = project.updated_at or project.created_at
        return beat < now - LEASE
    return False


def fail_stuck(project: CandidateProject) -> None:
    """End a project the sweep has re-dispatched to no effect."""
    project.status = STATUS_FAILED_EXTRACTION
    project.failure_code = "analysis_timeout"
    project.status_detail = DETAIL_STUCK
    project.updated_at = _now()

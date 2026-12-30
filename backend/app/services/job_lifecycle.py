"""A job's 30 days, its hold, and what happens when the 30 days are over (build document section 9).

A job LOCKS when it is published and is valid for 30 days from that moment
(`job_posting.POSTING_DAYS`, read from the generated `posting_end_date`). There
is no Extend. Hold and Close never stop the count:

* within the 30 days, removing a hold or a close continues the SAME job with
  the days it has left;
* after the 30 days, the job can only be ACTIVATED AS A NEW JOB
  (`activate_as_new`): every detail is copied into a new draft with its own
  reference, linked to the earlier one (`jobs.previous_job_id`), which the team
  can change before publishing it for a fresh 30 days. The earlier job's
  candidates are carried across (`job_candidate_links.carried_from_link_id`),
  so their earlier reports stay readable and are never charged again.

Every event is recorded with its date and person in `job_lifecycle_events`
(build document section 15): a change made before publishing (one row per
changed fact), publication, hold, hold removed, close, close removed and an
activation as a new job. Days on hold are derived from the hold rows.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import inspect as sa_inspect
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.assessment import JobCompetency
from app.models.candidate import JobCandidateLink
from app.models.enums import JobStatus
from app.models.job import Job
from app.models.vhint import JobVHintSettings
from app.services import (
    assessment_contract,
    hiring_pipeline,
    intelligence_events,
    intelligence_requisitions,
    job_posting,
)

CHANGED_BEFORE_PUBLISH = "changed_before_publish"
PUBLISHED = "published"
HELD = "held"
HOLD_REMOVED = "hold_removed"
CLOSED = "closed"
CLOSE_REMOVED = "close_removed"
ACTIVATED_AS_NEW = "activated_as_new"
#: Mirrored by `ck_job_lifecycle_events_kind` (migration 0175).
KINDS: tuple[str, ...] = (
    CHANGED_BEFORE_PUBLISH, PUBLISHED, HELD, HOLD_REMOVED, CLOSED, CLOSE_REMOVED, ACTIVATED_AS_NEW,
)

#: The facts a change row may carry verbatim. The job description is recorded
#: as "changed" only: its text is long and lives on the job.
_VERBATIM_LIMIT = 500

#: The server's sentences, rendered verbatim by the job page.
OVER_DETAIL = (
    "30 days are over for this job, so it will be activated as a new job. Your "
    "existing candidates will be available, and new V-HINT reports will use credits."
)
NOT_OVER_DETAIL = "This job still has days left. Remove the hold or the close to continue it."
NOT_ON_HOLD_DETAIL = "This job is not on hold."
ALREADY_ON_HOLD_DETAIL = "This job is already on hold."
NOT_CLOSED_DETAIL = "This job is not closed."
PURGED_DETAIL = (
    "This job's assessment records were deleted after it was closed, so it cannot "
    "continue. Activate it as a new job instead."
)
#: The remark on a carried candidate's first stage.
CARRIED_REMARK = "From the earlier job"


class LifecycleRefused(Exception):
    """Refused with the server's sentence; the route renders it verbatim."""

    def __init__(self, status_code: int, detail: str) -> None:
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail


async def record(
    session: AsyncSession,
    job: Job,
    kind: str,
    *,
    actor_user_id: uuid.UUID | None,
    field: str | None = None,
    old_value: str | None = None,
    new_value: str | None = None,
    related_job_id: uuid.UUID | None = None,
) -> None:
    """One `job_lifecycle_events` row, dated by the database."""
    if kind not in KINDS:
        raise ValueError(f"unknown job lifecycle event {kind!r}")
    await session.execute(
        text(
            "INSERT INTO job_lifecycle_events (tenant_id, job_id, kind, field, old_value, "
            "new_value, related_job_id, actor_user_id) VALUES (:tid, :jid, :kind, :field, "
            ":old, :new, :related, :actor)"
        ),
        {
            "tid": str(job.tenant_id), "jid": str(job.id), "kind": kind, "field": field,
            "old": old_value, "new": new_value,
            "related": str(related_job_id) if related_job_id else None,
            "actor": str(actor_user_id) if actor_user_id else None,
        },
    )


async def facts(session: AsyncSession, job_id: uuid.UUID) -> dict[str, str]:
    """The job's facts as display text, the same reading the requisition uses."""
    return await intelligence_requisitions.current_facts(session, job_id)


async def record_changes_before_publish(
    session: AsyncSession, job: Job, before: dict[str, str], *, actor_user_id: uuid.UUID
) -> None:
    """One row per fact that changed while the job is a draft. A published job
    records nothing here: it is locked, and its requisition records changes
    after approval (`intelligence_requisitions.record_changes`)."""
    if job.ratified_at is not None:
        return
    after = await facts(session, job.id)
    for name in sorted(set(before) | set(after)):
        old, new = before.get(name), after.get(name)
        if old == new:
            continue
        verbatim = name != "job_description"
        await record(
            session, job, CHANGED_BEFORE_PUBLISH, actor_user_id=actor_user_id, field=name,
            old_value=old[:_VERBATIM_LIMIT] if verbatim and old else None,
            new_value=new[:_VERBATIM_LIMIT] if verbatim and new else None,
        )


def _over(job: Job | dict[str, Any], now: datetime | None = None) -> bool:
    ratified = job.get("ratified_at") if isinstance(job, dict) else job.ratified_at
    return ratified is not None and job_posting.validity(job, now).over


def close_refusal(job: Job | dict[str, Any], now: datetime | None = None) -> str | None:
    """Why a close can no longer be removed (the records are purged, or the 30
    days are over), or None while `remove_close` could still undo it. A row
    mapping with the job's columns is read the same as the ORM object."""
    purged = job.get("assessment_purged_at") if isinstance(job, dict) else job.assessment_purged_at
    if purged is not None:
        return PURGED_DETAIL
    if _over(job, now):
        return OVER_DETAIL
    return None


async def hold(session: AsyncSession, job: Job, *, actor_user_id: uuid.UUID) -> None:
    if job.ratified_at is None:
        raise LifecycleRefused(409, "This job has never been published, so there is nothing to hold.")
    if job.held_at is not None:
        raise LifecycleRefused(409, ALREADY_ON_HOLD_DETAIL)
    job.held_at = datetime.now(timezone.utc)
    await session.flush()
    await record(session, job, HELD, actor_user_id=actor_user_id)


async def remove_hold(session: AsyncSession, job: Job, *, actor_user_id: uuid.UUID) -> None:
    """Within the 30 days the same job continues with the days left; after
    them it can only be activated as a new job."""
    if job.held_at is None:
        raise LifecycleRefused(409, NOT_ON_HOLD_DETAIL)
    if _over(job):
        raise LifecycleRefused(409, OVER_DETAIL)
    job.held_at = None
    await session.flush()
    await record(session, job, HOLD_REMOVED, actor_user_id=actor_user_id)


async def remove_close(session: AsyncSession, job: Job, *, actor_user_id: uuid.UUID) -> None:
    """Continue a closed job within its 30 days. The withheld assessment
    records are readable again and nothing is purged."""
    if job.closed_at is None:
        raise LifecycleRefused(409, NOT_CLOSED_DETAIL)
    refused = close_refusal(job)
    if refused is not None:
        raise LifecycleRefused(409, refused)
    job.closed_at = None
    job.closed_reason = None
    job.assessment_purge_due_at = None
    job.assessment_dispute_opened_at = None
    job.assessment_dispute_opened_by = None
    job.lifecycle_state = hiring_pipeline.JobLifecycleState.PUBLISHED.value
    await session.flush()
    await intelligence_requisitions.reopen(
        session, job.id, actor_user_id=actor_user_id, reason="The close was removed",
        cause=intelligence_requisitions.SLOT_JOB_CLOSED,
    )
    await intelligence_events.on_restored(session, job_id=job.id)
    await record(session, job, CLOSE_REMOVED, actor_user_id=actor_user_id)


#: Job columns an activation copies. Everything else (publication, the window,
#: closure, hold, retention, the correlation id) starts fresh.
_COPIED_JOB_COLUMNS: tuple[str, ...] = (
    "title", "department", "department_id", "level", "jd_json", "jd_markdown",
    "experience_min_years", "experience_max_years", "compensation_json", "hiring_team_json",
    "requirement_period", "assessment_status", "assessment_grade", "about_company",
    "work_life", "benefits", "framework_generated_at", "framework_approved_at",
    "assessment_context_json", "skills_draft_status", "skills_drafted_at", "question_target",
    "role_classification", "classification_confidence", "classification_signals",
    "classification_locked", "credit_cost_per_report", "classification_tentative",
    "classification_overridden", "classification_override_by", "raw_jd_text",
)
_SKIPPED_ROW_COLUMNS = frozenset({"id", "job_id", "created_at", "updated_at"})


def _row_values(row: Any, skip: frozenset[str]) -> dict[str, Any]:
    mapper = sa_inspect(type(row))
    return {
        attr.key: getattr(row, attr.key)
        for attr in mapper.column_attrs
        if attr.key not in skip and not any(column.computed is not None for column in attr.columns)
    }


async def activate_as_new(session: AsyncSession, job: Job, *, actor: Any) -> Job:
    """Copy a job whose 30 days are over into a new draft, linked to it.

    Copies every detail (the document, the job details, the saved skills, the
    V-HINT settings unlocked, the requisition facts and the team) so the team
    can change them before publishing. Carries every candidate still on the
    earlier job (`_carry_candidates`), each pointing at their earlier
    application. The route has checked the caller's authority over the
    earlier job; nobody outside its team is seated. The new job is published, and
    passes every publication gate, like any other.
    """
    if job.ratified_at is None or not _over(job):
        raise LifecycleRefused(409, NOT_OVER_DETAIL)
    from app.services import job_access  # noqa: PLC0415  (it imports the grant engine)

    saved = await assessment_contract.skills_saved(session, job.id)
    successor = Job(
        **{name: getattr(job, name) for name in _COPIED_JOB_COLUMNS},
        tenant_id=job.tenant_id,
        status=JobStatus.draft,
        created_by=actor.user_id,
        lifecycle_state=(
            hiring_pipeline.JobLifecycleState.FINALIZED.value
            if saved
            else hiring_pipeline.JobLifecycleState.DRAFT.value
        ),
        previous_job_id=job.id,
        correlation_id=f"job-{uuid.uuid4().hex}",
        posting_start_date=datetime.now(timezone.utc),
    )
    session.add(successor)
    await session.flush()

    competencies = (
        await session.execute(
            select(JobCompetency).where(JobCompetency.job_id == job.id, JobCompetency.is_active.is_(True))
        )
    ).scalars().all()
    for row in competencies:
        session.add(JobCompetency(**_row_values(row, _SKIPPED_ROW_COLUMNS), job_id=successor.id))

    settings = (
        await session.execute(select(JobVHintSettings).where(JobVHintSettings.job_id == job.id))
    ).scalar_one_or_none()
    if settings is not None:
        values = _row_values(
            settings, _SKIPPED_ROW_COLUMNS | {"version", "locked_at", "locked_by", "locked_on_behalf_of"}
        )
        session.add(JobVHintSettings(**values, job_id=successor.id))

    stated = await intelligence_requisitions.stated(session, job.id)
    if stated:
        stated.pop("approval_date", None)
        await intelligence_requisitions.save(
            session, successor.id,
            intelligence_requisitions.RequisitionIn(**{k: v for k, v in stated.items() if v is not None}),
            actor_user_id=actor.user_id,
        )

    # The earlier team, seat for seat. Nobody who was not on it is seated: the
    # caller's own reach (checked by the route) is what lets them open it.
    await session.execute(
        text(
            "INSERT INTO job_assignments (tenant_id, job_id, user_id, assignment_role, active, "
            "assigned_by, permissions_json) SELECT tenant_id, :new, user_id, assignment_role, true, "
            ":by, permissions_json FROM job_assignments WHERE job_id = :old AND active"
        ),
        {"new": str(successor.id), "old": str(job.id), "by": str(actor.user_id)},
    )
    job_access.forget(session)

    await _carry_candidates(session, job, successor, actor.user_id)
    await record(
        session, successor, ACTIVATED_AS_NEW, actor_user_id=actor.user_id, related_job_id=job.id
    )
    await session.refresh(successor)
    return successor


async def _carry_candidates(
    session: AsyncSession, earlier: Job, successor: Job, actor_user_id: uuid.UUID
) -> None:
    """Every application still on the earlier job, onto the new one, each with
    its own `pipeline_status` row. A decision already made stays made: a
    person not shortlisted (rejected) or joined keeps that status. A sourced
    person stays sourced; everybody else enters as applied, so the team can
    send them the new job's assessment."""
    links = (
        await session.execute(
            select(JobCandidateLink).where(
                JobCandidateLink.job_id == earlier.id, JobCandidateLink.archived_at.is_(None)
            )
        )
    ).scalars().all()
    now = datetime.now(timezone.utc)
    for old in links:
        previous = hiring_pipeline.normalize(old.status)
        status = (
            previous
            if previous in hiring_pipeline.TERMINAL or previous == hiring_pipeline.SOURCED
            else hiring_pipeline.APPLIED
        )
        link = JobCandidateLink(
            tenant_id=successor.tenant_id,
            job_id=successor.id,
            candidate_id=old.candidate_id,
            profile_id=old.profile_id,
            source=old.source,
            source_type=old.source_type,
            application_source=old.application_source,
            validation_json=old.validation_json,
            carried_from_link_id=old.id,
            status=status,
            status_updated_at=now,
            current_stage=hiring_pipeline.STAGE_LABELS.get(status, status),
        )
        session.add(link)
        await session.flush()
        await session.execute(
            text(
                "INSERT INTO pipeline_status "
                "(id, tenant_id, job_candidate_link_id, status, remarks, set_by, at) "
                "VALUES (gen_random_uuid(), :tid, :lid, :status, :remarks, :actor, :at)"
            ),
            {
                "tid": str(link.tenant_id), "lid": str(link.id), "status": status,
                "remarks": CARRIED_REMARK, "actor": str(actor_user_id), "at": now,
            },
        )


async def same_details_as_earlier(session: AsyncSession, job: Job) -> bool | None:
    """Whether this job states exactly what the job it was activated from
    stated: the document, title, band, assessment grade and saved skills. None
    when it was not activated from one. When True the earlier reports can be
    compared with new ones; when False they can only be viewed."""
    if job.previous_job_id is None:
        return None
    earlier = await session.get(Job, job.previous_job_id)
    if earlier is None:
        return None

    def described(row: Job) -> tuple[Any, ...]:
        return (
            (row.jd_markdown or "").strip(), row.title, row.experience_min_years,
            row.experience_max_years, row.assessment_grade,
        )

    async def skills(job_id: uuid.UUID) -> list[tuple[str, str, str]]:
        rows = await session.execute(
            select(JobCompetency.category, JobCompetency.name, JobCompetency.observable_evidence)
            .where(JobCompetency.job_id == job_id, JobCompetency.is_active.is_(True))
        )
        return sorted((c, n, e or "") for c, n, e in rows)

    return described(job) == described(earlier) and await skills(job.id) == await skills(earlier.id)

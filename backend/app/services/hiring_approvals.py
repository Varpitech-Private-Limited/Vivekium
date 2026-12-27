"""Approvals on a job: who was asked, in what order, and what they decided.

Creating a job, approving its requisition, approving its evaluation framework,
publishing it and approving a hire are separate acts. Which of them wait for an
approval is the company's policy (`tenant_access_policies`; no row means none,
which is the flow as it was).

A ROUND is the steps opened together: the rows of one job (or application) and
workflow that share `requested_at`. The newest round is the one that counts, and
it is approved when every one of its steps is.
"""
from __future__ import annotations

import uuid
from collections.abc import Sequence
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import ColumnElement, exists, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from app.models.access import ApprovalRequest, TenantAccessPolicy
from app.models.assessment import JobCompetency
from app.models.candidate import JobCandidateLink
from app.models.job import Job
from app.services import capabilities as caps
from app.services import intelligence_requisitions, job_access, job_team
from app.services.audit import record_action

ACTION_REQUESTED = "approval.requested"
ACTION_DECIDED = "approval.decided"

PENDING, APPROVED, RETURNED, CANCELLED = "pending", "approved", "returned", "cancelled"
REQUISITION, FRAMEWORK, HIRING_DECISION, OFFER = (
    "requisition", "framework", "hiring_decision", "offer",
)

WORKFLOW_LABELS: dict[str, str] = {
    REQUISITION: "Requisition",
    FRAMEWORK: "Skills and outcomes",
    HIRING_DECISION: "Final hiring decision",
    OFFER: "Offer",
}
#: workflow -> (what approving takes, what asking takes).
_CAPABILITY: dict[str, tuple[str, str]] = {
    REQUISITION: (caps.APPROVE_REQUISITION, caps.EDIT_JOB_DESCRIPTION),
    FRAMEWORK: (caps.APPROVE_FRAMEWORK, caps.FINALIZE_ROLE_DEFINITION),
    HIRING_DECISION: (caps.APPROVE_DECISION, caps.DECIDE_PROFILE),
    OFFER: (caps.APPROVE_DECISION, caps.DECIDE_PROFILE),
}
#: The workflows about one candidate rather than the job.
_PER_APPLICATION = frozenset({HIRING_DECISION, OFFER})

REQUISITION_REQUIRED = "This job needs an approved requisition before it can be published."
FRAMEWORK_REQUIRED = (
    "Your company asks for the skills and outcomes to be approved before they are saved. "
    "Ask for that approval, or ask again if the skills changed since it was given."
)
DECISION_REQUIRED = "This candidate needs an approved hiring decision before an offer."


async def policy(session: AsyncSession, tenant_id: Any) -> TenantAccessPolicy:
    """The company's policy; an unsaved all-False one when none was set."""
    row = await session.get(TenantAccessPolicy, uuid.UUID(str(tenant_id)))
    return row or TenantAccessPolicy(
        tenant_id=uuid.UUID(str(tenant_id)),
        requisition_approval_required=False,
        framework_approval_required=False,
        decision_approval_required=False,
        requester_may_approve=False,
    )


async def _round(
    session: AsyncSession,
    job_id: uuid.UUID,
    workflows: Sequence[str],
    link_id: uuid.UUID | None,
    *,
    lock: bool = False,
) -> list[ApprovalRequest]:
    """The newest round, in step order."""
    same = (
        ApprovalRequest.job_id == job_id,
        ApprovalRequest.workflow_type.in_(workflows),
        ApprovalRequest.job_candidate_link_id == link_id
        if link_id is not None
        else ApprovalRequest.job_candidate_link_id.is_(None),
    )
    newest = select(func.max(ApprovalRequest.requested_at)).where(*same).scalar_subquery()
    query = (
        select(ApprovalRequest)
        .where(*same, ApprovalRequest.requested_at == newest)
        .order_by(ApprovalRequest.sequence)
        .execution_options(populate_existing=True)
    )
    if lock:
        query = query.with_for_update()
    return list((await session.execute(query)).scalars())


async def _approved_at(
    session: AsyncSession,
    job_id: uuid.UUID,
    workflows: Sequence[str],
    link_id: uuid.UUID | None = None,
) -> datetime | None:
    """When the newest round was fully approved, or None."""
    steps = await _round(session, job_id, workflows, link_id)
    if not steps or any(step.status != APPROVED for step in steps):
        return None
    return max(step.decided_at for step in steps if step.decided_at is not None)


async def publication_refusal(session: AsyncSession, job: Job) -> str | None:
    """Why `job` may not be published yet for want of an approved requisition.

    The ONE gate every publication passes (`api/jobs.publish_job`; an
    activated job is a draft and publishes through it too). It asks for an
    approved requisition when the company's policy requires one AND whenever
    somebody asked for one that is still open: a requisition sent for approval
    is not approved by publishing past it, whatever the policy says (build
    document section 1, item 12). A request somebody cancelled asks nothing.
    """
    asked = [
        step for step in await _round(session, job.id, [REQUISITION], None)
        if step.status != CANCELLED
    ]
    if not asked and not (await policy(session, job.tenant_id)).requisition_approval_required:
        return None
    return None if await _approved_at(session, job.id, [REQUISITION]) else REQUISITION_REQUIRED


async def framework_refusal(
    session: AsyncSession, job: Job, *, saving_skills: bool
) -> str | None:
    """Saving the skills needs an approval of the skills as they stand, so one
    changed afterwards asks for a new approval. Locking the V-HINT settings
    comes after that save, so it asks only that the framework was approved."""
    if not (await policy(session, job.tenant_id)).framework_approval_required:
        return None
    approved_at = await _approved_at(session, job.id, [FRAMEWORK])
    if approved_at is None:
        return FRAMEWORK_REQUIRED
    if not saving_skills:
        return None
    changed_at = (
        await session.execute(
            select(
                func.max(func.coalesce(JobCompetency.updated_at, JobCompetency.created_at))
            ).where(JobCompetency.job_id == job.id)
        )
    ).scalar()
    return FRAMEWORK_REQUIRED if changed_at is not None and changed_at > approved_at else None


async def offer_refusal(
    session: AsyncSession, *, tenant_id: Any, job_id: uuid.UUID, link_id: uuid.UUID
) -> str | None:
    if not (await policy(session, tenant_id)).decision_approval_required:
        return None
    approved = await _approved_at(session, job_id, [HIRING_DECISION, OFFER], link_id)
    return None if approved else DECISION_REQUIRED


def _may_approve(theirs: job_access.Access, job: Job, workflow: str) -> bool:
    return theirs.reaches(job.id, job.department_id) and theirs.allows(
        _CAPABILITY[workflow][0], job.id
    )


async def all_can_approve(
    session: AsyncSession, job: Job, workflow: str, user_ids: Sequence[uuid.UUID]
) -> bool:
    """Whether each of these colleagues is active, reaches the job, and may give
    this approval on it."""
    people = await job_team.colleagues(session, job.tenant_id, user_ids)
    return len(people) == len(set(user_ids)) and all(
        _may_approve(theirs, job, workflow)
        for theirs in await job_access.load_many(session, job.tenant_id, people)
    )


async def _require_may_ask(session: AsyncSession, job: Job, actor: Any, workflow: str) -> None:
    asking = _CAPABILITY[workflow][1]
    if not await job_access.allows(session, actor, asking, job.id):
        raise job_team.TeamRefused(403, f"Missing capability: {asking}")


async def approvers(
    session: AsyncSession, job: Job, actor: Any, workflow: str
) -> list[job_team.Colleague]:
    """Who this person could ask. A convenience for the screen: `request`
    checks every approver again."""
    await _require_may_ask(session, job, actor, workflow)
    may_self_approve = (await policy(session, job.tenant_id)).requester_may_approve
    people = [
        person
        for person in await job_team.who_might_hold(session, job, _CAPABILITY[workflow][0])
        if may_self_approve or person.user_id != actor.user_id
    ]
    answers = await job_access.load_many(session, job.tenant_id, people)
    return [
        person
        for person, theirs in zip(people, answers, strict=True)
        if _may_approve(theirs, job, workflow)
    ]


async def request(
    session: AsyncSession,
    job: Job,
    actor: Any,
    workflow: str,
    approver_ids: Sequence[uuid.UUID],
    link_id: uuid.UUID | None,
) -> list[ApprovalRequest]:
    """Open one step per approver, in the order given."""
    await job_team.lock(session, job.id)
    await _require_may_ask(session, job, actor, workflow)
    access = await job_access.load(session, actor)
    if (workflow in _PER_APPLICATION) != (link_id is not None):
        raise job_team.TeamRefused(
            422, "Name the candidate for a hiring decision or an offer, and only for those."
        )
    if link_id is not None:
        link = await session.get(JobCandidateLink, link_id)
        if link is None or link.job_id != job.id:
            raise job_team.TeamRefused(404, "Application not found")
    if len(set(approver_ids)) != len(approver_ids):
        raise job_team.TeamRefused(422, "Name each approver once.")
    may_self_approve = (await policy(session, job.tenant_id)).requester_may_approve
    if access.user_id in approver_ids and not may_self_approve:
        raise job_team.TeamRefused(422, "You cannot approve your own request. Choose a colleague.")

    if not await all_can_approve(session, job, workflow, approver_ids):
        raise job_team.TeamRefused(
            422, "Every approver must be able to give this approval on this job."
        )
    open_steps = [
        step for step in await _round(session, job.id, [workflow], link_id, lock=True)
        if step.status == PENDING
    ]
    if open_steps:
        # A round nobody can finish must not block the job for good.
        if await all_can_approve(
            session, job, workflow, [step.approver_user_id for step in open_steps]
        ):
            raise job_team.TeamRefused(409, "This approval is already waiting for a decision.")
        await _cancel(session, open_steps)
    now = datetime.now(timezone.utc)
    steps = [
        ApprovalRequest(
            tenant_id=job.tenant_id,
            job_id=job.id,
            job_candidate_link_id=link_id,
            workflow_type=workflow,
            sequence=number,
            approver_user_id=user_id,
            status=PENDING,
            requested_by=access.user_id,
            requested_at=now,
        )
        for number, user_id in enumerate(approver_ids, start=1)
    ]
    session.add_all(steps)
    await session.flush()
    await record_action(
        session,
        action=ACTION_REQUESTED,
        actor_user_id=access.user_id,
        actor_role=access.role.value,
        tenant_id=job.tenant_id,
        resource_type="approval_request",
        resource_id=steps[0].id,
        job_id=job.id,
        application_id=link_id,
        correlation_id=job.correlation_id,
        new_state={"workflow": workflow, "approvers": [str(user_id) for user_id in approver_ids]},
    )
    return steps


async def _cancel(session: AsyncSession, steps: Sequence[ApprovalRequest]) -> None:
    if steps:
        await session.execute(
            update(ApprovalRequest)
            .where(ApprovalRequest.id.in_([step.id for step in steps]))
            .values(status=CANCELLED, decided_at=datetime.now(timezone.utc))
        )


async def decidable(
    session: AsyncSession, actor: Any, steps: Sequence[ApprovalRequest]
) -> set[uuid.UUID]:
    """The steps that are theirs to decide now, their turn included."""
    mine = [s for s in steps if s.status == PENDING and s.approver_user_id == actor.user_id]
    if not mine:
        return set()
    access = await job_access.load(session, actor)
    may_self_approve = (await policy(session, actor.tenant_id)).requester_may_approve
    theirs = {s.id for s in mine if _refusal(access, s, may_self_approve) is None}
    if not theirs:
        return set()
    # An earlier step of the newest round of the same thing that is not approved.
    step, earlier, newest = ApprovalRequest, aliased(ApprovalRequest), aliased(ApprovalRequest)

    def same(other: Any) -> tuple[ColumnElement[bool], ...]:
        return (
            other.job_id == step.job_id,
            other.workflow_type == step.workflow_type,
            other.job_candidate_link_id.is_not_distinct_from(step.job_candidate_link_id),
        )

    blocked = select(step.id).where(
        step.id.in_(theirs),
        exists().where(
            *same(earlier),
            earlier.sequence < step.sequence,
            earlier.status != APPROVED,
            earlier.requested_at
            == select(func.max(newest.requested_at)).where(*same(newest)).scalar_subquery(),
        ),
    )
    return theirs - set((await session.execute(blocked)).scalars())


def _refusal(
    access: job_access.Access, step: ApprovalRequest, may_self_approve: bool
) -> str | None:
    """Why this approver may not decide it, whatever its turn."""
    if step.approver_user_id != access.user_id:
        return "This approval is waiting for somebody else."
    approving = _CAPABILITY[step.workflow_type][0]
    if not access.allows(approving, step.job_id):
        return f"Missing capability: {approving}"
    if step.requested_by == access.user_id and not may_self_approve:
        return "You cannot approve your own request."
    return None


async def decide(
    session: AsyncSession, actor: Any, approval_id: uuid.UUID, decision: str, reason: str | None
) -> ApprovalRequest:
    """Record one decision. The job's lock is taken first and the approver's
    authority read after it, so somebody being taken off the job at this moment
    is off it before they decide or after, never during. The round is locked in
    step order, so the second of two decisions sees the first."""
    step = await session.get(ApprovalRequest, approval_id)
    if step is None or step.tenant_id != actor.tenant_id:
        raise job_team.TeamRefused(404, job_access.NOT_FOUND)
    await job_team.lock(session, step.job_id)
    if not await job_access.jobs_behind(session, actor, {"job_id": step.job_id}):
        raise job_team.TeamRefused(404, job_access.NOT_FOUND)
    refusal = _refusal(
        await job_access.load(session, actor),
        step,
        (await policy(session, step.tenant_id)).requester_may_approve,
    )
    if refusal is not None:
        raise job_team.TeamRefused(403, refusal)
    steps = await _round(
        session, step.job_id, [step.workflow_type], step.job_candidate_link_id, lock=True
    )
    current = next((s for s in steps if s.id == step.id), None)
    if current is None or current.status != PENDING:
        raise job_team.TeamRefused(409, "This approval has already been decided.")
    if any(s.status != APPROVED for s in steps if s.sequence < current.sequence):
        raise job_team.TeamRefused(409, "An earlier approval is still open.")
    if decision == RETURNED and not reason:
        raise job_team.TeamRefused(422, "Give a reason for returning it.")
    current.status = decision
    current.decided_at = datetime.now(timezone.utc)
    current.reason = reason
    if decision == RETURNED:
        await _cancel(session, [s for s in steps if s.status == PENDING and s.id != current.id])
    await session.flush()
    await record_action(
        session,
        action=ACTION_DECIDED,
        actor_user_id=actor.user_id,
        actor_role=actor.role.value,
        tenant_id=current.tenant_id,
        resource_type="approval_request",
        resource_id=current.id,
        job_id=current.job_id,
        application_id=current.job_candidate_link_id,
        previous_state={"status": PENDING},
        new_state={"status": decision, "workflow": current.workflow_type},
    )
    if decision == APPROVED and current.workflow_type == "requisition":
        # Records the baseline once the last step is in; earlier steps are a no-op.
        await intelligence_requisitions.approve(
            session, current.job_id, actor_user_id=actor.user_id
        )
    return current

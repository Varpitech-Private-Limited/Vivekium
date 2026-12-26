"""Job teams, company access rules and approvals
(docs/architecture/JOB_ACCESS_AND_INTELLIGENCE.md section 2).

The rules live in `services/job_access`, `services/job_team` and
`services/hiring_approvals`; a route here shapes the answer.
"""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import case, or_, select, text
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from app.api.deps import CurrentUser, get_tenant_db, require_capability
from app.core.config import get_settings
from app.models.access import ApprovalRequest, TenantAccessPolicy, TenantRoleCeiling
from app.models.candidate import Candidate, JobCandidateLink
from app.models.enums import Role
from app.models.job import Job
from app.models.user import User
from app.services import capabilities as caps
from app.services import (
    evaluation_readiness,
    hiring_approvals,
    job_access,
    job_team,
    locks,
    rbac,
    role_hierarchy,
)
from app.services.audit import record_action
from app.workers.dispatch import dispatch_after_commit

router = APIRouter()

JobRole = Literal[
    "recruiter", "hiring_manager", "interview_manager", "coordinator", "hr_manager",
    "head_hr", "chro", "cxo", "ceo", "md", "bgv_officer",
]

ACTION_CEILING_CHANGED = "access.role_ceiling_changed"
ACTION_POLICY_CHANGED = "access.policy_changed"
ACTION_SHARED = "access.candidate_shared"


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class PermissionOut(BaseModel):
    code: str
    label: str
    group: str
    allowed: bool
    source: Literal["template", "job", "ceiling"]
    locked_reason: str | None
    #: Whether the person asking may switch it on for this member.
    can_grant: bool


class MemberOut(BaseModel):
    assignment_id: uuid.UUID
    user_id: uuid.UUID
    name: str
    email: str | None
    title: str
    job_role: str
    job_role_label: str
    permissions: list[PermissionOut]
    scope: dict[str, Any]
    assigned_at: datetime
    assigned_by_name: str | None
    can_edit: bool


class JobRoleOut(BaseModel):
    key: str
    label: str


class TeamOut(BaseModel):
    members: list[MemberOut]
    can_manage: bool
    #: The job roles this person may assign on this job.
    job_roles: list[JobRoleOut]


class ColleagueOut(BaseModel):
    user_id: uuid.UUID
    name: str
    email: str | None
    title: str
    #: The job role their account role serves in.
    suggested_job_role: str | None


class TemplateOut(BaseModel):
    job_role: str
    job_role_label: str
    permissions: list[PermissionOut]


class _TeamBody(Strict):
    permissions: dict[str, bool] = Field(default_factory=dict)
    #: Narrowing a person to parts of a job is done with the permissions, which
    #: the server enforces. Anything else here would be stored and ignored, so
    #: it is refused.
    scope: dict[str, Any] = Field(default_factory=dict, max_length=0)


class TeamAddIn(_TeamBody):
    user_id: uuid.UUID
    job_role: JobRole


class TeamPatchIn(_TeamBody):
    job_role: JobRole | None = None


class AccessOut(BaseModel):
    permissions: list[str]
    job_role: str | None
    reach: Literal["assigned", "company"]


def _refused(exc: job_team.TeamRefused) -> HTTPException:
    return HTTPException(status_code=exc.status, detail=exc.detail)


async def _job(session: AsyncSession, job_id: uuid.UUID) -> Job:
    """The job the gate has already found for this person."""
    job = await session.get(Job, job_id)
    if job is None:
        raise HTTPException(status_code=404, detail=job_access.NOT_FOUND)
    return job


def _permissions(rows: list[dict[str, Any]]) -> list[PermissionOut]:
    return [PermissionOut(**row) for row in rows]


async def _member_out(
    session: AsyncSession, actor: job_access.Access, job: Job, row: dict[str, Any]
) -> MemberOut:
    person = job_team.as_colleague(row)
    job_role = row["assignment_role"]
    target = await job_access.load_as(session, person, job_role)
    return MemberOut(
        assignment_id=row["assignment_id"],
        user_id=person.user_id,
        name=person.name,
        email=person.email,
        title=person.title,
        job_role=job_role,
        job_role_label=job_team.job_role_label(job_role),
        permissions=_permissions(
            job_team.permission_list(
                target, job_role, rbac.sanitize_overrides(row["permissions_json"]), actor, job.id
            )
        ),
        scope=row["scope_json"],
        assigned_at=row["assigned_at"],
        assigned_by_name=row["assigned_by_name"],
        can_edit=job_team.may_edit(actor, job.id, person, job_role),
    )


async def _one_member(
    session: AsyncSession, user: CurrentUser, job: Job, assignment_id: uuid.UUID
) -> MemberOut:
    actor = await job_access.load(session, user)
    for row in await job_team.members(session, job.id):
        if row["assignment_id"] == assignment_id:
            return await _member_out(session, actor, job, row)
    raise HTTPException(status_code=404, detail=job_access.NOT_FOUND)


# ── The job's team ───────────────────────────────────────────────────────────


@router.get("/jobs/{job_id}/team", response_model=TeamOut)
async def get_team(
    job_id: uuid.UUID,
    user: CurrentUser = Depends(require_capability(caps.VIEW_COMPANY_JOBS)),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> TeamOut:
    job = await _job(session, job_id)
    actor = await job_access.load(session, user)
    fillable = job_team.fillable_roles(actor, job.id)
    rows = await job_team.members(session, job.id)
    # Read together, so `_member_out` finds each of them already answered.
    await job_access.load_many(
        session, job.tenant_id, [job_team.as_colleague(row) for row in rows]
    )
    return TeamOut(
        members=[await _member_out(session, actor, job, row) for row in rows],
        can_manage=bool(fillable),
        job_roles=[JobRoleOut(key=k, label=job_team.job_role_label(k)) for k in fillable],
    )


async def _require_can_fill(session: AsyncSession, user: CurrentUser, job_id: uuid.UUID) -> None:
    if not job_team.fillable_roles(await job_access.load(session, user), job_id):
        raise HTTPException(status_code=403, detail=f"Missing capability: {caps.MANAGE_JOB_TEAM}")


@router.get("/jobs/{job_id}/team/candidates", response_model=list[ColleagueOut])
async def team_candidates(
    job_id: uuid.UUID,
    q: str = Query(default="", max_length=100),
    user: CurrentUser = Depends(require_capability(caps.VIEW_COMPANY_JOBS)),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> list[ColleagueOut]:
    """Active colleagues who are not on this job yet."""
    await _require_can_fill(session, user, job_id)
    job = await _job(session, job_id)
    return [
        ColleagueOut(
            user_id=person.user_id,
            name=person.name,
            email=person.email,
            title=person.title,
            suggested_job_role=job_access.NATURAL_JOB_ROLE.get(person.role),
        )
        for person in await job_team.not_on_job(session, job, user.user_id, q)
    ]


@router.get("/jobs/{job_id}/team/template/{job_role}", response_model=TemplateOut)
async def team_template(
    job_id: uuid.UUID,
    job_role: JobRole,
    user_id: uuid.UUID | None = Query(
        default=None, description="Answer for this colleague, whose own role also limits them."
    ),
    user: CurrentUser = Depends(require_capability(caps.VIEW_COMPANY_JOBS)),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> TemplateOut:
    """The defaults of one job role, and which of them this person may grant."""
    await _require_can_fill(session, user, job_id)
    job = await _job(session, job_id)
    actor = await job_access.load(session, user)
    if user_id is None:
        refused = await rbac.company_refusals(session, user.tenant_id)
        target = job_access.Access(
            user_id=uuid.UUID(int=0),
            role=caps.JOB_ROLES[job_role][1],
            account=await job_access.role_template(session, user.tenant_id, job_role, refused),
            refused=refused,
        )
    else:
        person = await job_team.colleague(session, user.tenant_id, user_id)
        if person is None:
            raise HTTPException(status_code=404, detail="Team member not found")
        target = await job_access.load_as(session, person, job_role)
    return TemplateOut(
        job_role=job_role,
        job_role_label=job_team.job_role_label(job_role),
        permissions=_permissions(
            job_team.permission_list(target, job_role, {}, actor, job.id)
        ),
    )


@router.post(
    "/jobs/{job_id}/team", response_model=MemberOut, status_code=status.HTTP_201_CREATED
)
async def add_member(
    job_id: uuid.UUID,
    body: TeamAddIn,
    user: CurrentUser = Depends(require_capability(caps.VIEW_COMPANY_JOBS)),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> MemberOut:
    """The seat decides the capability: `services/job_team.may_fill`."""
    job = await _job(session, job_id)
    try:
        assignment_id = await job_team.add(
            session, job, user, body.user_id, body.job_role, body.permissions
        )
    except job_team.TeamRefused as exc:
        raise _refused(exc) from exc
    await evaluation_readiness.wake(session, user.tenant_id)
    return await _one_member(session, user, job, assignment_id)


@router.patch("/jobs/{job_id}/team/{assignment_id}", response_model=MemberOut)
async def change_member(
    job_id: uuid.UUID,
    assignment_id: uuid.UUID,
    body: TeamPatchIn,
    user: CurrentUser = Depends(require_capability(caps.VIEW_COMPANY_JOBS)),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> MemberOut:
    job = await _job(session, job_id)
    try:
        assignment_id = await job_team.change(
            session, job, user, assignment_id, body.job_role, body.permissions
        )
    except job_team.TeamRefused as exc:
        raise _refused(exc) from exc
    await evaluation_readiness.wake(session, user.tenant_id)
    return await _one_member(session, user, job, assignment_id)


@router.delete("/jobs/{job_id}/team/{assignment_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_member(
    job_id: uuid.UUID,
    assignment_id: uuid.UUID,
    user: CurrentUser = Depends(require_capability(caps.VIEW_COMPANY_JOBS)),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> Response:
    try:
        await job_team.remove(session, await _job(session, job_id), user, assignment_id)
    except job_team.TeamRefused as exc:
        raise _refused(exc) from exc
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/jobs/{job_id}/access", response_model=AccessOut)
async def my_access(
    job_id: uuid.UUID,
    user: CurrentUser = Depends(require_capability(caps.VIEW_COMPANY_JOBS)),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> AccessOut:
    """What the caller may do on this job. For the screen; every route decides
    again."""
    access = await job_access.load(session, user)
    assignment = access.assignments.get(job_id)
    return AccessOut(
        permissions=[code for code in caps.JOB_PERMISSIONS if access.allows(code, job_id)],
        job_role=assignment.job_role if assignment else None,
        reach="assigned" if assignment else "company",
    )


# ── Sharing a candidate with a colleague ─────────────────────────────────────


class ShareIn(Strict):
    item: Literal["profile", "report"]
    user_id: uuid.UUID


#: item -> (sharing it, being allowed to receive it, its name in the email)
_SHAREABLE = {
    "profile": (caps.SHARE_PROFILES, caps.VIEW_REVIEW_SCREEN, "candidate profile"),
    "report": (caps.SHARE_REPORTS, caps.VIEW_CANDIDATE_REPORTS, "V-HINT Analysis"),
}


@router.post("/applications/{link_id}/share", status_code=status.HTTP_204_NO_CONTENT)
async def share_candidate(
    link_id: uuid.UUID,
    body: ShareIn,
    user: CurrentUser = Depends(require_capability(caps.VIEW_REVIEW_SCREEN)),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> Response:
    """Send a colleague a link to one candidate. A link opens nothing by itself:
    the colleague must already be allowed to see it on this job, so sharing
    never widens anybody's access."""
    sharing, receiving, words = _SHAREABLE[body.item]
    link = await session.get(JobCandidateLink, link_id)
    job = await _job(session, link.job_id) if link is not None else None
    if link is None or job is None:
        raise HTTPException(status_code=404, detail=job_access.NOT_FOUND)
    actor = await job_access.load(session, user)
    if not (actor.allows(sharing, job.id) and actor.allows(receiving, job.id)):
        raise HTTPException(status_code=403, detail=f"Missing capability: {sharing}")
    person = await job_team.colleague(session, user.tenant_id, body.user_id)
    theirs = await job_access.load(session, person) if person is not None else None
    if (
        person is None
        or theirs is None
        or not person.email
        or not theirs.reaches(job.id, job.department_id)
        or not theirs.allows(receiving, job.id)
    ):
        raise HTTPException(
            status_code=422,
            detail="Choose a colleague who may already see this candidate on this job.",
        )
    sender = await session.get(User, user.user_id)
    sender_name = (sender.full_name or sender.email) if sender is not None else "A colleague"
    # `Colleague.name` falls back to the address or a placeholder; neither is a name.
    addressee = person.name if person.name not in (person.email, "Name pending") else "Colleague"
    dispatch_after_commit(
        session,
        "pickready.send_email",
        args=[
            str(user.tenant_id),
            person.email,
            "outreach_direct",
            {
                "subject": f"{sender_name} shared a {words} with you",
                "body": (
                    f"Dear {addressee},\n\n"
                    f"{sender_name} has shared a {words} on the {job.title} job "
                    "with you. Please sign in to open it:\n"
                    f"{get_settings().frontend_url}/org/jobs/{job.id}\n\n"
                    "Kind regards,\nVivekium"
                ),
            },
        ],
    )
    await record_action(
        session,
        action=ACTION_SHARED,
        actor_user_id=user.user_id,
        actor_role=user.role.value,
        tenant_id=user.tenant_id,
        resource_type=body.item,
        resource_id=link.id,
        job_id=job.id,
        application_id=link.id,
        candidate_id=link.candidate_id,
        metadata={"recipient_user_id": str(person.user_id)},
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ── The company's access rules ───────────────────────────────────────────────


class CeilingCapabilityOut(BaseModel):
    code: str
    label: str
    group: str
    allowed_by_product: bool
    denied: bool


class CeilingRoleOut(BaseModel):
    role: str
    label: str
    can_edit: bool
    capabilities: list[CeilingCapabilityOut]


class CeilingsOut(BaseModel):
    roles: list[CeilingRoleOut]


class CeilingIn(Strict):
    role: str
    denied: list[str]


async def _ceilings_out(session: AsyncSession, user: CurrentUser) -> CeilingsOut:
    refused = await rbac.company_refusals(session, user.tenant_id)
    return CeilingsOut(
        roles=[
            CeilingRoleOut(
                role=role.value,
                label=role_hierarchy.ROLE_LABELS[role],
                can_edit=role_hierarchy.can_manage(user.role, role),
                capabilities=[
                    CeilingCapabilityOut(
                        code=code,
                        label=label,
                        group=group,
                        allowed_by_product=caps.permits(caps.invariant_for(role, code)),
                        denied=code in refused.get(role, ()),
                    )
                    for code, (label, group) in caps.PERMISSION_CATALOGUE.items()
                ],
            )
            for role in caps.CLIENT_ROLES
            # The Company Owner sets the ceilings and is under none.
            if role is not Role.client
        ]
    )


@router.get("/companies/me/access/ceilings", response_model=CeilingsOut)
async def get_ceilings(
    user: CurrentUser = Depends(require_capability(caps.ASSIGN_ROLES)),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> CeilingsOut:
    return await _ceilings_out(session, user)


@router.put("/companies/me/access/ceilings", response_model=CeilingsOut)
async def put_ceiling(
    body: CeilingIn,
    user: CurrentUser = Depends(require_capability(caps.ASSIGN_ROLES)),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> CeilingsOut:
    """Replace what one role may never hold in this company. Only for a role
    beneath the caller's own, and only what they hold can be given back."""
    try:
        role = Role(body.role)
    except ValueError:
        raise HTTPException(status_code=422, detail="Unknown role.") from None
    if not role_hierarchy.can_manage(user.role, role):
        raise HTTPException(status_code=403, detail="You may not set the access of this role.")
    wanted = set(body.denied)
    unknown = sorted(wanted - set(caps.PERMISSION_CATALOGUE))
    if unknown:
        raise HTTPException(status_code=422, detail="Unknown permission: " + ", ".join(unknown))
    await locks.advisory_xact_lock(session, locks.STAFF_HIERARCHY, str(user.tenant_id))
    job_access.forget(session)
    held = set((await rbac.company_refusals(session, user.tenant_id)).get(role, ()))
    account = (await job_access.load(session, user)).account
    beyond = sorted((held - wanted) - account)
    if beyond:
        raise HTTPException(
            status_code=403,
            detail="You can only give back permissions you hold yourself: " + ", ".join(beyond),
        )
    if held - wanted:
        await session.execute(
            text(
                "DELETE FROM tenant_role_ceilings WHERE tenant_id = CAST(:tid AS uuid) "
                "AND role = :role AND capability = ANY(:codes)"
            ),
            {"tid": str(user.tenant_id), "role": role.value, "codes": sorted(held - wanted)},
        )
    session.add_all(
        TenantRoleCeiling(
            tenant_id=user.tenant_id, role=role.value, capability=code, set_by=user.user_id
        )
        for code in sorted(wanted - held)
    )
    await session.flush()
    if wanted != held:
        await record_action(
            session,
            action=ACTION_CEILING_CHANGED,
            actor_user_id=user.user_id,
            actor_role=user.role.value,
            tenant_id=user.tenant_id,
            resource_type="role",
            previous_state={"role": role.value, "denied": sorted(held)},
            new_state={"role": role.value, "denied": sorted(wanted)},
        )
    job_access.forget(session)
    return await _ceilings_out(session, user)


class PolicyBody(Strict):
    model_config = ConfigDict(extra="forbid", from_attributes=True)

    requisition_approval_required: bool
    framework_approval_required: bool
    decision_approval_required: bool
    requester_may_approve: bool


@router.get("/companies/me/access/policy", response_model=PolicyBody)
async def get_policy(
    user: CurrentUser = Depends(require_capability(caps.VIEW_COMPANY_JOBS)),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> PolicyBody:
    """Readable by everybody who works on jobs: the screens say which approvals
    a step waits for."""
    return PolicyBody.model_validate(await hiring_approvals.policy(session, user.tenant_id))


@router.put("/companies/me/access/policy", response_model=PolicyBody)
async def put_policy(
    body: PolicyBody,
    user: CurrentUser = Depends(require_capability(caps.ASSIGN_ROLES)),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> PolicyBody:
    await locks.advisory_xact_lock(session, locks.STAFF_HIERARCHY, str(user.tenant_id))
    row = await hiring_approvals.policy(session, user.tenant_id)
    before = PolicyBody.model_validate(row).model_dump()
    after = body.model_dump()
    if before == after:
        return body
    await session.merge(
        TenantAccessPolicy(
            tenant_id=user.tenant_id,
            updated_by=user.user_id,
            updated_at=datetime.now().astimezone(),
            **after,
        )
    )
    await record_action(
        session,
        action=ACTION_POLICY_CHANGED,
        actor_user_id=user.user_id,
        actor_role=user.role.value,
        tenant_id=user.tenant_id,
        resource_type="access_policy",
        resource_id=user.tenant_id,
        previous_state=before,
        new_state=after,
    )
    return body


# ── Approvals ────────────────────────────────────────────────────────────────


class ApprovalStepOut(BaseModel):
    id: uuid.UUID
    workflow_type: str
    workflow_label: str
    job_id: uuid.UUID
    job_title: str
    candidate_name: str | None
    approver_name: str | None
    requested_by_name: str | None
    requested_at: datetime
    due_at: datetime | None
    decided_at: datetime | None
    reason: str | None
    status: str
    sequence: int
    can_decide: bool
    link_id: uuid.UUID | None
    #: This person is the approver of this step.
    mine: bool


class ApproverOut(BaseModel):
    user_id: uuid.UUID
    name: str
    title: str


class ApprovalsOut(BaseModel):
    items: list[ApprovalStepOut]


Workflow = Literal["requisition", "framework", "hiring_decision", "offer"]


class ApprovalRequestIn(Strict):
    workflow_type: Workflow
    approver_user_ids: list[uuid.UUID] = Field(min_length=1, max_length=10)
    link_id: uuid.UUID | None = None


class ApprovalDecisionIn(Strict):
    decision: Literal["approved", "returned"]
    reason: str | None = Field(default=None, max_length=1000)


async def _approvals_out(
    session: AsyncSession, user: CurrentUser, *where: Any
) -> ApprovalsOut:
    requester, approver = aliased(User), aliased(User)
    rows = (
        await session.execute(
            select(ApprovalRequest, Job.title, Candidate.full_name, requester, approver)
            .join(Job, Job.id == ApprovalRequest.job_id)
            .outerjoin(
                JobCandidateLink, JobCandidateLink.id == ApprovalRequest.job_candidate_link_id
            )
            .outerjoin(Candidate, Candidate.id == JobCandidateLink.candidate_id)
            .outerjoin(requester, requester.id == ApprovalRequest.requested_by)
            .outerjoin(approver, approver.id == ApprovalRequest.approver_user_id)
            .where(
                ApprovalRequest.tenant_id == user.tenant_id,
                (await job_access.scope(session, user, caps.VIEW_COMPANY_JOBS)).clause(Job),
                *where,
            )
            .order_by(
                case((ApprovalRequest.status == hiring_approvals.PENDING, 0), else_=1),
                ApprovalRequest.requested_at.desc(),
                ApprovalRequest.sequence,
                ApprovalRequest.id,
            )
            .limit(200)
        )
    ).all()
    access = await job_access.load(session, user)
    decidable = await hiring_approvals.decidable(session, user, [row[0] for row in rows])

    def name(person: User | None) -> str | None:
        return (person.full_name or person.email) if person is not None else None

    return ApprovalsOut(
        items=[
            ApprovalStepOut(
                id=step.id,
                workflow_type=step.workflow_type,
                workflow_label=hiring_approvals.WORKFLOW_LABELS[step.workflow_type],
                job_id=step.job_id,
                job_title=title,
                # An approver has to know whose hire they decide; anybody else
                # sees the name only where they may see the profile.
                candidate_name=candidate_name
                if step.approver_user_id == user.user_id
                or access.allows(caps.VIEW_REVIEW_SCREEN, step.job_id)
                else None,
                approver_name=name(decider),
                requested_by_name=name(asker),
                requested_at=step.requested_at,
                due_at=step.due_at,
                decided_at=step.decided_at,
                reason=step.reason,
                status=step.status,
                sequence=step.sequence,
                can_decide=step.id in decidable,
                link_id=step.job_candidate_link_id,
                mine=step.approver_user_id == user.user_id,
            )
            for step, title, candidate_name, asker, decider in rows
        ]
    )


@router.get("/approvals", response_model=ApprovalsOut)
async def list_approvals(
    mine: bool = Query(default=True, description="Only what this person asked for or decides."),
    job_id: uuid.UUID | None = Query(default=None),
    user: CurrentUser = Depends(require_capability(caps.VIEW_COMPANY_JOBS)),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> ApprovalsOut:
    where: list[Any] = []
    if mine:
        where.append(
            or_(
                ApprovalRequest.approver_user_id == user.user_id,
                ApprovalRequest.requested_by == user.user_id,
            )
        )
    if job_id is not None:
        where.append(ApprovalRequest.job_id == job_id)
    return await _approvals_out(session, user, *where)


@router.get("/jobs/{job_id}/approvers", response_model=list[ApproverOut])
async def list_approvers(
    job_id: uuid.UUID,
    workflow_type: Workflow = Query(),
    user: CurrentUser = Depends(require_capability(caps.VIEW_COMPANY_JOBS)),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> list[ApproverOut]:
    """Who can give this approval on this job. The same permission as asking."""
    try:
        people = await hiring_approvals.approvers(
            session, await _job(session, job_id), user, workflow_type
        )
    except job_team.TeamRefused as exc:
        raise _refused(exc) from exc
    return [ApproverOut(user_id=p.user_id, name=p.name, title=p.title) for p in people]


@router.post(
    "/jobs/{job_id}/approvals", response_model=ApprovalsOut, status_code=status.HTTP_201_CREATED
)
async def request_approval(
    job_id: uuid.UUID,
    body: ApprovalRequestIn,
    user: CurrentUser = Depends(require_capability(caps.VIEW_COMPANY_JOBS)),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> ApprovalsOut:
    """What asking takes depends on the workflow (`hiring_approvals.request`)."""
    try:
        steps = await hiring_approvals.request(
            session, await _job(session, job_id), user,
            body.workflow_type, body.approver_user_ids, body.link_id,
        )
    except job_team.TeamRefused as exc:
        raise _refused(exc) from exc
    return await _approvals_out(
        session, user, ApprovalRequest.id.in_([step.id for step in steps])
    )


@router.post("/approvals/{approval_id}/decide", response_model=ApprovalStepOut)
async def decide_approval(
    approval_id: uuid.UUID,
    body: ApprovalDecisionIn,
    user: CurrentUser = Depends(require_capability(caps.VIEW_COMPANY_JOBS)),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> ApprovalStepOut:
    try:
        step = await hiring_approvals.decide(
            session, user, approval_id, body.decision, (body.reason or "").strip() or None
        )
    except job_team.TeamRefused as exc:
        raise _refused(exc) from exc
    await evaluation_readiness.wake(session, user.tenant_id)
    return (await _approvals_out(session, user, ApprovalRequest.id == step.id)).items[0]

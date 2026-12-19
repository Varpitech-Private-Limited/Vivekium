"""Hear the leaders, set the results: one job's leaders and its role brief.

* `/jobs/{job_id}/leaders...` is the company's side: invite a leader, see who
  has answered, read the answers side by side, settle disagreements.
* `/jobs/{job_id}/role-brief/confirm` opens the gate. Until it is called nothing
  about the job reaches a candidate (`services/leadership/role_gate`).
* `/leader-inputs/{token}` is the invited leader's own page. The token from the
  email is the whole authorization, so a handler reads that one seat only, and
  both routes are rate limited like every other public token route.
"""
from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import CurrentUser, get_public_db, get_tenant_db, require_capability
from app.models.job import Job
from app.models.leader_inputs import LEADER_TYPE_LABELS
from app.models.user import User
from app.schemas.job_leaders import (
    BriefTopicOut,
    ConflictOut,
    JobLeadersOut,
    LeaderAnswersIn,
    LeaderDueIn,
    LeaderGuestOut,
    LeaderInviteIn,
    LeaderInviteOut,
    NotUsedOut,
    RoleBriefEditIn,
    RoleBriefOut,
    RoleConfirmIn,
    SaidOut,
)
from app.services import capabilities as caps
from app.services import department_access
from app.services.leadership import brief as role_brief
from app.services.leadership import job_inputs
from app.services.rate_limit import rate_limit

router = APIRouter()
guest_router = APIRouter()


def _http(exc: job_inputs.LeaderInputRefused) -> HTTPException:
    return HTTPException(status_code=exc.status_code, detail=exc.detail)


async def _job(session: AsyncSession, user: CurrentUser, job_id: uuid.UUID) -> Job:
    job = await session.get(Job, job_id)
    if job is None or job.tenant_id != user.tenant_id:  # RLS is the boundary
        raise HTTPException(status_code=404, detail="Job not found")
    await department_access.require_job_in_scope(session, user, job.id)
    return job


def _actor(user: CurrentUser) -> job_inputs.Actor:
    return job_inputs.Actor(user_id=user.user_id, role=user.role.value)


def _said(entry: dict) -> SaidOut:
    return SaidOut(
        name=entry["name"],
        leader_type_label=LEADER_TYPE_LABELS[entry["leader_type"]],
        text=entry["text"],
    )


async def _out(session: AsyncSession, job: Job) -> JobLeadersOut:
    invites = [
        LeaderInviteOut(
            id=invite.id,
            leader_type=invite.leader_type,
            leader_type_label=LEADER_TYPE_LABELS[invite.leader_type],
            name=invite.name,
            email=invite.email,
            status=job_inputs.status_of(invite),
            due_at=invite.due_at,
            submitted_at=invite.submitted_at,
            last_reminded_at=invite.last_reminded_at,
        )
        for invite in await job_inputs.list_invites(session, job.id)
    ]
    row = await job_inputs.latest_brief(session, job.id)
    content = row.consolidated_json if row else {}
    conflicts = row.conflicts_json if row else []
    confirmed = row is not None and row.confirmed_at is not None
    _kept, left_out = role_brief.context_lines(content)
    confirmer = await session.get(User, row.confirmed_by) if row and row.confirmed_by else None
    topics = []
    for topic in role_brief.TOPICS:
        entry = content.get(topic) or {}
        topics.append(
            BriefTopicOut(
                topic=topic,
                label=role_brief.TOPIC_LABELS[topic],
                text=entry.get("text") or "",
                edited=bool(entry.get("edited")),
                required=topic in role_brief.REQUIRED_TOPICS,
                said=[_said(said) for said in entry.get("said") or []],
                not_used=[
                    NotUsedOut(text=line["text"], reason=line["reason"])
                    for line in left_out
                    if line["topic"] == topic
                ],
            )
        )
    return JobLeadersOut(
        invites=invites,
        brief=RoleBriefOut(
            version=row.version if row else 0,
            topics=topics,
            conflicts=[
                ConflictOut(
                    topic=conflict["topic"],
                    label=role_brief.TOPIC_LABELS[conflict["topic"]],
                    kind=conflict["kind"],
                    statements=[_said(said) for said in conflict["statements"]],
                )
                for conflict in conflicts
            ],
            missing=[] if confirmed else role_brief.missing_for_confirm(content, conflicts),
            confirmed=confirmed,
            confirmed_at=row.confirmed_at if row else None,
            confirmed_by=(confirmer.full_name or confirmer.email) if confirmer else None,
            note=row.note if row else None,
        ),
    )


# ── The company ──────────────────────────────────────────────────────────────


@router.get("/{job_id}/leaders", response_model=JobLeadersOut)
async def list_leaders(
    job_id: uuid.UUID,
    user: CurrentUser = Depends(require_capability(caps.VIEW_JOB_LEADER_INPUTS)),
    session: AsyncSession = Depends(get_tenant_db),
) -> JobLeadersOut:
    return await _out(session, await _job(session, user, job_id))


@router.post(
    "/{job_id}/leaders", response_model=JobLeadersOut, status_code=status.HTTP_201_CREATED
)
async def invite_leader(
    job_id: uuid.UUID,
    body: LeaderInviteIn,
    user: CurrentUser = Depends(require_capability(caps.INVITE_JOB_LEADERS)),
    session: AsyncSession = Depends(get_tenant_db),
) -> JobLeadersOut:
    job = await _job(session, user, job_id)
    try:
        await job_inputs.invite_leader(
            session,
            job,
            _actor(user),
            leader_type=body.leader_type,
            name=body.name,
            email=str(body.email),
            due_at=body.due_at,
        )
    except job_inputs.LeaderInputRefused as exc:
        raise _http(exc) from exc
    return await _out(session, job)


@router.patch("/{job_id}/leaders/{invite_id}", response_model=JobLeadersOut)
async def set_leader_due_date(
    job_id: uuid.UUID,
    invite_id: uuid.UUID,
    body: LeaderDueIn,
    user: CurrentUser = Depends(require_capability(caps.INVITE_JOB_LEADERS)),
    session: AsyncSession = Depends(get_tenant_db),
) -> JobLeadersOut:
    job = await _job(session, user, job_id)
    try:
        await job_inputs.set_due_date(session, job, _actor(user), invite_id, body.due_at)
    except job_inputs.LeaderInputRefused as exc:
        raise _http(exc) from exc
    return await _out(session, job)


@router.post("/{job_id}/leaders/{invite_id}/resend", response_model=JobLeadersOut)
async def resend_leader_invite(
    job_id: uuid.UUID,
    invite_id: uuid.UUID,
    user: CurrentUser = Depends(require_capability(caps.INVITE_JOB_LEADERS)),
    session: AsyncSession = Depends(get_tenant_db),
) -> JobLeadersOut:
    job = await _job(session, user, job_id)
    try:
        await job_inputs.resend(session, job, _actor(user), invite_id)
    except job_inputs.LeaderInputRefused as exc:
        raise _http(exc) from exc
    return await _out(session, job)


@router.post("/{job_id}/leaders/{invite_id}/revoke", response_model=JobLeadersOut)
async def revoke_leader_invite(
    job_id: uuid.UUID,
    invite_id: uuid.UUID,
    user: CurrentUser = Depends(require_capability(caps.INVITE_JOB_LEADERS)),
    session: AsyncSession = Depends(get_tenant_db),
) -> JobLeadersOut:
    job = await _job(session, user, job_id)
    try:
        await job_inputs.revoke(session, job, _actor(user), invite_id)
    except job_inputs.LeaderInputRefused as exc:
        raise _http(exc) from exc
    return await _out(session, job)


@router.put("/{job_id}/role-brief", response_model=JobLeadersOut)
async def edit_role_brief(
    job_id: uuid.UUID,
    body: RoleBriefEditIn,
    user: CurrentUser = Depends(require_capability(caps.CONFIRM_ROLE_BRIEF)),
    session: AsyncSession = Depends(get_tenant_db),
) -> JobLeadersOut:
    """The company's own words on a topic. Writing one settles its disagreement."""
    job = await _job(session, user, job_id)
    try:
        await job_inputs.edit_brief(session, job, _actor(user), body.topics, version=body.version)
    except job_inputs.LeaderInputRefused as exc:
        raise _http(exc) from exc
    return await _out(session, job)


@router.post("/{job_id}/role-brief/confirm", response_model=JobLeadersOut)
async def confirm_role(
    job_id: uuid.UUID,
    body: RoleConfirmIn,
    user: CurrentUser = Depends(require_capability(caps.CONFIRM_ROLE_BRIEF)),
    session: AsyncSession = Depends(get_tenant_db),
) -> JobLeadersOut:
    job = await _job(session, user, job_id)
    try:
        await job_inputs.confirm_role(session, job, _actor(user), version=body.version)
    except job_inputs.LeaderInputRefused as exc:
        raise _http(exc) from exc
    return await _out(session, job)


# ── The invited leader ───────────────────────────────────────────────────────


@guest_router.get(
    "/{token}",
    response_model=LeaderGuestOut,
    dependencies=[Depends(rate_limit("leader_input", limit=30, window=60))],
)
async def read_leader_input(
    token: str, session: AsyncSession = Depends(get_public_db)
) -> LeaderGuestOut:
    try:
        invite = await job_inputs.resolve(session, token)
        await job_inputs.mark_opened(session, invite)
        return LeaderGuestOut.model_validate(await job_inputs.guest_view(session, invite))
    except job_inputs.LeaderInputRefused as exc:
        raise _http(exc) from exc


@guest_router.put(
    "/{token}",
    response_model=LeaderGuestOut,
    # Above what autosave sends while somebody types, below a script's pace.
    dependencies=[Depends(rate_limit("leader_input_save", limit=60, window=60))],
)
async def save_leader_input(
    token: str, body: LeaderAnswersIn, session: AsyncSession = Depends(get_public_db)
) -> LeaderGuestOut:
    try:
        invite = await job_inputs.save_answers(
            session, token, body.answers.model_dump(), submit=body.submit
        )
        return LeaderGuestOut.model_validate(await job_inputs.guest_view(session, invite))
    except job_inputs.LeaderInputRefused as exc:
        raise _http(exc) from exc

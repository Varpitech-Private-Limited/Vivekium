"""Who is on a job's team, and the one writer of `job_assignments`.

The rows are authoritative. `jobs.hiring_team_json` is what the Create Job form
and the job page show as names: naming an active colleague there puts them on
the team, and a change to the team rewrites the seat it shows.

A row is never edited into somebody else's: a removal or a change of job role
ends it (`active` false, who and when), and a new row opens beside it, so the
table is the history.
"""
from __future__ import annotations

import json
import uuid
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.enums import Role
from app.models.job import Job
from app.services import capabilities as caps
from app.services import intelligence_events, job_access, locks, rbac, role_hierarchy
from app.services.audit import record_action

ACTION_ADDED = "job_team.member_added"
ACTION_CHANGED = "job_team.member_changed"
ACTION_REMOVED = "job_team.member_removed"

#: The capability that fills each seat. Every other job role is
#: `manage_job_team`.
_SEAT_CAPABILITY: dict[str, str] = {
    "recruiter": caps.ASSIGN_RECRUITER,
    "hiring_manager": caps.ASSIGN_HIRING_MANAGER,
    "interview_manager": caps.SCHEDULE_INTERVIEWS,
}

#: `jobs.hiring_team_json` role -> job role. A Functional Head reaches the job
#: through their department, so that seat needs no row.
_DISPLAY_SEATS: dict[str, str] = {
    "recruiter": "recruiter",
    "hiring_manager": "hiring_manager",
    "hr_head": "head_hr",
}

SOURCE_TEMPLATE, SOURCE_JOB, SOURCE_CEILING = "template", "job", "ceiling"


class TeamRefused(Exception):
    """A sentence for the person, and the status it is served with."""

    def __init__(self, status: int, detail: str) -> None:
        super().__init__(detail)
        self.status = status
        self.detail = detail


@dataclass(frozen=True)
class Colleague:
    """A person as `rbac` and `job_access` read one."""

    user_id: uuid.UUID
    tenant_id: uuid.UUID
    role: Role
    name: str
    email: str | None
    title: str


def job_role_label(job_role: str) -> str:
    return caps.JOB_ROLES[job_role][0]


def may_fill(access: job_access.Access, job_id: uuid.UUID, job_role: str) -> bool:
    return access.allows(_SEAT_CAPABILITY.get(job_role, caps.MANAGE_JOB_TEAM), job_id) or (
        job_role not in rbac.SINGULAR_ASSIGNMENTS and access.allows(caps.MANAGE_JOB_TEAM, job_id)
    )


def fillable_roles(access: job_access.Access, job_id: uuid.UUID) -> list[str]:
    return [job_role for job_role in caps.JOB_ROLES if may_fill(access, job_id, job_role)]


def may_edit(
    access: job_access.Access, job_id: uuid.UUID, colleague: Colleague, job_role: str
) -> bool:
    """Not yourself, and not somebody senior to you."""
    return (
        colleague.user_id != access.user_id
        and not role_hierarchy.outranks(colleague.role, access.role)
        and may_fill(access, job_id, job_role)
    )


def permission_list(
    target: job_access.Access,
    job_role: str,
    overrides: Mapping[str, bool],
    actor: job_access.Access,
    job_id: uuid.UUID,
) -> list[dict[str, Any]]:
    """Every job permission of one person in one job role, and where each
    answer comes from. `can_grant` is whether THIS actor may switch it on."""
    out = []
    for code, (label, group) in caps.JOB_PERMISSIONS.items():
        locked = target.locked(code, job_role)
        explicit = overrides.get(code)
        out.append(
            {
                "code": code,
                "label": label,
                "group": group,
                "allowed": False
                if locked
                else target.default(code, job_role) if explicit is None else explicit,
                "source": SOURCE_CEILING
                if locked
                else SOURCE_TEMPLATE if explicit is None else SOURCE_JOB,
                "locked_reason": locked,
                "can_grant": locked is None and actor.allows(code, job_id),
            }
        )
    return out


async def active_holders(
    session: AsyncSession, job_id: uuid.UUID, job_role: str
) -> list[Colleague]:
    """Who holds this role on the job and can sign in."""
    return [
        as_colleague(row)
        for row in await members(session, job_id)
        if row["assignment_role"] == job_role and row["status"] == "active"
    ]


async def colleague(session: AsyncSession, tenant_id: Any, user_id: Any) -> Colleague | None:
    """An active person of this company, or None."""
    found = await colleagues(session, tenant_id, [user_id])
    return found[0] if found else None


async def colleagues(
    session: AsyncSession, tenant_id: Any, user_ids: Sequence[Any]
) -> list[Colleague]:
    """Those of these people who are active in this company."""
    return await _colleagues(
        session, tenant_id, "u.id = ANY(CAST(:uids AS uuid[]))",
        {"uids": [str(user_id) for user_id in user_ids]},
    )


async def who_might_hold(session: AsyncSession, job: Job, capability: str) -> list[Colleague]:
    """The colleagues who could hold `capability` on this job, narrowed in SQL
    so a large company costs one query and not several per person: a role whose
    ceiling permits it, and either a seat on the job, or company-wide reach with
    the capability, each from their role or their own settings.
    `job_access` still decides each of them."""
    permitted, wide, holding = [], [], []
    for role in caps.CLIENT_ROLES:
        if not caps.permits(caps.invariant_for(role, capability)):
            continue
        permitted.append(role.value)
        held = await rbac.resolve_role_capabilities(session, job.tenant_id, role)
        if role is Role.client or caps.VIEW_ALL_JOBS in held:
            wide.append(role.value)
        if capability in held:
            holding.append(role.value)
    return await _colleagues(
        session,
        job.tenant_id,
        "u.role = ANY(:permitted) AND ("
        " EXISTS (SELECT 1 FROM job_assignments a WHERE a.job_id = CAST(:jid AS uuid) "
        "         AND a.user_id = u.id AND a.active) "
        " OR ((u.role = ANY(:wide) OR u.permissions_json->>'view_all_jobs' = 'true') "
        "     AND (u.role = ANY(:holding) OR u.permissions_json->>CAST(:capability AS text) = 'true')))",
        {
            "jid": str(job.id), "permitted": permitted, "wide": wide, "holding": holding,
            "capability": capability,
        },
        limit=200,
    )


async def _colleagues(
    session: AsyncSession, tenant_id: Any, where: str, params: Mapping[str, Any], *, limit: int = 50
) -> list[Colleague]:
    rows = (
        await session.execute(
            text(
                "SELECT u.id, u.tenant_id, u.role, u.full_name, u.email, u.role_title "
                "FROM users u WHERE u.tenant_id = CAST(:tid AS uuid) "
                f"AND u.status <> 'disabled' AND u.role = ANY(:roles) AND {where} "
                "ORDER BY COALESCE(u.full_name, u.email), u.id LIMIT :limit"
            ),
            {**params, "tid": str(tenant_id), "roles": [r.value for r in caps.CLIENT_ROLES],
             "limit": limit},
        )
    ).mappings().all()
    return [as_colleague(dict(row)) for row in rows]


def as_colleague(row: Mapping[str, Any]) -> Colleague:
    role = Role(row["role"])
    return Colleague(
        user_id=row["id"],
        tenant_id=row["tenant_id"],
        role=role,
        name=row["full_name"] or row["email"] or "Name pending",
        email=row["email"],
        title=row["role_title"] or role_hierarchy.ROLE_LABELS[role],
    )


async def not_on_job(
    session: AsyncSession, job: Job, actor_id: uuid.UUID, query: str
) -> list[Colleague]:
    """Active colleagues who can still be added, by name or email."""
    escaped = query.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return await _colleagues(
        session,
        job.tenant_id,
        "u.id <> CAST(:actor AS uuid) AND (u.full_name ILIKE :q OR u.email ILIKE :q) "
        "AND NOT EXISTS (SELECT 1 FROM job_assignments a WHERE a.job_id = CAST(:jid AS uuid) "
        "AND a.user_id = u.id AND a.active)",
        {"actor": str(actor_id), "jid": str(job.id), "q": f"%{escaped}%"},
    )


async def members(session: AsyncSession, job_id: uuid.UUID) -> list[dict[str, Any]]:
    """The active rows, singular seats first. A deactivated holder is listed,
    so somebody can free the seat."""
    rows = (
        await session.execute(
            text(
                "SELECT a.id AS assignment_id, a.assignment_role, a.permissions_json, "
                " a.scope_json, a.assigned_at, u.id, u.tenant_id, u.role, u.full_name, u.email, "
                " u.status, u.role_title, COALESCE(b.full_name, b.email) AS assigned_by_name "
                "FROM job_assignments a JOIN users u ON u.id = a.user_id "
                "LEFT JOIN users b ON b.id = a.assigned_by "
                "WHERE a.job_id = CAST(:jid AS uuid) AND a.active "
                "ORDER BY a.assigned_at, a.id"
            ),
            {"jid": str(job_id)},
        )
    ).mappings().all()
    order = list(caps.JOB_ROLES)
    return sorted((dict(row) for row in rows), key=lambda r: order.index(r["assignment_role"]))


async def lock(session: AsyncSession, job_id: uuid.UUID) -> None:
    """One change to a job's team at a time. Answers read before the lock are
    dropped, so authority taken away meanwhile is not used."""
    await locks.advisory_xact_lock(session, locks.JOB_TEAM, job_id)
    job_access.forget(session)


def _checked_overrides(
    target: job_access.Access,
    job_role: str,
    current: Mapping[str, bool],
    asked: Mapping[str, bool],
    actor: job_access.Access,
    job_id: uuid.UUID,
) -> dict[str, bool]:
    """The overlay to store: `current` with `asked` applied, keeping only what
    differs from the default, so an untouched permission keeps following it.

    Switching one ON needs the actor to hold it on this job, and no ceiling in
    the way. Switching one OFF needs neither: it only narrows.
    """
    unknown = sorted(set(asked) - set(caps.JOB_PERMISSIONS))
    if unknown:
        raise TeamRefused(422, "Unknown permission: " + ", ".join(unknown))
    out = dict(current)
    for code, allowed in asked.items():
        default = target.default(code, job_role)
        label = caps.JOB_PERMISSIONS[code][0]
        if allowed and not current.get(code, default):
            locked = target.locked(code, job_role)
            if locked:
                raise TeamRefused(422, f"{label}: {locked}")
            if not default and not actor.allows(code, job_id):
                raise TeamRefused(
                    403, f"You can only grant permissions you hold on this job. Not yours: {label}."
                )
        if allowed == default:
            out.pop(code, None)
        else:
            out[code] = allowed
    return out


async def _open(
    session: AsyncSession,
    job: Job,
    user_id: uuid.UUID,
    job_role: str,
    overrides: Mapping[str, bool],
    actor_id: uuid.UUID,
) -> uuid.UUID:
    """Write one active row. A taken singular seat is a 409: the partial unique
    index of 0061 decides it, whoever got there first."""
    try:
        async with session.begin_nested():
            assignment_id = (
                await session.execute(
                    text(
                        "INSERT INTO job_assignments (tenant_id, job_id, user_id, "
                        " assignment_role, active, assigned_by, permissions_json) "
                        "VALUES (:tid, :jid, :uid, :role, true, :by, CAST(:permissions AS jsonb)) "
                        "RETURNING id"
                    ),
                    {
                        "tid": str(job.tenant_id),
                        "jid": str(job.id),
                        "uid": str(user_id),
                        "role": job_role,
                        "by": str(actor_id),
                        "permissions": json.dumps(dict(overrides)),
                    },
                )
            ).scalar_one()
    except IntegrityError as exc:
        raise TeamRefused(
            409,
            f"This job already has a {job_role_label(job_role)}. "
            "Remove them before choosing somebody else.",
        ) from exc
    job_access.forget(session)
    return uuid.UUID(str(assignment_id))


async def _close(session: AsyncSession, assignment_id: uuid.UUID, actor_id: uuid.UUID) -> None:
    await session.execute(
        text(
            "UPDATE job_assignments SET active = false, revoked_at = now(), "
            "revoked_by = CAST(:by AS uuid) WHERE id = CAST(:aid AS uuid) AND active"
        ),
        {"aid": str(assignment_id), "by": str(actor_id)},
    )
    job_access.forget(session)


async def _show(session: AsyncSession, job: Job, job_role: str, person: Colleague | None) -> None:
    """Rewrite the seat this job role shows on the job page, if it shows one."""
    seat = next((seat for seat, role in _DISPLAY_SEATS.items() if role == job_role), None)
    if seat is None:
        return
    team = [member for member in (job.hiring_team_json or []) if member.get("role") != seat]
    if person is not None and person.email:
        team.append({"role": seat, "name": person.name, "email": person.email})
    job.hiring_team_json = team
    await session.flush()


async def _record(
    session: AsyncSession,
    job: Job,
    actor: job_access.Access,
    action: str,
    assignment_id: uuid.UUID,
    *,
    before: dict[str, Any] | None = None,
    after: dict[str, Any] | None = None,
) -> None:
    await record_action(
        session,
        action=action,
        actor_user_id=actor.user_id,
        actor_role=actor.role.value,
        tenant_id=job.tenant_id,
        resource_type="job_assignment",
        resource_id=assignment_id,
        job_id=job.id,
        correlation_id=job.correlation_id,
        previous_state=before,
        new_state=after,
    )
    # Pending actions follow the seat to whoever holds it now.
    await intelligence_events.on_assignment_changed(session, job.id)


def _state(user_id: Any, job_role: str, permissions: Mapping[str, bool]) -> dict[str, Any]:
    return {"user_id": str(user_id), "job_role": job_role, "permissions": dict(permissions)}


async def add(
    session: AsyncSession,
    job: Job,
    actor: Any,
    user_id: uuid.UUID,
    job_role: str,
    permissions: Mapping[str, bool],
) -> uuid.UUID:
    """Put a colleague on the job. `actor` is the signed-in user."""
    await lock(session, job.id)
    access = await job_access.load(session, actor)
    if not may_fill(access, job.id, job_role):
        raise TeamRefused(403, f"You may not assign a {job_role_label(job_role)} on this job.")
    if user_id == access.user_id:
        raise TeamRefused(403, "You cannot add yourself to a job. Ask a colleague to add you.")
    person = await colleague(session, job.tenant_id, user_id)
    if person is None:
        raise TeamRefused(404, "Team member not found")
    if any(row["id"] == user_id for row in await members(session, job.id)):
        raise TeamRefused(409, f"{person.name} is already on this job.")
    target = await job_access.load_as(session, person, job_role)
    if target.department_id is not None and target.department_id != job.department_id:
        raise TeamRefused(409, f"{person.name} is limited to another department.")
    if permissions and role_hierarchy.outranks(person.role, access.role):
        raise TeamRefused(403, f"You may not change permissions for {person.name}.")
    overrides = _checked_overrides(target, job_role, {}, permissions, access, job.id)
    assignment_id = await _open(session, job, user_id, job_role, overrides, access.user_id)
    await _show(session, job, job_role, person)
    await _record(
        session, job, access, ACTION_ADDED, assignment_id,
        after=_state(user_id, job_role, overrides),
    )
    return assignment_id


async def _member(session: AsyncSession, job: Job, assignment_id: uuid.UUID) -> dict[str, Any]:
    for row in await members(session, job.id):
        if row["assignment_id"] == assignment_id:
            return row
    raise TeamRefused(404, job_access.NOT_FOUND)


async def _editable(
    session: AsyncSession, job: Job, actor: Any, assignment_id: uuid.UUID
) -> tuple[dict[str, Any], Colleague, job_access.Access]:
    await lock(session, job.id)
    row = await _member(session, job, assignment_id)
    person = as_colleague(row)
    access = await job_access.load(session, actor)
    if not may_edit(access, job.id, person, row["assignment_role"]):
        raise TeamRefused(403, f"You may not change {person.name}'s access to this job.")
    return row, person, access


async def change(
    session: AsyncSession,
    job: Job,
    actor: Any,
    assignment_id: uuid.UUID,
    job_role: str | None,
    permissions: Mapping[str, bool],
) -> uuid.UUID:
    """Change a member's permissions, or their job role. Returns the id of the
    row that now stands."""
    row, person, access = await _editable(session, job, actor, assignment_id)
    held_role, held = row["assignment_role"], rbac.sanitize_overrides(row["permissions_json"])
    before = _state(person.user_id, held_role, held)
    target = await job_access.load_as(session, person, job_role or held_role)
    if job_role is not None and job_role != held_role:
        if not may_fill(access, job.id, job_role):
            raise TeamRefused(403, f"You may not assign a {job_role_label(job_role)} on this job.")
        # A new role starts from its own template, not from the old role's grants.
        overrides = _checked_overrides(target, job_role, {}, permissions, access, job.id)
        await _close(session, assignment_id, access.user_id)
        assignment_id = await _open(
            session, job, person.user_id, job_role, overrides, access.user_id
        )
        await _show(session, job, held_role, None)
        await _show(session, job, job_role, person)
    else:
        job_role = held_role
        overrides = _checked_overrides(target, held_role, held, permissions, access, job.id)
        await session.execute(
            text(
                "UPDATE job_assignments SET permissions_json = CAST(:permissions AS jsonb) "
                "WHERE id = CAST(:aid AS uuid)"
            ),
            {"aid": str(assignment_id), "permissions": json.dumps(overrides)},
        )
        job_access.forget(session)
    await _record(
        session, job, access, ACTION_CHANGED, assignment_id,
        before=before, after=_state(person.user_id, job_role, overrides),
    )
    return assignment_id


async def remove(
    session: AsyncSession, job: Job, actor: Any, assignment_id: uuid.UUID
) -> None:
    row, person, access = await _editable(session, job, actor, assignment_id)
    await _close(session, assignment_id, access.user_id)
    await _show(session, job, row["assignment_role"], None)
    await _record(
        session, job, access, ACTION_REMOVED, assignment_id,
        before=_state(
            person.user_id, row["assignment_role"], rbac.sanitize_overrides(row["permissions_json"])
        ),
    )


async def assign_creator(session: AsyncSession, job: Job, user: Any) -> None:
    """The person who created a job is on its team, in their own role.

    A Recruiter would otherwise not see the job they just made, and a SCOPED
    permission (`capabilities.Invariant`) asks everybody for an assignment. The
    Company Owner needs neither.
    """
    job_role = job_access.NATURAL_JOB_ROLE.get(user.role)
    if job_role is not None:
        await _open(session, job, user.user_id, job_role, {}, user.user_id)


async def ensure_interviewer(
    session: AsyncSession, job_id: uuid.UUID, actor: Any, user_id: uuid.UUID
) -> None:
    """An interviewer has to be able to open the candidate they will meet: put
    them on the team as one, unless they are on it already or are the person
    booking the interview."""
    job = await session.get(Job, job_id)
    if job is None or user_id == actor.user_id:
        return
    if any(row["id"] == user_id for row in await members(session, job_id)):
        return
    await add(session, job, actor, user_id, "interview_manager", {})


async def sync_named(session: AsyncSession, job: Job, actor: Any) -> None:
    """Put the colleagues named on the job form on the team, through `add`, the
    one function that holds the rules for a new member.

    Only an active colleague, only into an empty seat, only with the job role's
    defaults. Whoever `add` refuses (yourself, somebody of another department, a
    seat you may not fill) stays a name, as does an address that matches nobody:
    the form accepts people who have no account.
    """
    # A copy: `add` rewrites the seat it fills in `hiring_team_json`.
    for member in list(job.hiring_team_json or []):
        job_role = _DISPLAY_SEATS.get(member["role"])
        if job_role is None or any(
            row["assignment_role"] == job_role for row in await members(session, job.id)
        ):
            continue
        for person in await _colleagues(
            session, job.tenant_id, "lower(u.email) = lower(:email)", {"email": member["email"]}
        ):
            try:
                await add(session, job, actor, person.user_id, job_role, {})
            except TeamRefused:
                continue
            break

"""What one person may do on one job: the ONE place it is decided.

Design: docs/architecture/JOB_ACCESS_AND_INTELLIGENCE.md section 2. In order:

1. CEILING. `capabilities.RBAC_INVARIANTS` for the account role, then the
   company's own `tenant_role_ceilings` for the account role and for the job
   role. A refusal here is final.
2. REACH. An active `job_assignments` row on the job, or `view_all_jobs`. With
   neither the job does not exist for this person: 404, the body of a missing
   id. A Functional Head stays inside their department as well.
3. ASSIGNED. An explicit entry in the assignment's `permissions_json` wins,
   true or false. Otherwise: held by the account, and in the job role's default
   template. Somebody serving in their OWN role needs no template: their
   account is it, so a permission granted to the person counts on their jobs.
4. NOT ASSIGNED, company-wide. The account's own resolution, except for a
   SCOPED cell, which always asks for an assignment.

Missing or ambiguous means deny. The Company Owner reaches every job and is
under no company ceiling, so an owner cannot be locked out of their company.

`Access` holds the facts and answers purely; `load` reads them once per
request (the cache rides `session.info`), so a team change, a ceiling or a
deactivation applies on the next request. `require_capability` calls
`require_route` for every route that names a job, an application, a candidate, a
profile, a conversation, a verification or a recording; lists add
`JobScope.clause` or `JobScope.sql`. A route never re-implements any of it.
"""
from __future__ import annotations

import uuid
from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from typing import Any

from fastapi import HTTPException
from sqlalchemy import and_, text, true
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.enums import Role
from app.services import capabilities as caps
from app.services import department_access, rbac

_CACHE_KEY = "job_access.access"

#: What a denied or missing row looks like: one body for both.
NOT_FOUND = "Not found"

#: Account role -> the job role it serves in by nature.
NATURAL_JOB_ROLE: dict[Role, str] = {
    account: job_role for job_role, (_label, account) in caps.JOB_ROLES.items()
}


@dataclass(frozen=True)
class Assignment:
    id: uuid.UUID
    job_id: uuid.UUID
    job_role: str
    permissions: Mapping[str, bool] = field(default_factory=dict)


@dataclass(frozen=True)
class Access:
    """One person's authority in one company, as facts."""

    user_id: uuid.UUID
    role: Role
    #: Capabilities the ACCOUNT holds, after the product and company ceilings.
    account: frozenset[str] = frozenset()
    #: Account role -> what the company refuses to every holder of it.
    refused: Mapping[Role, frozenset[str]] = field(default_factory=dict)
    #: Job role -> its default permissions, for the job roles held here.
    templates: Mapping[str, frozenset[str]] = field(default_factory=dict)
    assignments: Mapping[uuid.UUID, Assignment] = field(default_factory=dict)
    department_id: uuid.UUID | None = None

    @property
    def is_owner(self) -> bool:
        return self.role is Role.client

    @property
    def company_wide(self) -> bool:
        return self.is_owner or caps.VIEW_ALL_JOBS in self.account

    def reaches(self, job_id: uuid.UUID, department_id: uuid.UUID | None) -> bool:
        """Whether this job exists for this person."""
        return (self.company_wide or job_id in self.assignments) and department_access.in_scope(
            self.department_id, department_id
        )

    def locked(self, capability: str, job_role: str | None = None) -> str | None:
        """Why no grant can open this capability here, or None."""
        if not caps.permits(caps.invariant_for(self.role, capability)):
            return "This role can never hold this permission."
        if not self.is_owner:
            if capability in self.refused.get(self.role, ()):
                return "Your company has switched this off for this person's role."
            if job_role and capability in self.refused.get(caps.JOB_ROLES[job_role][1], ()):
                return "Your company has switched this off for this job role."
        return None

    def default(self, capability: str, job_role: str) -> bool:
        """The answer in this job role with nothing set for this job."""
        if self.locked(capability, job_role):
            return False
        return capability in self.account and (
            self.is_owner
            or NATURAL_JOB_ROLE.get(self.role) == job_role
            # The template speaks about job permissions only; anything else is
            # the account's own (their dashboard, their mailbox).
            or capability not in caps.JOB_PERMISSIONS
            or capability in self.templates.get(job_role, frozenset())
        )

    def allows(self, capability: str, job_id: uuid.UUID) -> bool:
        """The decision for one job this person REACHES."""
        assignment = self.assignments.get(job_id)
        if assignment is None or self.is_owner:
            return self._unassigned(capability)
        if self.locked(capability, assignment.job_role):
            return False
        if capability in caps.JOB_PERMISSIONS and capability in assignment.permissions:
            return assignment.permissions[capability]
        return self.default(capability, assignment.job_role)

    def holds(self, capability: str) -> bool:
        """Whether they hold it anywhere: on the account, or on some job. The
        gate of a route that names no job; its rows are filtered per job."""
        return capability in self.account or any(
            self.allows(capability, job_id) for job_id in self.assignments
        )

    def scope(self, capability: str) -> JobScope:
        """The jobs on which this person holds `capability`."""
        everywhere = self._unassigned(capability)
        return JobScope(
            everywhere=everywhere,
            # Everywhere EXCEPT these, or ONLY these.
            job_ids=tuple(
                job_id for job_id in self.assignments
                if self.allows(capability, job_id) is not everywhere
            ),
            department_id=self.department_id,
        )

    def _unassigned(self, capability: str) -> bool:
        """The answer on a job they are not assigned to."""
        return capability in self.account and (
            self.is_owner
            or (
                self.company_wide
                and caps.invariant_for(self.role, capability) is not caps.Invariant.SCOPED
            )
        )


@dataclass(frozen=True)
class JobScope:
    """A set of jobs, as the predicate a list query adds."""

    everywhere: bool
    job_ids: tuple[uuid.UUID, ...] = ()
    department_id: uuid.UUID | None = None

    def clause(self, job: Any) -> Any:
        """For an ORM query over `job` (the `Job` class or an alias of it)."""
        parts: list[Any] = []
        if self.department_id is not None:
            parts.append(job.department_id == self.department_id)
        if self.everywhere:
            if self.job_ids:
                parts.append(job.id.not_in(self.job_ids))
        else:
            parts.append(job.id.in_(self.job_ids))
        return and_(true(), *parts)

    def sql(self, alias: str = "j", prefix: str = "scope") -> tuple[str, dict[str, Any]]:
        """The same predicate for `jobs AS <alias>`, and its parameters. Two
        scopes in one statement take two prefixes."""
        parts: list[str] = []
        params: dict[str, Any] = {}
        if self.department_id is not None:
            parts.append(f"{alias}.department_id = CAST(:{prefix}_department AS uuid)")
            params[f"{prefix}_department"] = str(self.department_id)
        if self.job_ids or not self.everywhere:
            op = "<> ALL" if self.everywhere else "= ANY"
            parts.append(f"{alias}.id {op} (CAST(:{prefix}_jobs AS uuid[]))")
            params[f"{prefix}_jobs"] = [str(job_id) for job_id in self.job_ids]
        return " AND ".join(parts) or "TRUE", params


# ── Loading ──────────────────────────────────────────────────────────────────


def forget(session: AsyncSession) -> None:
    """Drop this request's answers after a write that changes them."""
    session.info.pop(_CACHE_KEY, None)
    session.info.pop(rbac.REFUSALS_KEY, None)


async def role_template(
    session: AsyncSession,
    tenant_id: uuid.UUID | None,
    job_role: str,
    refused: Mapping[Role, frozenset[str]],
) -> frozenset[str]:
    """The default permissions of one job role in this company."""
    account_role = caps.JOB_ROLES[job_role][1]
    held = await rbac.resolve_role_capabilities(session, tenant_id, account_role)
    return frozenset(held) & set(caps.JOB_PERMISSIONS) - refused.get(account_role, frozenset())


async def load(session: AsyncSession, user: Any) -> Access:
    """Everything `Access` needs for one person, once per request.

    `user` is anything with `user_id`, `tenant_id` and `role`. An account that
    is disabled, or that is not in this tenant, holds nothing.
    """
    info = getattr(session, "info", None)
    cache: dict[str, Access] = info.setdefault(_CACHE_KEY, {}) if isinstance(info, dict) else {}
    key = f"{user.tenant_id}:{user.user_id}:{user.role}"
    if key in cache:
        return cache[key]

    role = Role(user.role)
    user_id = uuid.UUID(str(user.user_id))
    live = (
        await session.execute(
            text(
                "SELECT status <> 'disabled' FROM users WHERE id = CAST(:uid AS uuid) "
                "AND tenant_id IS NOT DISTINCT FROM CAST(:tid AS uuid)"
            ),
            {"uid": str(user_id), "tid": str(user.tenant_id) if user.tenant_id else None},
        )
    ).scalar()
    if not live:
        cache[key] = access = Access(user_id=user_id, role=role)
        return access

    refused = await rbac.company_refusals(session, user.tenant_id)
    rows = (
        await session.execute(
            text(
                "SELECT id, job_id, assignment_role, permissions_json FROM job_assignments "
                "WHERE user_id = CAST(:uid AS uuid) AND tenant_id = CAST(:tid AS uuid) AND active "
                "ORDER BY assigned_at DESC, id"
            ),
            {"uid": str(user_id), "tid": str(user.tenant_id)},
        )
    ).mappings().all()
    # One assignment per person per job. Should two ever exist, the first one
    # given stands: two job roles never combine on one job.
    assignments = {
        row["job_id"]: Assignment(
            id=row["id"],
            job_id=row["job_id"],
            job_role=row["assignment_role"],
            permissions=rbac.sanitize_overrides(row["permissions_json"]),
        )
        for row in rows
    }
    cache[key] = access = Access(
        user_id=user_id,
        role=role,
        account=frozenset(
            await rbac.resolve_role_capabilities(session, user.tenant_id, role, user_id)
        ),
        refused=refused,
        templates={
            job_role: await role_template(session, user.tenant_id, job_role, refused)
            for job_role in {a.job_role for a in assignments.values()}
        },
        assignments=assignments,
        department_id=await department_access.department_scope(session, user),
    )
    return access


async def load_as(session: AsyncSession, user: Any, job_role: str) -> Access:
    """`load`, with the template of a job role they may not hold yet: what
    `Access.default` answers from when somebody is being added to a job."""
    access = await load(session, user)
    if job_role in access.templates:
        return access
    refused = await rbac.company_refusals(session, user.tenant_id)
    template = await role_template(session, user.tenant_id, job_role, refused)
    return replace(access, templates={**access.templates, job_role: template})


async def scope(session: AsyncSession, user: Any, capability: str) -> JobScope:
    return (await load(session, user)).scope(capability)


async def allows(session: AsyncSession, user: Any, capability: str, job_id: Any) -> bool:
    """Whether they hold `capability` on a job they already reached."""
    return (await load(session, user)).allows(capability, uuid.UUID(str(job_id)))


# ── The gate ─────────────────────────────────────────────────────────────────

#: Path parameter -> the jobs behind that id. A candidate-level resource (a
#: profile, a conversation, a verification) belongs to every job the candidate
#: applied to in this company, and is reached through any of them.
_JOBS_OF_CANDIDATE = (
    "SELECT l.job_id FROM job_candidate_links l WHERE l.tenant_id = CAST(:tid AS uuid) "
    "AND l.candidate_id = ({})"
)
_VALUE = "CAST(:value AS uuid)"
JOB_BOUND_PARAMS: dict[str, str] = {
    "job_id": f"SELECT {_VALUE}",
    "link_id": f"SELECT l.job_id FROM job_candidate_links l WHERE l.id = {_VALUE}",
    "candidate_id": _JOBS_OF_CANDIDATE.format(_VALUE),
    "profile_id": f"SELECT l.job_id FROM job_candidate_links l WHERE l.profile_id = {_VALUE}",
    "conversation_id": _JOBS_OF_CANDIDATE.format(
        "SELECT c.candidate_id FROM conversations c WHERE c.tenant_id = CAST(:tid AS uuid) "
        f"AND c.id = {_VALUE}"
    ),
    "attachment_id": _JOBS_OF_CANDIDATE.format(
        "SELECT c.candidate_id FROM conversation_attachments a "
        "JOIN conversation_messages m ON m.id = a.message_id "
        "JOIN conversations c ON c.id = m.conversation_id "
        f"WHERE a.tenant_id = CAST(:tid AS uuid) AND a.id = {_VALUE}"
    ),
    "verification_id": _JOBS_OF_CANDIDATE.format(
        "SELECT v.candidate_id FROM bgv_verifications v "
        f"WHERE v.tenant_id = CAST(:tid AS uuid) AND v.id = {_VALUE}"
    ),
    "recording_id": (
        "SELECT l.job_id FROM video_recordings r "
        "JOIN job_candidate_links l ON l.id = r.job_candidate_link_id "
        f"WHERE r.id = {_VALUE}"
    ),
}


async def jobs_behind(
    session: AsyncSession, user: Any, params: Mapping[str, Any]
) -> list[uuid.UUID] | None:
    """The jobs these path parameters name that EXIST for this person, or None
    when they name none (a route about the company). Two parameters must agree:
    an application asked for under another job is not found."""
    named = {name: params[name] for name in JOB_BOUND_PARAMS if name in params}
    if not named:
        return None
    where = []
    binds: dict[str, str] = {"tid": str(user.tenant_id)}
    for index, (name, raw) in enumerate(named.items()):
        try:
            binds[f"value{index}"] = str(uuid.UUID(str(raw)))
        except ValueError:
            # The shape of an id is not an oracle either.
            return []
        where.append(f"j.id IN ({JOB_BOUND_PARAMS[name].replace(':value', f':value{index}')})")
    rows = (
        await session.execute(
            text(
                "SELECT j.id, j.department_id FROM jobs j "
                f"WHERE j.tenant_id = CAST(:tid AS uuid) AND {' AND '.join(where)}"
            ),
            binds,
        )
    ).all()
    access = await load(session, user)
    return [row.id for row in rows if access.reaches(row.id, row.department_id)]


async def require_route(
    session: AsyncSession, user: Any, capability: str, params: Mapping[str, Any]
) -> None:
    """404 when the resource does not exist for this person, 403 when it does
    and they may not do this."""
    jobs = await jobs_behind(session, user, params)
    access = await load(session, user)
    if jobs is None:
        granted = access.holds(capability)
    elif not jobs:
        raise HTTPException(status_code=404, detail=NOT_FOUND)
    else:
        granted = any(access.allows(capability, job_id) for job_id in jobs)
    if not granted:
        raise HTTPException(status_code=403, detail=f"Missing capability: {capability}")


async def _require(
    session: AsyncSession, user: Any, params: Mapping[str, Any], detail: str
) -> None:
    if not await jobs_behind(session, user, params):
        raise HTTPException(status_code=404, detail=detail)


async def require_job(
    session: AsyncSession, user: Any, job_id: Any, *, detail: str = "Job not found"
) -> None:
    """404 unless the job exists for this person. For an id that arrived in a
    body or a query, where no path parameter ran the gate."""
    await _require(session, user, {"job_id": job_id}, detail)


async def require_link(
    session: AsyncSession, user: Any, link_id: Any, *, detail: str = NOT_FOUND
) -> None:
    await _require(session, user, {"link_id": link_id}, detail)


async def require_candidate(
    session: AsyncSession, user: Any, candidate_id: Any, *, detail: str = "Candidate not found"
) -> None:
    await _require(session, user, {"candidate_id": candidate_id}, detail)

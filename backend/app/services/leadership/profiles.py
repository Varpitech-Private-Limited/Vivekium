"""The ONE writer and reader of a leader's own Leadership Intelligence.

Owner spec 2026-09-29, sections 12, 16, 18 and 28, and rules 37.11 and 37.12.

A ROLE NOBODY HOLDS (2026-12-23, migration 0166)
------------------------------------------------
`save_on_behalf` is the one exception to "nobody writes another's stream": an
administrator writes for a leader's role that has no active holder. The row
keeps the administrator as its author and says `on_behalf`. Standing in is not
reading: what a leader wrote themselves before leaving the role stays theirs,
and `empty_seats` says only that it exists and when it was saved, unless the
reader may read Leadership Intelligence.

THREE FIELDS, ONE FORM (owner 2026-12-20, W-54)
-----------------------------------------------
`goals`, `requirements` and `ideal_person`, for every leader. A company leader
writes them for the whole company and a department head for their department;
which of the two it is decides the column `requirements` lands in.

WHOSE STREAM A SAVE WRITES IS READ FROM THE DATABASE, NEVER FROM A REQUEST
--------------------------------------------------------------------------
The author's ROLE and, for a department head, their DEPARTMENT come from the
`users` row at the moment of the save. The request carries text and nothing
that says whose it is, so nobody can write another leader's stream (spec 34.5,
34.6, rule 37.12).

EVERY SAVE IS A NEW VERSION
---------------------------
Nothing is rewritten (the table is insert-only in the database). The version
number is the stream's highest plus one, under an advisory lock per stream so
two saves of one stream cannot mint the same number; the partial UNIQUE
indexes of 0154 are the second line. The previous version stays readable, and
the audit trail says a new version superseded it.

AN AI DRAFT IS NEVER SAVED BY ITSELF
------------------------------------
`draft_provenance` only RECORDS that the leader generated a draft before
saving and which sources it read. The text saved is always the text the leader
submitted: this module is the only writer and it takes text from a person.
"""
from __future__ import annotations

import uuid
from dataclasses import dataclass
from typing import Any, Mapping

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.department import CompanyDepartment
from app.models.enums import Role, UserStatus
from app.models.leadership import (
    AUTHOR_CEO,
    AUTHOR_FUNCTIONAL_HEAD,
    AUTHOR_ROLES,
    LeadershipProfile,
)
from app.models.user import User
from app.services import departments as departments_service
from app.services import locks, role_hierarchy
from app.services.audit import record_action
from app.services.leadership import compiler
from app.services.leadership.context import (
    active_company_leaders,
    active_head,
    company_input,
    company_profiles,
    company_stand_in,
    latest_profile,
)

__all__ = [
    "FIELD_MAX_CHARS",
    "LeadershipRefused",
    "NOT_A_LEADER",
    "author_of",
    "company_overview",
    "empty_seats",
    "my_view",
    "save",
    "save_on_behalf",
]

#: A leader's input is a summary of intent, not a document.
FIELD_MAX_CHARS = 4000

#: Server-authored refusals, rendered verbatim by the screen.
NOT_A_LEADER = (
    "Leadership Intelligence is written by your company's leaders and department "
    "heads. Your role can read it but not write it."
)
NOTHING_WRITTEN = "Write at least one of the three sections before saving."
NO_DEPARTMENT = (
    "Your account has no department, so there is nothing to write yet. Ask your "
    "company's Super Admin to assign your department."
)

#: The advisory-lock namespace: one writer per stream at a time.
LOCK_NAMESPACE = "leadership.profile"


class LeadershipRefused(Exception):
    """A refusal with the status the route answers and the sentence it says."""

    def __init__(self, status_code: int, detail: str) -> None:
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail


@dataclass(frozen=True)
class Author:
    user_id: uuid.UUID
    tenant_id: uuid.UUID
    role: str
    department_id: uuid.UUID | None
    #: Their title, in the company's own words when it gave one.
    label: str


def _role_value(role: Any) -> str:
    return str(getattr(role, "value", role))


async def author_of(session: AsyncSession, user_id: uuid.UUID) -> Author | None:
    """The leader behind this session, from the users row, or None."""
    user = await session.get(User, user_id)
    if user is None or user.tenant_id is None:
        return None
    role = _role_value(user.role)
    if role not in AUTHOR_ROLES:
        return None
    return Author(
        user_id=user.id,
        tenant_id=user.tenant_id,
        role=role,
        department_id=getattr(user, "department_id", None),
        label=role_hierarchy.title_of(user),
    )


def _clean(text: str | None) -> str:
    return (text or "").strip()


def _excluded(compiled: Mapping[str, Any] | None) -> list[dict[str, str]]:
    """The lines the compiler set aside, with their reason word (spec 19.1)."""
    out: list[dict[str, str]] = []
    for item in (compiled or {}).get("excluded_or_unsafe_claims") or []:
        if isinstance(item, Mapping) and item.get("text"):
            out.append({"text": str(item["text"]), "reason": str(item.get("reason") or "")})
    return out


async def _profile_out(
    session: AsyncSession, profile: LeadershipProfile | None
) -> dict[str, Any] | None:
    if profile is None:
        return None
    author = (
        await session.get(User, profile.author_user_id) if profile.author_user_id else None
    )
    return {
        "id": profile.id,
        "version": profile.version,
        "saved_by": (author.full_name or author.email) if author is not None else None,
        "saved_at": profile.created_at,
        "on_behalf": profile.on_behalf,
        "goals": profile.goals or "",
        "requirements": profile.company_requirements or profile.department_requirements or "",
        "ideal_person": profile.ideal_employee_expectations or "",
        "lines_not_used": _excluded(profile.compiled_json),
        "used_ai_draft": bool((profile.draft_provenance_json or {}).get("ai_draft_used")),
    }


async def _department(
    session: AsyncSession, tenant_id: uuid.UUID, department_id: uuid.UUID | None
) -> CompanyDepartment | None:
    if department_id is None:
        return None
    return await departments_service.get_department(session, tenant_id, department_id)


async def _stream(session: AsyncSession, author: Author) -> LeadershipProfile | None:
    return await latest_profile(
        session,
        author.tenant_id,
        author_user_id=author.user_id,
        department_id=author.department_id,
    )


async def my_view(session: AsyncSession, user_id: uuid.UUID) -> dict[str, Any]:
    """What the leader's own page shows: their stream's latest version. A
    reader who is not a leader is told so, with no stream."""
    author = await author_of(session, user_id)
    if author is None:
        return {"can_author": False, "refusal": NOT_A_LEADER}
    department = await _department(session, author.tenant_id, author.department_id)
    if author.role == AUTHOR_FUNCTIONAL_HEAD and department is None:
        return {"can_author": False, "refusal": NO_DEPARTMENT}
    return {
        "can_author": True,
        "author_label": author.label,
        "department": {"id": department.id, "name": department.name} if department else None,
        "profile": await _profile_out(session, await _stream(session, author)),
    }


async def save(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    goals: str | None,
    requirements: str | None,
    ideal_person: str | None,
    ai_draft_sources: list[str] | None,
) -> dict[str, Any]:
    """Save a NEW version of the caller's own stream. Returns `my_view`.

    Refuses (`LeadershipRefused`) a caller who is not a leader (403), a
    department head with no department (422) and an empty save (422). Nothing is
    written on any refusal.
    """
    author = await author_of(session, user_id)
    if author is None:
        raise LeadershipRefused(403, NOT_A_LEADER)
    head = author.role == AUTHOR_FUNCTIONAL_HEAD
    # THE DEPARTMENT IS THE USER ROW'S, never the request's (rule 37.12).
    if head and await _department(session, author.tenant_id, author.department_id) is None:
        raise LeadershipRefused(422, NO_DEPARTMENT)
    fields = _fields(head, goals, requirements, ideal_person)
    stream = f"{author.tenant_id}:{author.department_id or author.user_id}"
    await locks.advisory_xact_lock(session, LOCK_NAMESPACE, stream)
    previous = await _stream(session, author)
    await _write_version(
        session,
        author=author,
        actor_role=author.role,
        version=previous.version + 1 if previous is not None else 1,
        previous=previous,
        fields=fields,
        ai_draft_sources=ai_draft_sources,
    )
    return await my_view(session, user_id)


def _fields(
    head: bool, goals: str | None, requirements: str | None, ideal_person: str | None
) -> dict[str, str | None]:
    needs = _clean(requirements) or None
    fields = {
        "goals": _clean(goals) or None,
        "company_requirements": None if head else needs,
        "department_requirements": needs if head else None,
        "ideal_employee_expectations": _clean(ideal_person) or None,
    }
    if not any(fields.values()):
        raise LeadershipRefused(422, NOTHING_WRITTEN)
    return fields


async def _write_version(
    session: AsyncSession,
    *,
    author: Author,
    actor_role: str,
    version: int,
    previous: LeadershipProfile | None,
    fields: Mapping[str, str | None],
    ai_draft_sources: list[str] | None = None,
    on_behalf: bool = False,
) -> None:
    """Insert one version and its audit rows. `author.role` is the SEAT the
    version speaks for; `on_behalf` says its writer does not hold that seat."""
    profile_id = uuid.uuid4()
    compiled = compiler.compile_profile(
        role=author.role,
        profile_id=profile_id,
        version=version,
        department_id=author.department_id,
        **fields,
    )
    session.add(
        LeadershipProfile(
            id=profile_id,
            tenant_id=author.tenant_id,
            author_user_id=author.user_id,
            author_role=author.role,
            department_id=author.department_id,
            version=version,
            on_behalf=on_behalf,
            compiled_json=compiled,
            draft_provenance_json={
                "ai_draft_used": ai_draft_sources is not None,
                "sources": sorted(set(ai_draft_sources or [])),
            },
            **fields,
        )
    )
    await session.flush()

    # Identifiers and counts only: never a leader's words (spec 29).
    await record_action(
        session,
        action="leadership_profile_saved",
        actor_user_id=author.user_id,
        actor_role=actor_role,
        tenant_id=author.tenant_id,
        resource_type="leadership_profile",
        resource_id=profile_id,
        new_state={"version": version},
        metadata={
            "author_role": author.role,
            "on_behalf": on_behalf,
            "version": version,
            "department_id": str(author.department_id) if author.department_id else None,
            "lines_kept": sum(len(compiled[name]) for name in compiler.LISTS),
            "lines_not_used": len(compiled["excluded_or_unsafe_claims"]),
            "ai_draft_used": ai_draft_sources is not None,
        },
    )
    if previous is not None:
        await record_action(
            session,
            action="leadership_profile_superseded",
            actor_user_id=author.user_id,
            actor_role=actor_role,
            tenant_id=author.tenant_id,
            resource_type="leadership_profile",
            resource_id=previous.id,
            previous_state={"version": previous.version},
            new_state={"superseded_by_version": version},
            metadata={"author_role": author.role},
        )


def _seat(department: CompanyDepartment | None) -> str:
    return f"Head of {department.name}" if department is not None else "Company leader"


async def _seat_out(
    session: AsyncSession,
    department: CompanyDepartment | None,
    written: LeadershipProfile | None,
    *,
    may_read: bool,
) -> dict[str, Any]:
    readable = written is not None and (written.on_behalf or may_read)
    return {
        "label": _seat(department),
        "department": {"id": department.id, "name": department.name} if department else None,
        "saved_at": written.created_at if written is not None else None,
        "profile": await _profile_out(session, written) if readable else None,
    }


async def empty_seats(
    session: AsyncSession, tenant_id: uuid.UUID, *, may_read: bool
) -> list[dict[str, Any]]:
    """The leadership roles nobody holds, with what was last written for each.
    `may_read`: the reader holds `view_leadership_intelligence`."""
    seats: list[dict[str, Any]] = []
    if not await active_company_leaders(session, tenant_id):
        written = await company_input(session, tenant_id)
        seats.append(
            await _seat_out(session, None, written[0] if written else None, may_read=may_read)
        )
    for department in await departments_service.list_departments(session, tenant_id):
        if await active_head(session, tenant_id, department.id) is None:
            last = await latest_profile(session, tenant_id, department_id=department.id)
            seats.append(await _seat_out(session, department, last, may_read=may_read))
    return seats


async def save_on_behalf(
    session: AsyncSession,
    *,
    tenant_id: uuid.UUID,
    user_id: uuid.UUID,
    actor_role: str,
    department_id: uuid.UUID | None,
    goals: str | None,
    requirements: str | None,
    ideal_person: str | None,
) -> None:
    """Write a version for a role NOBODY holds. The row names who wrote it.

    Refused while somebody holds the role (409): their words are theirs. The
    first version they save themselves replaces this one.
    """
    department = await _department(session, tenant_id, department_id)
    if department_id is not None and (department is None or not department.is_active):
        raise LeadershipRefused(404, "Department not found")
    # Giving somebody the role takes this lock, so the check below holds until
    # this version is committed.
    await locks.advisory_xact_lock(session, locks.STAFF_HIERARCHY, tenant_id)
    await locks.advisory_xact_lock(
        session, LOCK_NAMESPACE, f"{tenant_id}:{department_id or 'on_behalf'}"
    )
    if department is not None:
        head = await active_head(session, tenant_id, department.id)
        holders = [head] if head is not None else []
        previous = await latest_profile(session, tenant_id, department_id=department.id)
        version = previous.version if previous is not None else 0
    else:
        holders = [leader for leader, _ in await active_company_leaders(session, tenant_id)]
        previous = await company_stand_in(session, tenant_id)
        # The stream is every version written for the empty seat; the writer's
        # own numbers count too, because the unique index is per author.
        version = (
            await session.execute(
                select(func.coalesce(func.max(LeadershipProfile.version), 0)).where(
                    LeadershipProfile.tenant_id == tenant_id,
                    LeadershipProfile.department_id.is_(None),
                    or_(
                        LeadershipProfile.on_behalf.is_(True),
                        LeadershipProfile.author_user_id == user_id,
                    ),
                )
            )
        ).scalar_one()
    if holders:
        names = ", ".join(holder.full_name or holder.email or "" for holder in holders)
        raise LeadershipRefused(
            409, f"{names} holds this role. Ask them to write their own input."
        )
    await _write_version(
        session,
        author=Author(
            user_id=user_id,
            tenant_id=tenant_id,
            role=AUTHOR_FUNCTIONAL_HEAD if department is not None else AUTHOR_CEO,
            department_id=department_id,
            label=_seat(department),
        ),
        actor_role=actor_role,
        version=version + 1,
        previous=previous,
        fields=_fields(department is not None, goals, requirements, ideal_person),
        on_behalf=True,
    )


async def company_overview(session: AsyncSession, tenant_id: uuid.UUID) -> dict[str, Any]:
    """Every leader on the team and what they last saved, or that they have
    saved nothing yet. Read-only; the capability gate is the route's."""
    company = [
        {
            "label": role_hierarchy.title_of(leader),
            "name": leader.full_name or leader.email or "",
            "profile": await _profile_out(session, profile),
        }
        for leader, profile in await company_profiles(session, tenant_id)
    ]
    heads: dict[uuid.UUID, User] = {}
    for head in (
        await session.execute(
            select(User)
            .where(
                User.tenant_id == tenant_id,
                User.role == Role.functional_head,
                User.status != UserStatus.disabled,
            )
            .order_by(User.created_at, User.id)
        )
    ).scalars():
        if head.department_id is not None:
            heads.setdefault(head.department_id, head)
    entries = []
    for department in await departments_service.list_departments(
        session, tenant_id, include_inactive=True
    ):
        holder = heads.get(department.id)
        profile = await latest_profile(session, tenant_id, department_id=department.id)
        if holder is None and profile is None:
            continue
        entries.append(
            {
                "label": (
                    role_hierarchy.title_of(holder)
                    if holder is not None
                    else role_hierarchy.ROLE_LABELS[Role.functional_head]
                ),
                "name": (holder.full_name or holder.email or "") if holder is not None else "",
                "department": {"id": department.id, "name": department.name},
                "profile": await _profile_out(session, profile),
            }
        )
    return {"company": company, "departments": entries}

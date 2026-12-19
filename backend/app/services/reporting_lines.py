"""Who reports to whom inside one company, and the org chart drawn from it.

`users.reports_to_id` (migration 0152) is the one source. A line is for display
and grants nothing: authority is rank (`services/role_hierarchy`). Callers hold
the `locks.STAFF_HIERARCHY` lock while they change a line, so two edits cannot
each pass the cycle check and together close a loop.
"""
from __future__ import annotations

import uuid

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.department import CompanyDepartment
from app.models.enums import Role, UserStatus
from app.models.user import User
from app.schemas.companies import OrgChartNode
from app.services.role_hierarchy import MANAGEABLE_ROLES, ROLE_LABELS, can_report_to

#: {member id: (old manager id, new manager id)}, for the caller's audit rows.
Changes = dict[uuid.UUID, tuple[uuid.UUID | None, uuid.UUID | None]]

_COMPANY_ROLES = MANAGEABLE_ROLES | {Role.client}


async def set_line(
    session: AsyncSession, member: User, manager_id: uuid.UUID | None
) -> Changes:
    """Point `member` at a manager, or clear the line. Refuses another tenant
    (404), a cycle (409), and a deactivated or lower-ranked manager (422)."""
    old = member.reports_to_id
    if manager_id is not None:
        people = {
            row.id: row
            for row in (
                await session.execute(
                    select(User.id, User.role, User.status, User.reports_to_id).where(
                        User.tenant_id == member.tenant_id,
                        User.role.in_(_COMPANY_ROLES),
                    )
                )
            ).all()
        }
        manager = people.get(manager_id)
        if manager is None:
            raise HTTPException(status_code=404, detail="Team member not found")
        above: uuid.UUID | None = manager_id
        while above is not None:
            if above == member.id:
                raise HTTPException(
                    status_code=409,
                    detail=(
                        "That would make a loop: nobody can report to themselves "
                        "or to someone who reports up to them."
                    ),
                )
            above = people[above].reports_to_id if above in people else None
        if manager.status == UserStatus.disabled and manager_id != old:
            raise HTTPException(
                status_code=422, detail="A deactivated account cannot be a manager."
            )
        if not can_report_to(member.role, manager.role):
            raise HTTPException(
                status_code=422,
                detail=(
                    f"The role {ROLE_LABELS[member.role]} cannot report to the role "
                    f"{ROLE_LABELS[manager.role]}. A manager must be at the same "
                    "level or higher, and a leader reports to the Company Owner."
                ),
            )
    if manager_id == old:
        return {}
    member.reports_to_id = manager_id
    await session.flush()
    return {member.id: (old, manager_id)}


async def clear_invalid(session: AsyncSession, member: User) -> Changes:
    """After `member` changed role, clear each line the new rank made invalid:
    their own, and those of the people who reported to them."""
    changes: Changes = {}
    if member.reports_to_id is not None:
        manager = await session.get(User, member.reports_to_id)
        if manager is None or not can_report_to(member.role, manager.role):
            changes[member.id] = (member.reports_to_id, None)
            member.reports_to_id = None
    reports = (
        await session.execute(
            select(User).where(
                User.tenant_id == member.tenant_id, User.reports_to_id == member.id
            )
        )
    ).scalars().all()
    for report in reports:
        if not can_report_to(report.role, member.role):
            changes[report.id] = (member.id, None)
            report.reports_to_id = None
    await session.flush()
    return changes


async def org_chart(session: AsyncSession, tenant_id: uuid.UUID) -> list[OrgChartNode]:
    """The company's people who are not deactivated, as a tree. Somebody whose
    manager is unset or deactivated is a root of their own, after the owner."""
    rows = (
        await session.execute(
            select(User, CompanyDepartment.name)
            .outerjoin(CompanyDepartment, CompanyDepartment.id == User.department_id)
            .where(
                User.tenant_id == tenant_id,
                User.role.in_(_COMPANY_ROLES),
                User.status != UserStatus.disabled,
            )
            .order_by(User.full_name, User.id)
        )
    ).all()
    nodes = {
        person.id: OrgChartNode(
            id=person.id,
            name=person.full_name or person.email or "Name pending",
            role=person.role.value,
            role_label=ROLE_LABELS[person.role],
            title=(
                f"{ROLE_LABELS[person.role]}, {department}"
                if department
                else ROLE_LABELS[person.role]
            ),
            reports=[],
        )
        for person, department in rows
    }
    roots: list[OrgChartNode] = []
    for person, _ in rows:
        manager = nodes.get(person.reports_to_id)
        (roots if manager is None else manager.reports).append(nodes[person.id])
    return sorted(roots, key=lambda node: node.role != Role.client.value)

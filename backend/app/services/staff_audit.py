"""The staff change log: which audit actions it holds, and each one in words."""
from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.enums import Role
from app.models.tenant import AuditLog
from app.models.user import User
from app.schemas.companies import StaffAuditEntry, StaffAuditPage
from app.services.role_hierarchy import ROLE_LABELS

ROLE_CHANGED = "staff_role_changed"
REPORTS_TO_CHANGED = "staff_reports_to_changed"
OWNERSHIP_TRANSFERRED = "ownership_transferred"
#: Written by the Provider console (`api/admin.transfer_super_admin`).
_PROVIDER_TRANSFER = "super_admin_transferred"

_SENTENCES: dict[str, str] = {
    "staff_created": "Added to the team",
    "staff_invited": "Invitation sent",
    "staff_invite_resent": "Invitation sent again",
    "staff_invite_accepted": "Accepted the invitation",
    "staff_updated": "Details saved",
    "staff_permissions_updated": "Permissions changed",
    "staff_deactivated": "Account deactivated",
    "staff_reactivated": "Account reactivated",
    ROLE_CHANGED: "Role changed",
    REPORTS_TO_CHANGED: "Reporting line changed",
    OWNERSHIP_TRANSFERRED: "Became the Company Owner",
    _PROVIDER_TRANSFER: "Ownership transferred by Vivekium",
}


def _as_uuid(value: object) -> uuid.UUID | None:
    try:
        return uuid.UUID(str(value))
    except ValueError:
        return None


def _role_label(value: object) -> str:
    try:
        return ROLE_LABELS[Role(str(value))]
    except (ValueError, KeyError):
        return "another role"


def summarise(
    action: str, metadata: dict, names: dict[uuid.UUID | None, str]
) -> str:
    if action == ROLE_CHANGED:
        return (
            f"Role changed from {_role_label(metadata.get('old'))} "
            f"to {_role_label(metadata.get('new'))}"
        )
    if action == REPORTS_TO_CHANGED:
        manager_id = metadata.get("new")
        if manager_id is None:
            return "No longer reports to anyone"
        return f"Now reports to {names.get(_as_uuid(manager_id), 'a former team member')}"
    return _SENTENCES[action]


async def page(
    session: AsyncSession, tenant_id: uuid.UUID, *, limit: int, offset: int
) -> StaffAuditPage:
    rows = (
        await session.execute(
            select(AuditLog)
            .where(AuditLog.tenant_id == tenant_id, AuditLog.action.in_(_SENTENCES))
            .order_by(AuditLog.at.desc(), AuditLog.id)
            .limit(limit + 1)
            .offset(offset)
        )
    ).scalars().all()
    names: dict[uuid.UUID | None, str] = {
        user_id: full_name or email or "Name pending"
        for user_id, full_name, email in (
            await session.execute(
                select(User.id, User.full_name, User.email).where(
                    User.tenant_id == tenant_id
                )
            )
        ).all()
    }
    return StaffAuditPage(
        entries=[
            StaffAuditEntry(
                id=row.id,
                at=row.at,
                action=row.action,
                summary=summarise(row.action, row.metadata_json or {}, names),
                actor_name=(
                    "Vivekium"
                    if row.action == _PROVIDER_TRANSFER
                    else names.get(row.actor_user_id, "Someone outside the team")
                ),
                target_name=names.get(_as_uuid(row.target_id)),
            )
            for row in rows[:limit]
        ],
        has_more=len(rows) > limit,
    )

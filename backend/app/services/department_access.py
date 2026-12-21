"""The department boundary: the ONE place it is decided (spec 2.11, 14).

A Functional Head belongs to exactly one department and may see only that
department's jobs, the candidates attached to those jobs, and the reports
from them. Frontend hiding is not a boundary (spec 14.3). This module answers
which department; `services/job_access` applies it, with the job assignment, to
every read and list of a job, an application, a candidate or a report, and
`rbac.decide` to every `authorize` call through `Principal.department_id`.

WHAT DECIDES THE SCOPE IS THE STORED DEPARTMENT, NEVER THE TOKEN
----------------------------------------------------------------
`department_scope` reads `users.department_id` from the database on every
request (cached on the session for the length of the request only). A token
is minted at sign-in and outlives any change a Super Admin makes; a
department moved, or a Recruiter re-seated as a Functional Head, must bind
on the next request, not at the next sign-in. The database CHECK
`ck_users_department_iff_functional_head` makes "has a department" and "is a
Functional Head" the same fact, so the rule is data rather than a role
branch.

It FAILS CLOSED in the one case the data cannot answer: a principal whose
token says functional_head and whose row cannot be read (deleted, or a
different tenant) is scoped to a department that matches nothing, rather
than to everything.

CROSS-DEPARTMENT IS A 404
-------------------------
The tenant-safe convention every cross-tenant read follows (spec 14.3 allows
403 or a tenant-safe 404 "according to existing API conventions"): telling a
Functional Head that the Finance job exists is the leak a boundary exists to
prevent. A job with NO department is outside every department and so outside
every Functional Head's scope. Nobody else carries a department.
"""
from __future__ import annotations

import uuid
from typing import Any, Protocol

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.enums import Role
from app.services import role_hierarchy

__all__ = [
    "NO_DEPARTMENT",
    "department_scope",
    "in_scope",
    "settle",
]

#: The scope of a department-scoped principal whose department cannot be
#: read. It matches no row, so the principal sees nothing.
NO_DEPARTMENT = uuid.UUID(int=0)

_CACHE_KEY = "department_access.scope"


class _Principal(Protocol):
    # Read-only members, so a frozen dataclass (`rbac.Principal`) satisfies it.
    @property
    def user_id(self) -> Any: ...

    @property
    def tenant_id(self) -> Any: ...

    @property
    def role(self) -> Any: ...


def _role(value: Any) -> Role | None:
    try:
        return value if isinstance(value, Role) else Role(str(getattr(value, "value", value)))
    except ValueError:
        return None


async def department_scope(session: AsyncSession, user: _Principal) -> uuid.UUID | None:
    """The one department this principal is confined to, or None for
    unrestricted (within their tenant; RLS draws that line).

    Read from `users.department_id` under the caller's own session, once per
    request.
    """
    if user is None or getattr(user, "user_id", None) is None:
        return None
    cache = _cache(session)
    if str(user.user_id) in cache:
        return cache[str(user.user_id)]
    row = (
        await session.execute(
            text(
                "SELECT department_id FROM users "
                "WHERE id = CAST(:uid AS uuid) "
                "AND tenant_id IS NOT DISTINCT FROM CAST(:tid AS uuid)"
            ),
            {
                "uid": str(user.user_id),
                "tid": str(user.tenant_id) if user.tenant_id is not None else None,
            },
        )
    ).first()
    return settle(session, user, row[0] if row is not None else None)


def _cache(session: AsyncSession) -> dict[str, uuid.UUID | None]:
    # The per-request cache rides the session's `info` dict. A session double
    # without one simply reads every time; the answer is the same.
    info = getattr(session, "info", None)
    return info.setdefault(_CACHE_KEY, {}) if isinstance(info, dict) else {}


def settle(session: AsyncSession, user: _Principal, stored: Any) -> uuid.UUID | None:
    """The scope a stored `users.department_id` (None when it could not be read)
    gives this principal. An answer already given in this request stands."""
    cache = _cache(session)
    key = str(user.user_id)
    if key in cache:
        return cache[key]
    scope: uuid.UUID | None
    if stored is not None:
        scope = uuid.UUID(str(stored))
    elif _role(getattr(user, "role", None)) in role_hierarchy.DEPARTMENT_SCOPED_ROLES:
        # The token says the principal is department-scoped and no department
        # can be read for them: confine them to nothing, never to everything.
        scope = NO_DEPARTMENT
    else:
        scope = None
    cache[key] = scope
    return scope


def in_scope(scope: uuid.UUID | None, department_id: Any) -> bool:
    """Pure: may a principal with `scope` see a resource in `department_id`."""
    if scope is None:
        return True
    if department_id is None:
        return False
    return str(department_id) == str(scope)

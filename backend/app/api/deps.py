"""FastAPI auth/session dependencies.

- JWT is read from the `pr_access` httpOnly cookie or an `Authorization:
  Bearer` header (API_CONTRACT.md).
- `get_tenant_db` yields an AsyncSession wrapped in `tenant_scope` — the
  Postgres RLS policies are the real tenant boundary (claude.md rule 1).
- `require_capability(name)` is the ONLY permission gate in business logic —
  never `if role == ...` (claude.md rule 3). Backed by the RBAC engine.
- Super Admin requests go through `get_superadmin_db`, which uses the RLS
  bypass scope AND writes an audit_log row for the cross-tenant access
  (FR-11.3).
"""
import uuid
from contextlib import asynccontextmanager
from dataclasses import dataclass
from typing import AsyncIterator

import jwt as pyjwt
from fastapi import Depends, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.admin_host import wrong_host
from app.core.db import get_session_factory, superadmin_scope, tenant_scope
from app.core.security import (
    AUDIENCE_CANDIDATE,
    AUDIENCE_ORG,
    AUDIENCE_OWNER,
    ACCESS_COOKIE,
    REFRESH_COOKIE,
    SESSION_HINT_COOKIE,
    auth_cookie_name,
    decode_token,
)
from app.models.enums import Role
from app.services import auth_sessions, department_access, job_access, rbac
from app.services.audit import audit

# The refresh cookie is scoped to the auth router so it is never sent to (and
# can't leak from) ordinary API calls.
REFRESH_COOKIE_PATH = "/api/v1/auth"

# ── Session-presence hint ────────────────────────────────────────────────────
# `pr_session` carries NO token material. Its only job is to answer one
# question, for anything that can see cookies at path "/": "is there still a
# refresh token behind this browser?"
#
# It originally covered the gap after an access cookie's Max-Age expired, while
# the path-scoped refresh cookie was invisible to the Next.js route gate. Both
# access and hint are now browser-session cookies. The hint remains for clients
# already using it, and carries no authentication authority.
#
# The hint cookie lives for the browser session, is path "/", stays
# HttpOnly (Next middleware reads request cookies server-side, so it never needs
# JavaScript access), and its value is a constant. Knowing it grants nothing.
SESSION_HINT_VALUE = "1"

# ── Real user activity ───────────────────────────────────────────────────────
# The ONE signal that renews the thirty-minute idle deadline. The browser sends
# `X-User-Activity: 1` only within a few seconds of a real pointer, key or touch
# event (`frontend/lib/user-activity.ts`), so a request fired by a timer, a
# poll or a refresh that repairs a poll's 401 carries no header and renews
# nothing. See `services/auth_sessions` for why "every request renews" was the
# bug. The value is a constant, not a claim about identity: forging it only
# keeps the forger's OWN session alive, which a real click would also do.
ACTIVITY_HEADER = "X-User-Activity"
ACTIVITY_HEADER_VALUE = "1"


def is_user_activity(request) -> bool:
    """Whether this request says a person just interacted with the page."""
    return request.headers.get(ACTIVITY_HEADER) == ACTIVITY_HEADER_VALUE


# ── Cookie hardening (single source of truth) ────────────────────────────────
# V-51 (docs/architecture/sign-in-across-hosts.md). Every auth cookie is
# HttpOnly, host-only (never a Domain, so no sibling host such as the business
# site or the demo ever receives it) and Secure whenever the site is https. The
# access cookie and the hint are SameSite=Lax, so a link in an email that opens
# the product arrives signed in; the refresh cookie stays SameSite=Strict, since
# nothing from outside ever needs it. Over https the names carry the `__Host-`
# and `__Secure-` prefixes (`app.core.security.auth_cookie_name`). A cookie's
# presence grants nothing: the JWT and its server-side session are verified.
_SAMESITE = {ACCESS_COOKIE: "lax", SESSION_HINT_COOKIE: "lax", REFRESH_COOKIE: "strict"}
_PATH = {ACCESS_COOKIE: "/", SESSION_HINT_COOKIE: "/", REFRESH_COOKIE: REFRESH_COOKIE_PATH}


def _cookie_kwargs(base: str) -> dict:
    """Attributes of one auth cookie, shared by its writer and its deletion."""
    from app.core.config import get_settings  # local: avoid import cycle at module load

    return {
        "key": auth_cookie_name(base),
        "path": _PATH[base],
        "httponly": True,
        # `Secure` follows the ORIGIN, not the environment name. See
        # `Settings.serves_over_https`.
        "secure": get_settings().serves_over_https,
        "samesite": _SAMESITE[base],
    }


def set_access_cookie(response, access: str) -> None:
    response.set_cookie(value=access, **_cookie_kwargs(ACCESS_COOKIE))


def set_auth_cookies(response, access: str, refresh: str) -> None:
    """Set three browser-session cookies on login and refresh."""
    set_access_cookie(response, access)
    response.set_cookie(value=refresh, **_cookie_kwargs(REFRESH_COOKIE))
    response.set_cookie(value=SESSION_HINT_VALUE, **_cookie_kwargs(SESSION_HINT_COOKIE))


def clear_auth_cookies(response) -> None:
    # A deletion must repeat the original name and path; SameSite and Secure are
    # carried so the deletion is not itself dropped by a policy the cookie met.
    for base in (ACCESS_COOKIE, REFRESH_COOKIE, SESSION_HINT_COOKIE):
        response.delete_cookie(**_cookie_kwargs(base))


def read_auth_cookie(request, base: str) -> str | None:
    """The value of one auth cookie under this deployment's name."""
    return request.cookies.get(auth_cookie_name(base))


@dataclass(frozen=True)
class CurrentUser:
    user_id: uuid.UUID
    tenant_id: uuid.UUID | None
    role: Role
    # The audience the presented token carried — the portal it was minted for.
    # The DB-session dependencies gate on this so a token minted for one portal
    # can't be replayed against another (owner vs org vs candidate).
    audience: str | None = None
    #: The server session record behind the token (`services/auth_sessions`).
    session_id: str | None = None


def _extract_token(request: Request) -> str | None:
    token = read_auth_cookie(request, ACCESS_COOKIE)
    if token:
        return token
    auth = request.headers.get("Authorization", "")
    if auth.startswith("Bearer "):
        return auth[len("Bearer "):]
    return None


def _unauthorized(detail: str = "Not authenticated") -> HTTPException:
    return HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=detail)


def _payload_to_user(payload: dict) -> CurrentUser:
    tenant = payload.get("tenant_id")
    return CurrentUser(
        user_id=uuid.UUID(payload["sub"]),
        tenant_id=uuid.UUID(tenant) if tenant else None,
        role=Role(payload["role"]),
        audience=payload.get("aud"),
        session_id=payload.get("sid"),
    )


def _decode_or_401(token: str, audience: str | list[str]) -> dict:
    """Decode against one audience, or a list (PyJWT accepts any match)."""
    try:
        payload = decode_token(token, audience=audience)
    except pyjwt.PyJWTError as exc:
        raise _unauthorized(str(exc)) from exc
    if payload.get("type") != "access":
        raise _unauthorized("not an access token")
    return payload


async def _authenticated_user(
    request: Request, token: str, audience: str | list[str]
) -> CurrentUser:
    payload = _decode_or_401(token, audience)
    if wrong_host(request.headers, payload["aud"]):
        raise _unauthorized("Session not valid on this host")
    user = _payload_to_user(payload)
    sid = payload.get("sid")
    if sid:
        if not await auth_sessions.validate(
            sid, user.user_id, touch=is_user_activity(request)
        ):
            raise _unauthorized("Session expired or revoked")
    elif read_auth_cookie(request, ACCESS_COOKIE) == token:
        # Existing cookie JWTs without a server record cannot be revoked.
        # Explicit Authorization bearer tokens remain for service clients.
        raise _unauthorized("Session expired or revoked")
    return user


# The two "internal" (staff-facing) audiences. get_current_user authenticates
# either; the DB-session dependencies below then gate the specific portal so an
# owner token can't act on org endpoints and vice versa.
_INTERNAL_AUDIENCES = [AUDIENCE_OWNER, AUDIENCE_ORG]


async def get_current_user(request: Request) -> CurrentUser:
    """Staff-facing authentication: accepts an owner (super_admin) OR an org
    token. This only proves the token is a valid internal access token — it does
    NOT decide the portal. Portal separation is enforced downstream:
    `get_superadmin_db` requires the OWNER audience, `get_tenant_db` requires the
    ORG audience. Candidate tokens are rejected here (different audience)."""
    token = _extract_token(request)
    if not token:
        raise _unauthorized()
    return await _authenticated_user(request, token, _INTERNAL_AUDIENCES)


async def get_current_candidate(request: Request) -> CurrentUser:
    """Candidate-portal audience — distinct JWT session scope (ESD §13)."""
    token = _extract_token(request)
    if not token:
        raise _unauthorized()
    user = await _authenticated_user(request, token, AUDIENCE_CANDIDATE)
    if user.role != Role.candidate:
        raise _unauthorized("candidate session required")
    return user


async def get_optional_candidate(request: Request) -> CurrentUser | None:
    """The candidate session if there is one, otherwise None -- never a 401.

    Exactly one kind of endpoint needs this: a tokenized link that has to
    answer "is this person signed in, and are they the RIGHT person?" in a
    single call. Requiring auth would make the unauthenticated case a 401 the
    page cannot distinguish from an expired link; making it public would leave
    the wrong-account check with nothing to compare against.

    A malformed or expired cookie is treated as absent rather than as an error,
    for the same reason: the page's job is to send them to sign in, and a
    stale cookie is the most ordinary way to arrive here.
    """
    token = _extract_token(request)
    if not token:
        return None
    try:
        user = await _authenticated_user(request, token, AUDIENCE_CANDIDATE)
    except HTTPException as exc:
        if exc.status_code == 401:
            return None
        raise
    if user.role != Role.candidate:
        return None
    return user


async def get_current_any(request: Request) -> CurrentUser:
    """Any portal — used only by /auth/me and /auth/logout."""
    token = _extract_token(request)
    if not token:
        raise _unauthorized()
    try:
        return await _authenticated_user(
            request, token, [AUDIENCE_OWNER, AUDIENCE_ORG, AUDIENCE_CANDIDATE]
        )
    except HTTPException as exc:
        if exc.status_code == 401:
            raise _unauthorized("invalid session") from exc
        raise


# ── DB sessions ──────────────────────────────────────────────────────────────

async def get_tenant_db(
    user: CurrentUser = Depends(get_current_user),
) -> AsyncIterator[AsyncSession]:
    """Tenant-scoped session: RLS var set for the whole request transaction.
    Commits on success, rolls back on exception.

    Org portal only: an owner (or any non-org) token is rejected here so a
    cross-portal token can't reach tenant data (returns 403, never 500)."""
    _require_tenant_user(user)
    async with get_session_factory()() as session:
        async with session.begin():
            async with tenant_scope(session, user.tenant_id):
                yield session


def _sibling(session: AsyncSession) -> AsyncSession:
    """A new session on the engine `session` uses (the request's own)."""
    return AsyncSession(bind=session.bind, expire_on_commit=False)


@asynccontextmanager
async def tenant_transaction(user: CurrentUser, after: AsyncSession) -> AsyncIterator[AsyncSession]:
    """A new tenant-scoped transaction, as `get_tenant_db` opens one, on the
    request session's engine. A route that commits its request session before
    a model call (REL-D12) writes what follows in one of these: the request
    session takes no command after that commit."""
    _require_tenant_user(user)
    async with _sibling(after) as session:
        async with session.begin():
            async with tenant_scope(session, user.tenant_id):
                yield session


def _require_tenant_user(user: CurrentUser) -> None:
    if user.audience != AUDIENCE_ORG:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Org-portal session required",
        )
    if user.tenant_id is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This endpoint requires a tenant-scoped account",
        )


async def get_superadmin_db(
    request: Request, user: CurrentUser = Depends(get_current_user)
) -> AsyncIterator[AsyncSession]:
    """Dedicated Super Admin path: RLS bypass scope + an audit_log row for
    every cross-tenant access (FR-11.3 / ESD §3). This is auth plumbing, not
    business logic — the role check here is the audience gate, not an RBAC
    shortcut.

    Owner portal only: requires BOTH the owner audience (so an org/candidate
    token can never reach the RLS-bypass scope) AND the super_admin role."""
    if user.audience != AUDIENCE_OWNER or user.role != Role.super_admin:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,
                            detail="Super Admin only")
    async with get_session_factory()() as session:
        async with session.begin():
            async with superadmin_scope(session):
                await audit(
                    session,
                    tenant_id=None,
                    actor_user_id=user.user_id,
                    action="superadmin_access",
                    target_type="endpoint",
                    target_id=None,
                    metadata={"method": request.method, "path": request.url.path,
                              "query": str(request.url.query or "")},
                )
                yield session


async def get_public_db() -> AsyncIterator[AsyncSession]:
    """Session for PUBLIC tokenized endpoints (employer verification form,
    candidate outreach link, inbound-email webhook).

    # ASSUMPTION: these endpoints cannot set an RLS tenant var before the
    # token's row is found (the tenant is unknown until then) — the signed,
    # single-use token itself is the authorization. They therefore use the
    # bypass scope; every handler MUST filter by the exact token and never
    # expose data beyond that one row's scope.
    """
    async with get_session_factory()() as session:
        async with session.begin():
            async with superadmin_scope(session):
                yield session


async def get_candidate_db(
    user: CurrentUser = Depends(get_current_candidate),
) -> AsyncIterator[AsyncSession]:
    """Candidate-portal session. Candidates have no tenant (they span tenants
    via the Databank), so RLS-by-tenant cannot apply; handlers MUST filter by
    the authenticated candidate's identity."""
    async with get_session_factory()() as session:
        async with session.begin():
            async with superadmin_scope(session):
                yield session


@asynccontextmanager
async def candidate_transaction(after: AsyncSession) -> AsyncIterator[AsyncSession]:
    """A new candidate-portal transaction, as `get_candidate_db` opens one, on
    the request session's engine, for the work a route does after committing
    its request session (REL-D12)."""
    async with _sibling(after) as session:
        async with session.begin():
            async with superadmin_scope(session):
                yield session


# ── Capability gate (RBAC) ───────────────────────────────────────────────────

def require_capability(capability: str, *alternatives: str):
    """Dependency factory: 403 unless the caller holds the capability, or one of
    the `alternatives` for a route two permissions open. Such a route decides in
    its body which of them applies.

    Where the route's path names a job, an application, a candidate, a profile,
    a conversation, a verification or a recording, it is held ON THAT JOB, and a
    job outside the caller's reach is a 404 (`services/job_access`).

    Resolved on EVERY privileged request, not cached from login: an HR Head who
    revokes someone's access expects it to take effect now, not whenever that
    person's session happens to expire.
    """

    async def dependency(
        request: Request,
        user: CurrentUser = Depends(get_current_user),
        session: AsyncSession = Depends(get_tenant_db, scope="function"),
    ) -> CurrentUser:
        for other in alternatives:
            try:
                await job_access.require_route(session, user, other, request.path_params)
                return user
            except HTTPException as refused:
                if refused.status_code != status.HTTP_403_FORBIDDEN:
                    raise
        await job_access.require_route(session, user, capability, request.path_params)
        return user

    return dependency



def require_platform_capability(capability: str):
    """`require_capability` for a Provider route: the caller has no tenant, so
    the grant is read from the GLOBAL permission rows, on the same audited
    session the route uses."""

    async def dependency(
        user: CurrentUser = Depends(get_current_user),
        session: AsyncSession = Depends(get_superadmin_db, scope="function"),
    ) -> CurrentUser:
        if not await rbac.has_capability(session, None, user.role, capability, user.user_id):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Missing capability: {capability}",
            )
        return user

    return dependency


#: The refusal a department-scoped principal (a Functional Head) reads on a
#: surface that is the whole company's and cannot be narrowed to one
#: department. One sentence, served verbatim by every such route.
ORGANISATION_WIDE_DETAIL = (
    "This view covers the whole company, so it is not available to an account "
    "limited to one department."
)


def require_organisation_wide(capability: str):
    """`require_capability`, and a refusal for a department-scoped principal.

    Some surfaces are company-wide by nature (the intelligence dashboards'
    aggregates, the team list, the compliance documents, the corporate
    senders): there is no department-shaped subset of them to show a
    Functional Head, so a grant of one (by a per-user overlay, since the
    template grants none) must not become a window onto every department
    (spec 2.11, 27.2). The scope is read by `department_access`, the one
    place it is decided.
    """
    capability_gate = require_capability(capability)

    async def dependency(
        user: CurrentUser = Depends(capability_gate),
        session: AsyncSession = Depends(get_tenant_db, scope="function"),
    ) -> CurrentUser:
        if await department_access.department_scope(session, user) is not None:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=ORGANISATION_WIDE_DETAIL,
            )
        return user

    return dependency

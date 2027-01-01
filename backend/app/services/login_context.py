"""Which workspace a proven identity may enter, and the chooser that picks one.

WHAT THIS IS
------------
Firebase proves WHO somebody is (claude.md rule 2); this module answers WHERE
they may go. One identifier (an email) can belong to
several `users` rows across roles and tenants: three portals, one login. So a
proven identity resolves to either exactly one eligible user (sign them in) or
several (show a workspace chooser, carrying a short-lived single-use
`context_token`, finalised by `POST /auth/select-context`).

WHERE IT CAME FROM
------------------
Extracted on 2026-09-24 from `services/otp.py`, which mixed this LIVE logic
with the retired login-OTP flow (challenges, codes, SMS fan-out) that no route
had reached since Firebase took over identity on 2026-07-24. The functions were
moved as they were and then changed in exactly two ways, both deliberate:

* THE DUAL-OTP PENDING GATE IS GONE from `select_context`. It asked whether a
  `client` user had verified BOTH an email and a phone (FR-1.2, superseded by
  Firebase identity) and, if not, answered a pending-channel list with no cookies.
  No screen has ever handled that list, so a multi-workspace client
  with an unverified phone was stranded at the chooser. A selection now
  activates an invited user exactly as `api/auth._finalize_single` does.
* THE SINGLE-USE FLAG FAILS CLOSED. It lived in a limiter that silently fell
  back to per-process memory on any Redis error, which made a context token
  replayable across API tasks during a Redis blip without anybody knowing. It
  is now one atomic set-if-absent on the short-lived store (`core/kv.py`), and
  a store that cannot answer raises `ContextStoreUnavailable` (the route
  answers 503), the posture `services/auth_sessions` takes for the session
  record.
"""
from __future__ import annotations

import secrets
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Sequence

import jwt as pyjwt
from fastapi import HTTPException
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import kv
from app.core.config import get_settings
from app.core.security import ALGORITHM
from app.models.enums import Role, UserStatus
from app.models.tenant import Tenant
from app.models.user import User
from app.services import auth_sessions, candidate_identity, firebase_auth, staff_invites

#: A context token is a short-lived proof that an identity was verified, listing
#: the workspaces it may be exchanged for. Five minutes: long enough to read a
#: chooser, short enough that a leaked token is worth little.
CONTEXT_TOKEN_TTL_MINUTES = 5
AUDIENCE_CONTEXT = "pickready:context"

#: Portal identifiers returned in the context list (contract rev 2).
PORTAL_OWNER = "owner"
PORTAL_ORG = "org"
PORTAL_CANDIDATE = "candidate"


# ── Typed errors ─────────────────────────────────────────────────────────────


class LoginContextError(Exception):
    """Base for workspace-resolution failures."""


class UserNotFound(LoginContextError):
    """No eligible account for this identity or selection."""


class ContextTokenInvalid(LoginContextError):
    """Malformed, expired, or wrong-type context token."""


class ContextTokenConsumed(LoginContextError):
    """Context token already exchanged for a session (single-use)."""


class ContextUserMismatch(LoginContextError):
    """The selected user_id is not one of the token's login contexts."""


class ContextStoreUnavailable(LoginContextError):
    """The single-use ledger could not answer, so the token is NOT exchanged.

    Failing open here would make a context token replayable, so the route
    answers 503 and the person tries again when the store is back.
    """


# ── Pure resolution core (DB-free, unit-testable) ────────────────────────────


def portal_for_role(role: Role | str) -> str:
    """Which portal a login context lands in: owner = super_admin role,
    candidate = candidate role, everything else is the shared org portal."""
    role = Role(role)
    if role == Role.super_admin:
        return PORTAL_OWNER
    if role == Role.candidate:
        return PORTAL_CANDIDATE
    return PORTAL_ORG


def eligible_login_users(users: Sequence[User], *, owner_email: str) -> list[User]:
    """Pure filter for login eligibility:
    - disabled users never log in;
    - a public demo row never logs in through Firebase or select-context;
    - a super_admin row whose email is not the platform owner's is treated as
      nonexistent (owner invariant, defense in depth; the migration deletes
      such rows).
    Invited users ARE eligible: a first proven sign-in is how they activate."""
    out: list[User] = []
    for u in users:
        if u.status == UserStatus.disabled:
            continue
        if u.public_demo:
            continue
        owner = (owner_email or "").strip().lower()
        if u.role == Role.super_admin and (not owner or (u.email or "").strip().lower() != owner):
            continue
        out.append(u)
    return out


@dataclass
class LoginResolution:
    """Exactly one user -> issue a session; several -> a workspace chooser."""

    user: User | None = None
    contexts: list[User] = field(default_factory=list)

    @property
    def is_multi(self) -> bool:
        return len(self.contexts) > 1


def resolve_login(users: Sequence[User], *, owner_email: str) -> LoginResolution:
    """Pure mapper: matched users -> single-session vs multi-context shape.
    Raises UserNotFound when nobody eligible remains."""
    eligible = eligible_login_users(users, owner_email=owner_email)
    if not eligible:
        raise UserNotFound("no account for this identifier")
    if len(eligible) == 1:
        return LoginResolution(user=eligible[0])
    return LoginResolution(contexts=eligible)


# ── Context tokens (signed, single-use) ──────────────────────────────────────


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def make_context_token(
    identifier: str,
    user_ids: Sequence[uuid.UUID | str],
    *,
    now: datetime | None = None,
    source_user_id: uuid.UUID | str | None = None,
    source_sid: str | None = None,
    proof: dict | None = None,
) -> str:
    """Short-TTL JWT proving a verified identity for `identifier`, listing the
    user contexts it may be exchanged for. Single-use via the jti ledger."""
    settings = get_settings()
    now = now or _utcnow()
    payload = {
        "type": "context",
        "aud": AUDIENCE_CONTEXT,
        "identifier": identifier,
        "user_ids": [str(u) for u in user_ids],
        "jti": secrets.token_urlsafe(16),
        "iat": now,
        "exp": now + timedelta(minutes=CONTEXT_TOKEN_TTL_MINUTES),
    }
    if source_user_id is not None:
        # Present only for an in-session workspace switch. It gives the audit
        # trail an unambiguous previous context without granting authority.
        payload["source_user_id"] = str(source_user_id)
    if source_sid is not None:
        # The session that offered the switch. The pick is refused once it
        # has ended, and its live record, not this token, supplies the proof.
        payload["source_sid"] = source_sid
    if proof is not None:
        # The identity behind the listed contexts, so the session the pick
        # opens can switch again on the same proof (`proof_of`).
        payload["proof"] = proof
    return pyjwt.encode(payload, settings.jwt_secret, algorithm=ALGORITHM)


def decode_context_token(token: str) -> dict:
    """Raises ContextTokenInvalid on any signature/expiry/shape problem."""
    try:
        payload = pyjwt.decode(
            token, get_settings().jwt_secret, algorithms=[ALGORITHM],
            audience=AUDIENCE_CONTEXT,
        )
    except pyjwt.PyJWTError as exc:
        raise ContextTokenInvalid("invalid or expired context token") from exc
    if payload.get("type") != "context" or not payload.get("jti"):
        raise ContextTokenInvalid("invalid or expired context token")
    return payload


def _consumed_key(jti: str) -> str:
    # Not a cache key and carries no tenant data. The spelling is kept from the
    # Redis ledger; flags set there are not carried over, and live five
    # minutes at most.
    return f"otp:ctx:{jti}"


async def _consume_once(jti: str) -> None:
    """Mark a context token used, atomically. Raises if it already was.

    One set-if-absent rather than a read followed by a write: two concurrent
    selections of one token cannot both see "unused". Fails CLOSED.
    """
    try:
        won = await kv.set_if_absent(
            _consumed_key(jti), "1", CONTEXT_TOKEN_TTL_MINUTES * 60
        )
    except kv.KvUnavailable as exc:
        raise ContextStoreUnavailable("the session store is unavailable") from exc
    if not won:
        raise ContextTokenConsumed("context token already used")


# ── DB-backed resolution ─────────────────────────────────────────────────────


@dataclass(frozen=True)
class LoginContext:
    """One selectable workspace in the chooser."""

    user_id: uuid.UUID
    role: Role
    tenant_id: uuid.UUID | None
    tenant_name: str | None
    portal: str


@dataclass(frozen=True)
class SelectionResult:
    """The user a context token was exchanged for. The route issues the
    session; this module never mints a cookie."""

    user: User
    #: The identity proof the new session is opened with.
    proof: dict | None = None


async def find_users(
    session: AsyncSession, *, uid: str | None, email: str | None
) -> list[User]:
    """Every user bound to this Firebase uid or carrying this email, across
    roles and tenants (unified login, contract rev 2). Ordering keeps the
    context list stable between requests.

    A MATCH IS NOT YET PROOF. `proven_users` decides which of these the
    identity may open; nothing may skip it.

    EMAIL, NEVER PHONE. A phone number is not an identity this product proves
    any more (phone sign-in was removed). Case-insensitive because the sign-in
    and the switcher must agree on which accounts share an address.
    """
    filters = []
    if uid:
        filters.append(User.firebase_uid == uid)
    if email:
        filters.append(func.lower(User.email) == email.strip().lower())
    if not filters:
        return []
    stmt = select(User).where(or_(*filters)).order_by(User.created_at, User.id)
    return list((await session.execute(stmt)).scalars().all())


def proven_users(
    users: Sequence[User], *, uid: str | None, email_verified: bool
) -> list[User]:
    """The matched rows this identity has PROVEN it may open.

    A row bound to the identity's own uid always. A row matched only by email
    only when Firebase verified the address, because control of the mailbox is
    then the proof the email match rests on. An unverified address proves
    nothing, so it opens nothing it is not already bound to (SEC-A01).
    """
    if email_verified:
        return list(users)
    return [u for u in users if uid and u.firebase_uid == uid]


def proof_of(identity) -> dict:
    """What a session remembers of the Firebase identity that opened it.

    The workspace switcher answers from THIS, never from the current row's
    email, which a person may be able to edit and which proves nothing about
    who signed in.
    """
    return {
        "uid": identity.uid,
        "email": (identity.email or "").strip().lower() or None,
        "email_verified": bool(identity.email_verified),
        "provider": identity.provider,
    }


async def record_proof(user: User, proof: dict | None, *, rebinds: bool) -> None:
    """Mark the account's address proven when this sign-in proves it
    (`candidate_identity.proves_address`).

    The first proof, and a proof by another Firebase identity than the one the
    account is bound to, ends every session opened earlier: nothing says who
    opened those. Call it before the new session is issued. The chooser binds
    no identity (`rebinds`): one person's identity is bound to one of their
    workspaces and opens the others by address.
    """
    if not candidate_identity.proves_address(user, proof):
        return
    first = user.email_verified_at is None
    if first or (rebinds and user.firebase_uid not in (None, (proof or {}).get("uid"))):
        await auth_sessions.revoke_all(user.id)
    if first:
        user.email_verified_at = datetime.now(timezone.utc)
        if user.firebase_uid != (proof or {}).get("uid"):
            # An identity that never proved the address stops opening it.
            user.firebase_uid = None


def proof_allows(
    proof: dict | None, user: User, *, current_user_id: uuid.UUID | str | None
) -> bool:
    """Whether the sign-in behind `proof` may open `user`'s account.

    The provider rule of a fresh sign-in holds for a switch too (a Google
    sign-in never opens a password-only company seat,
    `firebase_auth.providers_for_role`). A proof that names no provider
    proves nothing about it, so it opens only the account already open.
    """
    provider = (proof or {}).get("provider")
    if not provider:
        return current_user_id is not None and str(user.id) == str(current_user_id)
    return provider in firebase_auth.providers_for_role(user.role.value)


async def users_for_proof(session: AsyncSession, proof: dict) -> list[User]:
    """The rows a remembered identity may open: `find_users` then `proven_users`."""
    matches = await find_users(session, uid=proof.get("uid"), email=proof.get("email"))
    return proven_users(
        matches, uid=proof.get("uid"), email_verified=bool(proof.get("email_verified"))
    )


async def build_contexts(
    session: AsyncSession, users: Sequence[User]
) -> list[LoginContext]:
    tenant_ids = {u.tenant_id for u in users if u.tenant_id is not None}
    names: dict[uuid.UUID, str] = {}
    if tenant_ids:
        rows = (
            await session.execute(select(Tenant).where(Tenant.id.in_(tenant_ids)))
        ).scalars().all()
        names = {t.id: t.name for t in rows}
    return [
        LoginContext(
            user_id=u.id,
            role=u.role,
            tenant_id=u.tenant_id,
            tenant_name=names.get(u.tenant_id) if u.tenant_id else None,
            portal=portal_for_role(u.role),
        )
        for u in users
    ]


async def select_context(
    session: AsyncSession,
    *,
    context_token: str,
    user_id: uuid.UUID | str,
) -> SelectionResult:
    """Exchange a context token for ONE of the identifier's users. Single-use.

    Everything that could refuse the selection runs BEFORE the token is
    consumed, so a mismatched pick or an ineligible account does not burn a
    token the person could still use for a valid choice.

    Raises ContextTokenInvalid / ContextTokenConsumed / ContextUserMismatch /
    UserNotFound / ContextStoreUnavailable.
    """
    settings = get_settings()
    payload = decode_context_token(context_token)

    if str(user_id) not in payload.get("user_ids", []):
        raise ContextUserMismatch("user is not part of this login")

    user = await session.get(User, uuid.UUID(str(user_id)))
    if user is None or not eligible_login_users([user], owner_email=settings.owner_email):
        raise UserNotFound("account unavailable")

    # A SWITCH DIES WITH THE SESSION THAT OFFERED IT, and answers from that
    # session's live record. A chooser token (no source session) carries the
    # proof of the sign-in that minted it, and dies when the account's
    # sessions are revoked after it was issued.
    source_user_id = payload.get("source_user_id")
    try:
        record = (
            await auth_sessions.record(payload["source_sid"], source_user_id)
            if payload.get("source_sid") else None
        )
        revoked = await auth_sessions.revoked_after(user.id)
    except HTTPException as exc:
        # `auth_sessions` answers an unavailable store as a 503; anything
        # else it raised is not ours to translate.
        if exc.status_code != 503:
            raise
        raise ContextStoreUnavailable("the session store is unavailable") from exc
    if payload.get("source_sid"):
        if record is None:
            raise ContextTokenInvalid("the session that offered this switch has ended")
        proof = record.get("proof")
    else:
        proof = payload.get("proof")
    if not proof_allows(proof, user, current_user_id=source_user_id):
        raise UserNotFound("account unavailable")

    await _consume_once(payload["jti"])
    # After the token is spent: a revoked one is of no more use, and a second
    # use reads "already used" even when the first one ended earlier sessions.
    if revoked is not None and int(payload["iat"]) <= revoked:
        raise ContextTokenInvalid("invalid or expired context token")

    # Invited -> active on the first proven sign-in, exactly as
    # `api/auth._finalize_single` does for a single-workspace identity.
    if user.status == UserStatus.invited:
        user.status = UserStatus.active
    # Same session issuance, same acceptance (services/staff_invites).
    await staff_invites.accept_pending_invite(session, user.id)
    await record_proof(user, proof, rebinds=False)
    await session.flush()
    return SelectionResult(user=user, proof=proof)

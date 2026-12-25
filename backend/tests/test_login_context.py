"""The workspace chooser: who a proven identity may sign in as, and how once.

`services/login_context` was extracted from the retired code-login service on
2026-09-24. The pure resolution and context-token cases below are the ones
that used to live in the code-login tests and are ported unchanged, because
the behaviour is unchanged. Two behaviours DID change, and each is pinned here
in the direction that would catch the old code:

* A `client` whose phone was never verified used to be answered
  `pending_channels` and no session at the chooser, a state no screen handled.
  Mutation check: restore the pending gate and
  `test_a_client_with_no_verified_phone_is_signed_in_not_stranded` fails.
* The single-use flag used to fall back to per-process memory when Redis
  failed, which made a token replayable across API tasks. It is now on the
  short-lived store (`core/kv.py`). Mutation check: restore a memory fallback
  and `test_store_unavailable_refuses_rather_than_replaying` fails.
"""
from __future__ import annotations

import asyncio
import uuid
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.core import kv, security
from app.core.config import get_settings
from app.models.enums import Role, UserStatus
from app.models.tenant import Tenant
from app.models.user import User
from app.services import login_context
from app.services.login_context import (
    PORTAL_CANDIDATE,
    PORTAL_ORG,
    PORTAL_OWNER,
    ContextStoreUnavailable,
    ContextTokenConsumed,
    ContextTokenInvalid,
    ContextUserMismatch,
    UserNotFound,
    decode_context_token,
    eligible_login_users,
    make_context_token,
    portal_for_role,
    resolve_login,
)

OWNER_EMAIL = "owner@vivekium.test"


def make_user(
    role: Role = Role.recruiter,
    email: str = "user@example.com",
    status: UserStatus = UserStatus.active,
    tenant_id: uuid.UUID | None = None,
) -> User:
    u = User(role=role, email=email, status=status, tenant_id=tenant_id)
    u.id = uuid.uuid4()  # normally DB-assigned; needed for identity checks
    return u


# ── Pure resolution (ported) ─────────────────────────────────────────────────


def test_portal_mapping() -> None:
    assert portal_for_role(Role.super_admin) == PORTAL_OWNER
    assert portal_for_role(Role.candidate) == PORTAL_CANDIDATE
    for role in (Role.client, Role.hr_manager, Role.recruiter, Role.hiring_manager):
        assert portal_for_role(role) == PORTAL_ORG


def test_single_user_resolves_to_session_shape() -> None:
    user = make_user()
    resolution = resolve_login([user], owner_email=OWNER_EMAIL)
    assert resolution.user is user
    assert resolution.is_multi is False
    assert resolution.contexts == []


def test_multiple_users_resolve_to_contexts_shape() -> None:
    a = make_user(role=Role.recruiter, tenant_id=uuid.uuid4())
    b = make_user(role=Role.hr_manager, tenant_id=uuid.uuid4())
    resolution = resolve_login([a, b], owner_email=OWNER_EMAIL)
    assert resolution.user is None
    assert resolution.is_multi is True
    assert resolution.contexts == [a, b]


def test_disabled_users_are_filtered_out() -> None:
    active = make_user()
    disabled = make_user(status=UserStatus.disabled)
    assert resolve_login([active, disabled], owner_email=OWNER_EMAIL).user is active


def test_nobody_eligible_raises_user_not_found() -> None:
    with pytest.raises(UserNotFound):
        resolve_login([make_user(status=UserStatus.disabled)], owner_email=OWNER_EMAIL)
    with pytest.raises(UserNotFound):
        resolve_login([], owner_email=OWNER_EMAIL)


def test_invited_users_are_eligible() -> None:
    invited = make_user(status=UserStatus.invited)
    assert eligible_login_users([invited], owner_email=OWNER_EMAIL) == [invited]


def test_a_fake_owner_is_treated_as_nonexistent() -> None:
    impostor = make_user(role=Role.super_admin, email="evil@example.com")
    assert eligible_login_users([impostor], owner_email=OWNER_EMAIL) == []
    org = make_user(role=Role.client, tenant_id=uuid.uuid4())
    assert resolve_login([impostor, org], owner_email=OWNER_EMAIL).user is org


def test_the_real_owner_is_eligible_case_insensitively() -> None:
    owner = make_user(role=Role.super_admin, email="Owner@Vivekium.TEST")
    assert eligible_login_users([owner], owner_email=OWNER_EMAIL) == [owner]


# ── Context tokens (ported) ──────────────────────────────────────────────────


def test_context_token_roundtrip() -> None:
    ids = [uuid.uuid4(), uuid.uuid4()]
    payload = decode_context_token(make_context_token("who@example.com", ids))
    assert payload["type"] == "context"
    assert payload["identifier"] == "who@example.com"
    assert payload["user_ids"] == [str(i) for i in ids]
    assert payload["jti"]


def test_context_token_jti_is_unique_per_token() -> None:
    a = decode_context_token(make_context_token("x@y.com", [uuid.uuid4()]))
    b = decode_context_token(make_context_token("x@y.com", [uuid.uuid4()]))
    assert a["jti"] != b["jti"]


def test_an_expired_or_tampered_context_token_is_rejected() -> None:
    stale = datetime.now(timezone.utc) - timedelta(minutes=30)
    with pytest.raises(ContextTokenInvalid):
        decode_context_token(make_context_token("x@y.com", [uuid.uuid4()], now=stale))
    token = make_context_token("x@y.com", [uuid.uuid4()])
    with pytest.raises(ContextTokenInvalid):
        decode_context_token(token[:-4] + "AAAA")


def test_an_access_token_is_not_a_context_token() -> None:
    access = security.create_access_token(uuid.uuid4(), "client", uuid.uuid4())
    with pytest.raises(ContextTokenInvalid):
        decode_context_token(access)


def test_the_retired_dual_channel_gate_is_gone() -> None:
    assert not hasattr(login_context, "pending_channels_for")
    assert "pending_channels" not in login_context.SelectionResult.__dataclass_fields__


# ── select_context against the real tables ───────────────────────────────────


async def _db_or_skip():
    engine = create_async_engine(get_settings().database_url)
    try:
        async with engine.connect():
            pass
    except OSError:
        await engine.dispose()
        pytest.skip("no database reachable at DATABASE_URL")
    return engine


def _store_unavailable(monkeypatch) -> None:
    def unavailable():
        raise kv.KvUnavailable("TABLE_NAME is not set")

    monkeypatch.setattr(kv, "_table", unavailable)


@pytest.fixture
async def world(state_table):
    """Two workspaces for one email: an invited client with NO verified phone
    in tenant A, and a recruiter in tenant B. Removed afterwards."""
    engine = await _db_or_skip()
    factory = async_sessionmaker(engine, expire_on_commit=False)
    email = f"chooser-{uuid.uuid4().hex}@vivekium.test"
    ta, tb = uuid.uuid4(), uuid.uuid4()
    async with factory() as session:
        session.add(Tenant(id=ta, name="Chooser-A", domain=f"{ta}.chooser.test"))
        session.add(Tenant(id=tb, name="Chooser-B", domain=f"{tb}.chooser.test"))
        client = User(
            role=Role.client, email=email, tenant_id=ta,
            status=UserStatus.invited, phone_verified_at=None,
        )
        recruiter = User(
            role=Role.recruiter, email=email, tenant_id=tb, status=UserStatus.active
        )
        session.add_all([client, recruiter])
        await session.commit()
    token = make_context_token(
        email, [client.id, recruiter.id],
        proof={"uid": f"fb-{uuid.uuid4().hex}", "email": email, "email_verified": True, "provider": "password"},
    )
    try:
        yield factory, client.id, recruiter.id, token
    finally:
        async with factory() as session:
            for uid in (client.id, recruiter.id):
                await session.execute(User.__table__.delete().where(User.id == uid))
            for tid in (ta, tb):
                await session.execute(Tenant.__table__.delete().where(Tenant.id == tid))
            await session.commit()
        await engine.dispose()


async def test_a_client_with_no_verified_phone_is_signed_in_not_stranded(world) -> None:
    factory, client_id, _recruiter_id, token = world
    async with factory() as session:
        result = await login_context.select_context(
            session, context_token=token, user_id=client_id
        )
        await session.commit()
    assert result.user.id == client_id

    # Read back from a SECOND session: the activation was committed.
    async with factory() as session:
        stored = (
            await session.execute(select(User).where(User.id == client_id))
        ).scalar_one()
    assert stored.status == UserStatus.active
    assert stored.phone_verified_at is None, "selection proves nothing about a phone"


async def test_a_context_token_is_single_use_across_processes(world) -> None:
    """The flag lives in the store, so a second API task cannot replay the token.
    A fresh client between the two calls stands in for the second process."""
    factory, _client_id, recruiter_id, token = world
    async with factory() as session:
        await login_context.select_context(
            session, context_token=token, user_id=recruiter_id
        )
        await session.commit()

    kv._client.cache_clear()  # noqa: SLF001 - a different process's client
    async with factory() as session:
        with pytest.raises(ContextTokenConsumed):
            await login_context.select_context(
                session, context_token=token, user_id=recruiter_id
            )


async def test_a_mismatched_pick_does_not_burn_the_token(world) -> None:
    factory, _client_id, recruiter_id, token = world
    async with factory() as session:
        with pytest.raises(ContextUserMismatch):
            await login_context.select_context(
                session, context_token=token, user_id=uuid.uuid4()
            )
    async with factory() as session:
        result = await login_context.select_context(
            session, context_token=token, user_id=recruiter_id
        )
    assert result.user.id == recruiter_id


async def test_store_unavailable_refuses_rather_than_replaying(world, monkeypatch) -> None:
    factory, client_id, _recruiter_id, token = world
    _store_unavailable(monkeypatch)
    async with factory() as session:
        with pytest.raises(ContextStoreUnavailable):
            await login_context.select_context(
                session, context_token=token, user_id=client_id
            )
        await session.commit()
    async with factory() as session:
        stored = (
            await session.execute(select(User).where(User.id == client_id))
        ).scalar_one()
    assert stored.status == UserStatus.invited, "nothing is activated on a refusal"


async def test_the_route_answers_503_and_sets_no_cookie(world, monkeypatch) -> None:
    from fastapi import HTTPException, Request, Response

    from app.api.auth import select_context as select_context_route
    from app.schemas.auth import SelectContextIn

    factory, client_id, _recruiter_id, token = world
    _store_unavailable(monkeypatch)
    response = Response()
    async with factory() as session:
        with pytest.raises(HTTPException) as excinfo:
            await select_context_route(
                Request({"type": "http", "headers": []}),
                SelectContextIn(context_token=token, user_id=client_id),
                response, session,
            )
    assert excinfo.value.status_code == 503
    assert not [k for k, _v in response.raw_headers if k == b"set-cookie"]


async def test_a_store_error_mid_call_also_refuses(world, monkeypatch) -> None:
    from botocore.exceptions import EndpointConnectionError

    class _Broken:
        def get_item(self, **_kwargs):
            return {}  # reads answer: nothing revoked

        def put_item(self, **_kwargs):
            raise EndpointConnectionError(endpoint_url="http://store.invalid")

    factory, _client_id, recruiter_id, token = world
    monkeypatch.setattr(kv, "_client", lambda: _Broken())
    async with factory() as session:
        with pytest.raises(ContextStoreUnavailable):
            await login_context.select_context(
                session, context_token=token, user_id=recruiter_id
            )


async def test_concurrent_exchanges_of_one_token_have_exactly_one_winner(state_table) -> None:
    """Ten selections of one context token racing: one consumes it, nine are refused."""
    jti = f"race-{uuid.uuid4().hex}"
    results = await asyncio.gather(
        *(login_context._consume_once(jti) for _ in range(10)),  # noqa: SLF001
        return_exceptions=True,
    )
    assert results.count(None) == 1
    assert all(isinstance(r, ContextTokenConsumed) for r in results if r is not None)


def test_no_owner_configured_means_no_owner_row_can_sign_in() -> None:
    # A process with no OWNER_EMAIL (the webhooks function) boots, and owner
    # access fails closed: no super_admin row is eligible, not even one whose
    # email is blank.
    from types import SimpleNamespace

    from app.models.enums import Role, UserStatus
    from app.services.login_context import eligible_login_users

    def row(email: str) -> SimpleNamespace:
        return SimpleNamespace(role=Role.super_admin, email=email, status=UserStatus.active, public_demo=False)

    assert eligible_login_users([row(""), row("owner@vivekium.com")], owner_email="") == []
    assert eligible_login_users([row("owner@vivekium.com")], owner_email="owner@vivekium.com")

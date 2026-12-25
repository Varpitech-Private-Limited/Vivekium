"""Session lifecycle against the short-lived store (DynamoDB Local).

The store is shared across requests and tabs; route tests exercise real signed
JWTs and cookies. The clock is the process clock, moved by hand: the session
module and `core/kv` both read `time.time()`, so expiry on read follows it.
"""
import asyncio
import json
import time
import uuid
from types import SimpleNamespace

import pytest
from fastapi import HTTPException, Response
from starlette.requests import Request

from app.api import auth
from app.api.deps import ACCESS_COOKIE, REFRESH_COOKIE, _authenticated_user
from app.core import kv
from app.core.security import AUDIENCE_ORG
from app.core.security import decode_token
from app.models.enums import Role, UserStatus
from app.services import auth_sessions


def request_with_cookies(activity=False, **cookies):
    value = "; ".join(f"{key}={token}" for key, token in cookies.items())
    headers = [(b"cookie", value.encode())]
    if activity:
        headers.append((b"x-user-activity", b"1"))
    return Request({"type": "http", "headers": headers})


def cookie(response, name):
    for raw in response.headers.getlist("set-cookie"):
        if raw.startswith(name + "="):
            return raw.split(";", 1)[0].split("=", 1)[1]
    raise AssertionError(f"missing {name}")


@pytest.fixture
def store(monkeypatch, state_table):
    state = SimpleNamespace(now=1_800_000_000)
    monkeypatch.setattr(time, "time", lambda: state.now)
    return state



@pytest.fixture
def user():
    return SimpleNamespace(
        id=uuid.uuid4(), role=Role.recruiter, tenant_id=uuid.uuid4(),
        status=UserStatus.active,
    )


@pytest.mark.asyncio
async def test_idle_timeout_is_server_side_and_activity_slides_it(store, user):
    response = Response()
    await auth._issue_session(response, user, AUDIENCE_ORG)
    access = cookie(response, ACCESS_COOKIE)
    request = request_with_cookies(activity=True, **{ACCESS_COOKIE: access})
    assert (await _authenticated_user(request, access, AUDIENCE_ORG)).user_id == user.id
    sid = decode_token(access, AUDIENCE_ORG)["sid"]
    store.now += 29 * 60
    assert await auth_sessions.validate(sid, user.id, touch=True)
    store.now += 30 * 60 + 1
    assert not await auth_sessions.validate(sid, user.id, touch=True)


@pytest.mark.asyncio
async def test_two_tabs_refresh_one_browser_session_without_stranding_either(store, user):
    response = Response()
    await auth._issue_session(response, user, AUDIENCE_ORG)
    old_refresh = cookie(response, REFRESH_COOKIE)
    session = SimpleNamespace(get=lambda _model, _id: _async_user(user))
    first = Response()
    second = Response()
    request = request_with_cookies(activity=True, **{REFRESH_COOKIE: old_refresh})
    assert await auth.refresh(request, first, session) == {"refreshed": True}
    assert await auth.refresh(request, second, session) == {"refreshed": True}
    assert cookie(first, REFRESH_COOKIE) == cookie(second, REFRESH_COOKIE)
    store.now += auth_sessions.ROTATION_GRACE_SECONDS + 1
    denied = await auth.refresh(request, Response(), session)
    assert denied.status_code == 401


async def _async_user(user):
    return user


@pytest.mark.asyncio
async def test_logout_and_password_change_revoke_server_records(store, user):
    first = Response()
    second = Response()
    await auth._issue_session(first, user, AUDIENCE_ORG)
    await auth._issue_session(second, user, AUDIENCE_ORG)
    first_access = cookie(first, ACCESS_COOKIE)
    second_access = cookie(second, ACCESS_COOKIE)
    await auth.logout(request_with_cookies(**{ACCESS_COOKIE: first_access}), Response())
    with pytest.raises(Exception, match="Session expired or revoked"):
        await _authenticated_user(
            request_with_cookies(**{ACCESS_COOKIE: first_access}), first_access, AUDIENCE_ORG,
        )
    assert (await _authenticated_user(
        request_with_cookies(**{ACCESS_COOKIE: second_access}), second_access, AUDIENCE_ORG,
    )).user_id == user.id
    # A password change or reset revokes every session of the account
    # (`api/auth.password_change_complete` and `password_reset_complete` call
    # exactly this; tests/test_password_flows.py drives the routes). The
    # retired route that revoked on a fresh Firebase token is gone.
    await auth_sessions.revoke_all(user.id)
    with pytest.raises(Exception, match="Session expired or revoked"):
        await _authenticated_user(
            request_with_cookies(**{ACCESS_COOKIE: second_access}), second_access, AUDIENCE_ORG,
        )


async def _stored(user_id, sid):
    return json.loads(await kv.get(auth_sessions._pk(user_id), sk=sid))  # noqa: SLF001


@pytest.mark.asyncio
async def test_a_session_belongs_to_its_owner_only(store, user):
    sid = auth_sessions.new_id()
    await auth_sessions.create(sid, user.id, "jti-1")
    assert await auth_sessions.validate(sid, user.id, touch=False)
    assert not await auth_sessions.validate(sid, uuid.uuid4(), touch=True)
    assert await auth_sessions.rotate(
        sid, uuid.uuid4(), "jti-1", "jti-2", "token-2", old_token="token-1", touch=False
    ) is None


@pytest.mark.asyncio
async def test_concurrent_rotations_of_one_token_have_exactly_one_winner(store, user):
    """Ten tabs refresh with the same cookie at once. One rotation is written;
    every tab is handed that one winner's token, none is logged out."""
    sid = auth_sessions.new_id()
    await auth_sessions.create(sid, user.id, "jti-0")
    results = await asyncio.gather(*(
        auth_sessions.rotate(sid, user.id, "jti-0", f"jti-{n}", f"token-{n}", old_token="token-0", touch=False)
        for n in range(1, 11)
    ))
    assert len(set(results)) == 1 and results[0] is not None
    record = await _stored(user.id, sid)
    assert "token" not in record, "no refresh token is stored readable"
    assert results[0] not in json.dumps(record)
    assert record["jti"] == results[0].replace("token", "jti")
    assert record["previous_jti"] == "jti-0"


@pytest.mark.asyncio
async def test_a_replayed_refresh_token_is_refused_after_the_grace_window(store, user):
    sid = auth_sessions.new_id()
    await auth_sessions.create(sid, user.id, "jti-1")
    assert await auth_sessions.rotate(
        sid, user.id, "jti-1", "jti-2", "token-2", old_token="token-1", touch=False
    ) == "token-2"
    # Inside the grace window a racing tab gets the winner's token.
    assert await auth_sessions.rotate(
        sid, user.id, "jti-1", "jti-3", "token-3", old_token="token-1", touch=False
    ) == "token-2"
    # The winner's token is sealed under the previous token: naming the
    # previous jti without holding that token unseals nothing.
    assert await auth_sessions.rotate(
        sid, user.id, "jti-1", "jti-6", "token-6", old_token="forged", touch=False
    ) is None
    # A jti that was never current gets nothing, inside the window or out.
    assert await auth_sessions.rotate(
        sid, user.id, "jti-9", "jti-4", "token-4", old_token="token-9", touch=False
    ) is None
    store.now += auth_sessions.ROTATION_GRACE_SECONDS + 1
    assert await auth_sessions.rotate(
        sid, user.id, "jti-1", "jti-5", "token-5", old_token="token-1", touch=False
    ) is None
    assert (await _stored(user.id, sid))["jti"] == "jti-2", "a replay changes nothing"


@pytest.mark.asyncio
async def test_a_rotation_without_activity_keeps_the_deadline(store, user):
    sid = auth_sessions.new_id()
    await auth_sessions.create(sid, user.id, "jti-1")
    deadline = (await _stored(user.id, sid))["idle_until"]
    store.now += 60
    assert await auth_sessions.rotate(sid, user.id, "jti-1", "jti-2", "token-2", old_token="token-1", touch=False)
    assert (await _stored(user.id, sid))["idle_until"] == deadline
    store.now += 60
    assert await auth_sessions.rotate(sid, user.id, "jti-2", "jti-3", "token-3", old_token="token-2", touch=True)
    assert (await _stored(user.id, sid))["idle_until"] == store.now + auth_sessions.IDLE_SECONDS


@pytest.mark.asyncio
async def test_an_unavailable_store_answers_503_never_an_allow(monkeypatch):
    def unavailable():
        raise kv.KvUnavailable("TABLE_NAME is not set")

    monkeypatch.setattr(kv, "_table", unavailable)
    for call in (
        auth_sessions.validate("sid", uuid.uuid4(), touch=False),
        auth_sessions.rotate("sid", uuid.uuid4(), "a", "b", "c", old_token="z", touch=True),
        auth_sessions.create("sid", uuid.uuid4(), "a"),
        auth_sessions.revoke("sid", uuid.uuid4()),
        auth_sessions.revoke_all(uuid.uuid4()),
    ):
        with pytest.raises(HTTPException) as caught:
            await call
        assert caught.value.status_code == 503

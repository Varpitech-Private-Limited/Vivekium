"""The thirty-minute idle deadline moves for a person, never for a timer.

THE DEFECT
----------
`auth_sessions.validate` ran `EXPIRE` on every authenticated request, and
`rotate` did the same on every refresh. A tab left open on a polling page
therefore kept its session alive for ever: the poll renewed the deadline, and
when the fifteen-minute access token lapsed the poll's 401 was repaired by a
refresh that renewed it again. "Thirty minutes idle" meant "thirty minutes with
the tab closed".

THE RULE
--------
Only a request carrying `X-User-Activity: 1` renews, and the browser sends it
only within a few seconds of a real pointer, key or touch event. Everything
here runs against the REAL short-lived store (DynamoDB Local) through the
REAL HTTP stack with NO dependency overrides (`tests/candidate_session.py`),
and reads the deadline straight off the session item's `expires_at`, because
the question is what the server stored, not what a response said.

Mutation check: renewing unconditionally in `validate` fails
`test_a_request_without_the_activity_header_does_not_renew`; renewing on every
rotation in `rotate` fails `test_a_refresh_without_the_header_does_not_renew`.
"""
from __future__ import annotations

import json
import time

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.core import kv
from app.core.config import get_settings
from app.main import app
from app.services import auth_sessions
from tests.candidate_session import close_candidate_session, create_candidate_session

#: Low enough that a renewal to IDLE_SECONDS is unmistakable, high enough that
#: a slow request cannot run it out.
LOWERED_TTL = 120


@pytest.fixture
async def signed_in(state_table):
    engine = create_async_engine(get_settings().database_url, poolclass=NullPool)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    candidate = await create_candidate_session(factory)
    try:
        yield candidate
    finally:
        await close_candidate_session(factory, candidate)
        await engine.dispose()


async def _ttl(candidate) -> int:
    item = kv._client().get_item(  # noqa: SLF001 - read the stored expiry itself
        TableName=kv._table(),  # noqa: SLF001
        Key={
            "pk": {"S": auth_sessions._pk(candidate.user_id)},  # noqa: SLF001
            "sk": {"S": candidate.sid},
        },
        ConsistentRead=True,
    )["Item"]
    return int(item["expires_at"]["N"]) - int(time.time())


async def _lower(candidate) -> None:
    """Bring the deadline in to LOWERED_TTL, in the item and in the record."""
    pk = auth_sessions._pk(candidate.user_id)  # noqa: SLF001
    record = json.loads(await kv.get(pk, sk=candidate.sid))
    record["idle_until"] = int(time.time()) + LOWERED_TTL
    await kv.set(pk, json.dumps(record), LOWERED_TTL, sk=candidate.sid)


def _get_me(candidate, *, activity: bool) -> int:
    with TestClient(app, cookies=candidate.cookies()) as http:
        return http.get(
            "/api/v1/auth/me", headers=candidate.headers(activity=activity)
        ).status_code


def _refresh(candidate, *, activity: bool) -> int:
    with TestClient(app, cookies=candidate.cookies()) as http:
        return http.post(
            "/api/v1/auth/refresh", headers=candidate.headers(activity=activity)
        ).status_code


async def test_a_request_without_the_activity_header_does_not_renew(signed_in) -> None:
    await _lower(signed_in)
    assert _get_me(signed_in, activity=False) == 200
    assert await _ttl(signed_in) <= LOWERED_TTL


async def test_a_request_with_the_activity_header_renews(signed_in) -> None:
    await _lower(signed_in)
    assert _get_me(signed_in, activity=True) == 200
    assert await _ttl(signed_in) > LOWERED_TTL
    assert await _ttl(signed_in) <= auth_sessions.IDLE_SECONDS


async def test_a_refresh_without_the_header_does_not_renew(signed_in) -> None:
    """The poll's 401 is repaired by a refresh; the repair is not activity."""
    await _lower(signed_in)
    assert _refresh(signed_in, activity=False) == 200
    assert await _ttl(signed_in) <= LOWERED_TTL


async def test_a_refresh_with_the_header_renews(signed_in) -> None:
    await _lower(signed_in)
    assert _refresh(signed_in, activity=True) == 200
    assert await _ttl(signed_in) > LOWERED_TTL


async def test_an_expired_session_is_refused_whatever_the_header_says(signed_in) -> None:
    """The header renews a live session; it cannot resurrect a dead one."""
    await auth_sessions.revoke(signed_in.sid, signed_in.user_id)
    assert _get_me(signed_in, activity=True) == 401


async def test_validate_needs_an_explicit_decision() -> None:
    """No default for `touch`: a new caller must say whether it is activity."""
    with pytest.raises(TypeError):
        await auth_sessions.validate("sid", "user")  # type: ignore[call-arg]

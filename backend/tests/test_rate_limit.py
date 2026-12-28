"""Rate limiting: what it stops, and the two ways it must never fail.

The direction of each failure is the whole design, so both are asserted:

  * **Fails OPEN when the store is down.** A limiter that fails closed turns a
    store blip into a total outage of the candidate portal, for a mechanism
    whose only job is to slow down abuse. Nothing downstream is unsafe because
    a counter did not run: an over-limit request was authorized anyway.
  * **Never authorizes anything.** It is an abuse control. `require_capability`
    and the RLS boundary decide who may do what, and they do it whether or not
    this module works.

And the evasion the identifier has to resist: `X-Forwarded-For` is
caller-supplied, so the address is the one CloudFront observed
(`CloudFront-Viewer-Address`), and a limiter that read the forwarded header
would be one anyone can escape by sending it.

The counter tests run against DynamoDB Local (`state_table`), each in a bucket
of its own because the table outlives a test.
"""
from __future__ import annotations

import asyncio
import logging
import types
import uuid

import pytest
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient
from starlette.requests import Request

from app.core import kv
from app.core.security import AUDIENCE_CANDIDATE, AUDIENCE_ORG, create_access_token
from app.models.enums import Role
from app.services import rate_limit

store = pytest.mark.usefixtures("state_table")


def _bucket() -> str:
    return f"test-{uuid.uuid4()}"


@pytest.fixture
def store_down(monkeypatch):
    async def _refuse(*_args, **_kwargs):
        raise kv.KvUnavailable("update_item: ServiceUnavailable")

    monkeypatch.setattr(kv, "add", _refuse)


@pytest.fixture
def clock(monkeypatch):
    """One clock for the limiter and the store, so a window can be crossed
    without waiting for it."""
    now = types.SimpleNamespace(t=1_800_000_000)
    monkeypatch.setattr(rate_limit, "time", types.SimpleNamespace(time=lambda: now.t))
    monkeypatch.setattr(kv, "_now", lambda: now.t)
    return now


# ── The counter ─────────────────────────────────────────────────────────────

@store
async def test_requests_are_allowed_up_to_the_limit_and_refused_after() -> None:
    bucket = _bucket()
    for expected_remaining in (2, 1, 0):
        decision = await rate_limit.check(bucket, "ip:1.2.3.4", limit=3, window=60)
        assert decision.allowed
        assert decision.remaining == expected_remaining

    refused = await rate_limit.check(bucket, "ip:1.2.3.4", limit=3, window=60)
    assert not refused.allowed
    assert refused.remaining == 0
    # A caller told to back off needs to know for how long.
    assert refused.retry_after > 0


@store
async def test_the_window_is_aligned_to_the_clock_and_rolls_over(clock) -> None:
    """A busy caller must not be able to push the window forward forever, and
    a caller told to come back in N seconds must find the window reset then."""
    bucket = _bucket()
    clock.t = 1_800_000_000 - 1_800_000_000 % 60 + 50  # ten seconds before a boundary
    for _ in range(2):
        assert (await rate_limit.check(bucket, "ip:1.2.3.4", limit=2, window=60)).allowed
    refused = await rate_limit.check(bucket, "ip:1.2.3.4", limit=2, window=60)
    assert not refused.allowed
    assert refused.retry_after == 10

    clock.t += refused.retry_after
    fresh = await rate_limit.check(bucket, "ip:1.2.3.4", limit=2, window=60)
    assert fresh.allowed and fresh.remaining == 1


@store
async def test_buckets_and_callers_are_counted_separately() -> None:
    a, b = _bucket(), _bucket()
    await rate_limit.check(a, "ip:1", limit=1, window=60)
    # A different caller in the same bucket is unaffected.
    assert (await rate_limit.check(a, "ip:2", limit=1, window=60)).allowed
    # And the same caller in a different bucket.
    assert (await rate_limit.check(b, "ip:1", limit=1, window=60)).allowed
    # But the first pair is now over.
    assert not (await rate_limit.check(a, "ip:1", limit=1, window=60)).allowed


@store
async def test_concurrent_requests_never_exceed_the_limit() -> None:
    """The count is one atomic add, so a burst from many instances at once is
    admitted exactly `limit` times, never more. A read-then-write counter
    would let the racing requests all read the same total and all pass."""
    bucket = _bucket()
    decisions = await asyncio.gather(
        *(rate_limit.check(bucket, "ip:1.2.3.4", limit=10, window=3600) for _ in range(30))
    )
    assert sum(d.allowed for d in decisions) == 10
    assert sorted(d.remaining for d in decisions if d.allowed) == list(range(10))


# ── The failure direction ───────────────────────────────────────────────────

async def test_the_store_raising_allows_the_request_and_says_so(store_down, caplog) -> None:
    with caplog.at_level(logging.WARNING, logger="app.services.rate_limit"):
        for _ in range(10):
            decision = await rate_limit.check("bucket", "ip:1.2.3.4", limit=1, window=60)
            assert decision.allowed, "a broken store must never refuse a request"
    # No silent fallback: the degradation is recorded.
    assert any("rate_limit.store_unavailable" in r.getMessage() for r in caplog.records)


async def test_a_security_bucket_refuses_when_it_cannot_count(store_down) -> None:
    """Sign-in, codes and password routes fail CLOSED: without a counter they
    are open to guessing and to mail floods."""
    from fastapi import HTTPException

    with pytest.raises(rate_limit.LimiterUnavailable):
        await rate_limit.check("bucket", "ip:1.2.3.4", limit=1, window=60, fail_closed=True)
    guard = rate_limit.rate_limit("auth_exchange", limit=1, window=60, fail_closed=True)
    with pytest.raises(HTTPException) as refused:
        await guard(_request())
    assert refused.value.status_code == 503
    # A throughput bucket on the same broken store still lets the person in.
    await rate_limit.rate_limit("employer_page", limit=1, window=60)(_request())


def test_the_security_routes_are_the_fail_closed_ones() -> None:
    """Each route that mints a session, sends a code or sets a password
    declares its bucket fail-closed; a new one is a deliberate addition here."""
    import re

    from tests.removal_sweep import REPO

    declared = set()
    for path in (REPO / "backend" / "app" / "api").glob("*.py"):
        declared |= set(re.findall(
            r'rate_limit\("([a-z_]+)"[^)]*fail_closed=True', path.read_text(encoding="utf-8")
        ))
    assert declared == {
        "auth_exchange", "password_reset", "password_reset_verify",
        "password_reset_complete", "password_change", "password_change_verify",
        "password_change_complete", "invite_setup", "company_register",
        "company_register_resend", "company_register_verify",
        "company_register_activate", "bgv_dispatch",
        # The one-time code a candidate returns with after a lost connection
        # (build document section 5): it sends a code and opens a session.
        "assessment_resume_code", "assessment_resume_verify",
    }


# ── Who gets limited ────────────────────────────────────────────────────────

def _request(headers: dict[str, str] | None = None, client=("10.0.0.9", 1234)):
    scope = {
        "type": "http",
        "method": "GET",
        "path": "/",
        "headers": [
            (k.lower().encode(), v.encode()) for k, v in (headers or {}).items()
        ],
        "client": client,
        "query_string": b"",
    }
    return Request(scope)


def test_the_address_is_the_one_cloudfront_observed() -> None:
    """`CloudFront-Viewer-Address` is `ip:port`; the port goes, the address
    stays, and an IPv6 address keeps its own colons."""
    v4 = _request({"cloudfront-viewer-address": "203.0.113.7:46532"})
    assert rate_limit.client_identifier(v4) == "ip:203.0.113.7"

    v6 = _request({"cloudfront-viewer-address": "2001:db8::1:46532"})
    assert rate_limit.client_identifier(v6) == "ip:2001:db8::1"

    bracketed = _request({"cloudfront-viewer-address": "[2001:db8::7]:443"})
    assert rate_limit.client_identifier(bracketed) == "ip:2001:db8::7"


def test_x_forwarded_for_is_never_read() -> None:
    """Every entry a caller can write is ignored, first or last, so a rotating
    header cannot buy a fresh bucket."""
    behind_cloudfront = _request(
        {
            "x-forwarded-for": "evil-1, 198.51.100.1",
            "cloudfront-viewer-address": "203.0.113.7:46532",
        }
    )
    assert rate_limit.client_identifier(behind_cloudfront) == "ip:203.0.113.7"

    direct = _request({"x-forwarded-for": "198.51.100.1"})
    assert rate_limit.client_identifier(direct) == "ip:10.0.0.9"


@pytest.mark.parametrize("garbage", ["", "not-an-address:80", "203.0.113.7", ":443"])
def test_a_viewer_header_that_does_not_parse_falls_back_to_the_socket(garbage) -> None:
    request = _request({"cloudfront-viewer-address": garbage})
    assert rate_limit.client_identifier(request) == "ip:10.0.0.9"


def test_the_socket_address_is_used_when_there_is_no_viewer_header() -> None:
    assert rate_limit.client_identifier(_request()) == "ip:10.0.0.9"


# ── The authenticated subject ───────────────────────────────────────────────
#
# THESE TESTS REPLACE ONE THAT PASSED WHILE THE FEATURE WAS ENTIRELY DEAD.
# The previous version set `request.state.rate_limit_subject` by hand and
# asserted the branch that read it. Nothing in the application ever wrote that
# attribute, so every authenticated caller in production was limited by apparent
# address alone, and the test reported the opposite. A test that supplies the
# mechanism it is testing cannot fail when the mechanism is missing.
#
# So each of these builds a REAL signed token and puts it where a browser would,
# and the negative cases below are the ones that matter most: the subject is
# attacker-supplied unless the signature is checked, and an unverified `sub`
# would let anyone name a stranger's bucket and exhaust their allowance.


def _access_token(subject: str, audience: str = AUDIENCE_ORG) -> str:
    return create_access_token(subject, Role.recruiter.value, None, audience)


def test_an_authenticated_caller_is_limited_by_account_not_by_address() -> None:
    """Fairer and harder to escape: an office behind one NAT address is many
    people, and one account should not slip the limit by changing networks."""
    token = _access_token("user-123")
    request = _request(
        {"cloudfront-viewer-address": "203.0.113.7:1", "cookie": f"pr_access={token}"}
    )
    assert rate_limit.client_identifier(request) == "user:user-123"


def test_a_bearer_token_is_read_the_same_way_as_the_cookie() -> None:
    token = _access_token("user-456")
    request = _request({"authorization": f"Bearer {token}"})
    assert rate_limit.client_identifier(request) == "user:user-456"


def test_a_candidate_token_also_gets_its_own_bucket() -> None:
    """All three audiences are real sessions. A candidate limited by address
    would share a bucket with everyone else on their office network."""
    token = _access_token("cand-1", audience=AUDIENCE_CANDIDATE)
    request = _request({"cookie": f"pr_access={token}"})
    assert rate_limit.client_identifier(request) == "user:cand-1"


def test_a_tampered_token_falls_back_to_the_address() -> None:
    """THE ONE THAT MATTERS. If the signature were not checked, anyone could
    forge `sub` and either escape their own limit or burn somebody else's."""
    forged = _access_token("victim-user") + "tampered"
    request = _request(
        {"cloudfront-viewer-address": "203.0.113.7:1", "cookie": f"pr_access={forged}"}
    )
    assert rate_limit.client_identifier(request) == "ip:203.0.113.7"


def test_a_garbage_cookie_falls_back_to_the_address_and_does_not_raise() -> None:
    """This runs in front of unauthenticated endpoints too, so a malformed
    cookie must read as anonymous rather than 500 the sign-in path."""
    request = _request({"cookie": "pr_access=not-a-jwt-at-all"})
    assert rate_limit.client_identifier(request) == "ip:10.0.0.9"


def test_an_anonymous_caller_still_falls_back_to_the_address() -> None:
    assert rate_limit.client_identifier(_request()) == "ip:10.0.0.9"


# ── The dependency, end to end ──────────────────────────────────────────────

def _limited_app(bucket: str, limit: int) -> FastAPI:
    app = FastAPI()

    @app.get("/thing", dependencies=[Depends(rate_limit.rate_limit(bucket, limit=limit, window=60))])
    async def _thing() -> dict:
        return {"ok": True}

    return app


@store
def test_the_dependency_answers_429_with_a_real_cause_and_retry_after() -> None:
    client = TestClient(_limited_app(_bucket(), 2))
    assert client.get("/thing").status_code == 200
    assert client.get("/thing").status_code == 200

    refused = client.get("/thing")
    assert refused.status_code == 429
    # Not "Request failed (429)". Section 1: every error surfaces its cause.
    detail = refused.json()["detail"]
    assert "2 per 60 seconds" in detail
    assert "try again in" in detail
    assert refused.headers["Retry-After"].isdigit()
    assert refused.headers["X-RateLimit-Limit"] == "2"


def test_the_dependency_lets_everything_through_when_the_store_is_gone(store_down) -> None:
    client = TestClient(_limited_app("thing", 1))
    for _ in range(5):
        assert client.get("/thing").status_code == 200


# ── It is applied where it matters ──────────────────────────────────────────

def test_the_public_endpoints_that_do_real_work_are_limited() -> None:
    """A limiter nobody applied is a limiter that does nothing.

    Both of these are reachable with no session and do real work per call: one
    resolves an emailed token against the database, the other verifies a
    Firebase token over the network and mints a session.
    """
    # The ROUTERS, not `app.routes`: this FastAPI version keeps included
    # routers as lazy wrappers, so the app's route list is not flattened and a
    # scan of it silently finds nothing -- which would have made this test pass
    # by measuring an empty set.
    from app.api import assessment_conversation, auth

    def limited_paths(router) -> set[str]:
        found = set()
        for route in router.routes:
            for dependency in getattr(route, "dependencies", []):
                call = getattr(dependency, "dependency", None) or getattr(
                    dependency, "call", None
                )
                if "rate_limit" in getattr(call, "__qualname__", ""):
                    found.add(route.path)
        return found

    invitation = limited_paths(assessment_conversation.router)
    session = limited_paths(auth.router)
    assert any("invitations" in path for path in invitation), (
        f"the public invitation resolver is not rate limited: {invitation}"
    )
    assert any("firebase/session" in path for path in session), (
        f"the session exchange is not rate limited: {session}"
    )


def test_the_limiter_and_the_web_search_breaker_no_longer_reach_redis() -> None:
    """Rebuild task 3.4(c): both moved to the short-lived store, and a removal
    ships with its sweep."""
    import inspect

    from app.services import web_research

    for module in (rate_limit, web_research):
        assert "redis" not in inspect.getsource(module).lower(), module.__name__

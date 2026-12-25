"""Shared-counter rate limiting for the endpoints an anonymous caller can reach.

WHAT THIS PROTECTS AND WHAT IT DOES NOT
---------------------------------------
This is an ABUSE control, not an authorization control. Nothing here decides
who may do what; `require_capability` and the RLS boundary do that, and they do
it whether or not this module is working. What this stops is one caller
consuming a shared resource faster than the product can afford: the assessment
invitation resolver and the public apply page both do real database work for an
unauthenticated visitor, and answering an assessment turn costs a model call.

WHAT HAPPENS WHEN THE STORE IS DOWN: IT DEPENDS ON THE BUCKET
-------------------------------------------------------------
The counter lives in the short-lived store (`core/kv.py`, DynamoDB) since
rebuild task 3.4(c). When the store raises `KvUnavailable`:

* a THROUGHPUT bucket (the default, `fail_closed=False`) allows the request
  and logs `rate_limit.store_unavailable bucket=...` at warning. Failing
  closed there would turn a store blip into an outage of the candidate portal
  for a mechanism whose job is to slow abuse, and an over-limit request would
  have been authorized anyway.
* a SECURITY bucket (`fail_closed=True`) answers 503. These are the routes
  where the limit IS the protection: sign-in, security codes, password set and
  reset, invitation setup, company registration (each sends a code or mints a
  session). Without a counter they are open to guessing and to mail floods,
  and the sessions and codes they lead to need the same store anyway.

WHY A SHARED STORE AND NOT A PROCESS DICTIONARY
-----------------------------------------------
Many Lambda instances serve the API. A per-process counter divides the real
limit by the instance count and moves with scaling, so the limit a caller
experiences would depend on how busy the service is.

THE ALGORITHM IS A FIXED WINDOW, ON PURPOSE
-------------------------------------------
One atomic `kv.add` on a key that names the window (`now // window`). The
window is aligned to the clock, so `Retry-After` is computed here without a
second read and a busy caller cannot push its window forward. A sliding window
is more accurate at the boundary and buys nothing for "stop one address
hammering a public endpoint".
"""
from __future__ import annotations

import ipaddress
import logging
import time
from dataclasses import dataclass

from fastapi import HTTPException, Request, status
from jwt import PyJWTError

from app.core import kv
from app.core.security import (
    AUDIENCE_CANDIDATE,
    AUDIENCE_ORG,
    AUDIENCE_OWNER,
    ACCESS_COOKIE,
    auth_cookie_name,
    decode_token,
)

logger = logging.getLogger(__name__)

__all__ = ["Decision", "LimiterUnavailable", "check", "rate_limit", "client_address", "client_identifier"]


@dataclass(frozen=True)
class Decision:
    """The outcome, including the numbers a caller needs to back off politely."""

    allowed: bool
    limit: int
    remaining: int
    retry_after: int


# Every audience an access token can legitimately carry. PyJWT accepts a list
# and matches any one of them, which is the same call `deps._decode_or_401`
# makes for the two internal audiences.
_ALL_AUDIENCES = [AUDIENCE_OWNER, AUDIENCE_ORG, AUDIENCE_CANDIDATE]


def _verified_subject(request: Request) -> str | None:
    """The authenticated user id, or None for anyone this cannot prove.

    Never raises. This runs in front of every rate-limited endpoint including
    the unauthenticated ones, so a malformed cookie must read as "anonymous"
    rather than as a 500 on the sign-in path.
    """
    token = request.cookies.get(auth_cookie_name(ACCESS_COOKIE))
    if not token:
        auth = request.headers.get("Authorization", "")
        if auth.startswith("Bearer "):
            token = auth[len("Bearer ") :]
    if not token:
        return None
    try:
        payload = decode_token(token, audience=_ALL_AUDIENCES)
    except PyJWTError:
        return None
    # A refresh token presented here is not a session and must not share a
    # bucket with one.
    if payload.get("type") != "access":
        return None
    subject = payload.get("sub")
    return str(subject) if subject else None


def client_address(request: Request) -> str:
    """The viewer's address as CloudFront observed it.

    CloudFront sends `CloudFront-Viewer-Address` (`ip:port`, the port after the
    LAST colon, so an IPv6 address keeps its own colons) to the function URL,
    and the function URL is reachable only through CloudFront (origin access
    control, register I-49). `X-Forwarded-For` is not read: everything in it
    but CloudFront's own append is caller-supplied, and a limiter keyed on a
    caller-supplied value is one header away from unlimited. Without the header
    (the local stack, a test client) the socket address is used; a header that
    does not parse as an address is treated as absent.
    """
    viewer = request.headers.get("cloudfront-viewer-address", "")
    host = viewer.rpartition(":")[0].strip("[]")
    if host:
        try:
            return str(ipaddress.ip_address(host))
        except ValueError:
            logger.warning("rate_limit.viewer_address_unparsed")
    client = request.client
    return client.host if client else "unknown"


def client_identifier(request: Request) -> str:
    """Who is being limited.

    An authenticated caller is limited by USER, which is both fairer and more
    useful: an office behind one NAT address is many people, and a single
    account abusing an endpoint should not be able to escape by changing
    networks.

    Anonymous callers fall back to the client address CloudFront observed,
    because the socket address is a CloudFront edge server and would put every
    visitor in one bucket.

    THE ADDRESS IS THE ONE CLOUDFRONT SAW. See `client_address`.

    WHY THE SUBJECT IS DECODED HERE RATHER THAN READ OFF `request.state`.
    ---------------------------------------------------------------------
    This used to read `request.state.rate_limit_subject`, and NOTHING EVER SET
    IT, so the per-user branch was dead code and every authenticated caller was
    limited by apparent IP alone. That is the fairness hole the docstring above
    describes: one account could escape any limit by changing networks.

    Setting it from the auth dependency does not work, and the reason is
    ordering. `rate_limit` is attached as a ROUTE-LEVEL dependency
    (`dependencies=[Depends(rate_limit(...))]`), and FastAPI solves those
    BEFORE the endpoint signature's own dependencies, so `get_current_user` has
    not run yet when this is called. Anything written from there would arrive
    one dependency too late, on every request, silently.

    So the subject is resolved here, from the token, and it is VERIFIED. An
    unverified `sub` would be worse than no subject at all: the claim is
    attacker-controlled, so anyone could name somebody else's bucket and
    exhaust a stranger's allowance. A signature check is one HMAC and is
    cheaper than the store round trip that follows it.

    Any failure at all falls back to the address bucket. A request with no
    token, an expired token or a refresh token is exactly the anonymous case.
    """
    token_subject = _verified_subject(request)
    if token_subject:
        return f"user:{token_subject}"
    return f"ip:{client_address(request)}"


class LimiterUnavailable(Exception):
    """A fail-closed bucket could not be counted (the route answers 503)."""


async def check(
    bucket: str, identifier: str, *, limit: int, window: int, fail_closed: bool = False
) -> Decision:
    """Count one request against `bucket` for `identifier`.

    When the store cannot answer, allowed for a throughput bucket and
    `LimiterUnavailable` for a fail-closed one (see the module docstring).
    """
    now = int(time.time())
    retry_after = window - now % window  # seconds to the end of this window, 1..window
    try:
        count = await kv.add(
            f"ratelimit:{bucket}:{identifier}", 1, retry_after, sk=str(now // window)
        )
    except kv.KvUnavailable as exc:
        logger.warning(
            "rate_limit.store_unavailable bucket=%s fail_closed=%s err=%s",
            bucket, fail_closed, exc,
        )
        if fail_closed:
            raise LimiterUnavailable(bucket) from exc
        return Decision(True, limit, limit, 0)

    if count > limit:
        logger.warning(
            "rate_limit.exceeded bucket=%s identifier=%s count=%d limit=%d",
            bucket, identifier, count, limit,
        )
        return Decision(False, limit, 0, retry_after)
    return Decision(True, limit, limit - count, retry_after)


def rate_limit(bucket: str, *, limit: int, window: int, fail_closed: bool = False):
    """FastAPI dependency factory.

        @router.post("/things", dependencies=[Depends(rate_limit("things", limit=30, window=60))])

    `fail_closed=True` marks a security bucket: 503 when it cannot be counted.

    Answers 429 with a real cause and a `Retry-After` header, because
    "Request failed (429)" tells a caller nothing about when to come back.
    """

    async def _dependency(request: Request) -> None:
        try:
            decision = await check(
                bucket, client_identifier(request), limit=limit, window=window,
                fail_closed=fail_closed,
            )
        except LimiterUnavailable as exc:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="This is briefly unavailable. Please try again in a moment.",
                headers={"Retry-After": "5"},
            ) from exc
        if decision.allowed:
            return
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=(
                f"Too many requests. This endpoint allows {limit} per "
                f"{window} seconds; try again in {decision.retry_after} seconds."
            ),
            headers={
                "Retry-After": str(decision.retry_after),
                "X-RateLimit-Limit": str(decision.limit),
                "X-RateLimit-Remaining": "0",
            },
        )

    return _dependency

"""The health endpoints.

`/api/health` is the release smoke test: it names the image digest that answers
and touches no dependency, so a paused database stays asleep. `/api/health/wake`
queries the database, so the release also proves the new version can log in to
it. `probe_dependencies` (served by `main.py`) checks the database and Redis and
RAISES when either is down: a 200 carrying a degraded body would pass any check
that reads only the status code.

`probe_dependencies` serves `GET /health` and is the readiness probe of the local
Docker stack and the harness only. The Lambda deployment sets no `REDIS_URL`
(its short-lived state is DynamoDB, `core/kv.py`), so `/health` there can only
fail; the release and every monitor use `/api/health`. Redis is not a message
broker (Celery was removed on 2026-09-04); the probe opens a fresh connection
each time, because a pooled one can survive an outage.
"""
from __future__ import annotations

import asyncio
import os

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import get_settings
from app.services.rate_limit import rate_limit

router = APIRouter()

#: Bound on each dependency probe.
#:
#: MUST STAY BELOW A 10 SECOND HEALTH CHECK TIMEOUT. The two probes run
#: concurrently, so the endpoint's worst case is one of these plus overhead
#: rather than the sum. If the probe could outlast the load balancer's patience,
#: a slow dependency and an unreachable one would look identical from outside:
#: both would simply time out, and the response body naming which one failed
#: would never be read.
PROBE_TIMEOUT_SECONDS = 3.0


async def _probe_database() -> None:
    """Resolve a pooled session and execute against it.

    `SELECT 1` rather than a table read: this must prove connectivity and
    credentials without depending on a migration having run, because the
    migration function is separate, and a health check that failed before it
    completed would block the first release of an environment.
    """
    from app.core.db import get_session_factory

    async with get_session_factory()() as session:
        await session.execute(text("SELECT 1"))


async def _probe_redis() -> None:
    """PING Redis over a connection opened for this probe.

    Explicit socket timeouts on the client as well as the `wait_for` around it.
    The `wait_for` bounds the whole await; the socket timeouts bound the read
    itself, which matters because a TCP connection to a host that accepts and
    then never answers is the case that hangs without them, and it is the case
    this probe was added for.
    """
    import redis.asyncio as redis_asyncio

    client = redis_asyncio.from_url(
        get_settings().redis_url,
        socket_connect_timeout=PROBE_TIMEOUT_SECONDS,
        socket_timeout=PROBE_TIMEOUT_SECONDS,
    )
    try:
        await client.ping()
    finally:
        # Always closed. A probe that leaked a connection every 30 seconds would
        # exhaust the server's client limit in a day and take down the thing it
        # was checking on.
        await client.aclose()


async def probe_dependencies() -> dict:
    """Run every dependency probe and RAISE if any of them fails.

    Raising rather than returning a degraded body is the whole design: a 200
    carrying `{"database": "down"}` is a healthy response to anything that reads
    only the status code.

    The two probes run CONCURRENTLY, so the endpoint's worst case is one timeout
    rather than their sum, and `gather` re-raises the first exception.
    """
    await asyncio.gather(
        asyncio.wait_for(_probe_database(), timeout=PROBE_TIMEOUT_SECONDS),
        asyncio.wait_for(_probe_redis(), timeout=PROBE_TIMEOUT_SECONDS),
    )
    return {"status": "ok", "database": "ok", "cache": "ok"}


@router.get("/api/health")
async def release_health() -> dict:
    """The release smoke test: which image answers, with no dependency touched.

    The release invokes each new api version with this path, then fetches it
    through CloudFront, and refuses to move `live` unless the body names the
    digest it just built. IMAGE_DIGEST is set on the function by Terraform; the
    digest is an image identifier, not a score. It touches nothing, so a
    sleeping database stays asleep and the sign-in page can use it to wake the
    function.
    """
    return {"status": "ok", "image_digest": os.environ.get("IMAGE_DIGEST", "")}


#: Aurora resumes from a pause in about 15 seconds; the wake ping waits for it.
WAKE_TIMEOUT_SECONDS = 30.0


@router.get(
    "/api/health/wake",
    # Unauthenticated and it holds the database awake: a per-address bound
    # stops a poller keeping Aurora out of its pause (COST-D09).
    dependencies=[Depends(rate_limit("health_wake", limit=30, window=60))],
)
async def wake() -> dict:
    """Wake on intent (task 3.11): the sign-in and apply pages call this while
    the person types, so the function and the paused database are up before the
    form is sent. It answers 503 when the database does not answer in time."""
    from fastapi import HTTPException

    try:
        await asyncio.wait_for(_probe_database(), timeout=WAKE_TIMEOUT_SECONDS)
    except (TimeoutError, OSError, SQLAlchemyError) as exc:
        raise HTTPException(status_code=503, detail="database not ready") from exc
    return {"status": "ok"}

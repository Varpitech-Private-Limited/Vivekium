"""One redis-py client per event loop, and the warm-worker defect it fixed.

WHY THESE TESTS RUN `asyncio.run` THEMSELVES
--------------------------------------------
The defect only exists across TWO event loops: `workers/runtime._run` gives every
task body its own `asyncio.run`, so on a warm Lambda the second invocation used a
client built on the first invocation's loop. A pytest-asyncio test runs inside
one loop and structurally cannot see it, so every test here is synchronous and
opens its loops explicitly, exactly as the worker does.

Mutation check: give the cache a module-global client instead of its
`LoopBoundRedis` and `test_a_new_loop_gets_a_new_client` fails.

Everything else left Redis for `core/kv.py` in rebuild task 3.4.
"""
from __future__ import annotations

import asyncio
import logging

import pytest
from redis.exceptions import RedisError

from app.core import cache
from app.core.redis_loop import LoopBoundRedis


def _redis_reachable() -> bool:
    async def _ping() -> bool:
        probe = LoopBoundRedis(name="probe", socket_timeout=1, connect_timeout=1)
        client = probe.client()
        if client is None:
            return False
        try:
            return bool(await client.ping())
        except (RedisError, OSError):
            return False
        finally:
            await probe.aclose()

    return asyncio.run(_ping())


requires_redis = pytest.mark.skipif(
    not _redis_reachable(),
    reason="no Redis at REDIS_URL; the compose test stack provides one on 6381",
)


@pytest.fixture(autouse=True)
def _fresh_clients():
    for bound in (cache._CLIENT,):
        bound.reset_for_tests()
    yield
    for bound in (cache._CLIENT,):
        bound.reset_for_tests()


def test_a_new_loop_gets_a_new_client() -> None:
    bound = LoopBoundRedis(name="t", socket_timeout=1, connect_timeout=1)

    async def _get():
        return bound.client()

    first = asyncio.run(_get())
    second = asyncio.run(_get())
    assert first is not None and second is not None
    assert first is not second, "a client carried into a second loop fails every call"


def test_one_loop_reuses_its_client() -> None:
    bound = LoopBoundRedis(name="t", socket_timeout=1, connect_timeout=1)

    async def _twice():
        return bound.client(), bound.client()

    a, b = asyncio.run(_twice())
    assert a is b


def test_the_remaining_caller_uses_the_one_implementation() -> None:
    """Several copies of "a client for this loop" is how two of them were
    wrong. Since task 3.4 only the cache module still builds a Redis client."""
    assert isinstance(cache._CLIENT, LoopBoundRedis)


def test_a_build_failure_is_logged_and_latched_for_that_loop_only(
    monkeypatch, caplog
) -> None:
    import redis.asyncio as redis_asyncio

    bound = LoopBoundRedis(name="latched", socket_timeout=1, connect_timeout=1)
    real_from_url = redis_asyncio.from_url
    calls: list[int] = []

    def refuse(*_args, **_kwargs):
        calls.append(1)
        raise ConnectionError("refused")

    async def _twice():
        return bound.client(), bound.client()

    monkeypatch.setattr(redis_asyncio, "from_url", refuse)
    with caplog.at_level(logging.WARNING, logger="app.core.redis_loop"):
        first, again = asyncio.run(_twice())
    assert first is None and again is None
    assert len(calls) == 1, "one failed build per loop, not one per call"
    assert any("redis_loop.unavailable" in r.getMessage() for r in caplog.records)

    monkeypatch.setattr(redis_asyncio, "from_url", real_from_url)

    async def _once():
        return bound.client()

    assert asyncio.run(_once()) is not None, "the next loop must try again"


@requires_redis


def test_close_never_raises_and_forgets_the_client() -> None:
    bound = LoopBoundRedis(name="closing", socket_timeout=1, connect_timeout=1)

    async def _build_and_close():
        assert bound.client() is not None
        await bound.aclose()
        return bound._client  # noqa: SLF001

    assert asyncio.run(_build_and_close()) is None

"""Tenant-scoped cache facade over the one cache, `app.core.cache`.

Four delegations and nothing else. It once built its own `redis.asyncio`
client with no socket timeouts, on the hot path `rbac._permission_rows` reads
through for essentially every authorized route; folding it into `core/cache`
(2026-09-17) left one cache implementation. Since rebuild task 3.4(a) that
cache lives on the short-lived store (`core/kv.py`, DynamoDB).

Callers build keys with `cache.key(namespace, ...)`, the tenant as a part
(swept by `tests/test_cache_tenant_keying.py`). A read returns None on a miss
or an unreachable store, a write is dropped and logged, and the caller falls
through to Postgres.
"""
from __future__ import annotations

from typing import Any

from app.core import cache


async def get_json(key: str) -> Any | None:
    """Read a JSON value, or None on a miss, a decode failure or an outage."""
    return await cache.get(key)


async def set_json(key: str, value: Any, *, ttl: int = 120) -> None:
    """Write a JSON value with a TTL. A failed write is a dropped cache entry."""
    await cache.set(key, value, ttl)


async def delete(key: str) -> None:
    """Drop one key. Called by the write path, never by the read path."""
    await cache.invalidate(key)


async def delete_prefix(prefix_key: str) -> None:
    """Drop a key and every key below it. See `cache.purge_prefix`."""
    await cache.invalidate_prefix(prefix_key)

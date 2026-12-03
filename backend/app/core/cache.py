"""JSON cache for hot, rarely-changing reads (latency pass section 6), on the
short-lived store (`core/kv.py`, DynamoDB) since rebuild phase 3, task 3.4(a).

Three rules keep this from becoming a source of bugs rather than speed:

1. **A cache miss and an unreachable store look identical to the caller.** A
   `KvUnavailable` degrades to "not cached" and is logged at warning, instead
   of failing the request. A cache that can take the API down is worse than no
   cache at all.

2. **Nothing tenant-scoped is cached without the tenant in the key.** A shared
   key across tenants is a data leak wearing a performance costume, so
   `key()` takes the parts and joins them rather than letting callers hand-roll
   a string they might forget to scope.

3. **Only DERIVED or SLOW-CHANGING data.** A job description, a company
   profile, a price list. Never a balance, never a permission, never anything
   a user just wrote and expects to see back; those must be read through.

WHERE A KEY LIVES. Every key is built by `key(namespace, *parts)`. Its first
part is the namespace and becomes the partition (`pk = cache:v1:<namespace>`);
the remaining parts, joined by `:`, are the sort key. So a sweep is always one
partition: `invalidate_prefix(key("role_permissions"))` drops the namespace,
`invalidate_prefix(key("candidate", id))` drops that key and every key below it.
A string `key()` did not build is refused with ValueError.
shortcut: one partition per namespace; split a namespace by its first part if
one ever nears DynamoDB's per-partition rate (about 1,000 writes a second).

The namespace carries a version. Bumping `_VERSION` invalidates everything at
once, which is the escape hatch when a payload shape changes and stale entries
would deserialize into the wrong thing.

The Redis client (`_CLIENT`, `_redis`, `close`) is still defined here for the
modules that have not moved yet (sessions, security codes, rate limits,
proctoring, run status: task 3.4 (b) to (d)); the cache no longer uses it.
"""
from __future__ import annotations

import json
import logging
from typing import Any, Awaitable, Callable

from app.core import kv
from app.core.redis_loop import LoopBoundRedis

log = logging.getLogger(__name__)

_VERSION = "v1"
_PREFIX = f"pickready:{_VERSION}"

# TTLs, in seconds. Chosen per the latency brief's "5-60 minutes" guidance and
# by how badly a stale read would read to a user.
TTL_JOB_DESCRIPTION = 600      # 10 min: edited occasionally, read constantly
TTL_COMPANY_PROFILE = 900      # 15 min
TTL_CANDIDATE_PROFILE = 3600   # 1 hour: static between the candidate's edits
TTL_SHORT = 60

#: The one loop-bound Redis client for the rate limiter, the session store and
#: the security codes until they move to `core/kv.py` (all reach it through
#: `_redis()`, which is also the seam the harness and the tests substitute).
_CLIENT = LoopBoundRedis(name="cache", socket_timeout=1, connect_timeout=1)


def key(*parts: Any) -> str:
    """Build a namespaced cache key; the first part is the namespace.

    Callers pass the tenant id as a part for anything tenant-scoped; see rule 2.
    """
    return ":".join([_PREFIX, *(str(part) for part in parts)])


def _locate(cache_key: str) -> tuple[str, str]:
    """The (partition, sort key) a `key()` string is stored under."""
    head = _PREFIX + ":"
    if not cache_key.startswith(head) or len(cache_key) == len(head):
        raise ValueError(f"not a cache.key() string: {cache_key!r}")
    namespace, _, rest = cache_key[len(head):].partition(":")
    return f"cache:{_VERSION}:{namespace}", rest or kv.NO_SUB


def _redis():
    """The async Redis client for the running loop, or None if none can be built.

    REBUILT ON A NEW EVENT LOOP, the rule the realtime hub was taught on
    2026-09-16: a redis-py pool's connections belong to the loop that opened
    them. `core/redis_loop.LoopBoundRedis` is the one implementation of that
    rule, shared with `workers/status` and the web-search breaker; a build
    failure is logged at warning and latched for the current loop only.

    Kept as a function rather than exposing the object, because it is the seam
    the harness's `redis_down` fault and a dozen tests substitute.
    """
    return _CLIENT.client()


async def get(cache_key: str) -> Any | None:
    pk, sk = _locate(cache_key)
    try:
        raw = await kv.get(pk, sk)
    except kv.KvUnavailable as exc:
        log.warning("cache.get_failed key=%s err=%s", cache_key, exc)
        return None
    if raw is None:
        return None
    try:
        return json.loads(raw)
    except ValueError:
        # A value written by an older payload shape. Treat as a miss rather
        # than handing the caller something it cannot read.
        log.warning("cache.undecodable key=%s", cache_key)
        return None


async def set(cache_key: str, value: Any, ttl: int = TTL_SHORT) -> bool:  # noqa: A001
    pk, sk = _locate(cache_key)
    try:
        await kv.set(pk, json.dumps(value, default=str), ttl, sk)
    except kv.KvUnavailable as exc:
        log.warning("cache.set_failed key=%s err=%s", cache_key, exc)
        return False
    return True


async def invalidate(*cache_keys: str) -> None:
    """Drop specific keys. Called by the WRITE path, never by the read path.

    Invalidating on write is what makes a 10-minute TTL acceptable on something
    a recruiter edits: they see their own change immediately, and everyone else
    sees it within the TTL at worst.
    """
    for cache_key in cache_keys:
        pk, sk = _locate(cache_key)
        try:
            await kv.delete(pk, sk)
        except kv.KvUnavailable as exc:
            log.warning("cache.invalidate_failed key=%s err=%s", cache_key, exc)


async def purge_prefix(prefix_key: str) -> int:
    """Delete `prefix_key` and every key below it; raises `kv.KvUnavailable`.

    A bare namespace (`key("role_permissions")`) drops the whole partition.
    Otherwise the match is by whole segments: `key("candidate", "a")` drops
    `...:candidate:a` and `...:candidate:a:...`, never `...:candidate:ab`.
    For a caller that must know the purge happened (erasure).
    """
    pk, sk = _locate(prefix_key)
    if sk == kv.NO_SUB:
        return await kv.delete_prefix(pk, "")
    exact = 1 if await kv.delete(pk, sk) else 0
    return exact + await kv.delete_prefix(pk, sk + ":")


async def invalidate_prefix(prefix_key: str) -> None:
    """`purge_prefix` for a write path: an unreachable store is logged, and every
    entry carries a TTL, so an unswept key expires on its own."""
    try:
        await purge_prefix(prefix_key)
    except kv.KvUnavailable as exc:
        log.warning("cache.invalidate_prefix_failed key=%s err=%s", prefix_key, exc)


async def get_or_set(
    cache_key: str, loader: Callable[[], Awaitable[Any]], ttl: int = TTL_SHORT
) -> Any:
    """Read through the cache, computing on a miss.

    Deliberately NOT a lock-protected single-flight: a stampede on a miss costs
    a few duplicate computations, whereas a distributed lock costs a round trip
    on every hit and a stuck lock takes the endpoint down. The wrong trade for
    the data this module is allowed to hold.
    """
    cached = await get(cache_key)
    if cached is not None:
        return cached
    value = await loader()
    if value is not None:
        await set(cache_key, value, ttl)
    return value


async def close() -> None:
    """Release the Redis connection pool at shutdown. Never raises; failures are logged."""
    await _CLIENT.aclose()

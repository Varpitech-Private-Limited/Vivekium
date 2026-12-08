"""The short-lived store (`core/kv.py`) and the cache on it, against DynamoDB Local.

DynamoDB deletes an expired item up to days late, so the property that matters
most is that every operation treats a past `expires_at` as absent. The expired
items below are written straight to the table, past the module, because the
module refuses to write one.
"""
from __future__ import annotations

import asyncio
import time
import uuid

import pytest

from app.core import cache, kv

pytestmark = pytest.mark.usefixtures("state_table")


def _pk() -> str:
    return f"test:{uuid.uuid4()}"


def _write_expired(pk: str, sk: str = kv.NO_SUB, **attrs: dict) -> None:
    kv._client().put_item(  # noqa: SLF001
        TableName=kv._table(),  # noqa: SLF001
        Item={
            "pk": {"S": pk},
            "sk": {"S": sk},
            "expires_at": {"N": str(int(time.time()) - 1)},
            **attrs,
        },
    )


async def test_set_then_get_and_a_missing_key_is_none() -> None:
    pk = _pk()
    assert await kv.get(pk) is None
    await kv.set(pk, "one", 60)
    assert await kv.get(pk) == "one"
    await kv.set(pk, "two", 60)
    assert await kv.get(pk) == "two"


async def test_a_ttl_that_is_not_positive_is_refused() -> None:
    with pytest.raises(ValueError):
        await kv.set(_pk(), "x", 0)


async def test_an_expired_item_is_absent_to_every_operation() -> None:
    pk = _pk()
    _write_expired(pk, v={"S": "stale"})
    assert await kv.get(pk) is None
    assert await kv.compare_and_set(pk, "stale", "new", 60) is False
    assert await kv.get_and_delete(pk) is None

    _write_expired(pk, v={"S": "stale"})
    assert await kv.set_if_absent(pk, "fresh", 60) is True
    assert await kv.get(pk) == "fresh"

    counter = _pk()
    _write_expired(counter, n={"N": "41"})
    assert await kv.add(counter, 1, 60) == 1


async def test_set_if_absent_writes_once() -> None:
    pk = _pk()
    assert await kv.set_if_absent(pk, "first", 60) is True
    assert await kv.set_if_absent(pk, "second", 60) is False
    assert await kv.get(pk) == "first"


async def test_compare_and_set_replaces_only_the_expected_value() -> None:
    pk = _pk()
    await kv.set(pk, "a", 60)
    assert await kv.compare_and_set(pk, "b", "c", 60) is False
    assert await kv.compare_and_set(pk, "a", "c", 60) is True
    assert await kv.get(pk) == "c"
    assert await kv.compare_and_set(_pk(), "a", "c", 60) is False


async def test_get_and_delete_has_exactly_one_winner() -> None:
    pk = _pk()
    await kv.set(pk, "token", 60)
    results = await asyncio.gather(*(kv.get_and_delete(pk) for _ in range(10)))
    assert results.count("token") == 1
    assert results.count(None) == 9
    assert await kv.get(pk) is None


async def test_concurrent_adds_return_distinct_counts() -> None:
    pk = _pk()
    results = await asyncio.gather(*(kv.add(pk, 1, 60) for _ in range(40)))
    assert sorted(results) == list(range(1, 41))
    assert await kv.add(pk, 5, 60) == 45


async def test_count_reads_a_live_counter_and_never_writes() -> None:
    pk = _pk()
    assert await kv.count(pk) == 0
    assert await kv.get_and_delete(pk) is None, "count must not create an item"
    await kv.add(pk, 3, 60)
    assert await kv.count(pk) == 3
    await kv.set(pk, "text", 60, sk="value")
    assert await kv.count(pk, "value") == 0, "a value is not a counter"
    expired = _pk()
    _write_expired(expired, n={"N": "9"})
    assert await kv.count(expired) == 0


async def test_add_start_seeds_only_an_absent_or_expired_counter() -> None:
    pk = _pk()
    assert await kv.add(pk, 0, 60, start=2) == 2
    assert await kv.add(pk, 0, 60, start=7) == 2, "a live counter is never reseeded"
    assert await kv.add(pk, 1, 60) == 3

    expired = _pk()
    _write_expired(expired, n={"N": "41"})
    assert await kv.add(expired, 1, 60, start=5) == 6


async def test_concurrent_adds_after_a_seed_lose_nothing() -> None:
    pk = _pk()
    assert await kv.add(pk, 0, 60, start=2) == 2
    results = await asyncio.gather(
        *(kv.add(pk, 1, 60) for _ in range(30)),
        *(kv.add(pk, 0, 60, start=0) for _ in range(5)),
    )
    increments = sorted(results[:30])
    assert increments == list(range(3, 33))
    assert await kv.count(pk) == 32


async def test_concurrent_first_adds_with_a_start_lose_nothing() -> None:
    """Every writer races the conditional first put; exactly one seeds, the
    rest add onto it, so the total is the seed plus every increment."""
    pk = _pk()
    results = await asyncio.gather(*(kv.add(pk, 1, 60, start=10) for _ in range(20)))
    assert sorted(results) == list(range(11, 31))


def test_ensure_local_table_is_idempotent_and_refuses_without_a_local_endpoint(
    monkeypatch,
) -> None:
    assert kv.ensure_local_table() == kv._table()  # noqa: SLF001
    assert kv.ensure_local_table() == kv._table(), "a second call finds the table"  # noqa: SLF001

    from app.core.config import get_settings

    monkeypatch.setattr(get_settings(), "dynamodb_endpoint_url", "")
    with pytest.raises(kv.KvUnavailable, match="DYNAMODB_ENDPOINT_URL"):
        kv.ensure_local_table()


async def test_delete_reports_whether_there_was_an_item() -> None:
    pk = _pk()
    await kv.set(pk, "x", 60, sk="a")
    assert await kv.delete(pk, "a") is True
    assert await kv.delete(pk, "a") is False


async def test_delete_prefix_stays_inside_one_partition() -> None:
    pk, other = _pk(), _pk()
    for sk in ("a", "a:1", "a:2", "ab"):
        await kv.set(pk, "x", 60, sk=sk)
    await kv.set(other, "x", 60, sk="a:1")

    assert await kv.delete_prefix(pk, "a:") == 2
    assert await kv.get(pk, "a") == "x"
    assert await kv.get(pk, "ab") == "x"
    assert await kv.get(other, "a:1") == "x"

    assert await kv.delete_prefix(pk, "") == 2
    assert await kv.get(pk, "a") is None


# -- The cache on the store ---------------------------------------------------


async def test_cache_round_trips_json_and_get_or_set_loads_once() -> None:
    key = cache.key("test", uuid.uuid4(), "payload")
    assert await cache.set(key, {"a": [1, 2]}, ttl=60) is True
    assert await cache.get(key) == {"a": [1, 2]}

    calls = []

    async def loader():
        calls.append(1)
        return {"loaded": True}

    other = cache.key("test", uuid.uuid4())
    assert await cache.get_or_set(other, loader, ttl=60) == {"loaded": True}
    assert await cache.get_or_set(other, loader, ttl=60) == {"loaded": True}
    assert calls == [1]

    await cache.invalidate(key, other)
    assert await cache.get(key) is None
    assert await cache.get(other) is None


async def test_cache_prefix_purge_matches_whole_segments() -> None:
    namespace = f"test-{uuid.uuid4()}"
    a, ab = "a", "ab"
    keys = [cache.key(namespace, a), cache.key(namespace, a, "x"), cache.key(namespace, a, "x", "y")]
    survivor = cache.key(namespace, ab, "x")
    for key in [*keys, survivor]:
        await cache.set(key, 1, ttl=60)

    assert await cache.purge_prefix(cache.key(namespace, a)) == 3
    assert [await cache.get(key) for key in keys] == [None, None, None]
    assert await cache.get(survivor) == 1

    await cache.invalidate_prefix(cache.key(namespace))
    assert await cache.get(survivor) is None


async def test_cache_refuses_a_key_it_did_not_build() -> None:
    with pytest.raises(ValueError):
        await cache.get("pickready:tenant:x:company_profile")


async def test_an_unreachable_store_is_a_cache_miss(monkeypatch, caplog) -> None:
    def unavailable():
        raise kv.KvUnavailable("TABLE_NAME is not set")

    monkeypatch.setattr(kv, "_table", unavailable)
    key = cache.key("test", "down")
    assert await cache.set(key, 1, ttl=60) is False
    assert await cache.get(key) is None
    assert "cache.get_failed" in caplog.text
    with pytest.raises(kv.KvUnavailable):
        await cache.purge_prefix(key)

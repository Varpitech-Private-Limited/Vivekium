"""The short-lived store: one DynamoDB table, every operation with an expiry.

Replaces Redis for state that lives seconds to hours (rebuild phase 3, task
3.4; docs/architecture/CLOUD_WORKLOADS.md, decision D3). The table is
`vivekium-state` (`infra/modules/tables`), on demand, named to the functions by
the `TABLE_NAME` environment variable.

KEY DESIGN
----------
* `pk` (string) is `<namespace>:<key>`: the thing being stored, for example
  `cache:v1:public-job`. Everything one caller may need to sweep together lives
  in one partition, because a sweep is a Query on one `pk`.
* `sk` (string) is the sub-key inside that partition, or `NO_SUB` (`-`) when the
  key has none. `delete_prefix` deletes the items of one partition whose `sk`
  begins with a prefix; there is no scan across partitions, by design.
* `v` (string) holds a value; `n` (number) holds a counter (`add`).
* `expires_at` (number, epoch seconds) is on every item. It is the table's TTL
  attribute, but DynamoDB deletes expired items up to days late, so EVERY READ
  AND EVERY CONDITION here treats an item whose `expires_at` has passed as
  absent. Nothing is written without an expiry.

Errors: a conditional write that loses is an answer (`False`), not an error.
Anything else the service or the network raises surfaces as `KvUnavailable`, so
a caller decides its own degradation with a narrow `except`.

boto3 (already a dependency) runs in a worker thread; its clients are thread
safe and one is built per process.
"""
from __future__ import annotations

import asyncio
import functools
import time
from typing import Any

import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError

from app.core.config import get_settings

#: The sort key of an item that has no sub-key. DynamoDB refuses an empty key.
NO_SUB = "-"

#: Bound on the retries `add` makes when its first writer races another.
_ADD_ATTEMPTS = 8


class KvUnavailable(RuntimeError):
    """The store could not be reached, or refused the request."""


class _ConditionFailed(Exception):
    """A conditional write lost. Internal: every public function answers it."""


@functools.cache
def _client() -> Any:
    settings = get_settings()
    return boto3.client(
        "dynamodb",
        region_name=settings.aws_region,
        endpoint_url=settings.dynamodb_endpoint_url or None,
        config=Config(
            connect_timeout=1,
            read_timeout=2,
            retries={"max_attempts": 2, "mode": "standard"},
        ),
    )


def _table() -> str:
    name = get_settings().table_name
    if not name:
        raise KvUnavailable("TABLE_NAME is not set")
    return name


def _now() -> int:
    return int(time.time())


def _key(pk: str, sk: str) -> dict[str, dict[str, str]]:
    return {"pk": {"S": pk}, "sk": {"S": sk}}


def _expiry(ttl: int) -> dict[str, str]:
    if ttl <= 0:
        raise ValueError(f"ttl must be positive, got {ttl}")
    return {"N": str(_now() + int(ttl))}


def _live_value(item: dict[str, Any] | None) -> str | None:
    """The item's value, or None when it is absent, expired or a counter."""
    if not item or int(item["expires_at"]["N"]) <= _now() or "v" not in item:
        return None
    return str(item["v"]["S"])


def _call_sync(operation: str, **kwargs: Any) -> dict[str, Any]:
    try:
        result: dict[str, Any] = getattr(_client(), operation)(TableName=_table(), **kwargs)
        return result
    except ClientError as exc:
        if exc.response["Error"]["Code"] == "ConditionalCheckFailedException":
            raise _ConditionFailed from exc
        raise KvUnavailable(f"{operation}: {exc.response['Error']['Code']}") from exc
    except BotoCoreError as exc:
        raise KvUnavailable(f"{operation}: {type(exc).__name__}") from exc


async def _call(operation: str, **kwargs: Any) -> dict[str, Any]:
    return await asyncio.to_thread(_call_sync, operation, **kwargs)


async def _put(pk: str, sk: str, attrs: dict[str, Any], ttl: int, condition: str | None,
               values: dict[str, Any] | None = None) -> bool:
    item = {**_key(pk, sk), **attrs, "expires_at": _expiry(ttl)}
    kwargs: dict[str, Any] = {"Item": item}
    if condition:
        kwargs["ConditionExpression"] = condition
        kwargs["ExpressionAttributeValues"] = {":now": {"N": str(_now())}, **(values or {})}
    try:
        await _call("put_item", **kwargs)
    except _ConditionFailed:
        return False
    return True


_ABSENT = "attribute_not_exists(pk) OR expires_at <= :now"


async def get(pk: str, sk: str = NO_SUB) -> str | None:
    """The value, or None when absent or expired."""
    out = await _call("get_item", Key=_key(pk, sk), ConsistentRead=True)
    return _live_value(out.get("Item"))


async def set(pk: str, value: str, ttl: int, sk: str = NO_SUB) -> None:  # noqa: A001
    """Write a value that expires after `ttl` seconds, replacing any other."""
    await _put(pk, sk, {"v": {"S": value}}, ttl, None)


async def set_if_absent(pk: str, value: str, ttl: int, sk: str = NO_SUB) -> bool:
    """Write only when no live item holds the key. True when this call wrote."""
    return await _put(pk, sk, {"v": {"S": value}}, ttl, _ABSENT)


async def compare_and_set(
    pk: str, expected: str, value: str, ttl: int, sk: str = NO_SUB
) -> bool:
    """Replace the value only when the live value is `expected`. True when it did."""
    return await _put(
        pk, sk, {"v": {"S": value}}, ttl,
        "v = :expected AND expires_at > :now", {":expected": {"S": expected}},
    )


async def get_and_delete(pk: str, sk: str = NO_SUB) -> str | None:
    """Remove the item and return its value, or None when it was absent or expired.

    One conditional DeleteItem, so two callers racing for a one-time value
    cannot both win: the loser's condition fails.
    """
    try:
        out = await _call(
            "delete_item",
            Key=_key(pk, sk),
            ConditionExpression="attribute_exists(pk)",
            ReturnValues="ALL_OLD",
        )
    except _ConditionFailed:
        return None
    return _live_value(out.get("Attributes"))


async def delete_if(pk: str, expected: str, sk: str = NO_SUB) -> bool:
    """Remove the item only when its value is `expected`. True when it did."""
    try:
        await _call(
            "delete_item",
            Key=_key(pk, sk),
            ConditionExpression="v = :expected",
            ExpressionAttributeValues={":expected": {"S": expected}},
        )
    except _ConditionFailed:
        return False
    return True


async def count(pk: str, sk: str = NO_SUB) -> int:
    """A counter's total, or 0 when it is absent or expired. Never writes."""
    out = await _call("get_item", Key=_key(pk, sk), ConsistentRead=True)
    item = out.get("Item")
    if not item or int(item["expires_at"]["N"]) <= _now() or "n" not in item:
        return 0
    return int(item["n"]["N"])


async def add(pk: str, amount: int, ttl: int, sk: str = NO_SUB, start: int = 0) -> int:
    """Add to a counter atomically and return the new total.

    A missing or expired counter starts again at `start + amount` and expires
    `ttl` seconds from now; a live one keeps its expiry (a fixed window, which
    is what a rate limit or a warning count needs). So `add(pk, 0, ttl,
    start=n)` is "seed at n unless a live counter exists", in one call.
    """
    for _ in range(_ADD_ATTEMPTS):
        try:
            out = await _call(
                "update_item",
                Key=_key(pk, sk),
                UpdateExpression="ADD n :amount",
                ConditionExpression="expires_at > :now",
                ExpressionAttributeValues={
                    ":amount": {"N": str(amount)},
                    ":now": {"N": str(_now())},
                },
                # ALL_NEW, not UPDATED_NEW: an add of zero (the seed) changes
                # nothing, and UPDATED_NEW may then omit `n`.
                ReturnValues="ALL_NEW",
            )
            return int(out["Attributes"]["n"]["N"])
        except _ConditionFailed:
            if await _put(pk, sk, {"n": {"N": str(start + amount)}}, ttl, _ABSENT):
                return start + amount
            # Another first writer won the put; its counter is live, so add again.
    raise KvUnavailable(f"add: no settled counter after {_ADD_ATTEMPTS} attempts")


async def delete(pk: str, sk: str = NO_SUB) -> bool:
    """Remove the item. True when there was one to remove."""
    out = await _call("delete_item", Key=_key(pk, sk), ReturnValues="ALL_OLD")
    return bool(out.get("Attributes"))


def _delete_prefix_sync(pk: str, prefix: str) -> int:
    condition = "pk = :pk AND begins_with(sk, :prefix)" if prefix else "pk = :pk"
    values: dict[str, Any] = {":pk": {"S": pk}}
    if prefix:
        values[":prefix"] = {"S": prefix}
    deleted = 0
    start: dict[str, Any] | None = None
    while True:
        page = _call_sync(
            "query",
            KeyConditionExpression=condition,
            ExpressionAttributeValues=values,
            ProjectionExpression="pk, sk",
            ConsistentRead=True,
            **({"ExclusiveStartKey": start} if start else {}),
        )
        for item in page.get("Items", []):
            _call_sync("delete_item", Key=item)
            deleted += 1
        start = page.get("LastEvaluatedKey")
        if not start:
            return deleted


async def items_after(pk: str, after_sk: str, limit: int) -> list[tuple[str, str]]:
    """Up to `limit` live `(sk, value)` pairs of partition `pk` whose sort key
    sorts after `after_sk` (every item when it is empty), in sort key order.
    Expired items and counters are skipped, so fewer than `limit` may come back
    while more remain."""
    values: dict[str, Any] = {":pk": {"S": pk}}
    if after_sk:  # DynamoDB refuses an empty key value
        values[":after"] = {"S": after_sk}
    out = await _call(
        "query",
        KeyConditionExpression="pk = :pk AND sk > :after" if after_sk else "pk = :pk",
        ExpressionAttributeValues=values,
        ConsistentRead=True,
        Limit=limit,
    )
    pairs = []
    for item in out.get("Items", []):
        value = _live_value(item)
        if value is not None:
            pairs.append((str(item["sk"]["S"]), value))
    return pairs


def ensure_local_table() -> str:
    """Create the table on DynamoDB Local, shaped as Terraform shapes
    `vivekium-state` (infra/modules/tables), when it is absent. Returns its name.

    For the test suite and the harness only. It refuses without
    `DYNAMODB_ENDPOINT_URL`: in AWS the table is Terraform's, never the app's.
    """
    endpoint = get_settings().dynamodb_endpoint_url
    if not endpoint:
        raise KvUnavailable("no DYNAMODB_ENDPOINT_URL; only a local table is created here")
    name = _table()
    try:
        client = _client()
        if name not in client.list_tables()["TableNames"]:
            client.create_table(
                TableName=name,
                AttributeDefinitions=[
                    {"AttributeName": "pk", "AttributeType": "S"},
                    {"AttributeName": "sk", "AttributeType": "S"},
                ],
                KeySchema=[
                    {"AttributeName": "pk", "KeyType": "HASH"},
                    {"AttributeName": "sk", "KeyType": "RANGE"},
                ],
                BillingMode="PAY_PER_REQUEST",
            )
            client.get_waiter("table_exists").wait(TableName=name)
    except ClientError as exc:
        code = exc.response["Error"]["Code"]
        if code != "ResourceInUseException":  # another process is creating it
            raise KvUnavailable(f"ensure_local_table: {code}") from exc
        _client().get_waiter("table_exists").wait(TableName=name)
    except BotoCoreError as exc:
        raise KvUnavailable(f"ensure_local_table at {endpoint}: {type(exc).__name__}") from exc
    return name


async def delete_prefix(pk: str, prefix: str) -> int:
    """Remove every item in partition `pk` whose sort key begins with `prefix`
    (the whole partition when `prefix` is empty). Returns how many it removed."""
    return await asyncio.to_thread(_delete_prefix_sync, pk, prefix)

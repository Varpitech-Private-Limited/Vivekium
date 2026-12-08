"""The proctoring state and the run-status record on the short-lived store
(`core/kv.py`, DynamoDB Local), since rebuild phase 3, task 3.4(d).

The property that matters most is the warning counter's: two batches from the
same browser in the same second must take two different warning numbers, and
no increment may be lost, or a candidate gets a warning for free. The tests
that need DynamoDB Local request `state_table`; the failure-path tests break
the store on purpose and need nothing running.
"""
from __future__ import annotations

import asyncio
import json
import logging
import time
import uuid
from datetime import datetime, timezone

import pytest

from app.core import kv
from app.services.proctoring import state
from app.workers import status

needs_store = pytest.mark.usefixtures("state_table")


def _break_the_store(monkeypatch) -> None:
    def unavailable():
        raise kv.KvUnavailable("TABLE_NAME is not set")

    monkeypatch.setattr(kv, "_table", unavailable)


# -- The warning counter --------------------------------------------------------


@needs_store
async def test_concurrent_warnings_take_distinct_numbers_and_lose_none() -> None:
    session = uuid.uuid4()
    numbers = await asyncio.gather(*(state.increment_warning(session) for _ in range(50)))
    assert sorted(numbers) == list(range(1, 51))
    assert await state.warnings_used(session) == 50


@needs_store
async def test_the_seed_never_overwrites_a_live_counter() -> None:
    session = uuid.uuid4()
    assert await state.warnings_used(session) == 0
    assert await state.seed_warnings(session, 2) == 2
    numbers = await asyncio.gather(
        *(state.increment_warning(session) for _ in range(10)),
        *(state.seed_warnings(session, 0) for _ in range(3)),
    )
    assert sorted(numbers[:10]) == list(range(3, 13))
    assert await state.seed_warnings(session, 1) == 12
    assert await state.warnings_used(session) == 12


@needs_store
async def test_a_counter_lost_to_expiry_resumes_from_the_row_mirror() -> None:
    session = uuid.uuid4()
    kv._client().put_item(  # noqa: SLF001 -- an expired item, which the module refuses to write
        TableName=kv._table(),  # noqa: SLF001
        Item={
            "pk": {"S": f"proctoring:{session}"},
            "sk": {"S": "warnings"},
            "n": {"N": "1"},
            "expires_at": {"N": str(int(time.time()) - 1)},
        },
    )
    assert await state.warnings_used(session) == 0
    assert await state.seed_warnings(session, 2) == 2
    assert await state.increment_warning(session) == 3


# -- Cooldowns, markers and runs -------------------------------------------------


@needs_store
async def test_a_once_per_session_claim_has_exactly_one_winner() -> None:
    session = uuid.uuid4()
    claims = await asyncio.gather(*(state.claim_once(session, "multi_display") for _ in range(10)))
    assert claims.count(True) == 1
    assert await state.claim_once(session, "other_marker") is True


@needs_store
async def test_cooldowns_markers_and_consecutive_runs() -> None:
    session = uuid.uuid4()
    assert await state.in_cooldown(session, "tab") is False
    await state.start_cooldown(session, "tab", 30)
    assert await state.in_cooldown(session, "tab") is True
    assert await state.in_cooldown(session, "fullscreen") is False

    assert await state.recall(session, "speech") is None
    await state.remember(session, "speech", "event-1")
    assert await state.recall(session, "speech") == "event-1"

    runs = await asyncio.gather(*(state.bump_consecutive(session, "identity") for _ in range(5)))
    assert sorted(runs) == [1, 2, 3, 4, 5]
    await state.reset_consecutive(session, "identity")
    assert await state.bump_consecutive(session, "identity") == 1


@needs_store
async def test_the_minute_window_counts_every_event_and_resets_by_minute() -> None:
    session = uuid.uuid4()
    now = datetime.now(timezone.utc)
    totals = await asyncio.gather(*(state.count_in_minute(session, now, 3) for _ in range(10)))
    assert max(totals) == 30
    assert sorted(totals) == list(range(3, 31, 3))
    next_minute = datetime.fromtimestamp(now.timestamp() + 60, timezone.utc)
    assert await state.count_in_minute(session, next_minute, 1) == 1


@needs_store
async def test_clear_session_drops_one_session_and_only_that_one() -> None:
    session, other = uuid.uuid4(), uuid.uuid4()
    for sid in (session, other):
        await state.increment_warning(sid)
        await state.start_cooldown(sid, "tab", 30)
        await state.claim_once(sid, "x")
    await state.clear_session(session)
    assert await state.warnings_used(session) == 0
    assert await state.in_cooldown(session, "tab") is False
    assert await state.claim_once(session, "x") is True
    assert await state.warnings_used(other) == 1
    assert await state.in_cooldown(other, "tab") is True


async def test_an_unreachable_store_fails_closed(monkeypatch, caplog) -> None:
    """The cache reads an outage as a miss; the proctoring gate must not. A
    decision that could not be made answers 503, never "nothing happened"."""
    _break_the_store(monkeypatch)
    session = uuid.uuid4()
    for call in (
        state.warnings_used(session),
        state.increment_warning(session),
        state.seed_warnings(session, 1),
        state.claim_once(session, "x"),
        state.count_in_minute(session, datetime.now(timezone.utc), 1),
        state.clear_session(session),
    ):
        with pytest.raises(state.StateUnavailable):
            await call
    assert "proctoring.state.unavailable op=warnings.incr" in caplog.text


# -- The run-status record ------------------------------------------------------


@needs_store
def test_a_status_written_in_one_loop_reads_back_in_the_next() -> None:
    """A warm worker gives every task its own `asyncio.run`; the record must
    read back across loops. Not a UUID, so no ledger row is looked up."""
    run_id = f"kv-status-{uuid.uuid4().hex}"
    asyncio.run(status.write(run_id, status.STATE_PROGRESS, {"stage": "one"}))
    read_back = asyncio.run(status.read(run_id))
    assert (read_back.state, read_back.payload, read_back.source) == (
        status.STATE_PROGRESS, {"stage": "one"}, "store",
    )
    asyncio.run(status.write(run_id, status.STATE_SUCCESS, {"stage": "two"}))
    final = asyncio.run(status.read(run_id))
    assert (final.state, final.payload, final.done) == (status.STATE_SUCCESS, {"stage": "two"}, True)


@needs_store
async def test_a_corrupt_status_record_reads_unknown_loudly(caplog) -> None:
    run_id = f"kv-status-{uuid.uuid4().hex}"
    await kv.set(f"taskrun:v1:{run_id}", "not json", 60)
    with caplog.at_level(logging.WARNING, logger="app.workers.status"):
        result = await status.read(run_id)
    assert result.state == status.STATE_UNKNOWN
    assert f"taskrun.read_corrupt run_id={run_id}" in caplog.text


@needs_store
async def test_a_status_record_expires_with_its_ttl() -> None:
    run_id = f"kv-status-{uuid.uuid4().hex}"
    await status.write(run_id, status.STATE_PROGRESS, {"stage": "x"})
    raw = await kv.get(f"taskrun:v1:{run_id}")
    assert json.loads(raw)["state"] == status.STATE_PROGRESS
    out = kv._client().get_item(  # noqa: SLF001
        TableName=kv._table(),  # noqa: SLF001
        Key={"pk": {"S": f"taskrun:v1:{run_id}"}, "sk": {"S": kv.NO_SUB}},
    )
    expires_at = int(out["Item"]["expires_at"]["N"])
    assert 0 < expires_at - time.time() <= status.TTL_SECONDS


def test_a_status_write_failure_is_a_warning_naming_the_run_and_never_the_payload(
    monkeypatch, caplog
) -> None:
    _break_the_store(monkeypatch)
    with caplog.at_level(logging.WARNING, logger="app.workers.status"):
        asyncio.run(status.write("run-1", status.STATE_PROGRESS, {"secret": "PAYLOAD"}))
        result = asyncio.run(status.read("run-1"))

    assert result.state == status.STATE_UNKNOWN  # unreadable store, no ledger row: never PENDING
    messages = [r.getMessage() for r in caplog.records if r.levelno >= logging.WARNING]
    assert any("taskrun.write_failed run_id=run-1" in m for m in messages), messages
    assert any("taskrun.read_failed run_id=run-1" in m for m in messages), messages
    assert all("PAYLOAD" not in m for m in messages)


# -- The Redis seams are gone -----------------------------------------------------


def test_no_caller_reaches_the_retired_redis_seams() -> None:
    """The two modules' Redis clients, their `_redis()` seams, the run-status
    `_read_redis` and the `pickready:proctoring` key prefix went with task
    3.4(d). A test or harness that still patched one would patch nothing."""
    import pathlib
    import re

    from tests.removal_sweep import sweep

    pattern = re.compile(
        r"_read_redis\b|pickready:proctoring|(?:status|proctoring_state|state)\._(?:CLIENT|redis)\b"
    )
    # Positive control: the shapes the old tests used.
    for seam in ('monkeypatch.setattr(status, "_read_redis", f)', "status._CLIENT.reset_for_tests()",
                 "proctoring_state._redis()", "pickready:proctoring:warnings"):
        assert pattern.search(seam), seam
    this_file = pathlib.Path(__file__)  # names the patterns it sweeps for
    assert sweep(pattern, exempt=[this_file]) == []

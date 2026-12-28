"""The shared proctoring state, on the short-lived store (proctoring-spec-doc.md
section 9; `core/kv.py`, DynamoDB, since rebuild phase 3, task 3.4(d)).

WHY THIS IS IN THE STORE AND NOT ON THE ROW
-------------------------------------------
Two API tasks can receive two batches from the same browser in the same
second. The merge window (one act counts once), the once-per-session markers
and the page that last heartbeated (a second device) must be decided once
across both, and the store's conditional writes do that atomically.

WHY IT FAILS LOUD
-----------------
`core/cache` and `services/rate_limit` fail OPEN when their store is
unreachable. That argument does not hold here: a note that could not be
decided must not read as a note that nothing happened. `StateUnavailable` is
raised instead and the API answers 503, so the browser retries the batch.

KEYS. One partition per session (`proctoring:<session id>`), so `clear_session`
is one partition sweep; the sort key names the piece of state. The namespace is
deliberately not `core/cache`'s versioned one: this is not a cache and must
never be invalidated by a cache version bump.
"""
from __future__ import annotations

import logging
import uuid
from datetime import datetime
from typing import Awaitable, TypeVar

from app.core import kv

logger = logging.getLogger(__name__)

__all__ = [
    "StateUnavailable",
    "in_cooldown",
    "start_cooldown",
    "claim_once",
    "count_in_minute",
    "remember",
    "recall",
    "clear_session",
]

#: Every key expires. A session's shared state has no meaning once the session
#: is over, and a key with no expiry would accumulate one entry per assessment
#: forever. One day is the ceiling `schemas/proctoring.EventIn` already places
#: on any single event's duration, and no assessment runs that long. A counter
#: keeps the expiry of its first write (`kv.add`), so this is a ceiling on the
#: session, not on the gap between events.
SESSION_KEY_TTL_SECONDS = 24 * 60 * 60
#: The fixed rate-limit window, in seconds. The limit itself is
#: `catalog.CLIENT_RATE_LIMIT_PER_MINUTE`; this is only the unit it is stated in.
_ONE_MINUTE_SECONDS = 60

_T = TypeVar("_T")


class StateUnavailable(RuntimeError):
    """The store could not answer. The API turns this into a 503 so the client
    retries, because a proctoring decision that was not made must not read as a
    decision that nothing happened."""


async def _call(operation: str, awaitable: Awaitable[_T]) -> _T:
    """Await one store operation, converting `KvUnavailable` into
    `StateUnavailable`. Named so the log line says which decision was lost."""
    try:
        return await awaitable
    except kv.KvUnavailable as exc:
        logger.error("proctoring.state.unavailable op=%s err=%s", operation, exc)
        raise StateUnavailable(f"proctoring state unavailable during {operation}") from exc


def _pk(session_id: uuid.UUID) -> str:
    return f"proctoring:{session_id}"


# ── Cooldowns and once-per-session markers (section 4.2) ─────────────────────


async def in_cooldown(session_id: uuid.UUID, cooldown_key: str) -> bool:
    found = await _call("cooldown.get", kv.get(_pk(session_id), f"cooldown:{cooldown_key}"))
    return found is not None


async def start_cooldown(session_id: uuid.UUID, cooldown_key: str, seconds: int) -> None:
    await _call(
        "cooldown.set",
        kv.set(_pk(session_id), "1", max(1, int(seconds)), f"cooldown:{cooldown_key}"),
    )


async def claim_once(session_id: uuid.UUID, marker: str) -> bool:
    """True the FIRST time a marker is claimed for a session, False after.

    A conditional put makes the claim atomic, so two requests racing on "more
    than one display" cannot both record it.
    """
    return await _call(
        "once.claim",
        kv.set_if_absent(_pk(session_id), "1", SESSION_KEY_TTL_SECONDS, f"once:{marker}"),
    )


async def remember(session_id: uuid.UUID, name: str, value: str) -> None:
    """Hold one small marker for a session: the page that last heartbeated
    (`ingestion.heartbeat`). Expires with every other key of the session."""
    await _call(
        "marker.set", kv.set(_pk(session_id), value, SESSION_KEY_TTL_SECONDS, f"marker:{name}")
    )


async def recall(session_id: uuid.UUID, name: str) -> str | None:
    return await _call("marker.get", kv.get(_pk(session_id), f"marker:{name}"))


# ── The abuse ceiling ────────────────────────────────────────────────────────


async def count_in_minute(session_id: uuid.UUID, now: datetime, events: int) -> int:
    """Add `events` to this minute's fixed window and return the new total.

    Keyed by the session rather than the caller: the ceiling is about one
    browser's event stream, and a candidate on a shared office address is not
    the abuser.
    """
    minute = int(now.timestamp()) // _ONE_MINUTE_SECONDS
    return await _call(
        "rate.add",
        kv.add(_pk(session_id), int(events), _ONE_MINUTE_SECONDS, f"rate:{minute}"),
    )


async def clear_session(session_id: uuid.UUID) -> None:
    """Drop every key for a session once it has ended.

    Not required for correctness (everything expires), but an ended session
    whose markers linger would let a resumed request read stale state.
    """
    await _call("clear", kv.delete_prefix(_pk(session_id), ""))

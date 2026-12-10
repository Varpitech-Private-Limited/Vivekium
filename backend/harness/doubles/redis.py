"""One in-memory Redis double, covering the operations the product issues.

WHAT IT IS SCOPED TO, AND HOW THAT SCOPE WAS DECIDED
------------------------------------------------------
By reading the callers rather than by copying a vendor's command list. The
modules below reach Redis through `core/cache._redis()` or build a client the same
way, and between them they issue exactly the commands implemented below:

    services/rate_limit       incr, expire, ttl
    tests (rate-limit fixture) scan_iter  (core/cache moved to DynamoDB, task 3.4(a))
    api/health                ping, aclose

`workers/status` and `services/proctoring/state` moved to DynamoDB in task
3.4(d). `set(nx=)`, `incrby`, `exists` and `scan` were theirs; they stay here,
parity-checked, until Redis itself is retired with the rest of task 3.4.

Anything outside that set is ABSENT rather than approximated. A double that
answers a command the product does not issue is a claim nobody checked, and a
double that answers one it issues WRONGLY is worse, because the scenario passes.

DECODED RESPONSES, BECAUSE THE CLIENT IS BUILT THAT WAY
---------------------------------------------------------
`cache._redis()` builds its client with `decode_responses=True`, so every read
in the product is a `str`. This double stores `str` and stringifies on write for
the same reason real Redis does: a counter written as an `int` reads back as
text the caller must `int()`. A double that handed back the
Python object it was given would let a test pass on a round trip the wire cannot
perform.
"""
from __future__ import annotations

import fnmatch
from typing import Any, AsyncIterator, Iterable

from harness.doubles.clock import Clock


class RedisDoubleError(RuntimeError):
    """The double was asked for something it cannot answer faithfully.

    Its own type so a scenario can tell "the product issued a command this
    double does not implement" from "the product's own code raised". The first
    is a gap in the harness and is fixed here; the second is a finding.
    """


class WrongTypeError(RedisDoubleError):
    """A key holding a value of one shape was addressed as another.

    Real Redis answers an error for an INCRBY on text that is not an integer.
    Nothing in the product should ever provoke it, so reaching it means two
    features are sharing a key name, which is worth an exception rather than a
    coerced answer.
    """


#: What TTL reports for a key that exists and carries no deadline.
_NO_EXPIRY = -1

#: What TTL reports for a key that is not there at all. A different answer from
#: the one above, and `rate_limit` reads them differently, so they are not
#: collapsed.
_NO_KEY = -2


class InMemoryRedis:
    """Enough of an async Redis client to drive this product.

    Takes a `Clock` so key expiry is controllable: a scenario proving that a
    rate-limit window closes has to cross that deadline without waiting it
    out, and a double reading the wall clock would make that
    test either slow or a sleep nobody trusts.
    """

    def __init__(self, clock: Clock | None = None) -> None:
        self._clock = clock if clock is not None else Clock()
        self._strings: dict[str, str] = {}
        self._expiry: dict[str, float] = {}
        self.closed = False

    @property
    def clock(self) -> Clock:
        return self._clock

    # -- Expiry, which every read goes through --------------------------------

    def _expired(self, key: str) -> bool:
        deadline = self._expiry.get(key)
        return deadline is not None and self._clock.time() >= deadline

    def _reap(self, key: str) -> None:
        """Drop `key` if its deadline has passed.

        Lazy rather than swept, which is what real Redis does and what this
        double has no choice about: the harness clock does not tick on its own,
        so there is nothing for a sweep to run on.
        """
        if self._expired(key):
            self._strings.pop(key, None)
            self._expiry.pop(key, None)

    def _present(self, key: str) -> bool:
        self._reap(key)
        return key in self._strings

    def _live_keys(self) -> list[str]:
        for key in sorted(self._strings):
            self._reap(key)
        return sorted(self._strings)

    # -- Strings and counters -------------------------------------------------

    async def get(self, key: str) -> str | None:
        self._reap(key)
        return self._strings.get(key)

    async def set(
        self,
        key: str,
        value: Any,
        ex: int | None = None,
        nx: bool = False,
    ) -> bool | None:
        """SET, with the two modifiers the product uses.

        Returns None rather than False when `nx` loses, because that is what
        redis-py returns and a caller of `nx` reads the result for
        truthiness: False behaves identically today and would diverge the moment
        somebody writes `is None`.
        """
        self._reap(key)
        if nx and key in self._strings:
            return None
        self._strings[key] = str(value)
        if ex is None:
            self._expiry.pop(key, None)
        else:
            self._expiry[key] = self._clock.time() + float(ex)
        return True

    async def incr(self, key: str) -> int:
        return await self.incrby(key, 1)

    async def incrby(self, key: str, amount: int) -> int:
        """INCRBY, which CREATES a missing key at zero and keeps any TTL.

        Both halves matter. The fixed window counter in `rate_limit` depends on
        the create, and the fact that INCRBY does not touch an existing expiry
        is why that module re-reads `ttl` and re-applies `expire` when it finds
        -1. A double that reset the deadline on every increment would make a
        window that never closes look correct.
        """
        self._reap(key)
        current = self._strings.get(key, "0")
        try:
            total = int(current) + int(amount)
        except ValueError as exc:
            raise WrongTypeError(
                f"key {key!r} holds {current!r}, which is not an integer"
            ) from exc
        self._strings[key] = str(total)
        return total

    async def delete(self, *keys: str) -> int:
        removed = 0
        for key in keys:
            present = self._present(key)
            self._strings.pop(key, None)
            self._expiry.pop(key, None)
            removed += int(present)
        return removed

    async def exists(self, *keys: str) -> int:
        return sum(int(self._present(key)) for key in keys)

    # -- Expiry commands ------------------------------------------------------

    async def expire(self, key: str, seconds: int, nx: bool = False) -> bool:
        """EXPIRE, with the `nx` modifier redis-py accepts.

        `nx` sets a deadline only when the key has none, which is how a fixed
        window is pinned to its FIRST request rather than sliding forward on
        every later one.
        """
        if not self._present(key):
            return False
        if nx and key in self._expiry:
            return False
        self._expiry[key] = self._clock.time() + float(seconds)
        return True

    async def ttl(self, key: str) -> int:
        """Seconds remaining: -2 for a missing key, -1 for one with no deadline.

        Rounded UP, matching Redis, so a key with half a second left reports 1
        rather than 0. A 0 reads to `rate_limit` as a window it should re-arm,
        which would extend a window that was about to close.
        """
        if not self._present(key):
            return _NO_KEY
        deadline = self._expiry.get(key)
        if deadline is None:
            return _NO_EXPIRY
        remaining_ms = int((deadline - self._clock.time()) * 1000)
        return max(0, -(-remaining_ms // 1000))

    # -- Scanning -------------------------------------------------------------

    async def scan(
        self, cursor: int = 0, match: str | None = None, count: int | None = None
    ) -> tuple[int, list[str]]:
        """SCAN, returning the whole keyspace in ONE round trip.

        Paginating would emulate a guarantee real SCAN does not make: the cursor
        protocol promises only that a key present for the whole scan is returned
        at least once, and `count` is advisory to the server. What IS reproduced
        faithfully is the cursor sentinel, zero meaning complete, because that
        is the value a SCAN loop stops on and an always-nonzero cursor
        would spin for ever.
        """
        if cursor != 0:
            return 0, []
        keys = self._live_keys()
        if match is not None:
            keys = [key for key in keys if fnmatch.fnmatchcase(key, match)]
        return 0, keys

    async def scan_iter(
        self, match: str | None = None, count: int | None = None
    ) -> AsyncIterator[str]:
        _, keys = await self.scan(0, match=match, count=count)
        for key in keys:
            yield key

    # -- Connection -----------------------------------------------------------

    async def ping(self) -> bool:
        return True

    async def aclose(self) -> None:
        self.closed = True


#: The commands this double implements, as DATA, so a test can compare the list
#: against what the product actually issues rather than trusting the docstring
#: above to have kept up with it.
SUPPORTED_COMMANDS: frozenset[str] = frozenset(
    {
        "get", "set", "incr", "incrby", "delete", "exists",
        "expire", "ttl",
        "scan", "scan_iter",
        "ping", "aclose",
    }
)


def supported(client: object) -> Iterable[str]:
    """The commands `client` answers, for a parity check against real Redis."""
    return sorted(name for name in SUPPORTED_COMMANDS if hasattr(client, name))

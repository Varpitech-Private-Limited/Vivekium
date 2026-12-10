"""Sessions, context tokens and security codes live on the short-lived store.

Rebuild phase 3, task 3.4(b) moved `services/auth_sessions`,
`services/login_context` and `services/security_codes` from Redis onto
`core/kv.py`. Two sweeps hold that: none of the three modules reaches Redis,
and the two Lua scripts that rotated and touched a session (`_ROTATE`,
`_TOUCH`) are gone from the tree, along with the harness double's emulation
of them.
"""
from __future__ import annotations

import re

from tests.removal_sweep import BACKEND, sweep

SELF = BACKEND / "tests" / "test_session_store_off_redis.py"
MOVED = [
    BACKEND / "app" / "services" / "auth_sessions.py",
    BACKEND / "app" / "services" / "login_context.py",
    BACKEND / "app" / "services" / "security_codes.py",
]

#: A Redis import, the shared client factory, or a raw Redis command.
REDIS_USE = re.compile(r"\bimport redis\b|\bfrom redis\b|\b_redis\(|\bRedisError\b|\.eval\(")

#: The session scripts and their harness emulation.
SCRIPTS = re.compile(r"\bauth_sessions\._(?:ROTATE|TOUCH)\b|\b_eval_(?:rotate|touch)\b")


def test_the_moved_modules_do_not_reach_redis() -> None:
    hits = sweep(REDIS_USE, roots=MOVED)
    assert not hits, "a moved module still reaches Redis:\n" + "\n".join(hits)


def test_the_positive_control_finds_a_redis_import() -> None:
    """The pattern matches what it is meant to, so an empty sweep means something."""
    assert REDIS_USE.search("from redis.exceptions import RedisError")
    assert REDIS_USE.search("client = cache._redis()")
    assert SCRIPTS.search("await client.eval(auth_sessions._ROTATE, 2)")


def test_the_session_scripts_are_gone() -> None:
    hits = sweep(SCRIPTS, exempt=[SELF])
    assert not hits, "a session Lua script or its emulation survives:\n" + "\n".join(hits)

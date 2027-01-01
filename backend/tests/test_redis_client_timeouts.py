"""Every Redis client in `app/` bounds its socket, or is named here with a reason.

WHY A SWEEP AND NOT A REVIEW
-----------------------------
`services/tenant_cache.py` built its client with no `socket_connect_timeout`
and no `socket_timeout` for its whole life, and that module backs
`rbac._permission_rows`, which `require_capability` reaches on essentially
every authorized route in the product. It looked safe, because every operation
was wrapped in `except Exception`. It was not: a guard catches a RAISED error,
and an unreachable Redis does not raise, it BLOCKS. With no socket timeout a
partition between the API task and ElastiCache stalls the request rather than
failing it, the fallback to Postgres never runs, and nothing anywhere logs a
thing. This repository has already been taught the same lesson once by a broker
publish with no timeout (claude.md, 2026-08-05) and once by botocore's
60-second default (claude.md, 2026-09-05).

So the rule is structural: no client without both bounds. This file is the
regression guard that would have caught the original defect, and it fails in
the direction that matters -- a NEW client added for a new cache is the exact
shape of the next occurrence.

WHAT COUNTS AS A CLIENT CONSTRUCTION
--------------------------------------
Two shapes, because the tree uses both:

  * `<something redis>.from_url(...)`, however the module was imported
    (`aioredis`, `redis_asyncio`, `redis.Redis`);
  * a direct `Redis(...)` constructor call.
"""
from __future__ import annotations

import ast
import pathlib

import app as _app_package

BACKEND_APP = pathlib.Path(_app_package.__file__).resolve().parent

#: Both keywords, because either one alone leaves a hang available: a connect
#: timeout does not bound a read on an established connection that stops
#: answering, which is what a mid-flight partition looks like.
REQUIRED_KEYWORDS = ("socket_connect_timeout", "socket_timeout")


def _module_key(path: pathlib.Path) -> str:
    return path.relative_to(BACKEND_APP).as_posix()


def _dotted(node: ast.AST) -> str:
    """`redis.asyncio.Redis` from the attribute chain, best effort."""
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        return f"{_dotted(node.value)}.{node.attr}"
    return ""


def _is_redis_construction(node: ast.AST) -> bool:
    if not isinstance(node, ast.Call):
        return False
    func = node.func
    if isinstance(func, ast.Attribute) and func.attr == "from_url":
        return "redis" in _dotted(func.value).lower()
    if isinstance(func, ast.Attribute) and func.attr == "Redis":
        return True
    if isinstance(func, ast.Name) and func.id == "Redis":
        return True
    return False


def _client_sites() -> dict[str, list[tuple[int, set[str]]]]:
    """Every Redis client construction in `app/`: module -> [(line, kwargs)]."""
    sites: dict[str, list[tuple[int, set[str]]]] = {}
    for path in sorted(BACKEND_APP.rglob("*.py")):
        if "__pycache__" in path.parts:
            continue
        try:
            tree = ast.parse(path.read_text(encoding="utf-8"))
        except SyntaxError:  # pragma: no cover - a broken file fails elsewhere
            continue
        found = [
            (node.lineno, {kw.arg for kw in node.keywords if kw.arg})
            for node in ast.walk(tree)
            if _is_redis_construction(node)
        ]
        if found:
            sites[_module_key(path)] = sorted(found, key=lambda item: item[0])
    return sites


# ── The sweep ────────────────────────────────────────────────────────────────


def test_the_sweep_actually_finds_redis_clients() -> None:
    """The guard on the guard.

    A matcher that found nothing would pass for ever and protect nothing. One
    module is named outright: `core/redis_loop.py` builds the client
    the session store, every run-status poll and the proctoring state go
    through (since 2026-09-24 they share it rather than each building their
    own, so the floor moved from five to four with that reason; to three on
    2026-12-03, when the erasure purge moved to DynamoDB, task 3.4(a); to two on
    2027-01-01, when a finished one-off check of the live stack was deleted). The
    rate limits and the web-search breaker left Redis in task 3.4(c); the
    sweep in `test_rate_limit.py` keeps them off it.
    """
    sites = _client_sites()
    assert len(sites) >= 2, f"only {sorted(sites)} matched; the sweep is broken"
    assert "core/redis_loop.py" in sites


def test_the_loop_bound_callers_build_no_client_of_their_own() -> None:
    """The modules that share `LoopBoundRedis` must not grow a second,
    process-global client back: that is exactly the warm-worker defect."""
    sites = _client_sites()
    for module in (
        "core/cache.py",
    ):
        assert module not in sites, module
        source = (BACKEND_APP / module).read_text(encoding="utf-8")
        assert "LoopBoundRedis(" in source, module


def test_the_store_callers_reach_no_redis_at_all() -> None:
    """The run-status record and the proctoring state moved to `core/kv.py`
    (DynamoDB) in rebuild phase 3, task 3.4(d). Neither may reach Redis again,
    by a client of its own or through the shared loop-bound one."""
    for module in ("workers/status.py", "services/proctoring/state.py"):
        source = (BACKEND_APP / module).read_text(encoding="utf-8")
        assert "from app.core import kv" in source, module
        assert "redis" not in source.lower(), f"{module} reaches Redis again"


def test_every_redis_client_bounds_its_socket() -> None:
    offenders: list[str] = []
    for module, found in _client_sites().items():
        for line, keywords in found:
            missing = [kw for kw in REQUIRED_KEYWORDS if kw not in keywords]
            if missing:
                offenders.append(f"{module}:{line} missing {', '.join(missing)}")
    assert not offenders, (
        "These Redis clients can HANG rather than fail. An unreachable Redis "
        "does not raise, so the `except Exception` around the call never runs "
        "and the request stalls instead of degrading. Pass "
        + " and ".join(REQUIRED_KEYWORDS)
        + ":\n  "
        + "\n  ".join(offenders)
    )


def test_the_hot_path_has_exactly_one_client() -> None:
    """One implementation per concept, asserted where it was broken.

    `tenant_cache` used to build its own client -- a second cache layer, and
    the one on the RBAC hot path was the one missing the guard. It is a facade
    over `core/cache` now and must construct nothing of its own.
    """
    sites = _client_sites()
    assert "services/tenant_cache.py" not in sites, (
        "services/tenant_cache.py builds a Redis client again. It is a facade "
        "over app/core/cache.py; a second client there is the defect this "
        "consolidation removed."
    )

    from app.services import tenant_cache

    source = pathlib.Path(tenant_cache.__file__).read_text(encoding="utf-8")
    assert "from app.core import cache" in source


def test_the_matcher_recognises_the_shape_the_defect_had() -> None:
    """The sweep is only worth what its matcher catches.

    Exercised against the exact source `tenant_cache` carried before the
    repair, so a future refactor of `_is_redis_construction` that stopped
    matching an aliased import fails here rather than going quiet.
    """
    tree = ast.parse(
        "from redis import asyncio as aioredis\n"
        "c = aioredis.from_url(url, decode_responses=True)\n"
    )
    calls = [node for node in ast.walk(tree) if _is_redis_construction(node)]
    assert len(calls) == 1
    assert {kw.arg for kw in calls[0].keywords} == {"decode_responses"}

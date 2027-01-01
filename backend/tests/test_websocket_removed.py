"""The conversation WebSocket and its Redis fan-out are gone (rebuild 3.6).

Screens poll the message list while their tab is visible
(`frontend/lib/visible-poll.ts`). An API function cannot hold a socket open,
and the socket only ever said "this thread changed", so nothing here may bring
back a socket route, the realtime hub or its after-commit publish. A future
socket (for example a browser stream straight to a speech service) is an owner
decision first, and then a named exemption here.

Spoken answers were that decision (W-106, W-107) until 2027-01-01, when the
browser began to turn speech into text itself. No file is exempt now.
"""
from __future__ import annotations

import importlib
import re

import pytest
from fastapi.routing import APIWebSocketRoute

from app.main import app
from tests.removal_sweep import BACKEND, REPO, normalised, sweep
from tests.route_tree import mounted_routes

BACKEND_ROOTS = (BACKEND / "app",)
FRONTEND_ROOTS = (
    REPO / "frontend" / "app",
    REPO / "frontend" / "components",
    REPO / "frontend" / "lib",
)

#: Bounded on purpose: the sweep flattens whitespace, so a `.*` would run from
#: one import to an unrelated word anywhere later in the same file.
BACKEND_GONE = re.compile(
    r"\bWebSocket\b|\.websocket\(|services[./]realtime"
    r"|from app\.services import \(?[\w, ]*\brealtime\b|\bimport realtime\b"
    r"|publish_after_commit"
)
FRONTEND_GONE = re.compile(r"new WebSocket\b")


def test_the_patterns_match_samples() -> None:
    """Matched after the same whitespace flattening the sweep applies."""
    for sample in (
        '@router.websocket("/x")',
        "from app.services import (\n    conversations,\n    realtime,\n)",
        "realtime.publish_after_commit(session, payload)",
        "async def stream(websocket: WebSocket) -> None: ...",
    ):
        assert BACKEND_GONE.search(normalised(sample)[0]), sample
    # The flattened file must not let an import reach an unrelated later word.
    assert not BACKEND_GONE.search(
        normalised("from app.services import cache\n# the realtime hub")[0]
    )
    assert FRONTEND_GONE.search("const s = new WebSocket(url);")


def test_the_sweep_walks_real_trees() -> None:
    """A mis-rooted walk would pass by seeing nothing."""
    assert len(sweep(re.compile(r"\bget_tenant_db\b"), roots=BACKEND_ROOTS)) > 20
    assert len(sweep(re.compile(r"\buseVisibleInterval\b"), roots=FRONTEND_ROOTS)) > 5


def test_no_socket_or_publish_in_the_backend() -> None:
    hits = sweep(BACKEND_GONE, roots=BACKEND_ROOTS)
    assert not hits, hits


def test_no_socket_in_the_frontend() -> None:
    hits = sweep(FRONTEND_GONE, roots=FRONTEND_ROOTS)
    assert not hits, hits


def test_the_module_is_gone_and_no_socket_route_is_mounted() -> None:
    assert not (BACKEND / "app" / "services" / "realtime.py").exists()
    with pytest.raises(ModuleNotFoundError):
        importlib.import_module("app.services.realtime")
    mounted = list(mounted_routes(app.routes))
    assert len(mounted) > 100, len(mounted)  # the walk reached nested routers
    sockets = [path for path, route, _ in mounted if isinstance(route, APIWebSocketRoute)]
    assert not sockets, sockets

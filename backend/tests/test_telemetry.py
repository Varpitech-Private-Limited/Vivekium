"""Telemetry must be anonymous, bounded, and safe to run without the store."""


import pytest
from fastapi.testclient import TestClient

from app.api import telemetry
from app.core import kv
from app.core.config import get_settings
from app.main import app
from app.services.telemetry import (
    CLIENT_ERROR_LIMIT,
    LANDING_VIEW_LIMIT,
    LANDING_VIEW_WINDOW_SECONDS,
    landing_view_allowed,
    public_client_key,
)


def test_public_client_key_is_stable_and_not_the_raw_host() -> None:
    key = public_client_key("203.0.113.10")
    assert key == public_client_key("203.0.113.10")
    assert "203.0.113.10" not in key


async def test_landing_views_are_counted_by_the_one_rate_limiter(monkeypatch) -> None:
    """`services/rate_limit.check` is the counter, keyed by the HMAC of the host
    and never the host itself; the view past the limit is refused."""
    counts: dict[str, int] = {}
    ttls: list[int] = []

    async def _add(pk: str, amount: int, ttl: int, sk: str = kv.NO_SUB) -> int:
        counts[pk] = counts.get(pk, 0) + amount
        ttls.append(ttl)
        return counts[pk]

    monkeypatch.setattr(kv, "add", _add)
    host = "203.0.113.20"
    answers = [await landing_view_allowed(host) for _ in range(LANDING_VIEW_LIMIT + 1)]
    assert answers[:-1] == [True] * LANDING_VIEW_LIMIT
    assert answers[-1] is False
    (key,) = counts
    assert public_client_key(host) in key and host not in key
    assert all(0 < ttl <= LANDING_VIEW_WINDOW_SECONDS for ttl in ttls)


async def test_a_landing_view_is_counted_open_when_the_store_is_down(monkeypatch) -> None:
    """A landing counter fails OPEN: an outage must not stop anybody reading
    the page. The old limiter's silent per-process memory fallback is gone."""
    async def _refuse(*_args, **_kwargs):
        raise kv.KvUnavailable("update_item: ServiceUnavailable")

    monkeypatch.setattr(kv, "add", _refuse)
    assert await landing_view_allowed("203.0.113.30") is True


CLIENT_ERROR = {"kind": "render", "route": "/org/jobs/[id]/vhint/[id]", "name": "TypeError"}


@pytest.fixture
def browser_errors(monkeypatch):
    """The endpoint with an in-memory counter, and the lines it writes."""
    counts: dict[str, int] = {}

    async def _add(pk: str, amount: int, ttl: int, sk: str = kv.NO_SUB) -> int:
        counts[pk] = counts.get(pk, 0) + amount
        return counts[pk]

    lines: list[tuple[str, dict]] = []

    class _Log:
        def warning(self, event, **fields):
            lines.append((event, fields))

    monkeypatch.setattr(kv, "add", _add)
    monkeypatch.setattr(telemetry, "log", _Log())
    with TestClient(app) as http:
        yield lambda body: http.post("/api/v1/telemetry/client-error", json=body).status_code, lines


def test_a_browser_error_is_one_log_line_and_bounded(browser_errors) -> None:
    send, lines = browser_errors
    answers = [send(CLIENT_ERROR) for _ in range(CLIENT_ERROR_LIMIT + 1)]
    assert set(answers) == {204}
    assert len(lines) == CLIENT_ERROR_LIMIT
    assert lines[0] == (
        "telemetry.client_error",
        {"kind": "render", "route": "/org/jobs/[id]/vhint/[id]", "error_name": "TypeError"},
    )


@pytest.mark.parametrize(
    "change",
    [
        {"message": "no row for asha@example.com"},
        {"route": "/org/jobs/9f1c2d"},
        {"route": "/portal?next=asha@example.com"},
        {"route": "/join/[id]\nforged line"},
        {"route": "/a" * 11},
        {"name": "asha@example.com"},
        {"kind": "anything"},
    ],
)
def test_a_browser_error_carries_no_free_text(browser_errors, change) -> None:
    send, lines = browser_errors
    assert send({**CLIENT_ERROR, **change}) == 422
    assert lines == []


def test_a_trusted_page_on_another_host_may_send_a_browser_error() -> None:
    """The business site's pages call the product host, so the browser asks first."""
    with TestClient(app) as http:
        answer = http.options(
            "/api/v1/telemetry/client-error",
            headers={
                "Origin": get_settings().trusted_origins[0],
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "content-type",
            },
        )
    assert answer.status_code == 200
    assert answer.headers["access-control-allow-origin"] == get_settings().trusted_origins[0]

"""Telemetry must be anonymous, bounded, and safe to run without the store."""


from app.core import kv
from app.services.telemetry import (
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



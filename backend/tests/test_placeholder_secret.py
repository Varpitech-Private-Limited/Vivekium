"""The unpopulated-secret sentinel `Settings` turns back into "".

The pilot Terraform that seeded every Secrets Manager secret with it was
removed on 2026-12-14; these tests pin what the normaliser in
`app.core.config` still does: a sentinel never reads as a configured value,
and a real value is left alone.
"""
from __future__ import annotations

from app.core.config import PLACEHOLDER_SECRET, get_settings


def test_the_sentinel_cannot_be_mistaken_for_a_credential() -> None:
    """It is read by a human in the console before it is read by anything else.

    No punctuation that would let it parse as a URL, a JSON document or a
    base64 blob, and a name that says what it is.
    """
    assert PLACEHOLDER_SECRET.isupper()
    assert "NOT_CONFIGURED" in PLACEHOLDER_SECRET
    assert not any(character in PLACEHOLDER_SECRET for character in ':/@.{}"=')


def test_a_real_value_is_left_alone(monkeypatch) -> None:
    """The guard on the guard: a normaliser that blanked everything would pass
    the test above and break the product."""
    monkeypatch.setenv("TAVILY_API_KEY", "tvly-a-real-looking-key")
    get_settings.cache_clear()
    try:
        assert get_settings().tavily_api_key == "tvly-a-real-looking-key"
    finally:
        get_settings.cache_clear()


def test_the_sentinel_never_survives_into_settings(monkeypatch) -> None:
    """A surviving sentinel would make an unconfigured credential read as
    configured and fail later at a provider with a 401."""
    monkeypatch.setenv("TAVILY_API_KEY", PLACEHOLDER_SECRET)
    get_settings.cache_clear()
    try:
        assert get_settings().tavily_api_key == ""
    finally:
        get_settings.cache_clear()

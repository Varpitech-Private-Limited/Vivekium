"""The voice-relay function serves only the relay (VOICE_RELAY_ONLY).

It runs the api app with no database, bucket, model or queue grant, so any
other route there would fail on its first query. The setting is off on every
other function, where the middleware is not installed at all.
"""
from __future__ import annotations

from fastapi.testclient import TestClient

from app.core.config import Settings, get_settings
from app.main import RelayOnlyMiddleware, app


def test_the_setting_is_off_by_default_and_the_api_is_unfiltered() -> None:
    assert Settings.model_fields["voice_relay_only"].default is False
    assert not any(m.cls is RelayOnlyMiddleware for m in app.user_middleware)


def test_only_the_relay_and_the_health_check_answer_on_the_relay_function() -> None:
    relay = get_settings().voice_relay_path
    with TestClient(RelayOnlyMiddleware(app, prefix=relay)) as http:
        assert http.get("/api/health").status_code == 200
        for path in ("/api/v1/jobs", "/api/v2/assessments/conversations/links/x/consent", "/docs", "/health"):
            assert http.get(path).status_code == 404, path
        assert http.get(f"{relay}x/sessions/s/events").status_code == 404
        # Reaches the relay route itself, which refuses a call without its token.
        events = http.get(f"{relay}/sessions/00000000000000000000000000000000/events")
        assert events.status_code == 422, events.text

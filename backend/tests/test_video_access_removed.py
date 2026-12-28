"""Video playback and download are gone (owner, 2026-12-28: "NO video recording
any more, only audio"). The `/videos` routes, their schemas, the access module,
the delivery-URL settings, the list words and the video verbs of the sharing
decision are removed; stored recordings are
only deleted (`pickready.purge_assessment_media`)."""
from __future__ import annotations

import re

from tests.removal_sweep import BACKEND, REPO, sweep

GONE = re.compile(
    r"assessment_video_access\b"
    r"|app\.api\.videos\b|app\.schemas\.videos\b|from app\.api import videos\b"
    r"|video_(?:preview|download)_url_ttl_seconds\b"
    r"|VIDEO_(?:PREVIEW|DOWNLOAD)_URL_TTL_SECONDS\b"
    r"|video_status_detail\b|video_recording_status\b"
    # The video verbs of the sharing decision (`report_access`).
    r"|VIDEO_NOT_SHARED\b|VIDEO_VIEW_ONLY\b|VIDEO_VERSION\b|video_consented\b"
    r"|keeps_video\b|keep_video\b|video_download_allowed\b"
)

ROOTS = (
    BACKEND / "app",
    BACKEND / "tests",
    BACKEND / "scripts",
    BACKEND / "harness",
    REPO / "infra",
    REPO / ".env.example",
)


def test_the_pattern_matches_a_sample() -> None:
    assert GONE.search("from app.services import assessment_video_access as v")
    assert GONE.search("VIDEO_PREVIEW_URL_TTL_SECONDS=300")
    assert GONE.search("settings.video_download_url_ttl_seconds")
    assert GONE.search("report_access.VIDEO_NOT_SHARED")
    assert GONE.search("retention_consent.video_download_allowed(candidate)")
    assert not GONE.search("app.services.assessment_report_status")


def test_nothing_names_the_removed_video_access() -> None:
    here = BACKEND / "tests" / "test_video_access_removed.py"
    assert not sweep(GONE, exempt=(here,), roots=ROOTS)


def test_no_videos_route_is_registered() -> None:
    from app.main import app

    paths = [getattr(route, "path", "") for route in app.routes]
    assert len(paths) > 50, "the route listing went vacuous"
    assert not [path for path in paths if "/videos" in path]


def test_no_video_url_setting_remains() -> None:
    from app.core.config import Settings

    fields = set(Settings.model_fields)
    assert "proctoring_heartbeat_gap_seconds" in fields, "the settings listing went vacuous"
    assert not {f for f in fields if f.startswith("video_") and f.endswith("_url_ttl_seconds")}

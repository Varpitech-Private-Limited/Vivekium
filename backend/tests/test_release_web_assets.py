"""The release uploads the web app's static files before it serves new pages.

CloudFront sends ``/_next/static/*`` to the web-assets bucket. With no upload every
script answered 403 and no page worked (found on production 2026-12-11).
"""

from __future__ import annotations

import pathlib

RELEASE = (
    pathlib.Path(__file__).resolve().parents[2] / ".github" / "workflows" / "release.yml"
).read_text(encoding="utf-8")


def _step(name: str) -> str:
    return RELEASE.split(f"- name: {name}", 1)[1].split("\n      - name: ", 1)[0]


def test_assets_are_uploaded_before_live_moves() -> None:
    assert RELEASE.index("- name: Upload web assets") < RELEASE.index("- name: Move live")
    upload = _step("Upload web assets")
    assert "/_next/static/" in upload
    # Cached pages and a rollback still need the older files.
    assert "--delete" not in upload


def test_the_site_smoke_test_fetches_a_script() -> None:
    assert "_next/static" in _step("Smoke test the site and confirm the served digest")

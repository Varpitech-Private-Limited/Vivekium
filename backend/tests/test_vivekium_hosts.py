"""Sign-in across hosts (V-51) and vivekium.com everywhere (owed change 17).

* The business site (vivekium.com) holds the sign-in page and calls the API on
  the product host (app.vivekium.com) with credentials: CORS and the Origin
  check trust exactly FRONTEND_URL plus CORS_ALLOWED_ORIGINS.
* A state-changing request carrying a session cookie from any other origin is
  refused (CSRF: every *.vivekium.com host is the same site).
* The old product domain never comes back, and neither do the two removed
  cookie settings.
"""
from __future__ import annotations

import re

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core import config, origin_check, security
from app.core.config import Settings
from app.core.origin_check import OriginCheckMiddleware, origin_refused
from tests.removal_sweep import DEFAULT_ROOTS, REPO, sweep

APP = "https://app.vivekium.com"
SITE = "https://vivekium.com"


@pytest.fixture
def production(monkeypatch):
    settings = Settings(frontend_url=APP, cors_allowed_origins=SITE)
    for module in (config, security, origin_check):
        monkeypatch.setattr(module, "get_settings", lambda: settings)
    return settings


def test_production_trusts_the_two_hosts_and_nothing_else(production):
    assert production.trusted_origins == [APP, SITE]


def test_a_laptop_trusts_the_local_frontend():
    origins = Settings(frontend_url="http://localhost:3000").trusted_origins
    assert "http://localhost:3000" in origins
    assert not any(o.startswith("https://") for o in origins)


@pytest.mark.parametrize("origin", [APP, SITE, SITE + "/"])
def test_the_two_hosts_may_change_state(production, origin):
    assert not origin_refused("POST", origin, "__Host-pr_access=t")


@pytest.mark.parametrize(
    "origin",
    [None, "https://demo.vivekium.com", "https://www.vivekium.com", "https://evil.example", "null"],
)
def test_any_other_origin_is_refused_with_a_session_cookie(production, origin):
    for cookie in ("__Host-pr_access=t", "__Host-pr_session=1", "__Secure-pr_refresh=r"):
        assert origin_refused("DELETE", origin, f"a=b; {cookie}")


def test_only_state_changing_requests_with_a_session_cookie_are_checked(production):
    assert not origin_refused("GET", "https://evil.example", "__Host-pr_access=t")
    assert not origin_refused("OPTIONS", "https://evil.example", "__Host-pr_access=t")
    assert not origin_refused("POST", "https://evil.example", "")
    # A bearer-token client carries no cookie.
    assert not origin_refused("POST", None, "other=1")


def test_over_http_a_missing_origin_passes_but_a_foreign_one_does_not():
    assert not origin_refused("POST", None, "pr_access=t")
    assert origin_refused("POST", "https://evil.example", "pr_access=t")


def test_the_middleware_answers_403_before_the_route(production):
    reached = []
    app = FastAPI()
    app.add_middleware(OriginCheckMiddleware)

    @app.post("/x")
    def x():
        reached.append(1)
        return {"ok": True}

    client = TestClient(app, base_url=APP)
    refused = client.post("/x", headers={"origin": "https://demo.vivekium.com", "cookie": "__Host-pr_access=t"})
    assert refused.status_code == 403
    assert reached == []
    allowed = client.post("/x", headers={"origin": SITE, "cookie": "__Host-pr_access=t"})
    assert allowed.status_code == 200
    assert reached == [1]


def test_production_sets_the_business_site_as_the_cors_origin():
    main_tf = (REPO / "infra" / "production" / "main.tf").read_text(encoding="utf-8")
    assert 'CORS_ALLOWED_ORIGINS = "https://${var.domain}"' in main_tf
    assert "FRONTEND_URL = local.app_origin" in main_tf


# ── Sweeps ───────────────────────────────────────────────────────────────────

# Assembled so this file does not match itself.
OLD_DOMAIN = re.compile(r"readypick" + r"\.ai|pickready" + r"\.app|picready" + r"\.com", re.IGNORECASE)
FRONTEND_ROOT_FILES = tuple(REPO / "frontend" / n for n in ("proxy.ts", "next.config.js", ".env.local.example"))
REMOVED_COOKIE_SETTINGS = re.compile(r"\b(?:COOKIE_|cookie_)(?:SAMESITE|DOMAIN|samesite|domain)\b")

EXEMPT = (
    # The retired pilot deployment that served the old domain. Its SES identity
    # and sender defaults are real for that deployment while it still runs.
    REPO / "infra" / "legacy",
)


def test_the_old_domain_is_gone():
    hits = sweep(OLD_DOMAIN, exempt=EXEMPT, roots=(*DEFAULT_ROOTS, *FRONTEND_ROOT_FILES))
    assert hits == [], "the old product domain is back; use vivekium.com:\n" + "\n".join(hits)


def test_the_removed_cookie_settings_are_gone():
    hits = sweep(REMOVED_COOKIE_SETTINGS)
    assert hits == [], "\n".join(hits)


def test_the_sweeps_see_what_they_look_for(tmp_path):
    """Positive control: the patterns match, and the swept tree is not empty."""
    planted = tmp_path / "planted.ts"
    planted.write_text('const u = "https://ReadyPick' + '.ai/x"; // COOKIE_' + "DOMAIN\n", encoding="utf-8")
    text = planted.read_text(encoding="utf-8")
    assert OLD_DOMAIN.search(text)
    assert REMOVED_COOKIE_SETTINGS.search(text)
    assert sweep(re.compile(r"vivekium\.com"), exempt=EXEMPT), "the sweep read no files"

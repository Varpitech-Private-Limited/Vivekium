"""The administration host (owner, 2026-12-23): staff work there and nowhere
else, and nobody else works there. Real routes, real sessions, real database.

The host comes from `x-viewer-host`, which CloudFront overwrites, so the tests
also send what a client could forge: `Host`, `X-Forwarded-Host`, `Forwarded`.
"""
from __future__ import annotations

import asyncio
import uuid
from types import SimpleNamespace

import pytest
import sqlalchemy as sa
from fastapi import Response
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.api import auth
from app.core import admin_host, config, origin_check, security
from app.core import db as core_db
from app.core.admin_host import on_admin_host, wrong_host
from app.core.config import Settings, get_settings
from app.core.db import superadmin_scope
from app.core.origin_check import origin_refused
from app.core.security import (
    AUDIENCE_CANDIDATE,
    AUDIENCE_ORG,
    AUDIENCE_OWNER,
    audience_for_role,
)
from app.main import app
from app.models.enums import Role
from app.services import firebase_auth, login_context, rate_limit
from app.services.firebase_auth import FirebaseIdentity
from tests.removal_sweep import REPO
from tests.support.tenant_cleanup import purge_tenants_sql

APP, SITE, ADMIN = "https://app.vivekium.com", "https://vivekium.com", "https://admin.vivekium.com"
ADMIN_HOST = "admin.vivekium.com"
#: Every host that is not the admin host, a missing name and near misses included.
PUBLIC_HOSTS = [
    "app.vivekium.com", "vivekium.com", "www.vivekium.com", "demo.vivekium.com",
    "d123.cloudfront.net", "admin.vivekium.com.evil.example", "xadmin.vivekium.com", "", None,
]
#: What a client can put on a request itself.
FORGED = {
    "host": ADMIN_HOST, "x-forwarded-host": ADMIN_HOST, "forwarded": f"host={ADMIN_HOST}",
    "x-original-host": ADMIN_HOST, "referer": f"{ADMIN}/admin",
}


def _settings(monkeypatch, **values) -> Settings:
    settings = Settings(**values)
    for module in (config, security, origin_check, admin_host):
        monkeypatch.setattr(module, "get_settings", lambda: settings)
    return settings


@pytest.fixture
def production(monkeypatch):
    return _settings(monkeypatch, frontend_url=APP, cors_allowed_origins=SITE, admin_url=ADMIN)


@pytest.fixture
def laptop(monkeypatch):
    return _settings(
        monkeypatch, frontend_url="http://localhost:3000", cors_allowed_origins="",
        admin_url="http://admin.localhost:3000",
    )


def _viewer(host: str | None) -> dict[str, str]:
    return {} if host is None else {"x-viewer-host": host}


# ── Which host ───────────────────────────────────────────────────────────────

def test_only_the_edge_header_names_the_admin_host_in_production(production):
    assert on_admin_host({"x-viewer-host": ADMIN_HOST}) is True
    assert on_admin_host({"x-viewer-host": "ADMIN.vivekium.com:443"}) is True
    for host in PUBLIC_HOSTS:
        assert on_admin_host({**FORGED, **_viewer(host)}) is False, host


@pytest.mark.parametrize("host", [*PUBLIC_HOSTS, ADMIN_HOST])
def test_each_audience_has_its_own_side(production, host):
    staff_side = host == ADMIN_HOST
    assert wrong_host(_viewer(host), AUDIENCE_OWNER) is not staff_side
    assert wrong_host(_viewer(host), AUDIENCE_ORG) is staff_side
    assert wrong_host(_viewer(host), AUDIENCE_CANDIDATE) is staff_side


def test_a_laptop_reads_the_frontend_proxys_host_and_a_direct_call_is_unjudged(laptop):
    assert on_admin_host({"x-forwarded-host": "admin.localhost:3000"}) is True
    assert on_admin_host({"x-forwarded-host": "localhost:3000"}) is False
    assert on_admin_host({}) is None
    assert not wrong_host({}, AUDIENCE_OWNER) and not wrong_host({}, AUDIENCE_ORG)


def test_production_names_the_host():
    main_tf = (REPO / "infra" / "production" / "main.tf").read_text(encoding="utf-8")
    assert 'ADMIN_URL = "https://admin.${var.domain}"' in main_tf


# ── The Origin check ─────────────────────────────────────────────────────────

def test_the_admin_host_trusts_only_its_own_pages(production):
    cookie = "__Host-pr_access=t"
    for method in ("GET", "POST"):
        assert not origin_refused(method, ADMIN, cookie, admin_host=True)
        for origin in (APP, SITE, "https://demo.vivekium.com", "null"):
            assert origin_refused(method, origin, cookie, admin_host=True), (method, origin)
    assert not origin_refused("GET", None, cookie, admin_host=True)
    assert origin_refused("POST", None, cookie, admin_host=True)
    # And the product does not trust the admin host.
    assert origin_refused("POST", ADMIN, cookie)
    assert ADMIN not in production.trusted_origins


# ── Real routes ──────────────────────────────────────────────────────────────

def _run(coro):
    loop = asyncio.new_event_loop()
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()


def _sessions():
    return async_sessionmaker(
        create_async_engine(get_settings().database_url, poolclass=NullPool),
        expire_on_commit=False,
    )


@pytest.fixture
def people(state_table):
    """One Business Development user, one company user, one candidate, all on
    one email address, as the workspace chooser may meet them."""
    email = f"admin-host-{uuid.uuid4().hex}@portal.test"
    tenant = uuid.uuid4()
    ids = {Role.bd: uuid.uuid4(), Role.recruiter: uuid.uuid4(), Role.candidate: uuid.uuid4()}
    sessions = _sessions()

    async def seed():
        async with sessions() as s, s.begin(), superadmin_scope(s):
            await s.execute(
                sa.text("INSERT INTO tenants (id, name, domain, spf_dkim_status) VALUES (:i, 'Admin-Host', :d, 'pending')"),
                {"i": str(tenant), "d": f"{tenant}.t"},
            )
            for role, uid in ids.items():
                await s.execute(
                    sa.text("INSERT INTO users (id, tenant_id, email, role, status) VALUES (:i, :t, :e, :r, 'active')"),
                    {"i": str(uid), "t": str(tenant) if role == Role.recruiter else None, "e": email, "r": role.value},
                )

    async def drop():
        async with sessions() as s, s.begin(), superadmin_scope(s):
            await s.execute(sa.text("DELETE FROM users WHERE email = :e"), {"e": email})
            await s.execute(sa.text(purge_tenants_sql("id = :i")), {"i": str(tenant)})

    _run(seed())
    yield SimpleNamespace(email=email, ids=ids, tenant=tenant)
    _run(drop())


def _cookies(people, role: Role) -> str:
    """A live session's cookies, as the browser would send them."""
    response = Response()
    user = SimpleNamespace(
        id=people.ids[role], role=role,
        tenant_id=people.tenant if role == Role.recruiter else None,
    )
    proof = {"uid": f"fb-{uuid.uuid4().hex}", "email": people.email,
             "email_verified": True, "provider": "password"}
    _run(auth._issue_session(response, user, audience_for_role(role), proof=proof))
    return "; ".join(raw.split(";", 1)[0] for raw in response.headers.getlist("set-cookie"))


@pytest.fixture
def http(monkeypatch):
    # Each request runs on its own loop, so the app gets an unpooled engine.
    monkeypatch.setattr(core_db, "_session_factory", _sessions())

    async def _allow(_bucket, _identifier, *, limit, window, **_kw):  # not under test
        return rate_limit.Decision(True, limit, limit, 0)

    monkeypatch.setattr(rate_limit, "check", _allow)
    return TestClient(app, base_url=APP)


@pytest.mark.parametrize("role", [Role.bd, Role.recruiter, Role.candidate])
def test_a_session_works_on_its_own_side_only(production, people, http, role):
    cookies = _cookies(people, role)
    for host in ("app.vivekium.com", "vivekium.com", "demo.vivekium.com", None, ADMIN_HOST):
        allowed = (host == ADMIN_HOST) == (role == Role.bd)
        answer = http.get("/api/v1/auth/me", headers={**FORGED, "cookie": cookies, **_viewer(host)})
        assert answer.status_code == (200 if allowed else 401), (role, host, answer.text)
        # The same token presented as a bearer token is no way round.
        token = cookies.split("=", 1)[1].split(";", 1)[0]
        answer = http.get("/api/v1/auth/me", headers={"authorization": f"Bearer {token}", **_viewer(host)})
        assert answer.status_code == (200 if allowed else 401), (role, host)


def test_the_portals_own_routes_refuse_the_other_side(production, people, http):
    staff, recruiter = _cookies(people, Role.bd), _cookies(people, Role.recruiter)
    get = lambda path, cookies, host: http.get(  # noqa: E731
        f"/api/v1{path}", headers={"cookie": cookies, "x-viewer-host": host}
    ).status_code
    assert get("/bd/me", staff, ADMIN_HOST) == 200
    assert get("/bd/me", staff, "app.vivekium.com") == 401
    assert get("/companies/departments", recruiter, "app.vivekium.com") == 200
    assert get("/companies/departments", recruiter, ADMIN_HOST) == 401


def test_refresh_ends_a_session_on_the_wrong_host(production, people, http):
    for role, right in ((Role.bd, ADMIN), (Role.recruiter, APP)):
        wrong = APP if right == ADMIN else ADMIN
        cookies = _cookies(people, role)
        post = lambda origin: http.post(  # noqa: E731
            "/api/v1/auth/refresh",
            headers={"cookie": cookies, "origin": origin, "x-viewer-host": origin.removeprefix("https://")},
        )
        refused = post(wrong)
        assert refused.status_code == 401
        assert 'pr_access=""' in refused.headers["set-cookie"]
        assert post(right).status_code == 200


@pytest.mark.parametrize("purpose", ["staff_login", "candidate_login", "candidate_register", "company_login", "invite_join"])
def test_sign_in_is_refused_on_the_wrong_host_before_the_token_is_read(production, monkeypatch, http, purpose):
    asked = []

    def verify(token):
        asked.append(token)
        raise auth.HTTPException(status_code=401, detail="Invalid Firebase session")

    monkeypatch.setattr(firebase_auth, "verify_id_token", verify)
    for host in (*PUBLIC_HOSTS, ADMIN_HOST):
        asked.clear()
        answer = http.post(
            "/api/v1/auth/firebase/session",
            json={"id_token": "t" * 40, "captcha_purpose": purpose},
            headers={**FORGED, **_viewer(host)},
        )
        right = (host == ADMIN_HOST) == (purpose == "staff_login")
        assert (answer.status_code, len(asked)) == ((401, 1) if right else (403, 0)), (host, answer.text)
        # The refusal names no other address.
        assert "admin" not in answer.text.lower()


def test_staff_sign_in_opens_the_console_on_the_admin_host(production, people, monkeypatch, http):
    monkeypatch.setattr(firebase_auth, "verify_id_token", lambda _t: FirebaseIdentity(
        uid=f"u-{uuid.uuid4().hex}", email=people.email, name="B", provider="password", email_verified=True,
    ))
    body = {"id_token": "t" * 40, "captcha_purpose": "staff_login"}
    answer = http.post("/api/v1/auth/firebase/session", json=body, headers=_viewer(ADMIN_HOST))
    assert answer.status_code == 200, answer.text
    assert answer.json()["user"]["role"] == "bd"
    assert "domain=" not in answer.headers["set-cookie"].lower()
    assert http.post(
        "/api/v1/auth/firebase/session", json=body, headers=_viewer("app.vivekium.com")
    ).status_code == 403


def test_the_workspace_switcher_never_crosses_hosts(production, people, http):
    recruiter = _cookies(people, Role.recruiter)
    offered = http.post(
        "/api/v1/auth/workspaces",
        headers={"cookie": recruiter, "origin": APP, "x-viewer-host": "app.vivekium.com"},
    )
    assert offered.status_code == 200, offered.text
    assert {c["role"] for c in offered.json()["contexts"]} == {"recruiter", "candidate"}
    # A context token that names the staff account anyway is refused, unspent.
    token = login_context.make_context_token(
        people.email, list(people.ids.values()),
        proof={"uid": "fb-x", "email": people.email, "email_verified": True, "provider": "password"},
    )
    choose = lambda role, host: http.post(  # noqa: E731
        "/api/v1/auth/select-context",
        json={"context_token": token, "user_id": str(people.ids[role])}, headers=_viewer(host),
    )
    assert choose(Role.bd, "app.vivekium.com").status_code == 403
    assert choose(Role.recruiter, ADMIN_HOST).status_code == 403
    assert choose(Role.bd, ADMIN_HOST).status_code == 200


def test_the_demo_seat_for_staff_follows_the_same_rule(production, monkeypatch, http):
    monkeypatch.setattr(auth.demo_access, "require_enabled", lambda: None)
    send = lambda portal, host: http.post(  # noqa: E731
        "/api/v1/auth/demo/session",
        json={"email": "x@portal.test", "password": "p", "portal": portal}, headers=_viewer(host),
    ).status_code
    assert send("staff", "app.vivekium.com") == 403
    assert send("company", ADMIN_HOST) == 403


def test_staff_support_notices_open_on_the_admin_host():
    source = (REPO / "backend" / "app" / "workers" / "tasks.py").read_text(encoding="utf-8")
    assert "{get_settings().admin_url.rstrip('/')}/admin/support\"" in source
    assert "frontend_url}/admin" not in source and "frontend_url}/bd" not in source

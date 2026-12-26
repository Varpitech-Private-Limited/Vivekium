"""The Company Profile over real routes and a real database (2026-12-21).

Real: the routes, the capability gates, Postgres under Row Level Security as
`deps.get_tenant_db` enters it, migration 0155's columns and narrowed CHECK,
the dispatched research task run through the worker runtime. Doubled: the
principal, the grant engine's cache, the web and the model (recorded answers),
and the upload transport (`FakeUploads` runs the logo kind's REAL byte checks).
Writes are read back from a SECOND connection.
"""
from __future__ import annotations

import asyncio
import json
import uuid
from typing import Iterator

import pytest
import sqlalchemy as sa
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.api.deps import CurrentUser, get_current_user, get_tenant_db
from app.core.config import get_settings
from app.core.db import tenant_scope
from app.core.security import AUDIENCE_ORG
from app.main import app
from app.models.enums import Role
from app.services import company_research, web_research
from app.workers import dispatch as dispatch_mod
from tests import fake_s3
from tests.direct_upload_fixtures import FakeUploads
from tests.support.tenant_cleanup import purge_tenants_sql

URL = "/api/v1/companies"
PNG = b"\x89PNG\r\n\x1a\n" + b"p" * 200
FACTS = {
    "company_name": "Profile Alpha Labs",
    "website": "https://www.alpha-labs.example/",
    "headquarters": "Hyderabad",
    "industry": "Technology",
    "branches": "Bengaluru, Pune",
    "employee_band": "51 to 200",
}


class World:
    def __init__(self) -> None:
        self.tenant = uuid.uuid4()
        self.other_tenant = uuid.uuid4()
        self.job = uuid.uuid4()
        self.users = {"alpha": uuid.uuid4(), "beta": uuid.uuid4()}
        self.tenant_of = {"alpha": self.tenant, "beta": self.other_tenant}


def _engine():
    return create_async_engine(get_settings().database_url, poolclass=NullPool)


async def _sql(sql: str, params: dict | None = None) -> list[dict]:
    engine = _engine()
    try:
        async with engine.begin() as conn:
            await conn.execute(sa.text("SET LOCAL app.bypass_rls = 'on'"))
            result = await conn.execute(sa.text(sql), params or {})
            return [dict(row) for row in result.mappings()] if result.returns_rows else []
    finally:
        await engine.dispose()


def rows(sql: str, **params) -> list[dict]:
    return asyncio.run(_sql(sql, params))


async def _reachable() -> bool:
    try:
        await _sql("SELECT logo_sha256 FROM tenants LIMIT 0")
        return True
    except Exception:  # noqa: BLE001 - the reason is reported by the skip
        return False


async def _seed(w: World) -> None:
    for tenant, name in ((w.tenant, "Profile Alpha"), (w.other_tenant, "Profile Beta")):
        await _sql(
            "INSERT INTO tenants (id, name, domain, spf_dkim_status) "
            "VALUES (:id, :name, :domain, 'pending')",
            {"id": tenant, "name": name, "domain": f"{tenant}.profile.test"},
        )
    for key, user in w.users.items():
        await _sql(
            "INSERT INTO users (id, tenant_id, role, email, full_name, status, auth_providers) "
            "VALUES (:id, :tenant, 'client', :email, 'Test Admin', 'active', '[]'::jsonb)",
            {"id": user, "tenant": w.tenant_of[key], "email": f"{user}@profile.test"},
        )
    await _sql(
        "INSERT INTO jobs (id, tenant_id, title, department, jd_json, jd_markdown, status, "
        "ratified_at, posting_start_date) VALUES (:id, :tenant, "
        "'Platform Engineer', 'Engineering', '{}'::jsonb, '## Description\nBuilds things.', "
        "'ratified', now(), now())",
        {"id": w.job, "tenant": w.tenant},
    )


@pytest.fixture(scope="module")
def world() -> Iterator[World]:
    if not asyncio.run(_reachable()):
        pytest.skip("the migrated test database is not reachable")
    state = World()
    asyncio.run(_seed(state))
    try:
        yield state
    finally:
        rows(purge_tenants_sql("id = ANY(:ids)"), ids=[state.tenant, state.other_tenant])


@pytest.fixture(autouse=True)
def _no_caches(monkeypatch):
    """Doubles for the caches, never for a decision."""
    from app.core import cache
    from app.services import tenant_cache

    async def _miss(*_args, **_kwargs):
        return None

    for module, names in ((tenant_cache, ("get_json", "set_json", "delete")), (cache, ("get", "set"))):
        for name in names:
            monkeypatch.setattr(module, name, _miss)


class Caller:
    def __init__(self, world: World) -> None:
        self.world = world
        self.principal: CurrentUser | None = None
        self.http: TestClient | None = None

    def as_(self, key: str) -> TestClient:
        self.principal = CurrentUser(
            user_id=self.world.users[key],
            tenant_id=self.world.tenant_of[key],
            role=Role.client,
            audience=AUDIENCE_ORG,
        )
        return self.http


@pytest.fixture
def caller(world: World) -> Iterator[Caller]:
    factory = async_sessionmaker(_engine(), expire_on_commit=False)
    state = Caller(world)

    async def _current_user() -> CurrentUser:
        assert state.principal is not None
        return state.principal

    async def _tenant_db():
        async with factory() as session:
            async with session.begin():
                async with tenant_scope(session, state.principal.tenant_id):
                    yield session

    previous = dict(app.dependency_overrides)
    app.dependency_overrides[get_current_user] = _current_user
    app.dependency_overrides[get_tenant_db] = _tenant_db
    try:
        with TestClient(app) as http:
            state.http = http
            yield state
    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(previous)


def _run_recorded(name: str) -> str:
    from app.workers import runtime
    from app.workers.registry import resolve

    item = [entry for entry in dispatch_mod.recorded() if entry.name == name][-1]
    runtime.run_task(dispatch_mod.payload_for(item.id, resolve(name), item.args, item.kwargs))
    return item.id


# ── Facts and research ───────────────────────────────────────────────────────


def test_research_saves_the_facts_dispatches_and_is_polled_by_its_owner(
    caller: Caller, world: World, monkeypatch
) -> None:
    about = " ".join(["Profile Alpha Labs builds payment reconciliation software for lenders."] * 14)
    pages = [
        {"url": "https://alpha-labs.example/", "raw_content": about * 3},
        {"url": "https://alpha-labs.example/about", "raw_content": about * 3},
    ]

    async def _search(_query, _key, *, exclude_domains=None, include_domains=None):
        return web_research.SearchBatch(results=())

    async def _extract(urls, _key):
        return pages

    async def _chat(task_type, messages, response_format_json=False, session=None):
        return json.dumps({"about_company": " ".join(about.split()[:150])})

    monkeypatch.setattr(web_research, "is_configured", lambda: True)
    monkeypatch.setattr(web_research, "tavily_api_key", lambda: "k")
    monkeypatch.setattr(web_research, "_tavily_search", _search)
    monkeypatch.setattr(web_research, "tavily_extract", _extract)
    monkeypatch.setattr(company_research.llm_router, "chat_completion", _chat)

    before = rows("SELECT name, website_domain FROM tenants WHERE id = :t", t=world.tenant)[0]
    # A renamed company in the request must not rename the tenant (it signs
    # candidate emails), and the typed website must not reach website_domain
    # (the mailbox domain allowlist trusts it).
    started = caller.as_("alpha").post(
        f"{URL}/me/profile/research", json={**FACTS, "company_name": "Impostor Corp"}
    )
    assert started.status_code == 202, started.text
    body = started.json()
    assert body["profile"]["website"] == "alpha-labs.example"
    assert body["profile"]["employee_band"] == "51 to 200"
    saved = rows(
        "SELECT name, website_domain, research_website, headquarters, branches, employee_band, industry "
        "FROM tenants WHERE id = :t",
        t=world.tenant,
    )[0]
    assert saved == {
        "name": before["name"], "website_domain": before["website_domain"],
        "research_website": "alpha-labs.example",
        "headquarters": "Hyderabad", "branches": "Bengaluru, Pune",
        "employee_band": "51 to 200", "industry": "Technology",
    }

    task_id = body["task_id"]
    assert caller.as_("alpha").get(f"{URL}/me/profile/research/{task_id}").json()["status"] == "pending"
    assert _run_recorded("pickready.research_company_profile") == task_id

    ready = caller.as_("alpha").get(f"{URL}/me/profile/research/{task_id}")
    assert ready.status_code == 200, ready.text
    draft = ready.json()
    assert draft["status"] == "ready" and not draft["degraded"]
    assert draft["about_company"].startswith("Profile Alpha Labs builds")
    assert draft["sources"].count("https://alpha-labs.example/") == 1
    # The draft is never applied by the research.
    assert rows("SELECT about_company FROM companies WHERE tenant_id = :t", t=world.tenant) in ([], [{"about_company": None}])
    # Another company polling the same id is told nothing exists.
    assert caller.as_("beta").get(f"{URL}/me/profile/research/{task_id}").status_code == 404
    events = rows(
        "SELECT action FROM audit_log WHERE tenant_id = :t AND action IN "
        "('company_facts_updated', 'company_profile_researched')",
        t=world.tenant,
    )
    assert {event["action"] for event in events} == {"company_facts_updated", "company_profile_researched"}


@pytest.mark.parametrize(
    "change",
    [{"company_name": "  "}, {"website": "not a site"}, {"employee_band": "about 40"}],
    ids=["blank-name", "bad-website", "unknown-band"],
)
def test_bad_facts_are_refused_and_nothing_is_dispatched(caller: Caller, change) -> None:
    before = len(dispatch_mod.recorded())
    answer = caller.as_("alpha").put(f"{URL}/me/profile/facts", json=FACTS | change)
    assert answer.status_code == 422
    assert caller.as_("alpha").post(f"{URL}/me/profile/research", json=FACTS | change).status_code == 422
    assert len(dispatch_mod.recorded()) == before


# ── The logo ─────────────────────────────────────────────────────────────────


def test_the_logo_is_uploaded_served_publicly_and_printed_on_the_job(
    caller: Caller, world: World, monkeypatch
) -> None:
    store = fake_s3.install(monkeypatch)
    uploads = FakeUploads(store).install(monkeypatch)
    good = uploads.add("company-logo", PNG, "logo.png", "image/png", tenant_id=world.tenant)
    bad = uploads.add("company-logo", b"GIF89a" + PNG, "logo.png", "image/png", tenant_id=world.tenant)

    refused = caller.as_("alpha").post(f"{URL}/me/profile/logo", data={"upload_id": bad})
    assert refused.status_code == 422 and "not a valid PNG" in refused.text

    saved = caller.as_("alpha").post(f"{URL}/me/profile/logo", data={"upload_id": good})
    assert saved.status_code == 200, saved.text
    logo_url = saved.json()["logo_url"]
    assert logo_url.startswith(f"/companies/logos/{world.tenant}?v=")
    stored = rows("SELECT logo_key, logo_mime_type FROM tenants WHERE id = :t", t=world.tenant)[0]
    assert stored["logo_key"].startswith(f"company-logos/{world.tenant}/")
    assert stored["logo_mime_type"] == "image/png"

    served = caller.http.get(f"/api/v1{logo_url}")
    assert served.status_code == 200 and served.content == PNG
    assert served.headers["content-type"] == "image/png"
    assert "sandbox" in served.headers["content-security-policy"]
    assert served.headers["x-content-type-options"] == "nosniff"

    # The public job carries it, where the initials used to be.
    job = caller.http.get(f"/api/v1/jobs/public/{world.job}")
    assert job.status_code == 200, job.text
    assert job.json()["company_logo_url"] == logo_url

    # Company B has no logo, and cannot reach A's by naming its upload.
    assert caller.http.get(f"{URL}/logos/{world.other_tenant}").status_code == 404
    assert caller.http.get(f"{URL}/logos/{uuid.uuid4()}").status_code == 404

    removed = caller.as_("alpha").delete(f"{URL}/me/profile/logo")
    assert removed.json()["logo_url"] is None
    assert caller.http.get(f"/api/v1{logo_url}").status_code == 404


def test_an_upload_of_another_kind_is_not_a_logo(caller: Caller, world: World, monkeypatch) -> None:
    uploads = FakeUploads(fake_s3.install(monkeypatch)).install(monkeypatch)
    other_kind = uploads.add("compliance-document", PNG, "pan.png", "image/png", tenant_id=world.tenant)
    answer = caller.as_("alpha").post(f"{URL}/me/profile/logo", data={"upload_id": other_kind})
    assert answer.status_code == 404


# ── Compliance: six slots ────────────────────────────────────────────────────


def test_the_bank_slot_is_gone_from_the_route_and_the_database(caller: Caller, world: World) -> None:
    slots = caller.as_("alpha").get(f"{URL}/me/compliance-documents")
    assert slots.status_code == 200, slots.text
    assert [slot["document_type"] for slot in slots.json()] == [
        "gstin_certificate", "pan_card", "tan_number",
        "signed_agreement", "purchase_order", "msme_certificate",
    ]
    filed = caller.as_("alpha").post(
        f"{URL}/me/compliance-documents",
        data={"document_type": "bank_account_details", "upload_id": str(uuid.uuid4())},
    )
    assert filed.status_code == 422
    # The narrowed CHECK refuses the row even from a writer that skips the route.
    with pytest.raises(Exception, match="ck_compliance_documents_type"):
        rows(
            "INSERT INTO compliance_documents (tenant_id, document_type, file_url, file_name) "
            "VALUES (:t, 'bank_account_details', 's3://x', 'bank.pdf')",
            t=world.tenant,
        )

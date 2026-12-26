"""The Candidates page filters and the Dashboard stage table, over real routes
and a real database (owner walkthrough, 2026-12-21).

WHAT IS REAL HERE
-----------------
Routing, capability gates, Postgres with Row Level Security entered as
`deps.get_tenant_db` enters it, and the seeded `role_permissions`. Only the
principal is injected (the login flow has its own suite).

THE WORLD
---------
Company A has two published jobs. Job One holds an applicant (resume check
graded Highly Matching), a databank-sourced person, a shortlisted applicant
(graded Partly Matching) and an applicant on the legacy `offered` status. Job
Two holds a joined hire, one on hold and an archived rejection. Company B has
one job with one applicant, which must never be counted or listed for A.
"""
from __future__ import annotations

import asyncio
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
from tests.support.tenant_cleanup import purge_tenants_sql

V1 = "/api/v1"


class World:
    def __init__(self) -> None:
        self.tenant = uuid.uuid4()
        self.other_tenant = uuid.uuid4()
        self.user = uuid.uuid4()
        self.job_one = uuid.uuid4()
        self.job_two = uuid.uuid4()
        self.foreign_job = uuid.uuid4()
        # name -> (job, status, source_type, pre_score, archived)
        self.links: dict[str, tuple[uuid.UUID, str, str, float | None, bool]] = {
            "applied": (self.job_one, "applied", "applied", 95.0, False),
            "sourced": (self.job_one, "sourced", "databank", None, False),
            "shortlisted": (self.job_one, "shortlisted", "applied", 65.0, False),
            "offered": (self.job_one, "offered", "applied", None, False),
            "joined": (self.job_two, "joined", "applied", None, False),
            "hold": (self.job_two, "hold", "sourced", None, False),
            "archived": (self.job_two, "rejected", "applied", None, True),
            "foreign": (self.foreign_job, "applied", "applied", 95.0, False),
        }
        self.ids = {name: uuid.uuid4() for name in self.links}


def _engine():
    return create_async_engine(get_settings().database_url, poolclass=NullPool)


async def _reachable() -> bool:
    engine = _engine()
    try:
        async with engine.connect() as conn:
            await conn.execute(sa.text("SELECT source_type FROM job_candidate_links LIMIT 0"))
        return True
    except Exception:  # noqa: BLE001 - the reason is reported by the skip
        return False
    finally:
        await engine.dispose()


async def _seed(w: World) -> None:
    engine = _engine()
    try:
        async with engine.begin() as conn:
            await conn.execute(sa.text("SET LOCAL app.bypass_rls = 'on'"))
            for tenant, name in ((w.tenant, "Alpha Tables Co"), (w.other_tenant, "Beta Tables Co")):
                await conn.execute(
                    sa.text(
                        "INSERT INTO tenants (id, name, domain, spf_dkim_status) "
                        "VALUES (:id, :name, :domain, 'pending')"
                    ),
                    {"id": tenant, "name": name, "domain": f"{tenant}.tables.test"},
                )
            await conn.execute(
                sa.text(
                    "INSERT INTO users (id, tenant_id, role, email, full_name, status, "
                    "auth_providers) VALUES (:id, :tenant, 'client', :email, "
                    "'Test Client', 'active', '[]'::jsonb)"
                ),
                {"id": w.user, "tenant": w.tenant, "email": f"{w.user}@tables.test"},
            )
            for job, tenant, title in (
                (w.job_one, w.tenant, "Platform Engineer"),
                (w.job_two, w.tenant, "Data Analyst"),
                (w.foreign_job, w.other_tenant, "Foreign Role"),
            ):
                await conn.execute(
                    sa.text(
                        "INSERT INTO jobs (id, tenant_id, title, jd_json, status, "
                        "lifecycle_state, ratified_at) VALUES (:id, :tenant, :title, "
                        "'{}'::jsonb, 'ratified', 'CANDIDATE_APPLICATIONS', now())"
                    ),
                    {"id": job, "tenant": tenant, "title": title},
                )
            for name, (job, status, source_type, pre, archived) in w.links.items():
                tenant = w.other_tenant if job == w.foreign_job else w.tenant
                candidate = uuid.uuid4()
                await conn.execute(
                    sa.text(
                        "INSERT INTO candidates (id, tenant_id, full_name, email, "
                        "consent_databank) VALUES (:id, :tenant, :name, :email, false)"
                    ),
                    {
                        "id": candidate,
                        "tenant": tenant,
                        "name": f"Test {name.title()}",
                        "email": f"{candidate}@tables.test",
                    },
                )
                await conn.execute(
                    sa.text(
                        "INSERT INTO job_candidate_links (id, tenant_id, job_id, "
                        "candidate_id, source, status, source_type, yukti_status, "
                        "yukti_pre_score, archived_at) VALUES (:id, :tenant, :job, "
                        ":cand, :source, :status, :source_type, :yukti, :pre, "
                        "CASE WHEN :archived THEN now() END)"
                    ),
                    {
                        "id": w.ids[name],
                        "tenant": tenant,
                        "job": job,
                        "cand": candidate,
                        "source": "databank" if source_type == "databank" else "fresh",
                        "status": status,
                        "source_type": source_type,
                        "yukti": "scored" if pre is not None else "pending",
                        "pre": pre,
                        "archived": archived,
                    },
                )
    finally:
        await engine.dispose()


async def _teardown(w: World) -> None:
    engine = _engine()
    try:
        async with engine.begin() as conn:
            await conn.execute(sa.text("SET LOCAL app.bypass_rls = 'on'"))
            await conn.execute(
                sa.text(purge_tenants_sql("id = ANY(:ids)")),
                {"ids": [w.tenant, w.other_tenant]},
            )
    finally:
        await engine.dispose()


@pytest.fixture(scope="module")
def world() -> Iterator[World]:
    if not asyncio.run(_reachable()):
        pytest.skip("the migrated test database is not reachable")
    state = World()
    asyncio.run(_seed(state))
    try:
        yield state
    finally:
        asyncio.run(_teardown(state))


@pytest.fixture(autouse=True)
def _no_permission_cache(monkeypatch):
    """A double for the grant engine's CACHE, never for the decision."""
    from app.services import tenant_cache

    async def _miss(key):  # noqa: ANN001
        return None

    async def _noop(key, value, *, ttl=120):  # noqa: ANN001
        return None

    monkeypatch.setattr(tenant_cache, "get_json", _miss)
    monkeypatch.setattr(tenant_cache, "set_json", _noop)


@pytest.fixture
def http(world: World) -> Iterator[TestClient]:
    factory = async_sessionmaker(_engine(), expire_on_commit=False)
    principal = CurrentUser(
        user_id=world.user, tenant_id=world.tenant, role=Role.client, audience=AUDIENCE_ORG
    )

    async def _current_user() -> CurrentUser:
        return principal

    async def _tenant_db():
        async with factory() as session:
            async with session.begin():
                async with tenant_scope(session, principal.tenant_id):
                    yield session

    previous = dict(app.dependency_overrides)
    app.dependency_overrides[get_current_user] = _current_user
    app.dependency_overrides[get_tenant_db] = _tenant_db
    try:
        with TestClient(app) as client:
            yield client
    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(previous)


def _counts(stages: list[dict]) -> dict[str, int]:
    return {row["status"]: row["count"] for row in stages}


# ── The Dashboard stage table ────────────────────────────────────────────────


def test_the_total_view_counts_every_job_and_sums_the_totals_row(
    http: TestClient, world: World
) -> None:
    response = http.get(f"{V1}/dashboard/summary")
    assert response.status_code == 200, response.text
    body = response.json()
    jobs = {row["job_id"]: row for row in body["jobs"]}
    assert set(jobs) == {str(world.job_one), str(world.job_two)}

    one = _counts(jobs[str(world.job_one)]["stages"])
    assert one["applied"] == 1
    assert one["sourced"] == 1
    assert one["shortlisted"] == 1
    # The legacy `offered` spelling is counted under Offer extended.
    assert one["offer_extended"] == 1
    assert jobs[str(world.job_one)]["total"] == 4

    two = _counts(jobs[str(world.job_two)]["stages"])
    assert two["joined"] == 1 and two["hold"] == 1
    # The archived rejection is not in anybody's pipeline.
    assert two["rejected"] == 0
    assert jobs[str(world.job_two)]["total"] == 2

    totals = _counts(body["totals"])
    for stage, count in totals.items():
        assert count == one[stage] + two[stage], stage
    assert body["total"] == 6
    # Every stage is present, in pipeline order, on every row.
    assert [row["status"] for row in body["totals"]] == [
        row["status"] for row in jobs[str(world.job_one)]["stages"]
    ]


def test_one_job_view_narrows_to_that_job(http: TestClient, world: World) -> None:
    response = http.get(f"{V1}/dashboard/summary?job_id={world.job_two}")
    assert response.status_code == 200, response.text
    body = response.json()
    assert [row["job_id"] for row in body["jobs"]] == [str(world.job_two)]
    assert body["total"] == 2
    assert _counts(body["totals"])["joined"] == 1


def test_another_tenants_job_is_the_same_404_as_no_job(
    http: TestClient, world: World
) -> None:
    foreign = http.get(f"{V1}/dashboard/summary?job_id={world.foreign_job}")
    missing = http.get(f"{V1}/dashboard/summary?job_id={uuid.uuid4()}")
    assert foreign.status_code == missing.status_code == 404
    assert foreign.json() == missing.json()


def test_the_job_pipeline_strip_agrees_with_the_dashboard(
    http: TestClient, world: World
) -> None:
    strip = http.get(f"{V1}/pipeline/jobs/{world.job_one}/candidate-pipeline").json()
    summary = http.get(f"{V1}/dashboard/summary?job_id={world.job_one}").json()
    assert _counts(strip["stages"]) == _counts(summary["jobs"][0]["stages"])
    assert strip["total"] == summary["total"]


# ── The Candidates table filters ─────────────────────────────────────────────


def _listed(http: TestClient, job: uuid.UUID, query: str = "") -> set[str]:
    response = http.get(f"{V1}/jobs/{job}/candidates{query}")
    assert response.status_code == 200, response.text
    body = response.json()
    ids = {row["link_id"] for row in body["results"]}
    assert body["total"] == len(ids)
    return ids


def test_the_source_filter(http: TestClient, world: World) -> None:
    assert _listed(http, world.job_one, "?source_type=databank") == {str(world.ids["sourced"])}
    assert _listed(http, world.job_one, "?source_type=applied") == {
        str(world.ids[name]) for name in ("applied", "shortlisted", "offered")
    }


def test_the_stage_filter_includes_the_legacy_offer_spelling(
    http: TestClient, world: World
) -> None:
    assert _listed(http, world.job_one, "?status=shortlisted") == {str(world.ids["shortlisted"])}
    assert _listed(http, world.job_one, "?status=offer_extended") == {str(world.ids["offered"])}


def test_the_grade_filter_finds_the_rows_showing_that_word(
    http: TestClient, world: World
) -> None:
    response = http.get(f"{V1}/jobs/{world.job_one}/candidates?ai_match=Highly Matching")
    assert response.status_code == 200, response.text
    rows = response.json()["results"]
    assert [row["link_id"] for row in rows] == [str(world.ids["applied"])]
    assert rows[0]["ai_match_label"] == "Highly Matching"

    partly = _listed(http, world.job_one, "?ai_match=Partly Matching")
    assert partly == {str(world.ids["shortlisted"])}
    # Nobody without a resume check has a grade, so nobody matches Not Matching.
    assert _listed(http, world.job_one, "?ai_match=Not Matching") == set()


def test_filters_combine(http: TestClient, world: World) -> None:
    assert _listed(http, world.job_one, "?source_type=applied&status=applied") == {
        str(world.ids["applied"])
    }


@pytest.mark.parametrize(
    "query", ["?status=nonsense", "?ai_match=Excellent", "?source_type=import"]
)
def test_an_unknown_filter_value_is_refused(
    http: TestClient, world: World, query: str
) -> None:
    assert http.get(f"{V1}/jobs/{world.job_one}/candidates{query}").status_code == 422


def test_a_foreign_jobs_candidates_are_404_whatever_the_filter(
    http: TestClient, world: World
) -> None:
    assert (
        http.get(f"{V1}/jobs/{world.foreign_job}/candidates?source_type=applied").status_code
        == 404
    )

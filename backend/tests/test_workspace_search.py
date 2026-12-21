"""The header search (owner 2026-12-21, W-71) over real Postgres and pg_trgm.

What it must prove: typos still find a job or a candidate; another company's
rows never appear; a recruiter finds only the candidates on jobs assigned to
them, as on the Candidate Dashboard; and the route is capability-gated and
rate limited.
"""
from __future__ import annotations


import pytest
import sqlalchemy as sa
from fastapi.testclient import TestClient

from app.api import search as search_api
from app.api.deps import CurrentUser, get_current_user, get_tenant_db
from app.core.db import tenant_scope
from app.core.security import AUDIENCE_ORG
from app.main import app
from app.models.enums import Role
from tests import comms_world


@pytest.fixture
async def worlds():
    if not await comms_world.reachable():
        pytest.skip("no database reachable -- skipping search tests")
    sessions = comms_world.factory()
    mine, theirs = await comms_world.seed(sessions), await comms_world.seed(sessions)
    async with sessions() as session:
        async with session.begin():
            await comms_world.bypass(session)
            # Their company has a candidate and a job with names close to ours.
            await session.execute(
                sa.text("UPDATE candidates SET full_name = 'Karthik Kumaran' WHERE id = :id"),
                {"id": str(theirs.candidate)},
            )
    try:
        yield mine, theirs
    finally:
        await comms_world.cleanup(sessions, mine)
        await comms_world.cleanup(sessions, theirs)


@pytest.fixture
def http(worlds):
    mine, _ = worlds
    principal: dict = {}
    sessions = comms_world.factory()

    async def _user() -> CurrentUser:
        return principal["user"]

    async def _db():
        async with sessions() as session:
            async with session.begin():
                async with tenant_scope(session, principal["user"].tenant_id):
                    yield session

    def act_as(role: Role) -> None:
        principal["user"] = CurrentUser(
            user_id=mine.recruiter, tenant_id=mine.tenant, role=role, audience=AUDIENCE_ORG
        )

    previous = dict(app.dependency_overrides)
    app.dependency_overrides[get_current_user] = _user
    app.dependency_overrides[get_tenant_db] = _db
    act_as(Role.client)
    try:
        with TestClient(app) as client:
            yield client, act_as
    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(previous)


def test_a_typo_still_finds_the_job_and_the_candidate(worlds, http) -> None:
    mine, _ = worlds
    client, _ = http
    job = client.get("/api/v1/search", params={"q": "backnd enginer"})
    assert job.status_code == 200, job.text
    assert [j["id"] for j in job.json()["jobs"]] == [str(mine.job)]

    person = client.get("/api/v1/search", params={"q": "karthk"}).json()
    assert [c["candidate_id"] for c in person["candidates"]] == [str(mine.candidate)]
    assert person["candidates"][0] == {
        "candidate_id": str(mine.candidate),
        "name": "Karthik Kumar",
        "job_id": str(mine.job),
        "job_title": "Backend Engineer",
    }


def test_another_companys_rows_never_appear(worlds, http) -> None:
    _, theirs = worlds
    client, _ = http
    body = client.get("/api/v1/search", params={"q": "Karthik"}).json()
    found = {c["candidate_id"] for c in body["candidates"]}
    assert str(theirs.candidate) not in found
    jobs = client.get("/api/v1/search", params={"q": "Backend"}).json()["jobs"]
    assert str(theirs.job) not in {j["id"] for j in jobs}


async def test_a_recruiter_finds_only_candidates_on_jobs_assigned_to_them(worlds, http) -> None:
    mine, _ = worlds
    client, act_as = http
    act_as(Role.recruiter)

    def found() -> tuple[list[str], list[str]]:
        people = client.get("/api/v1/search", params={"q": "Karthik"}).json()["candidates"]
        jobs = client.get("/api/v1/search", params={"q": "Backend"}).json()["jobs"]
        return [c["candidate_id"] for c in people], [j["id"] for j in jobs]

    assert found() == ([str(mine.candidate)], [str(mine.job)])
    sessions = comms_world.factory()
    async with sessions() as session:
        async with session.begin():
            await comms_world.bypass(session)
            await session.execute(
                sa.text(
                    "UPDATE job_assignments SET active = false, revoked_at = now() "
                    "WHERE user_id = :u"
                ),
                {"u": str(mine.recruiter)},
            )
    assert found() == ([], [])


def test_wildcards_are_letters_not_patterns(worlds, http) -> None:
    client, _ = http
    body = client.get("/api/v1/search", params={"q": "%_"}).json()
    assert body == {"jobs": [], "candidates": []}


def test_a_one_letter_query_is_refused(worlds, http) -> None:
    client, _ = http
    assert client.get("/api/v1/search", params={"q": "k"}).status_code == 422


def test_the_route_is_capability_gated_and_rate_limited() -> None:
    (route,) = [r for r in search_api.router.routes if getattr(r, "path", None) == ""]
    names = [
        getattr(dependency.call, "__qualname__", "")
        for dependency in route.dependant.dependencies
        if getattr(dependency, "call", None) is not None
    ]
    assert any("rate_limit" in name for name in names), names
    assert any("require_capability" in name for name in names), names


def test_without_a_session_it_is_401() -> None:
    with TestClient(app) as client:
        assert client.get("/api/v1/search", params={"q": "karthik"}).status_code == 401

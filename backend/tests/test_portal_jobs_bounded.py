"""SEC-A09: the New Jobs board is a bounded, paged read with search in SQL.

Over HTTP as a real signed-in candidate, against real Postgres.
"""
from __future__ import annotations

import json
import uuid

import pytest
from fastapi.testclient import TestClient

from app.main import app
from tests.candidate_session import close_candidate_session, create_candidate_session
from tests.portal_fixtures import drop_employer, engine_and_factory, scalar, seed_employer


@pytest.fixture
async def board():
    engine, factory = engine_and_factory()
    employer = await seed_employer(factory, jobs=3)
    candidate = await create_candidate_session(factory)
    token = f"qz{uuid.uuid4().hex[:10]}"
    for job_id in employer.job_ids:
        await scalar(
            factory, "UPDATE jobs SET title = :t WHERE id = :j RETURNING id",
            t=f"{token} Analyst", j=str(job_id),
        )
    skill = f"sk{uuid.uuid4().hex[:10]}"
    await scalar(
        factory, "UPDATE jobs SET jd_json = CAST(:jd AS jsonb) WHERE id = :j RETURNING id",
        jd=json.dumps({"skills": [{"name": skill.upper()}]}), j=str(employer.job_ids[2]),
    )
    try:
        yield employer, candidate, token, skill
    finally:
        await drop_employer(factory, employer)
        await close_candidate_session(factory, candidate)
        await engine.dispose()


def _get(candidate, path: str, **params):
    with TestClient(app, cookies=candidate.cookies()) as http:
        return http.get(path, params=params, headers=candidate.headers())


async def test_search_pages_through_every_match_once(board) -> None:
    employer, candidate, token, _skill = board
    first = _get(candidate, "/api/v1/portal/jobs", search=token, limit=2)
    assert first.status_code == 200, first.text
    body = first.json()
    assert len(body["jobs"]) == 2 and body["next_cursor"]

    second = _get(candidate, "/api/v1/portal/jobs", search=token, limit=2,
                  cursor=body["next_cursor"])
    assert second.status_code == 200, second.text
    rest = second.json()
    assert rest["next_cursor"] is None
    seen = [job["id"] for job in body["jobs"] + rest["jobs"]]
    assert sorted(seen) == sorted(str(j) for j in employer.job_ids)


async def test_search_reaches_the_jd_skills_in_sql(board) -> None:
    employer, candidate, _token, skill = board
    response = _get(candidate, "/api/v1/portal/jobs", search=skill)
    assert response.status_code == 200, response.text
    assert [job["id"] for job in response.json()["jobs"]] == [str(employer.job_ids[2])]


async def test_the_page_size_has_a_ceiling_and_a_bad_cursor_is_refused(board) -> None:
    _employer, candidate, token, _skill = board
    assert _get(candidate, "/api/v1/portal/jobs", limit=1000).status_code == 422
    assert _get(candidate, "/api/v1/portal/jobs", search=token, cursor="nope").status_code == 422
    naive = "2026-01-01T00:00:00|" + str(uuid.uuid4())
    assert _get(candidate, "/api/v1/portal/jobs", all_jobs="true", cursor=naive).status_code == 422

"""The 30 days start at publishing, and a resume goes onto a published job only
(change document 2026-12-31, section 12), over the real routes and database."""
from __future__ import annotations

import pathlib
import re
import uuid
from datetime import timedelta

import pytest

from app.core.db import get_engine
from app.services import job_posting
from tests import comms_world
from tests import job_setup_api_fixtures as http
from tests import skills_fixtures as fx
from tests.candidate_session import close_candidate_session, create_candidate_session
from tests.test_job_publish_gate import SAVED_SKILLS
from tests.test_sourced_links import install_uploads, sourced

APP = pathlib.Path(__file__).resolve().parents[1] / "app"


@pytest.fixture
async def world(monkeypatch):
    uploads = install_uploads(monkeypatch)
    w = await fx.seed(skills=SAVED_SKILLS, saved=True, lifecycle_state="FINALIZED")
    await http.demo(w)
    await http.confirm_agreed_results(w)
    w.uploads = uploads
    yield w
    await http.sql(
        w, "DELETE FROM candidates WHERE id IN (SELECT candidate_id FROM job_candidate_links "
        "WHERE tenant_id = :t)", t=w.tenant,
    )
    await http.sql(w, "UPDATE jobs SET previous_job_id = NULL WHERE tenant_id = :t", t=w.tenant)
    await http.drop(w)
    # The public routes use the app's own pool, which belongs to this test's loop.
    await get_engine().dispose()


async def _uploads(api, w, job) -> list:
    """One resume through each route that puts one on a job."""
    single = await api.http.post(
        f"/api/v1/candidates/jobs/{job}/upload-resume",
        data={"email": f"{uuid.uuid4().hex[:10]}@found.test",
              "resume_upload_id": sourced(w.uploads)},
    )
    bulk = await api.http.post(
        f"{http.JOBS}/{job}/candidates/databank", data={"upload_ids": [sourced(w.uploads)]}
    )
    return [single, bulk]


async def _links(job) -> int:
    (row,) = await http.read("SELECT count(*) AS n FROM job_candidate_links WHERE job_id = :j", j=job)
    return row["n"]


async def test_the_30_days_run_from_publishing_not_from_creation(world) -> None:
    w = world
    await http.sql(
        w, "UPDATE jobs SET created_at = now() - interval '40 days', "
        "posting_start_date = now() - interval '40 days' WHERE id = :j", j=w.job,
    )
    async with http.api(w) as api:
        draft = (await api.http.get(f"{http.JOBS}/{w.job}")).json()
        published = await api.http.post(f"{http.JOBS}/{w.job}/publish")
    assert draft["validity_state"] == "draft" and draft["posting_start_date"] is None
    assert published.status_code == 200, published.text
    (job,) = await http.read(
        "SELECT created_at, ratified_at, posting_start_date, posting_end_date FROM jobs WHERE id = :j",
        j=w.job,
    )
    assert job["posting_start_date"] == job["ratified_at"]
    assert job["posting_end_date"] - job["ratified_at"] == timedelta(days=30)
    assert job["ratified_at"] - job["created_at"] > timedelta(days=39)
    assert published.json()["validity_sentence"] == "30 days left for this job"


@pytest.mark.parametrize("lifecycle", ["DRAFT", "FINALIZED"])
async def test_an_unpublished_job_refuses_every_resume_and_a_published_one_takes_it(
    world, lifecycle
) -> None:
    w = world
    await http.sql(w, "UPDATE jobs SET lifecycle_state = :s WHERE id = :j", s=lifecycle, j=w.job)
    async with http.api(w) as api:
        for refused in await _uploads(api, w, w.job):
            assert (refused.status_code, refused.json()["detail"]) == (
                409, job_posting.UPLOAD_UNPUBLISHED_DETAIL,
            )
        assert await _links(w.job) == 0
        await http.sql(w, "UPDATE jobs SET lifecycle_state = 'FINALIZED' WHERE id = :j", j=w.job)
        assert (await api.http.post(f"{http.JOBS}/{w.job}/publish")).status_code == 200
        for taken in await _uploads(api, w, w.job):
            assert taken.status_code == 201, taken.text
    assert await _links(w.job) == 2


async def test_a_job_activated_as_new_refuses_resumes_until_it_is_published(world) -> None:
    w = world
    async with http.api(w) as api:
        assert (await api.http.post(f"{http.JOBS}/{w.job}/publish")).status_code == 200
        await http.sql(
            w, "UPDATE jobs SET posting_start_date = now() - interval '31 days', "
            "ratified_at = now() - interval '31 days' WHERE id = :j", j=w.job,
        )
        activated = await api.http.post(f"{http.JOBS}/{w.job}/activate-as-new")
        assert activated.status_code == 201, activated.text
        new_job = uuid.UUID(activated.json()["id"])
        for refused in await _uploads(api, w, new_job):
            assert (refused.status_code, refused.json()["detail"]) == (
                409, job_posting.UPLOAD_UNPUBLISHED_DETAIL,
            )
        published = await api.http.post(f"{http.JOBS}/{new_job}/publish")
        assert published.json()["validity_sentence"] == "30 days left for this job"
        for taken in await _uploads(api, w, new_job):
            assert taken.status_code == 201, taken.text


async def test_nobody_applies_to_an_unpublished_job(world) -> None:
    """The public application: the job does not exist for a candidate yet."""
    import httpx

    from app.main import app

    person = await create_candidate_session(comms_world.factory())
    try:
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test", cookies=person.cookies()
        ) as client:
            applied = await client.post(
                f"/api/v1/portal/jobs/{world.job}/apply", data={"validation": "{}"},
                headers=person.headers(activity=True),
            )
            public = await client.get(f"{http.JOBS}/{world.job}/public")
    finally:
        await close_candidate_session(comms_world.factory(), person)
    assert (applied.status_code, applied.json()["detail"]) == (404, "Job not found")
    assert public.status_code == 404
    assert await _links(world.job) == 0


def test_these_are_all_the_ways_onto_a_job() -> None:
    """A new way to put a person on a job must ask `upload_refusal` too, or be
    the candidate's own application or the activation of a new job."""
    made = re.compile(r"\bJobCandidateLink\(\n|INSERT INTO job_candidate_links")
    found = {
        path.relative_to(APP).as_posix()
        for path in APP.rglob("*.py")
        if "scripts" not in path.parts and made.search(path.read_text(encoding="utf-8"))
    }
    assert found == {
        "api/candidates.py", "api/jobs.py", "api/portal.py", "services/job_lifecycle.py",
    }
    for route in ("api/candidates.py", "api/jobs.py"):
        assert "job_posting.upload_refusal(job)" in (APP / route).read_text(encoding="utf-8")

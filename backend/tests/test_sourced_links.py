"""A resume the recruitment team puts on a job enters at `sourced`, with its
history row, through the real routes (audit Part 1 #5, PLAN-p2 test 9).

The single recruiter upload recorded the person as `applied` with no history;
the databank bulk upload set `sourced` by hand and wrote no `pipeline_status`
row. Both now go through `hiring_pipeline.start_sourced`, and both dispatch the
parse only after the request commits (`dispatch_after_commit`). Every
stored-state assertion reads from a SECOND connection after the response.

Mutation checks recorded in the Phase 2 WP-B report: replacing
`start_sourced` with a bare `session.add` in the single upload fails
`test_the_single_upload_enters_at_sourced_with_one_history_row`; in the bulk
upload, `test_the_databank_upload_enters_at_sourced_with_one_history_row`.
"""
from __future__ import annotations

import uuid
from types import SimpleNamespace

import pytest
from sqlalchemy import text

from app.core.db import superadmin_scope
from app.services import hiring_pipeline
from app.services.projects import reading
from app.workers import dispatch
from tests import fake_s3
from tests import job_setup_api_fixtures as fxapi
from tests import skills_fixtures as fx
from tests.direct_upload_fixtures import FakeUploads
from tests.project_fixtures import pdf_bytes

PDF = pdf_bytes()


def install_uploads(monkeypatch) -> FakeUploads:
    """Resumes already uploaded straight to storage and checked on arrival
    (rebuild phase 3, task 3.7); the bytes sit in a fake store, because the
    data bank reads each one back for its contact details."""
    return FakeUploads(store=fake_s3.install(monkeypatch)).install(monkeypatch)


def sourced(uploads: FakeUploads, data: bytes = PDF, filename: str = "cv.pdf") -> str:
    return uploads.add("sourced-resume", data, filename, "application/pdf")


@pytest.fixture
async def world(monkeypatch):
    uploads = install_uploads(monkeypatch)
    w = await fx.seed(saved=True)
    async with fx.sessions()() as session:
        async with session.begin():
            async with superadmin_scope(session):
                await session.execute(
                    text(
                        "UPDATE jobs SET ratified_at = now(), status = 'ratified', "
                        "lifecycle_state = 'PUBLISHED' WHERE id = :j"
                    ),
                    {"j": w.job},
                )
    w.uploads = uploads
    try:
        yield w
    finally:
        async with fx.sessions()() as session:
            async with session.begin():
                async with superadmin_scope(session):
                    await session.execute(
                        text(
                            "DELETE FROM candidates WHERE id IN (SELECT candidate_id "
                            "FROM job_candidate_links WHERE job_id = :j)"
                        ),
                        {"j": w.job},
                    )
        await fx.drop(w)


async def _links(job_id: uuid.UUID) -> list[dict]:
    async with fx.sessions()() as session:
        async with superadmin_scope(session):
            links = (
                await session.execute(
                    text(
                        "SELECT id, status, source_type, current_stage, profile_id "
                        "FROM job_candidate_links WHERE job_id = :j"
                    ),
                    {"j": job_id},
                )
            ).mappings().all()
            out = []
            for link in links:
                history = (
                    await session.execute(
                        text(
                            "SELECT status, set_by, remarks FROM pipeline_status "
                            "WHERE job_candidate_link_id = :l"
                        ),
                        {"l": link["id"]},
                    )
                ).all()
                out.append({**dict(link), "history": [tuple(h) for h in history]})
    return out


async def test_the_single_upload_enters_at_sourced_with_one_history_row(world) -> None:
    async with fxapi.api(world) as api:
        response = await api.http.post(
            f"/api/v1/candidates/jobs/{world.job}/upload-resume",
            data={
                "email": f"{uuid.uuid4().hex[:10]}@found.test",
                "full_name": "Found Person",
                "resume_upload_id": sourced(world.uploads),
            },
        )
        names = dispatch.recorded_names()
    assert response.status_code == 201, response.text
    [link] = await _links(world.job)
    assert (link["status"], link["source_type"]) == ("sourced", "sourced")
    assert link["current_stage"] == hiring_pipeline.STAGE_LABELS[hiring_pipeline.SOURCED]
    assert len(link["history"]) == 1
    status, set_by, _remarks = link["history"][0]
    assert (status, set_by) == ("sourced", world.client)
    assert names == ["pickready.parse_resume"], "dispatched after the commit, and only the parse"


async def test_the_databank_upload_enters_at_sourced_with_one_history_row(world) -> None:
    async with fxapi.api(world) as api:
        response = await api.http.post(
            f"/api/v1/jobs/{world.job}/candidates/databank",
            data={
                "upload_ids": [
                    sourced(world.uploads, pdf_bytes("one"), "one.pdf"),
                    sourced(world.uploads, pdf_bytes("two"), "two.pdf"),
                ]
            },
        )
        names = dispatch.recorded_names()
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["created"] == 2, body
    links = await _links(world.job)
    assert len(links) == 2
    for link in links:
        assert (link["status"], link["source_type"]) == ("sourced", "databank")
        assert [(h[0], h[1]) for h in link["history"]] == [("sourced", world.client)]
    assert names == ["pickready.parse_resume", "pickready.parse_resume"], (
        "one parse per file, after the commit, and no job-wide AI Matching run"
    )


async def test_one_bad_file_costs_that_file_and_not_the_batch(world, monkeypatch) -> None:
    from app.api import jobs as jobs_api

    real = jobs_api._store_one_databank_resume
    calls = {"n": 0}

    async def flaky(session, user, job, upload_id, reader):
        calls["n"] += 1
        result = await real(session, user, job, upload_id, reader)
        if calls["n"] == 1:
            raise RuntimeError("the first file broke after writing its rows")
        return result

    monkeypatch.setattr(jobs_api, "_store_one_databank_resume", flaky)
    async with fxapi.api(world) as api:
        response = await api.http.post(
            f"/api/v1/jobs/{world.job}/candidates/databank",
            data={
                "upload_ids": [
                    sourced(world.uploads, pdf_bytes("one"), "one.pdf"),
                    sourced(world.uploads, pdf_bytes("two"), "two.pdf"),
                ]
            },
        )
    assert response.status_code == 201, response.text
    assert response.json()["created"] == 1
    links = await _links(world.job)
    assert len(links) == 1, "the broken file's rows rolled back with its savepoint"


async def test_a_batch_that_runs_out_of_time_keeps_what_it_stored(world, monkeypatch) -> None:
    """A fake clock: each file takes 30 seconds to read."""
    from app.api import jobs as jobs_api

    assert jobs_api.DATABANK_SECONDS + 30 < 120, "the request itself ends at 120 seconds"
    now = [1000.0]
    monkeypatch.setattr(jobs_api, "time", SimpleNamespace(monotonic=lambda: now[0]))

    def slow(self, part, data, filename):
        now[0] += 30
        return {"text": f"{filename}@found.test"}

    monkeypatch.setattr(reading.Reader, "document", slow)
    names = [f"cv{n}.pdf" for n in range(5)]
    async with fxapi.api(world) as api:
        response = await api.http.post(
            f"/api/v1/jobs/{world.job}/candidates/databank",
            data={"upload_ids": [sourced(world.uploads, pdf_bytes(name), name) for name in names]},
        )
        queued = dispatch.recorded_names()
    assert response.status_code == 201, response.text
    body = response.json()
    assert [row["ok"] for row in body["results"]] == [True, True, True, False, False]
    assert [row["error"] for row in body["results"][3:]] == [jobs_api.NOT_REACHED] * 2
    assert (body["received"], body["created"], body["failed"]) == (5, 3, 2)
    assert len(await _links(world.job)) == 3
    assert queued == ["pickready.parse_resume"] * 3


def test_a_sourced_link_applies_or_is_sent_the_assessment_and_nothing_else() -> None:
    """Build document 2026-12-27, section 10: Send assessments reaches databank
    candidates too. A decision still never does."""
    assert hiring_pipeline.allowed_transitions(hiring_pipeline.SOURCED) >= {
        hiring_pipeline.APPLIED
    }
    assert hiring_pipeline.can_transition(
        hiring_pipeline.SOURCED, hiring_pipeline.ASSESSMENT_INVITED
    )
    assert not hiring_pipeline.can_transition(
        hiring_pipeline.SOURCED, hiring_pipeline.SHORTLISTED
    )


async def test_start_sourced_refuses_a_link_that_already_exists(world) -> None:
    from app.models import JobCandidateLink

    async with fx.sessions()() as session:
        await session.begin()
        async with superadmin_scope(session):
            cand = uuid.uuid4()
            await session.execute(
                text("INSERT INTO candidates (id, full_name, email) VALUES (:c, 'X', :e)"),
                {"c": cand, "e": f"{cand}@x.test"},
            )
            link = JobCandidateLink(
                tenant_id=world.tenant, job_id=world.job, candidate_id=cand, source="fresh"
            )
            session.add(link)
            await session.flush()
            with pytest.raises(ValueError, match="already exists"):
                await hiring_pipeline.start_sourced(session, link)
        await session.rollback()

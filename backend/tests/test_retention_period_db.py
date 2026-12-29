"""The keep-period answer against the real database and the real routes
(owner 2026-12-29, B2 and B3): saved and changed by the candidate with every
act kept, read by the candidates list and the Consent box under RLS, and
refused across candidates and tenants. The candidate uses a real session.
"""
from __future__ import annotations

import uuid

import pytest
from sqlalchemy import text

from app.core.db import tenant_scope
from app.services import job_candidates, retention_period
from tests import conversation_world as cw
from tests.candidate_session import close_candidate_session, create_candidate_session

URL = "/api/v1/portal/me/retention-periods"


@pytest.fixture
async def people():
    if not await cw.reachable():
        pytest.skip("no database reachable")
    factory = cw.sessions()
    first = await create_candidate_session(factory)
    second = await create_candidate_session(factory)
    try:
        yield first, second
    finally:
        await close_candidate_session(factory, first)
        await close_candidate_session(factory, second)


def _mine(body: dict, link: uuid.UUID) -> dict:
    (row,) = [row for row in body["applications"] if row["link_id"] == str(link)]
    return row


async def test_the_candidate_answers_changes_and_every_act_is_kept(people) -> None:
    candidate, other = people
    factory = cw.sessions()
    world = await cw.seed(factory, candidate_id=candidate.candidate_id)
    elsewhere = await cw.seed(factory, candidate_id=other.candidate_id)
    try:
        with cw.client(candidate) as http:
            shown = http.get(URL)
            first = http.put(f"{URL}/{world.link}", json={"period": "3_months"})
            changed = http.put(f"{URL}/{world.link}", json={"period": "none"})
            wrong = http.put(f"{URL}/{world.link}", json={"period": "1_year"})
            not_mine = http.put(f"{URL}/{elsewhere.link}", json={"period": "6_months"})
            missing = http.put(f"{URL}/{uuid.uuid4()}", json={"period": "6_months"})
        assert shown.status_code == 200, shown.text
        body = shown.json()
        assert body["question"] == retention_period.question()
        assert body["note"] == "The period starts on the day the job closes."
        assert [o["label"] for o in body["options"]] == ["Do not keep", "3 months", "6 months"]
        # Nothing chosen in advance.
        assert _mine(body, world.link)["period"] is None
        assert str(elsewhere.link) not in {row["link_id"] for row in body["applications"]}
        assert first.status_code == 200 and _mine(first.json(), world.link)["period"] == "3_months"
        assert changed.status_code == 200 and _mine(changed.json(), world.link)["period"] == "none"
        assert wrong.status_code == 422
        assert not_mine.status_code == 404 and missing.status_code == 404

        rows = await cw.committed(
            factory,
            "SELECT period, question, records, version, tenant_id FROM retention_period_events "
            "WHERE job_candidate_link_id = :l ORDER BY recorded_at",
            l=str(world.link),
        )
        assert [row[0] for row in rows] == ["3_months", "none"]
        assert rows[0][1] == retention_period.question()
        assert rows[0][2] == ["V-HINT report", "interview answers", "background verification"]
        assert {row[3] for row in rows} == {1} and {row[4] for row in rows} == {world.tenant}
        assert not await cw.committed(
            factory,
            "SELECT 1 FROM retention_period_events WHERE job_candidate_link_id = :l",
            l=str(elsewhere.link),
        )
        audit = await cw.committed(
            factory,
            "SELECT count(*) FROM audit_log WHERE action = 'candidate_retention_period_saved' "
            "AND target_id = :l",
            l=str(world.link),
        )
        assert audit[0][0] == 2

        # The company reads it under its own tenant only.
        async with factory() as s:
            async with s.begin():
                async with tenant_scope(s, elsewhere.tenant):
                    seen = (
                        await s.execute(
                            text("SELECT count(*) FROM retention_period_events WHERE job_candidate_link_id = :l"),
                            {"l": str(world.link)},
                        )
                    ).scalar_one()
        assert seen == 0
        async with factory() as s:
            async with s.begin():
                async with tenant_scope(s, world.tenant):
                    box = await retention_period.consent_box(s, world.link)
                    page = await job_candidates.ranked_candidates(s, world.job)
        # The job is open: the period is not shown anywhere.
        assert box["label"] == "Consent given"
        assert box["period"] is None and box["delete_by"] is None
        assert box["statement"] == retention_period.question()
        assert box["consented_at"] is not None
        (row,) = [row for row in page.rows if row["link_id"] == world.link]
        assert row["consent_label"] == "Consent given"

        # Closed within its 30 days: the close can still be removed, so nothing shows.
        await cw.committed(
            factory,
            "UPDATE jobs SET posting_start_date = now() - interval '2 days', closed_at = now() "
            "WHERE id = :j RETURNING id",
            j=str(world.job),
        )
        async with factory() as s:
            async with s.begin():
                async with tenant_scope(s, world.tenant):
                    box = await retention_period.consent_box(s, world.link)
                    page = await job_candidates.ranked_candidates(s, world.job)
        assert (box["label"], box["period"], box["delete_by"]) == ("Consent given", None, None)
        (row,) = [row for row in page.rows if row["link_id"] == world.link]
        assert row["consent_label"] == "Consent given"

        # The records are purged: the close is final and the period shows.
        await cw.committed(
            factory, "UPDATE jobs SET assessment_purged_at = now() WHERE id = :j RETURNING id", j=str(world.job)
        )
        async with factory() as s:
            async with s.begin():
                async with tenant_scope(s, world.tenant):
                    box = await retention_period.consent_box(s, world.link)
                    page = await job_candidates.ranked_candidates(s, world.job)
        assert box["period"] == "Do not keep"
        assert box["label"] == f"Delete by {box['delete_by'].day} {box['delete_by']:%b %Y}"
        (row,) = [row for row in page.rows if row["link_id"] == world.link]
        assert row["consent_label"] == box["label"]
    finally:
        await cw.cleanup(factory, world)
        await cw.cleanup(factory, elsewhere)


async def test_an_unanswered_application_is_pending_then_not_asked(people) -> None:
    candidate, _other = people
    factory = cw.sessions()
    world = await cw.seed(factory, candidate_id=candidate.candidate_id)
    try:
        async with factory() as s:
            async with s.begin():
                async with tenant_scope(s, world.tenant):
                    assert (await retention_period.consent_box(s, world.link))["label"] == "Consent pending"
        await cw.committed(
            factory,
            "UPDATE assessment_conversations SET started_at = now() WHERE id = :c RETURNING id",
            c=str(world.conversation),
        )
        async with factory() as s:
            async with s.begin():
                async with tenant_scope(s, world.tenant):
                    box = await retention_period.consent_box(s, world.link)
        assert (box["label"], box["period"], box["consented_at"]) == ("Not asked", None, None)
    finally:
        await cw.cleanup(factory, world)

"""Closing a role tells its live applicants, once each.

Real Postgres and the real routes; no email is sent: the outbox row is what is
asserted, read back from a second connection.
"""
from __future__ import annotations

import asyncio
import uuid

import pytest

from tests import job_setup_api_fixtures as http
from tests import skills_fixtures as fx

SKILLS = [
    ("must_have", "Python", True, "sutra", None, "Shipped a Python service."),
    ("behavioural", "Ownership", True, "sutra", None, "Owned an incident end to end."),
]


@pytest.fixture
async def world():
    w = await fx.seed(skills=SKILLS, saved=True, lifecycle_state="FINALIZED")
    await http.confirm_agreed_results(w)
    yield w
    await http.drop(w)


async def _applicant(w: fx.World, status: str) -> tuple[uuid.UUID, uuid.UUID]:
    candidate, link = uuid.uuid4(), uuid.uuid4()
    await http.sql(
        w, "INSERT INTO candidates (id, full_name, email, consent_databank, created_at) "
        "VALUES (:c, 'John Doe', :e, false, now() - interval '1 day')",
        c=candidate, e=f"{candidate.hex[:10]}@example.com",
    )
    await http.sql(
        w, "INSERT INTO job_candidate_links (id, tenant_id, job_id, candidate_id, source, status) "
        "VALUES (:l, :t, :j, :c, 'fresh', :s)",
        l=link, t=w.tenant, j=w.job, c=candidate, s=status,
    )
    return candidate, link


async def test_closing_a_role_emails_each_live_applicant_once(world) -> None:
    from app.workers.tasks_closure import send_closure_emails

    w = world
    _c1, applied = await _applicant(w, "applied")
    await _applicant(w, "rejected")
    await _applicant(w, "sourced")
    async with http.api(w) as api:
        assert (await api.http.post(f"{http.JOBS}/{w.job}/publish")).status_code == 200
        closed = await api.http.post(f"{http.JOBS}/{w.job}/close", json={"reason": "Filled"})
        assert closed.status_code == 200, closed.text
        (task,) = http.recorded("pickready.send_closure_emails")
        await asyncio.to_thread(send_closure_emails, *task.args)
        await asyncio.to_thread(send_closure_emails, *task.args)
    rows = await http.read(
        "SELECT job_candidate_link_id FROM email_log WHERE job_id = :j "
        "AND email_type = 'application_closed'", j=w.job,
    )
    assert rows == [{"job_candidate_link_id": applied}]

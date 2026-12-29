"""A closed job's BGV is kept for the candidate and never reopened to the company.

B1 of the owner change document of 2026-12-29 keeps background verification
after the thirty day purge. Every company path to a job's run-bound BGV data
goes through the closure gate (`job_assessment_retention.require_bgv_readable`
and `BGV_ON_OPEN_JOB_SQL`): the employer thread, its attachment, the
verification routes and the email log. The reply notice to the company stops
too. Real routes over real Postgres; see `job_access_world`.
"""
from __future__ import annotations

import asyncio
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import text

from app.core.db import superadmin_scope
from tests.dashboard_world import caller, no_permission_cache  # noqa: F401
from tests.job_access_world import API, World, sessions, sql, world  # noqa: F401


def _run_thread(w: World) -> dict[str, uuid.UUID]:
    """A run-bound verification of the job, its employer thread, a message with
    a file, and the request mail to the previous employer."""
    ids = {name: uuid.uuid4() for name in
           ("employment", "run", "verification", "thread", "message", "attachment", "mail")}
    sql("INSERT INTO candidate_employments (id, candidate_id, employer_name, designation, "
        " started_on, ended_on, hr_name, hr_email) VALUES (:id, :c, 'Old Co', 'Engineer', "
        " '2020-01-01', '2022-01-01', 'HR', 'hr@example.com')", id=ids["employment"], c=w.candidate)
    sql("INSERT INTO bgv_runs (id, tenant_id, job_candidate_link_id, job_id, candidate_id, "
        " day0_at, window_ends_at) VALUES (:id, :t, :l, :j, :c, now() - interval '2 days', "
        " now() + interval '5 days')",
        id=ids["run"], t=w.tenant, l=w.link, j=w.job, c=w.candidate)
    sql("INSERT INTO bgv_verifications (id, tenant_id, candidate_id, candidate_employment_id, "
        " bgv_run_id, status, created_at) VALUES (:id, :t, :c, :e, :r, 'pending', now())",
        id=ids["verification"], t=w.tenant, c=w.candidate, e=ids["employment"], r=ids["run"])
    sql("INSERT INTO conversations (id, tenant_id, kind, subject, status, candidate_id, "
        " bgv_verification_id, thread_token, last_message_at, created_at) "
        "VALUES (:id, :t, 'bgv', 'Old Co', 'open', :c, :v, :tok, now(), now())",
        id=ids["thread"], t=w.tenant, c=w.candidate, v=ids["verification"], tok=uuid.uuid4().hex)
    sql("UPDATE bgv_verifications SET conversation_id = :th WHERE id = :v",
        th=ids["thread"], v=ids["verification"])
    sql("INSERT INTO conversation_messages (id, conversation_id, tenant_id, author_party, "
        " body, channel) VALUES (:id, :th, :t, 'recruiter', 'Please confirm.', 'chat')",
        id=ids["message"], th=ids["thread"], t=w.tenant)
    sql("INSERT INTO conversation_attachments (id, message_id, tenant_id, object_key, "
        " filename, content_type, size_bytes) VALUES (:id, :m, :t, 'bgv/letter.pdf', "
        " 'letter.pdf', 'application/pdf', 10)", id=ids["attachment"], m=ids["message"], t=w.tenant)
    sql("INSERT INTO email_log (id, tenant_id, job_id, candidate_id, email_type, "
        " recipient_email, subject, body, bgv_verification_id) VALUES (:id, :t, :j, :c, "
        " 'bgv_verification', 'hr@example.com', 'Verification', 'Please confirm', :v)",
        id=ids["mail"], t=w.tenant, j=w.job, c=w.candidate, v=ids["verification"])
    return ids


def _close(w: World) -> None:
    sql("UPDATE jobs SET closed_at = now(), assessment_purge_due_at = now() + interval '30 days' "
        "WHERE id = :j", j=w.job)


def _company_reads(w: World, ids: dict[str, uuid.UUID]) -> dict[str, object]:
    thread = str(ids["thread"])
    listed = [row["id"] for row in w.call("bgv", "GET", f"{API}/conversations").json()]
    mail = w.call("owner", "GET", f"{API}/emails", params={"job_id": str(w.job)})
    assert mail.status_code == 200, mail.text
    return {
        "messages": w.status("bgv", "GET", f"{API}/conversations/{thread}/messages"),
        "listed": thread in listed,
        "attachment": w.status("bgv", "GET", f"{API}/conversations/attachments/"
                               f"{ids['attachment']}/url"),
        "draft": w.status("bgv", "POST", f"{API}/bgv/verifications/{ids['verification']}/draft"),
        "mail": str(ids["mail"]) in [row["id"] for row in mail.json()],
    }


def test_a_closed_jobs_bgv_is_refused_to_the_company_and_kept_for_the_candidate(
    world: World, monkeypatch
) -> None:
    from app.api.bgv import _history_out
    from app.services import object_storage

    monkeypatch.setattr(object_storage, "presigned_get_url", lambda key, **kw: "https://u")
    world.assign("bgv", "bgv_officer")
    ids = _run_thread(world)

    # Positive control: the job is live, so every company path reads it.
    assert _company_reads(world, ids) == {
        "messages": 200, "listed": True, "attachment": 200, "draft": 200, "mail": True,
    }
    _close(world)
    assert _company_reads(world, ids) == {
        "messages": 410, "listed": False, "attachment": 410, "draft": 410, "mail": False,
    }

    async def _candidate_view():
        async with sessions()() as session:
            async with superadmin_scope(session):
                history = await _history_out(session, world.candidate)
                kept = (await session.execute(text(
                    "SELECT count(*) FROM bgv_verifications WHERE id = :v"),
                    {"v": str(ids["verification"])})).scalar_one()
                return [e.employer_name for e in history.employments], kept

    assert asyncio.run(_candidate_view()) == (["Old Co"], 1)


def test_the_sweep_does_not_notify_the_company_of_a_closed_jobs_reply(world: World) -> None:
    from app.services import bgv_runs

    ids = _run_thread(world)
    sql("UPDATE bgv_verifications SET responded_at = now() - interval '2 hours' WHERE id = :v",
        v=ids["verification"])
    _close(world)

    async def _sweep() -> None:
        async with sessions()() as session, session.begin():
            async with superadmin_scope(session):
                await bgv_runs.sweep(session, now=datetime.now(timezone.utc) + timedelta(hours=1))

    asyncio.run(_sweep())
    [row] = sql("SELECT responded_at, notice_sent_at FROM bgv_verifications WHERE id = :v",
                v=ids["verification"])
    # The reply stays recorded for the candidate; the stamp makes the sweep converge.
    assert row["responded_at"] is not None and row["notice_sent_at"] is not None
    notices = "SELECT count(*) AS n FROM email_log WHERE job_id = :j AND email_type = 'bgv_notice'"
    assert sql(notices, j=world.job) == [{"n": 0}]
    asyncio.run(_sweep())
    assert sql(notices, j=world.job) == [{"n": 0}]


def test_bgv_mail_with_no_job_is_still_its_runs_and_new_mail_names_the_job(
    world: World,
) -> None:
    """A row written before the job was stored on BGV mail: job_id NULL, bound
    to a run's verification. A company-wide findings holder sees it while the
    job is open and not after it closes. New mail names the run's job."""
    from app.services import bgv_delivery

    ids = _run_thread(world)
    sql("UPDATE email_log SET job_id = NULL WHERE id = :m", m=ids["mail"])

    def listed() -> bool:
        mail = world.call("owner", "GET", f"{API}/emails")
        assert mail.status_code == 200, mail.text
        return str(ids["mail"]) in [row["id"] for row in mail.json()]

    assert listed() is True
    _close(world)
    assert listed() is False

    async def _record() -> uuid.UUID:
        async with sessions()() as session, session.begin():
            async with superadmin_scope(session):
                return await bgv_delivery.record_outbound(
                    session, tenant_id=world.tenant, verification_id=ids["verification"],
                    candidate_id=world.candidate, recipient="hr@example.com",
                    subject="Verification", body="Please confirm",
                    generated_by_ai=False, edited_by_human=True,
                )

    log_id = asyncio.run(_record())
    [row] = sql("SELECT job_id, job_candidate_link_id FROM email_log WHERE id = :i", i=log_id)
    assert (row["job_id"], row["job_candidate_link_id"]) == (world.job, world.link)

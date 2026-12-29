"""Phase 4 steps 5 to 7: download consent (V-13, V-21), the BGV run's days
(V-12) and removal after closure (V-21, V-31)."""
from __future__ import annotations

import asyncio
import uuid
from datetime import date, datetime, timedelta, timezone

import pytest
from sqlalchemy import text

from app.services import bgv_runs, erasure, report_access
from tests.recording_world import World, cleanup, factory_or_skip, seed

DAY0 = datetime(2026, 12, 1, 9, 0, tzinfo=timezone.utc)


def _day(day: float) -> datetime:
    return DAY0 + timedelta(days=day)


# ── The BGV days, pure ───────────────────────────────────────────────────────


def _due(sent: list[float], now: float, **flags: bool) -> bool:
    return bgv_runs.request_due(
        day0=DAY0,
        sent=[_day(d) for d in sent],
        now=_day(now),
        responded=flags.get("responded", False),
        bounced=flags.get("bounced", False),
        stopped=flags.get("stopped", False),
    )


def test_requests_go_on_days_three_and_six_and_never_after_the_window() -> None:
    assert not _due([0], 2.9)
    assert _due([0], 3)
    assert not _due([0, 3], 5.9)
    assert _due([0, 3], 6)
    assert _due([0], 6.5)  # a late sweep sends one request, not two
    assert not _due([0, 6.5], 6.6)
    assert not _due([0, 3], 7)
    for flag in ("responded", "bounced", "stopped"):
        assert not _due([0], 3, **{flag: True})


def test_notices_combine_and_the_summary_goes_on_day_eight() -> None:
    first = _day(1)
    assert not bgv_runs.notice_due([first], first + timedelta(minutes=29))
    assert bgv_runs.notice_due([first, first + timedelta(minutes=29)],
                               first + timedelta(minutes=30))
    summary = dict(day0=DAY0, summary_sent=False, stopped=False)
    assert not bgv_runs.summary_due(**summary, now=_day(7.9))
    assert bgv_runs.summary_due(**summary, now=_day(8))
    assert not bgv_runs.summary_due(day0=DAY0, summary_sent=False, stopped=True, now=_day(9))
    assert bgv_runs.is_late(_day(7.1), DAY0) and not bgv_runs.is_late(_day(6.9), DAY0)


def test_the_words_a_person_reads() -> None:
    word = bgv_runs.employer_word
    assert word(responded=False, status=None, delivery=None, stopped=False) == "Awaiting response"
    assert word(responded=False, status=None, delivery=None, stopped=True) == "Stopped at job closure"
    assert word(responded=True, status="verified", delivery=None, stopped=True) == "Employer confirmed"


# ── Download, pure ───────────────────────────────────────────────────────────


def _facts(**over: object) -> report_access.AccessFacts:
    base = dict(
        report_download=report_access.CONSENTED,
        request_status=None,
        decided_at=_day(-1),
        job_purge_due_at=None,
    )
    return report_access.AccessFacts(**{**base, **over})


def test_a_consented_download_is_open_at_once_and_ends_with_the_window() -> None:
    """W-95, W-96: no waiting day. The closure window of V-21 still ends it."""
    assert report_access.sharing(_facts(), _day(-1)).download is None
    panel = report_access.panel(_facts(), _day(-1))
    assert panel["access"]["download_open"] and panel["access"]["message"] is None
    closed = _facts(job_purge_due_at=_day(32))
    assert report_access.sharing(closed, _day(2)).download is None
    assert report_access.sharing(closed, _day(32)).download[0] == 410


def test_withdrawal_and_a_pending_request_leave_the_report_view_only() -> None:
    withdrawn = _facts(report_download=report_access.WITHDRAWN, downloaded=True)
    assert report_access.sharing(withdrawn, _day(9)).download[0] == 403
    panel = report_access.panel(withdrawn, _day(9))
    assert panel["consent"]["status"] == "Withdrawn"
    assert panel["access"]["copy_flag"] == "Consent withdrawn"
    assert panel["access"]["viewable"] and panel["access"]["can_request"]
    silent = _facts(report_download=report_access.DECLINED, request_status="pending")
    assert report_access.sharing(silent, _day(9)).download[0] == 403


def test_the_removal_log_carries_counts_and_ids_only() -> None:
    job_id = uuid.uuid4()
    receipt = erasure.JobClosureReceipt(job_id, _day(0), 1, 1, 1, 1, 1).as_json()
    assert receipt.pop("job_id") == str(job_id)
    receipt.pop("erased_at")
    assert all(isinstance(value, int) for value in receipt.values())


# ── Against the real schema ──────────────────────────────────────────────────


async def _open_run(s, world: World, day0: datetime) -> int:
    """Two previous employers and the shortlist that opens the run on day 0."""
    from app.services import bgv_autostart

    for name, start in (("Alpha", date(2019, 1, 1)), ("Beta", date(2021, 1, 1))):
        await s.execute(
            text(
                "INSERT INTO candidate_employments (id, candidate_id, "
                "employer_name, designation, started_on, ended_on, "
                "hr_name, hr_email, created_at) VALUES "
                "(gen_random_uuid(), :c, :n, 'Engineer', "
                ":s, DATE '2022-01-01', 'HR', :e, now())"
            ),
            {"c": str(world.cand_id), "n": name, "s": start,
             "e": f"hr@{name.lower()}.test"},
        )
    await s.execute(
        text("UPDATE candidates SET employment_background = 'experienced', "
             "employment_history_finalized_at = now() WHERE id = :c"),
        {"c": str(world.cand_id)},
    )
    return await bgv_autostart.on_shortlist(
        s, tenant_id=world.tenant_id, candidate_id=world.cand_id,
        link_id=world.link_id, job_id=world.job_id, now=day0,
    )


@pytest.mark.asyncio
async def test_a_run_through_its_days_then_removed_with_the_job() -> None:
    from app.core.db import superadmin_scope

    engine, factory = await factory_or_skip()
    world = World()
    day0 = datetime.now(timezone.utc) - timedelta(days=10)
    link = {"lid": str(world.link_id)}
    try:
        await seed(factory, world)
        async with factory() as s:
            async with s.begin():
                async with superadmin_scope(s):
                    asked = await _open_run(s, world, day0)
        assert asked == 2

        async def _sweep(at: datetime) -> list:
            async with factory() as s:
                async with s.begin():
                    async with superadmin_scope(s):
                        await bgv_runs.sweep(s, now=at)
                        return (await s.execute(text(
                            "SELECT cardinality(v.requests_sent_at) AS sent, "
                            "v.responded_at, v.notice_sent_at, r.summary_sent_at "
                            "FROM bgv_verifications v JOIN bgv_runs r ON r.id = v.bgv_run_id "
                            "JOIN candidate_employments e ON e.id = v.candidate_employment_id "
                            "WHERE r.job_candidate_link_id = :lid ORDER BY e.started_on"
                        ), link)).mappings().all()

        async def _reply(employer: str, at: datetime) -> None:
            async with factory() as s:
                async with s.begin():
                    async with superadmin_scope(s):
                        await s.execute(text(
                            "UPDATE bgv_verifications v SET responded_at = :at "
                            "FROM candidate_employments e WHERE e.id = v.candidate_employment_id "
                            "AND e.employer_name = :n AND e.candidate_id = :c"
                        ), {"at": at, "n": employer, "c": str(world.cand_id)})

        assert [r["sent"] for r in await _sweep(day0 + timedelta(days=3, hours=1))] == [2, 2]
        await _reply("Alpha", day0 + timedelta(days=4))
        rows = await _sweep(day0 + timedelta(days=6, hours=1))
        assert [r["sent"] for r in rows] == [2, 3]
        assert rows[0]["notice_sent_at"] is not None
        rows = await _sweep(day0 + timedelta(days=8, hours=1))
        assert rows[0]["summary_sent_at"] is not None
        await _reply("Beta", day0 + timedelta(days=9))
        rows = await _sweep(day0 + timedelta(days=9, hours=1))
        assert rows[1]["notice_sent_at"] is not None  # a late reply is notified

        async with factory() as s:
            async with s.begin():
                async with superadmin_scope(s):
                    section = await bgv_runs.section(s, world.link_id)
                    assert [e["late"] for e in section["employers"]] == [True, False]

                    row = await report_access.consent_row(s, world.link_id)
                    row.report_download, row.report_download_version = report_access.CONSENTED, 2
                    await s.flush()
                    assert (await report_access.load_sharing(s, world.link_id)).download is None
                    await report_access.withdraw(
                        s, link_id=world.link_id, candidate_id=world.cand_id
                    )
                    refused = (await report_access.load_sharing(s, world.link_id)).download
                    assert refused[0] == 403

                    # B1, 2026-12-29: the BGV stays until the candidate
                    # deletes the account; the closure purge keeps it. The
                    # notices were mail to the company, and go.
                    bgv_rows = text(
                        "SELECT (SELECT count(*) FROM bgv_runs WHERE job_id = :j), "
                        "(SELECT count(*) FROM bgv_verifications WHERE candidate_id = :c), "
                        "(SELECT count(*) FROM email_log WHERE job_id = :j "
                        " AND email_type = 'bgv_verification')"
                    )
                    notices = text(
                        "SELECT count(*) FROM email_log WHERE job_id = :j "
                        "AND email_type = 'bgv_notice'"
                    )
                    ids = {"c": str(world.cand_id), "j": str(world.job_id)}
                    # This world has no hiring manager to notify, so one notice
                    # is written here for the purge to remove.
                    await s.execute(text(
                        "INSERT INTO email_log (id, tenant_id, job_id, candidate_id, "
                        "email_type, recipient_email, subject, body) VALUES "
                        "(gen_random_uuid(), :t, :j, :c, 'bgv_notice', 'hm@bgv.test', "
                        "'Background verification', 'A previous employer replied')"
                    ), ids | {"t": str(world.tenant_id)})
                    before = tuple((await s.execute(bgv_rows, ids)).one())
                    assert min(before) > 0, before
                    assert (await s.execute(notices, ids)).scalar_one() == 1
                    await erasure.job_closure_erasure(s, job_id=world.job_id)
                    assert tuple((await s.execute(bgv_rows, ids)).one()) == before
                    assert (await s.execute(notices, ids)).scalar_one() == 0
    finally:
        await cleanup(factory, world)
        await engine.dispose()


@pytest.mark.asyncio
async def test_overlapping_sweeps_send_one_notice_and_one_request() -> None:
    """The nightly sweep and a one-time one overlap: the second starts while the
    first has sent but not committed. Each reply and each request goes once."""
    from app.core.db import superadmin_scope

    engine, factory = await factory_or_skip()
    world = World()
    day0 = datetime.now(timezone.utc) - timedelta(days=5)
    owner = uuid.uuid4()
    try:
        await seed(factory, world)
        async with factory() as s:
            async with s.begin():
                async with superadmin_scope(s):
                    await s.execute(
                        text("INSERT INTO users (id, tenant_id, email, full_name, role, status) "
                             "VALUES (:id, :t, :e, 'Owner', 'org_admin', 'active')"),
                        {"id": str(owner), "t": str(world.tenant_id), "e": f"{owner}@bgv.test"},
                    )
                    await s.execute(
                        text("UPDATE jobs SET created_by = :u WHERE id = :j"),
                        {"u": str(owner), "j": str(world.job_id)},
                    )
                    await _open_run(s, world, day0)
                    await s.execute(
                        text("UPDATE bgv_verifications v SET responded_at = :at "
                             "FROM candidate_employments e WHERE e.id = v.candidate_employment_id "
                             "AND e.employer_name = 'Alpha' AND v.candidate_id = :c"),
                        {"at": day0 + timedelta(hours=1), "c": str(world.cand_id)},
                    )

        async def _overlap(at: datetime) -> None:
            async with factory() as first, factory() as second, factory() as watcher:
                async with superadmin_scope(first), superadmin_scope(second):
                    await bgv_runs.sweep(first, now=at)
                    pid = (await second.execute(text("SELECT pg_backend_pid()"))).scalar_one()

                    async def _late() -> None:
                        await bgv_runs.sweep(second, now=at)
                        await second.commit()

                    late = asyncio.create_task(_late())
                    # The barrier: commit only once the second is waiting on the first.
                    async with asyncio.timeout(30):
                        while not (
                            await watcher.execute(
                                text("SELECT cardinality(pg_blocking_pids(:p))"), {"p": pid}
                            )
                        ).scalar_one():
                            assert not late.done()
                        await first.commit()
                        await late

        await _overlap(day0 + timedelta(days=1))  # Alpha's notice only
        await _overlap(day0 + timedelta(days=3, hours=1))  # Beta's day 3 request only
        async with factory() as s:
            async with superadmin_scope(s):
                notices = (await s.execute(
                    text("SELECT count(*) FROM email_log WHERE job_id = :j "
                         "AND email_type = 'bgv_notice'"), {"j": str(world.job_id)},
                )).scalar_one()
                sent = (await s.execute(
                    text("SELECT cardinality(v.requests_sent_at) FROM bgv_verifications v "
                         "JOIN candidate_employments e ON e.id = v.candidate_employment_id "
                         "WHERE v.candidate_id = :c ORDER BY e.started_on"),
                    {"c": str(world.cand_id)},
                )).scalars().all()
        assert notices == 1
        assert sent == [1, 2]
    finally:
        await cleanup(factory, world)
        await engine.dispose()

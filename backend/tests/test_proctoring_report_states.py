"""The Proctoring Report: what it states about a session, the states it can be
in, and the sweep that writes a missing one."""
from __future__ import annotations

import asyncio
import uuid
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest
from sqlalchemy import select, text

from app.models.proctoring import (
    OUTCOME_ABANDONED,
    OUTCOME_ACTIVE,
    OUTCOME_COMPLETED,
    ProctoringReport,
    ProctoringSession,
    QUALITY_GOOD,
)
from app.schemas.proctoring import EventBatchIn, EventIn
from app.services.proctoring import catalog, ingestion, phrasing, state
from app.services.proctoring import report as proctoring_report
from app.services.proctoring.config import get_config
from app.workers import schedule, tasks_proctoring
from app.workers.runtime import TaskContext
from tests.test_proctoring_pipeline import (
    _batch,
    _cleanup,
    _events,
    _factory_or_skip,
    _Fx,
    _load,
    _seed,
)

CONFIG = get_config()
MS = 1000
NOW = datetime(2026, 11, 1, 10, 0, 0, tzinfo=timezone.utc)
OVERDUE = timedelta(minutes=CONFIG.report_overdue_minutes)
FIRST = TaskContext(run_id="", name="", attempt=1, max_attempts=1)


@pytest.fixture(autouse=True)
def _no_merge_window(monkeypatch):
    """Tests drive separate acts back to back; the merge window runs on the
    store's own clock (`test_proctoring_pipeline` covers it)."""
    from app.services.proctoring import ingestion, state

    real = state.start_cooldown

    async def _start_cooldown(session_id, key, seconds):
        if key != ingestion._ATTEMPT_WINDOW:
            await real(session_id, key, seconds)

    monkeypatch.setattr(state, "start_cooldown", _start_cooldown)


async def _ingest(factory, fx, batch, *, now=None):
    from app.core.db import superadmin_scope

    async with factory() as s:
        async with s.begin():
            async with superadmin_scope(s):
                ps = await _load(s, fx)
                return await ingestion.ingest(
                    s, ps, batch,
                    now=now or datetime.now(timezone.utc), enqueue=fx.enqueue,
                )


async def _stored(factory, fx) -> list:
    from app.core.db import superadmin_scope

    async with factory() as s:
        async with superadmin_scope(s):
            return await _events(s, fx)


# ══════════════════════════════════════════════════════════════════════════
# B. The sound-level advisory
# ══════════════════════════════════════════════════════════════════════════


# ══════════════════════════════════════════════════════════════════════════
# A. A camera that could not see is not a camera that saw nothing
# ══════════════════════════════════════════════════════════════════════════


def _ps(**overrides):
    base = dict(
        started_at=NOW, consented_at=NOW, ended_at=NOW + timedelta(minutes=30),
        outcome=OUTCOME_COMPLETED, warnings_used=0, termination_reason=None,
        session_quality=QUALITY_GOOD,
    )
    base.update(overrides)
    return SimpleNamespace(**base)


def _view(event_type: str, *, at_minutes: int = 1, **metadata) -> proctoring_report.EventView:
    return proctoring_report.EventView(
        event_type=event_type,
        occurred_at=NOW + timedelta(minutes=at_minutes),
        duration_ms=None,
        path=catalog.spec_for(event_type).path,
        warning_issued=False,
        warning_number=None,
        metadata=metadata,
    )


def _compose(events, **ps):
    return proctoring_report.compose(
        candidate_name="Test Candidate", assessment_name="Tatva Assessment for Tester",
        ps=_ps(**ps), events=events,
    )


def test_a_clean_session_with_no_events_reads_as_genuinely_clean() -> None:
    content = _compose([])
    assert content["monitoring_was_incomplete"] is False
    assert content["activity_log"] == []
    assert phrasing.NO_EVENTS_AT_ALL in content["summary"]


def test_a_noted_session_is_not_said_to_hold_nothing() -> None:
    content = _compose([
        _view("TYPING_TIMINGS_MISSING"), _view("TYPING_TIMINGS_MISSING", at_minutes=2),
    ])
    assert content["outcome"] == "Assessment completed."
    assert content["summary"].startswith("No concern was found. Two notes were recorded.")
    assert len(content["activity_log"]) == 2


def test_blocked_attempts_alone_are_never_summed_up_as_no_issues() -> None:
    content = _compose([_view("BLOCKED_ACTION_ATTEMPTED")])
    assert content["findings"]["screen_browser"] != [phrasing.NO_ISSUES]
    assert content["summary"].startswith("The most notable thing detected:")
    assert "no issues" not in f"{content['outcome']} {content['summary']}".lower()


def test_failing_camera_analysis_is_stated_and_marks_the_report_incomplete() -> None:
    content = _compose([_view("SESSION_QUALITY_DEGRADED", note=phrasing.CAMERA_ANALYSIS_FAILING_NOTE)])
    assert content["monitoring_was_incomplete"] is True
    assert phrasing.CAMERA_ANALYSIS_FAILING in content["summary"]
    # It is not mistaken for the slow-device sentence.
    assert phrasing.MONITORING_REDUCED_RATE not in content["summary"]
    assert content["activity_log"][0]["what_happened"] == phrasing.CAMERA_ANALYSIS_FAILING_ACTIVITY


def test_monitoring_that_stopped_responding_is_stated_and_marks_the_report_incomplete() -> None:
    content = _compose(
        [_view("INTEGRITY_CHECK_WARNING", components=["models"], source="heartbeat")]
    )
    assert content["monitoring_was_incomplete"] is True
    assert phrasing.MONITORING_COMPONENT_STOPPED in content["summary"]


def test_a_slow_device_is_still_stated_as_a_reduced_rate() -> None:
    content = _compose([_view("SESSION_QUALITY_DEGRADED", note="inference_below_normal_rate")])
    assert phrasing.MONITORING_REDUCED_RATE in content["summary"]
    assert content["monitoring_was_incomplete"] is True


# ══════════════════════════════════════════════════════════════════════════
# F. Why is there no Proctoring Report?
# ══════════════════════════════════════════════════════════════════════════


def _row(**content):
    return SimpleNamespace(report_content=content)


def _state(ps, report):
    return proctoring_report.state_of(ps, report, now=NOW, overdue=OVERDUE)


def test_every_state_is_distinct_and_none_reads_as_an_all_clear() -> None:
    ended = _ps(ended_at=NOW - timedelta(minutes=1))
    cases = {
        proctoring_report.STATE_NO_SESSION: _state(None, None),
        proctoring_report.STATE_IN_PROGRESS: _state(_ps(outcome=OUTCOME_ACTIVE, ended_at=None), None),
        proctoring_report.STATE_GENERATING: _state(ended, None),
        proctoring_report.STATE_FAILED: _state(_ps(ended_at=NOW - OVERDUE - timedelta(minutes=1)), None),
        proctoring_report.STATE_PARTIAL: _state(
            ended, _row(monitoring_was_incomplete=True, activity_log=[{"time": "10:01"}])
        ),
        proctoring_report.STATE_NO_EVENTS: _state(
            ended, _row(monitoring_was_incomplete=False, activity_log=[])
        ),
    }
    for expected, (got, message) in cases.items():
        assert got == expected
        assert message, expected
        assert "no issues" not in message.lower(), expected
    assert len({state_name for state_name, _ in cases.values()}) == len(cases)
    assert _state(ended, _row(monitoring_was_incomplete=False, activity_log=[{"time": "10:01"}])) == (
        proctoring_report.STATE_READY, None
    )


def test_a_report_that_is_just_late_is_generating_and_a_long_overdue_one_is_failed() -> None:
    assert _state(_ps(ended_at=NOW - OVERDUE + timedelta(seconds=5)), None)[0] == "generating"
    assert _state(_ps(ended_at=NOW - OVERDUE - timedelta(seconds=5)), None)[0] == "failed"


def test_the_state_messages_carry_no_digit_and_no_em_dash() -> None:
    for message in phrasing.REPORT_STATE_MESSAGES.values():
        assert not any(ch.isdigit() for ch in message), message
        assert "—" not in message


@pytest.mark.asyncio
async def test_a_late_report_for_a_long_finished_session_is_written_once() -> None:
    engine, factory = await _factory_or_skip()
    fx = _Fx()
    try:
        from app.core.db import superadmin_scope

        await _seed(factory, fx)
        async with factory() as s:
            async with s.begin():
                async with superadmin_scope(s):
                    ps = await _load(s, fx)
                    ps.outcome = OUTCOME_COMPLETED
                    ps.ended_at = datetime.now(timezone.utc) - timedelta(days=3)

        async def _generate() -> uuid.UUID:
            async with factory() as s:
                async with s.begin():
                    async with superadmin_scope(s):
                        ps = await _load(s, fx)
                        return (await proctoring_report.generate(s, ps)).id

        ids = await asyncio.gather(_generate(), _generate(), _generate())
        assert len(set(ids)) == 1
        async with factory() as s:
            async with superadmin_scope(s):
                rows = (
                    await s.execute(
                        select(ProctoringReport).where(
                            ProctoringReport.proctoring_session_id == fx.ps_id
                        )
                    )
                ).scalars().all()
                assert len(rows) == 1
    finally:
        await _cleanup(factory, fx)
        await engine.dispose()


@pytest.mark.asyncio
async def test_a_report_with_several_warnings_lists_each_with_its_number() -> None:
    engine, factory = await _factory_or_skip()
    fx = _Fx()
    try:
        from app.core.db import superadmin_scope

        await _seed(factory, fx)
        for _ in range(3):
            await _ingest(factory, fx, _batch(("WINDOW_FOCUS_LOST", 30_000)))
        async with factory() as s:
            async with s.begin():
                async with superadmin_scope(s):
                    ps = await _load(s, fx)
                    ps.outcome = OUTCOME_COMPLETED
                    ps.ended_at = datetime.now(timezone.utc)
                    await s.flush()
                    content = (await proctoring_report.generate(s, ps)).report_content
        assert "three times" in content["outcome"] or "three" in content["outcome"]
        # Owner 2026-12-21: the third attempt is the last warning, no hold.
        assert [row["what_the_system_did"] for row in content["activity_log"]] == [
            "Issued the first warning",
            "Issued the second warning",
            "Issued the third warning",
        ]
    finally:
        await _cleanup(factory, fx)
        await engine.dispose()


# ══════════════════════════════════════════════════════════════════════════
# F. The reconciler and the report task
# ══════════════════════════════════════════════════════════════════════════


def _run_with_factory(work):
    async def _go():
        engine, factory = await _factory_or_skip()
        try:
            return await work(factory)
        finally:
            await engine.dispose()

    return asyncio.run(_go())


@pytest.fixture
def dispatched(monkeypatch):
    """Record what the sweep hands to the dispatcher, and how."""
    calls: list[tuple[str, str, str]] = []
    monkeypatch.setattr(
        tasks_proctoring, "dispatch",
        lambda name, *, args=None, kwargs=None: calls.append(("now", name, args[0])),
    )
    monkeypatch.setattr(
        tasks_proctoring, "dispatch_after_commit",
        lambda session, name, *, args=None, kwargs=None: calls.append(("after_commit", name, args[0])),
    )
    return calls


async def _end(factory, fx, *, outcome=OUTCOME_COMPLETED, ended_ago: timedelta, report=False) -> None:
    from app.core.db import superadmin_scope

    async with factory() as s:
        async with s.begin():
            async with superadmin_scope(s):
                ps = await _load(s, fx)
                ps.outcome = outcome
                ps.ended_at = datetime.now(timezone.utc) - ended_ago
                await s.flush()
                if report:
                    await proctoring_report.generate(s, ps)


def _seed_and_end(fx, **kwargs):
    async def _work(factory):
        await _seed(factory, fx, completed=True)
        await _end(factory, fx, **kwargs)

    _run_with_factory(_work)


def _clean(fx):
    async def _work(factory):
        await _cleanup(factory, fx)

    _run_with_factory(_work)


REPORT_TASK = "pickready.generate_proctoring_report"


def test_the_sweep_redispatches_an_ended_session_that_never_got_its_report(dispatched) -> None:
    fx = _Fx()
    try:
        _seed_and_end(fx, ended_ago=OVERDUE + timedelta(hours=1))
        tasks_proctoring.reconcile_proctoring_sessions()
        assert ("after_commit", REPORT_TASK, str(fx.link_id)) in dispatched
    finally:
        _clean(fx)


def test_the_sweep_leaves_a_recent_an_old_and_an_already_reported_session_alone(dispatched) -> None:
    recent, old, reported = _Fx(), _Fx(), _Fx()
    try:
        _seed_and_end(recent, ended_ago=timedelta(minutes=1))
        _seed_and_end(old, ended_ago=timedelta(days=tasks_proctoring._REPORT_RETRY_WINDOW_DAYS + 5))
        _seed_and_end(reported, ended_ago=OVERDUE + timedelta(hours=1), report=True)
        tasks_proctoring.reconcile_proctoring_sessions()
        mine = {str(fx.link_id) for fx in (recent, old, reported)}
        assert [call for call in dispatched if call[2] in mine] == []
    finally:
        for fx in (recent, old, reported):
            _clean(fx)


def test_the_sweep_abandons_a_silent_session_and_orders_its_report_after_the_commit(dispatched) -> None:
    fx = _Fx()

    async def _work(factory):
        await _seed(factory, fx, heartbeat_at=datetime.now(timezone.utc) - timedelta(days=30))

    try:
        _run_with_factory(_work)
        tasks_proctoring.reconcile_proctoring_sessions()

        async def _check(factory):
            from app.core.db import superadmin_scope

            async with factory() as s:
                async with superadmin_scope(s):
                    return (await s.get(ProctoringSession, fx.ps_id)).outcome

        assert _run_with_factory(_check) == OUTCOME_ABANDONED
        # After the commit, never before it: a report task that started first
        # would read the session as still active and defer.
        assert ("after_commit", REPORT_TASK, str(fx.link_id)) in dispatched
        assert ("now", REPORT_TASK, str(fx.link_id)) not in dispatched
    finally:
        _clean(fx)


def test_the_report_task_defers_while_the_assessment_is_still_open() -> None:
    fx = _Fx()

    async def _work(factory):
        await _seed(factory, fx, completed=False)

    async def _check(factory):
        from app.core.db import superadmin_scope

        async with factory() as s:
            async with superadmin_scope(s):
                ps = await s.get(ProctoringSession, fx.ps_id)
                rows = (
                    await s.execute(
                        text("SELECT count(*) FROM proctoring_reports WHERE proctoring_session_id = :p"),
                        {"p": str(fx.ps_id)},
                    )
                ).scalar_one()
                return ps.outcome, rows

    try:
        _run_with_factory(_work)
        tasks_proctoring.generate_proctoring_report(FIRST, str(fx.link_id))
        assert _run_with_factory(_check) == (OUTCOME_ACTIVE, 0)
    finally:
        _clean(fx)


def test_the_report_task_closes_a_completed_assessment_and_writes_its_report_once() -> None:
    fx = _Fx()

    async def _work(factory):
        await _seed(factory, fx, completed=True)

    async def _check(factory):
        from app.core.db import superadmin_scope

        async with factory() as s:
            async with superadmin_scope(s):
                ps = await s.get(ProctoringSession, fx.ps_id)
                rows = (
                    await s.execute(
                        text("SELECT count(*) FROM proctoring_reports WHERE proctoring_session_id = :p"),
                        {"p": str(fx.ps_id)},
                    )
                ).scalar_one()
                return ps.outcome, rows

    try:
        _run_with_factory(_work)
        tasks_proctoring.generate_proctoring_report(FIRST, str(fx.link_id))
        # A retried or duplicated delivery is harmless.
        tasks_proctoring.generate_proctoring_report(FIRST, str(fx.link_id))
        assert _run_with_factory(_check) == (OUTCOME_COMPLETED, 1)
    finally:
        _clean(fx)


@pytest.mark.parametrize("ended_ago, retried", [
    (timedelta(minutes=1), True),
    # The retry itself runs once the report is overdue, so it sets no other.
    (OVERDUE + timedelta(minutes=2), False),
])
def test_a_failed_report_run_is_ordered_once_more_the_same_day(
    monkeypatch, ended_ago, retried
) -> None:
    fx = _Fx()

    async def _fails(*_args):
        raise RuntimeError("the store did not answer")

    try:
        _seed_and_end(fx, ended_ago=ended_ago)
        monkeypatch.setattr(proctoring_report, "generate", _fails)
        schedule.clear_recorded()
        for attempt in (1, 2):
            with pytest.raises(RuntimeError):
                tasks_proctoring.generate_proctoring_report(
                    TaskContext(run_id="", name="", attempt=attempt, max_attempts=2),
                    str(fx.link_id),
                )
        due = [row.at for row in schedule.recorded()]
        assert [row.task for row in schedule.recorded()] == (
            ["pickready.reconcile_proctoring_sessions"] if retried else []
        )
        # Late enough for the reconciler to call the report overdue.
        assert all(at >= datetime.now(timezone.utc) + OVERDUE - ended_ago for at in due)
    finally:
        _clean(fx)

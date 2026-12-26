"""The event pipeline end to end (spec section 11's integration list).

    "Full event pipeline: client emission, ingestion, storage, report
     generation. Session termination flows for every Path A trigger. Warning
     policy branching at the third warning. Report appears correctly in the
     Executive Profile."

These run against the real database and the real short-lived store (DynamoDB Local), because the three
things they are about are only true there: the warning counter is an atomic
update, the rows carry CHECK constraints the ORM cannot see, and the gate the
assessment API calls reads a committed row. A fake for any of those would
test the fake.

The Executive Profile of the specification is the V-HINT Analysis, so the last
group asserts the report reaches `FunctionalReportOut.proctoring` through the
same loader the route uses.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import select, text

from app.models.proctoring import (
    OUTCOME_ABANDONED,
    OUTCOME_ACTIVE,
    OUTCOME_COMPLETED,
    OUTCOME_TECHNICAL_FAILURE,
    OUTCOME_TERMINATED_INTEGRITY,
    OUTCOME_TERMINATED_WARNINGS,
)
from app.schemas.proctoring import EventBatchIn, EventIn
from app.services.proctoring import catalog, ingestion, state
from app.services.proctoring import report as proctoring_report
from app.services.proctoring.config import get_config
from tests.support.tenant_cleanup import purge_tenants_sql

CONFIG = get_config()
MS = 1000


@pytest.fixture(autouse=True)
def _no_merge_window(monkeypatch):
    """Tests drive separate acts back to back; the merge window runs on the
    store's own clock, so it is switched off except where it is the subject."""
    real = state.start_cooldown

    async def _start_cooldown(session_id, key, seconds):
        if key != ingestion._ATTEMPT_WINDOW:
            await real(session_id, key, seconds)

    monkeypatch.setattr(state, "start_cooldown", _start_cooldown)


async def _factory_or_skip():
    from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

    from app.core.config import get_settings

    engine = create_async_engine(get_settings().database_url)
    try:
        async with engine.connect():
            pass
    except Exception:  # noqa: BLE001
        await engine.dispose()
        pytest.skip("no database reachable")
    return engine, async_sessionmaker(engine, expire_on_commit=False)


class _Fx:
    def __init__(self) -> None:
        self.tenant_id = uuid.uuid4()
        self.job_id = uuid.uuid4()
        self.cand_id = uuid.uuid4()
        self.user_id = uuid.uuid4()
        self.link_id = uuid.uuid4()
        self.conv_id = uuid.uuid4()
        self.ps_id = uuid.uuid4()
        self.enqueued: list[str] = []

    def enqueue(self, link_id: str) -> None:
        """Stands in for `workers.dispatch.dispatch`, so the tests can assert the
        report was ordered without a broker."""
        self.enqueued.append(link_id)


async def _seed(
    factory,
    fx: _Fx,
    *,
    warnings_used: int = 0,
    completed: bool = False,
    heartbeat_at: datetime | None = None,
) -> None:
    from app.core.db import superadmin_scope
    from app.models import Candidate, Job, JobStatus, LinkSource, Tenant, User
    from app.models.assessment import AssessmentConversation
    from app.models.candidate import JobCandidateLink
    from app.models.enums import Role, UserStatus
    from app.models.proctoring import ProctoringSession

    now = datetime.now(timezone.utc)
    async with factory() as s:
        async with s.begin():
            async with superadmin_scope(s):
                s.add(Tenant(id=fx.tenant_id, name=f"Proc {fx.tenant_id.hex[:6]}",
                             domain=f"{fx.tenant_id}.proc.test"))
                s.add(User(id=fx.user_id, email=f"u{fx.user_id.hex[:8]}@proc.test",
                           role=Role.candidate, tenant_id=None,
                           full_name="Proctored Candidate", status=UserStatus.active))
                await s.flush()
                s.add(Job(id=fx.job_id, tenant_id=fx.tenant_id, title="Platform Engineer",
                          jd_json={}, status=JobStatus.ratified, ratified_at=now,
                          assessment_status="ready_for_candidates",
                          assessment_grade="non_managerial"))
                s.add(Candidate(id=fx.cand_id, email=f"c{fx.cand_id.hex[:8]}@proc.test",
                                user_id=fx.user_id, full_name="Proctored Candidate",
                                consent_databank=False))
                await s.flush()
                s.add(JobCandidateLink(id=fx.link_id, tenant_id=fx.tenant_id,
                                       job_id=fx.job_id, candidate_id=fx.cand_id,
                                       source=LinkSource.fresh, status="applied"))
                await s.flush()
                s.add(AssessmentConversation(
                    id=fx.conv_id, tenant_id=fx.tenant_id, job_id=fx.job_id,
                    job_candidate_link_id=fx.link_id, grade="non_managerial",
                    status="completed" if completed else "active",
                    next_question_index=0, started_at=now,
                    invitation_sent_at=now,
                    completed_at=now if completed else None,
                ))
                await s.flush()
                s.add(ProctoringSession(
                    id=fx.ps_id, tenant_id=fx.tenant_id, conversation_id=fx.conv_id,
                    job_candidate_link_id=fx.link_id, candidate_id=fx.cand_id,
                    job_id=fx.job_id, consented_at=now, started_at=now,
                    outcome=OUTCOME_ACTIVE, warnings_used=warnings_used,
                    device_context={}, system_check={},
                    last_heartbeat_at=heartbeat_at or now,
                ))


async def _cleanup(factory, fx: _Fx) -> None:
    from app.core.db import superadmin_scope

    await state.clear_session(fx.ps_id)
    async with factory() as s:
        async with s.begin():
            async with superadmin_scope(s):
                await s.execute(text(purge_tenants_sql("id = :t")),
                                {"t": str(fx.tenant_id)})
                await s.execute(text("DELETE FROM candidates WHERE id = :c"),
                                {"c": str(fx.cand_id)})
                await s.execute(text("DELETE FROM users WHERE id = :u"),
                                {"u": str(fx.user_id)})


def _batch(*events: tuple[str, int | None]) -> EventBatchIn:
    now = datetime.now(timezone.utc)
    return EventBatchIn(
        events=[
            EventIn(event_type=kind, occurred_at=now, duration_ms=duration)
            for kind, duration in events
        ]
    )


async def _load(session, fx: _Fx):
    from app.models.proctoring import ProctoringSession

    return await session.get(ProctoringSession, fx.ps_id)


async def _events(session, fx: _Fx) -> list:
    from app.models.proctoring import ProctoringEvent

    return list(
        (
            await session.execute(
                select(ProctoringEvent)
                .where(ProctoringEvent.proctoring_session_id == fx.ps_id)
                .order_by(ProctoringEvent.occurred_at, ProctoringEvent.created_at)
            )
        ).scalars().all()
    )


# ══════════════════════════════════════════════════════════════════════════
# 1. INGESTION AND STORAGE
# ══════════════════════════════════════════════════════════════════════════


@pytest.mark.asyncio
async def test_a_logged_event_is_stored_and_warns_nobody() -> None:
    engine, factory = await _factory_or_skip()
    fx = _Fx()
    try:
        await _seed(factory, fx)
        from app.core.db import superadmin_scope

        async with factory() as s:
            async with s.begin():
                async with superadmin_scope(s):
                    ps = await _load(s, fx)
                    result = await ingestion.ingest(
                        s, ps, _batch(("MULTIPLE_DISPLAYS_DETECTED", 60_000)),
                        now=datetime.now(timezone.utc), enqueue=fx.enqueue,
                    )
                    assert result.accepted == 1
                    assert result.warning is None
                    assert result.termination is None
                    assert result.warnings_used == 0
                    rows = await _events(s, fx)
                    assert [r.event_type for r in rows] == ["MULTIPLE_DISPLAYS_DETECTED"]
                    assert rows[0].path == catalog.PATH_C
                    assert rows[0].warning_issued is False
        assert fx.enqueued == []
    finally:
        await _cleanup(factory, fx)
        await engine.dispose()


@pytest.mark.asyncio
async def test_one_refused_event_does_not_discard_the_valid_ones_beside_it() -> None:
    engine, factory = await _factory_or_skip()
    fx = _Fx()
    try:
        await _seed(factory, fx)
        from app.core.db import superadmin_scope

        now = datetime.now(timezone.utc).isoformat()
        batch = EventBatchIn(events=[
            {"event_type": "KEYBOARD_SHORTCUT_BLOCKED", "occurred_at": now,
             "metadata": {"keys": "Ctrl+C"}},
            # Server-only since W-106: a browser may not send it.
            {"event_type": "CAMERA_STREAM_FAILED", "occurred_at": now},
            {"event_type": "NOT_AN_EVENT", "occurred_at": now},
            {"occurred_at": now},
        ])
        async with factory() as s:
            async with s.begin():
                async with superadmin_scope(s):
                    ps = await _load(s, fx)
                    result = await ingestion.ingest(
                        s, ps, batch, now=datetime.now(timezone.utc), enqueue=fx.enqueue,
                    )
                    assert result.accepted == 1
                    assert result.refused == ["CAMERA_STREAM_FAILED", "NOT_AN_EVENT", "invalid"]
                    assert result.warning is None and result.termination is None
                    rows = await _events(s, fx)
                    assert [(r.event_type, r.path) for r in rows] == [
                        ("KEYBOARD_SHORTCUT_BLOCKED", catalog.PATH_C)
                    ]
    finally:
        await _cleanup(factory, fx)
        await engine.dispose()


@pytest.mark.asyncio
@pytest.mark.parametrize("kind", ["ABUSIVE_INPUT", "PROMPT_INJECTION_ATTEMPT"])
async def test_a_conduct_event_is_recorded_and_never_warns_or_ends(kind) -> None:
    engine, factory = await _factory_or_skip()
    fx = _Fx()
    try:
        await _seed(factory, fx)
        from app.core.db import superadmin_scope

        async with factory() as s:
            async with s.begin():
                async with superadmin_scope(s):
                    ps = await _load(s, fx)
                    for _ in range(4):
                        result = await ingestion.apply_server_event(
                            s, ps, kind, now=datetime.now(timezone.utc), enqueue=fx.enqueue,
                        )
                        assert result.warning is None and result.termination is None
                    assert ps.outcome == OUTCOME_ACTIVE and ps.warnings_used == 0
                    rows = await _events(s, fx)
                    assert [r.path for r in rows] == [catalog.PATH_C] * 4
        assert fx.enqueued == []
    finally:
        await _cleanup(factory, fx)
        await engine.dispose()


@pytest.mark.asyncio
async def test_the_first_warning_is_issued_and_mirrored_onto_the_row() -> None:
    """The counter is authoritative in the store; the row is the mirror a report
    is generated from. They must agree after every batch."""
    engine, factory = await _factory_or_skip()
    fx = _Fx()
    try:
        await _seed(factory, fx)
        from app.core.db import superadmin_scope

        async with factory() as s:
            async with s.begin():
                async with superadmin_scope(s):
                    ps = await _load(s, fx)
                    result = await ingestion.ingest(
                        s, ps, _batch(("WINDOW_FOCUS_LOST", 30_000)),
                        now=datetime.now(timezone.utc), enqueue=fx.enqueue,
                    )
                    assert result.warning is not None
                    assert result.warning.number == 1
                    assert result.warning.final is False
                    assert "first of three warnings" in result.warning.message
                    assert ps.warnings_used == 1
                    assert await state.warnings_used(fx.ps_id) == 1
    finally:
        await _cleanup(factory, fx)
        await engine.dispose()


@pytest.mark.asyncio
async def test_only_one_warning_is_issued_per_batch() -> None:
    """A batch is a few seconds of one browser's life. Warning three times in
    one round trip would leave a candidate no chance to act on the first."""
    engine, factory = await _factory_or_skip()
    fx = _Fx()
    try:
        await _seed(factory, fx)
        from app.core.db import superadmin_scope

        async with factory() as s:
            async with s.begin():
                async with superadmin_scope(s):
                    ps = await _load(s, fx)
                    result = await ingestion.ingest(
                        s, ps, _batch(
                            ("WINDOW_FOCUS_LOST", 30_000),
                            ("FULLSCREEN_EXITED", 5_000),
                            ("WINDOW_FOCUS_LOST", 5_000),
                        ),
                        now=datetime.now(timezone.utc), enqueue=fx.enqueue,
                    )
                    assert result.warnings_used == 1
                    assert result.accepted == 3
                    rows = await _events(s, fx)
                    assert sum(1 for r in rows if r.warning_issued) == 1
                    deferred = [
                        r for r in rows
                        if r.metadata_json.get(ingestion.NOTE_KEY)
                        == ingestion.NOTE_BATCH_ALREADY_WARNED
                    ]
                    assert len(deferred) == 2
    finally:
        await _cleanup(factory, fx)
        await engine.dispose()


@pytest.mark.asyncio
async def test_the_counter_is_shared_across_different_path_b_types() -> None:
    """Different malpractices share one counter (P-33)."""
    engine, factory = await _factory_or_skip()
    fx = _Fx()
    try:
        await _seed(factory, fx)
        from app.core.db import superadmin_scope

        now = datetime.now(timezone.utc)
        async with factory() as s:
            async with s.begin():
                async with superadmin_scope(s):
                    ps = await _load(s, fx)
                    numbers = []
                    for index, kind in enumerate(
                        ("WINDOW_FOCUS_LOST", "FULLSCREEN_EXITED", "WINDOW_FOCUS_LOST")
                    ):
                        result = await ingestion.ingest(
                            s, ps, _batch((kind, 30_000)),
                            now=now + timedelta(minutes=index * 5), enqueue=fx.enqueue,
                        )
                        if result.warning is not None:
                            numbers.append(result.warning.number)
                    assert numbers == [1, 2, 3]  # the third is the last warning
                    assert ps.warnings_used == CONFIG.max_warnings
    finally:
        await _cleanup(factory, fx)
        await engine.dispose()


@pytest.mark.asyncio
async def test_an_over_limit_batch_is_refused_rather_than_stored() -> None:
    engine, factory = await _factory_or_skip()
    fx = _Fx()
    try:
        await _seed(factory, fx)
        from app.core.db import superadmin_scope

        now = datetime.now(timezone.utc)
        async with factory() as s:
            async with s.begin():
                async with superadmin_scope(s):
                    ps = await _load(s, fx)
                    await state.count_in_minute(
                        fx.ps_id, now, catalog.CLIENT_RATE_LIMIT_PER_MINUTE
                    )
                    with pytest.raises(ingestion.RateLimited):
                        await ingestion.ingest(
                            s, ps,                             _batch(("MULTIPLE_DISPLAYS_DETECTED", 1_000)),
                            now=now, enqueue=fx.enqueue,
                        )
                    assert await _events(s, fx) == []
    finally:
        await _cleanup(factory, fx)
        await engine.dispose()


@pytest.mark.asyncio
async def test_an_event_for_an_ended_session_is_refused() -> None:
    engine, factory = await _factory_or_skip()
    fx = _Fx()
    try:
        await _seed(factory, fx)
        from app.core.db import superadmin_scope

        async with factory() as s:
            async with s.begin():
                async with superadmin_scope(s):
                    ps = await _load(s, fx)
                    ps.outcome = OUTCOME_COMPLETED
                    await s.flush()
                    with pytest.raises(ingestion.SessionEnded):
                        await ingestion.ingest(
                            s, ps,                             _batch(("MULTIPLE_DISPLAYS_DETECTED", 1_000)),
                            now=datetime.now(timezone.utc), enqueue=fx.enqueue,
                        )
    finally:
        await _cleanup(factory, fx)
        await engine.dispose()


# ══════════════════════════════════════════════════════════════════════════
# 2. TERMINATION, FOR EVERY PATH A TRIGGER
# ══════════════════════════════════════════════════════════════════════════


#: Every client-emittable Path A trigger, with a duration that clears its own
#: rule so the server does not downgrade it. No camera or microphone event is
#: a client event since W-106.
PATH_A_TRIGGERS = [
    ("INTEGRITY_CHECK_FAILED", CONFIG.integrity_failure_termination_seconds * MS),
]


@pytest.mark.parametrize("trigger,duration", PATH_A_TRIGGERS)
@pytest.mark.asyncio
async def test_every_path_a_trigger_ends_the_session_and_the_conversation(
    trigger: str, duration: int | None
) -> None:
    """Section 4.1: end the session immediately, save the answers, tell the
    candidate plainly, record the reason. The conversation is marked
    terminated so `gate.require_active` refuses the next turn."""
    engine, factory = await _factory_or_skip()
    fx = _Fx()
    try:
        await _seed(factory, fx)
        from app.core.db import superadmin_scope
        from app.models.assessment import AssessmentConversation

        async with factory() as s:
            async with s.begin():
                async with superadmin_scope(s):
                    ps = await _load(s, fx)
                    result = await ingestion.ingest(
                        s, ps, _batch((trigger, duration)),
                        now=datetime.now(timezone.utc), enqueue=fx.enqueue,
                    )
                    assert result.termination is not None
                    assert result.termination.reason_code == trigger
                    assert "Your assessment has ended" in result.termination.message
                    assert ps.outcome in (
                        OUTCOME_TERMINATED_INTEGRITY, OUTCOME_TECHNICAL_FAILURE
                    )
                    assert ps.ended_at is not None
                    assert ps.termination_reason == trigger
                    conversation = await s.get(AssessmentConversation, fx.conv_id)
                    assert conversation.status == ingestion.CONVERSATION_TERMINATED
                    assert conversation.completed_at is None
                    rows = await _events(s, fx)
                    assert rows[-1].event_type == trigger
                    assert rows[-1].path == catalog.PATH_A
        # The V-HINT Analysis is written from the answers saved so far.
        assert fx.enqueued == [str(fx.link_id)]
    finally:
        await _cleanup(factory, fx)
        await engine.dispose()


@pytest.mark.asyncio
async def test_a_terminated_conversation_is_refused_by_the_gate() -> None:
    """The gate is what the assessment API calls, so this is the property
    that actually stops the next answer being accepted."""
    engine, factory = await _factory_or_skip()
    fx = _Fx()
    try:
        await _seed(factory, fx)
        from fastapi import HTTPException

        from app.core.db import superadmin_scope
        from app.models.assessment import AssessmentConversation
        from app.services.proctoring import gate

        async with factory() as s:
            async with s.begin():
                async with superadmin_scope(s):
                    ps = await _load(s, fx)
                    conversation = await s.get(AssessmentConversation, fx.conv_id)
                    assert await gate.require_active(s, conversation) is not None
                    await ingestion.ingest(
                        s, ps, _batch(("INTEGRITY_CHECK_FAILED", CONFIG.integrity_failure_termination_seconds * MS)),
                        now=datetime.now(timezone.utc), enqueue=fx.enqueue,
                    )
                    with pytest.raises(HTTPException) as caught:
                        await gate.require_active(s, conversation)
                    assert caught.value.status_code == 409
                    assert "has ended" in caught.value.detail
    finally:
        await _cleanup(factory, fx)
        await engine.dispose()


# ══════════════════════════════════════════════════════════════════════════
# 3. THE THIRD WARNING, BOTH POLICY BRANCHES
# ══════════════════════════════════════════════════════════════════════════


@pytest.mark.asyncio
async def test_the_counter_survives_a_lost_store_record_through_the_row_mirror() -> None:
    """The row is the mirror, and re-seeding from it is what stops a candidate
    getting three fresh warnings because a cache blinked."""
    engine, factory = await _factory_or_skip()
    fx = _Fx()
    try:
        await _seed(factory, fx, warnings_used=2)
        await state.clear_session(fx.ps_id)
        from app.core.db import superadmin_scope

        async with factory() as s:
            async with s.begin():
                async with superadmin_scope(s):
                    ps = await _load(s, fx)
                    result = await ingestion.ingest(
                        s, ps, _batch(("FULLSCREEN_EXITED", 30_000)),
                        now=datetime.now(timezone.utc), enqueue=fx.enqueue,
                    )
                    assert result.warnings_used == CONFIG.max_warnings
                    assert result.termination is None
                    assert result.warning is not None and result.warning.final
    finally:
        await _cleanup(factory, fx)
        await engine.dispose()


async def _three_attempts(fx: _Fx, factory):
    from app.core.db import superadmin_scope

    now = datetime.now(timezone.utc)
    async with factory() as s:
        async with s.begin():
            async with superadmin_scope(s):
                ps = await _load(s, fx)
                result = None
                for index in range(CONFIG.max_warnings):
                    result = await ingestion.ingest(
                        s, ps, _batch(("FULLSCREEN_EXITED", 30_000)),
                        now=now + timedelta(minutes=index * 5), enqueue=fx.enqueue,
                    )
                return result


@pytest.mark.asyncio
async def test_no_attempt_pauses_or_ends_the_assessment() -> None:
    """Owner 2026-12-21 (walkthrough line 104): the third attempt is the last
    warning and a fourth is recorded with no warning; the session stays
    active, no clock stops for a decision, and every attempt is stored."""
    engine, factory = await _factory_or_skip()
    fx = _Fx()
    try:
        await _seed(factory, fx)
        from app.core.db import superadmin_scope

        third = await _three_attempts(fx, factory)
        assert third.termination is None
        assert third.warning is not None and third.warning.number == CONFIG.max_warnings
        assert third.warning.final is True
        later = datetime.now(timezone.utc) + timedelta(minutes=30)
        async with factory() as s:
            async with s.begin():
                async with superadmin_scope(s):
                    ps = await _load(s, fx)
                    fourth = await ingestion.ingest(
                        s, ps, _batch(("FULLSCREEN_EXITED", 30_000)), now=later, enqueue=fx.enqueue,
                    )
                    assert fourth.warning is None and fourth.termination is None
                    assert ps.outcome == OUTCOME_ACTIVE
        async with factory() as s:
            async with superadmin_scope(s):
                reasons = (await s.execute(
                    text("SELECT reason FROM assessment_pauses WHERE conversation_id = :c"),
                    {"c": str(fx.conv_id)},
                )).scalars().all()
                attempts = (await s.execute(
                    text(
                        "SELECT count(*) FROM proctoring_events WHERE proctoring_session_id = :p "
                        "AND event_type = 'FULLSCREEN_EXITED'"
                    ),
                    {"p": str(fx.ps_id)},
                )).scalar_one()
        assert "recruiter_decision" not in reasons
        assert attempts == CONFIG.max_warnings + 1
    finally:
        await _cleanup(factory, fx)
        await engine.dispose()


@pytest.mark.asyncio
async def test_one_act_counts_once(monkeypatch) -> None:
    monkeypatch.undo()  # the real merge window
    engine, factory = await _factory_or_skip()
    fx = _Fx()
    try:
        await _seed(factory, fx)
        from app.core.db import superadmin_scope

        async with factory() as s:
            async with s.begin():
                async with superadmin_scope(s):
                    ps = await _load(s, fx)
                    now = datetime.now(timezone.utc)
                    for kind in ("WINDOW_FOCUS_LOST", "FULLSCREEN_EXITED"):
                        result = await ingestion.ingest(
                            s, ps, _batch((kind, 30_000)), now=now, enqueue=fx.enqueue
                        )
                    assert result.warnings_used == 1
    finally:
        await _cleanup(factory, fx)
        await engine.dispose()


# ══════════════════════════════════════════════════════════════════════════
# 4. HEARTBEAT AND MONITORING GAPS
# ══════════════════════════════════════════════════════════════════════════


# ══════════════════════════════════════════════════════════════════════════
# 5. REPORT GENERATION AND ITS PLACE IN THE V-HINT ANALYSIS
# ══════════════════════════════════════════════════════════════════════════


@pytest.mark.asyncio
async def test_a_report_is_generated_once_and_only_after_the_session_ends() -> None:
    engine, factory = await _factory_or_skip()
    fx = _Fx()
    try:
        await _seed(factory, fx)
        from app.core.db import superadmin_scope

        async with factory() as s:
            async with s.begin():
                async with superadmin_scope(s):
                    ps = await _load(s, fx)
                    with pytest.raises(proctoring_report.ReportNotReady):
                        await proctoring_report.generate(s, ps)
                    await ingestion.ingest(
                        s, ps, _batch(("INTEGRITY_CHECK_FAILED", CONFIG.integrity_failure_termination_seconds * MS)),
                        now=datetime.now(timezone.utc), enqueue=fx.enqueue,
                    )
                    first = await proctoring_report.generate(s, ps)
                    second = await proctoring_report.generate(s, ps)
                    assert first.id == second.id
                    assert first.report_content["outcome"]
                    assert "technical problem" in first.report_content["outcome"].lower()
    finally:
        await _cleanup(factory, fx)
        await engine.dispose()


@pytest.mark.asyncio
async def test_the_generated_report_describes_what_actually_happened() -> None:
    engine, factory = await _factory_or_skip()
    fx = _Fx()
    try:
        await _seed(factory, fx)
        from app.core.db import superadmin_scope

        now = datetime.now(timezone.utc)
        async with factory() as s:
            async with s.begin():
                async with superadmin_scope(s):
                    ps = await _load(s, fx)
                    await ingestion.ingest(
                        s, ps, _batch(("WINDOW_FOCUS_LOST", 30_000)),
                        now=now, enqueue=fx.enqueue,
                    )
                    await ingestion.ingest(
                        s, ps, _batch(("BLOCKED_ACTION_ATTEMPTED", None)),
                        now=now + timedelta(minutes=2), enqueue=fx.enqueue,
                    )
                    ps.outcome = OUTCOME_COMPLETED
                    ps.ended_at = now + timedelta(minutes=30)
                    await s.flush()
                    row = await proctoring_report.generate(s, ps)
                    content = row.report_content
                    assert content["candidate"] == "Proctored Candidate"
                    assert "Platform Engineer" in content["assessment"]
                    screen = " ".join(content["findings"]["screen_browser"])
                    assert "attempted these once" in screen
                    assert "warned once" in content["outcome"]
                    assert len(content["activity_log"]) == 2
    finally:
        await _cleanup(factory, fx)
        await engine.dispose()


@pytest.mark.asyncio
async def test_the_report_reaches_the_vhint_payload_through_the_loader() -> None:
    """Section 11: "Report appears correctly in the Executive Profile." The
    Executive Profile is the V-HINT Analysis, and `load_report_out` is what
    `api/assessments.get_report` attaches."""
    engine, factory = await _factory_or_skip()
    fx = _Fx()
    try:
        await _seed(factory, fx)
        from app.core.db import superadmin_scope

        async with factory() as s:
            async with s.begin():
                async with superadmin_scope(s):
                    ps = await _load(s, fx)
                    assert await proctoring_report.load_report_out(s, fx.link_id) is None
                    await ingestion.ingest(
                        s, ps, _batch(("INTEGRITY_CHECK_FAILED", CONFIG.integrity_failure_termination_seconds * MS)),
                        now=datetime.now(timezone.utc), enqueue=fx.enqueue,
                    )
                    await proctoring_report.generate(s, ps)
                    out = await proctoring_report.load_report_out(s, fx.link_id)
                    assert out is not None
                    assert out.candidate == "Proctored Candidate"
                    assert out.closing
                    assert out.generated_at is not None
                    from app.services.siddhi import numbers

                    assert not numbers.scan(out, path="proctoring")
    finally:
        await _cleanup(factory, fx)
        await engine.dispose()


@pytest.mark.asyncio
async def test_an_application_with_no_proctoring_session_has_no_report() -> None:
    """`FunctionalReportOut.proctoring` is None rather than an error: a report
    written before proctoring existed still has to open."""
    engine, factory = await _factory_or_skip()
    fx = _Fx()
    try:
        await _seed(factory, fx)
        from app.core.db import superadmin_scope

        async with factory() as s:
            async with superadmin_scope(s):
                assert await proctoring_report.load_report_out(s, uuid.uuid4()) is None
    finally:
        await _cleanup(factory, fx)
        await engine.dispose()


@pytest.mark.asyncio
async def test_an_abandoned_session_is_settled_and_reported() -> None:
    """The reconciler's rule, exercised through the same `end_session` the
    task calls: a candidate who closed the tab leaves an active session that
    nothing else will ever close."""
    engine, factory = await _factory_or_skip()
    fx = _Fx()
    try:
        stale = datetime.now(timezone.utc) - timedelta(days=30)
        await _seed(factory, fx, heartbeat_at=stale)
        from app.core.db import superadmin_scope

        async with factory() as s:
            async with s.begin():
                async with superadmin_scope(s):
                    ps = await _load(s, fx)
                    await ingestion.end_session(
                        s, ps, outcome=OUTCOME_ABANDONED, reason_code=None,
                        now=datetime.now(timezone.utc),
                    )
                    assert ps.outcome == OUTCOME_ABANDONED
                    row = await proctoring_report.generate(s, ps)
                    assert "not completed" in row.report_content["outcome"]
    finally:
        await _cleanup(factory, fx)
        await engine.dispose()

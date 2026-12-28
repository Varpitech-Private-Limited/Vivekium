"""The Conversation notes pipeline end to end (owner, 2026-12-28).

Rewritten on 2026-12-28 with the change it pins: the warning counter, the
third-warning policy and every termination were removed, so the tests that
drove them went with them. What is pinned now, against the real database and
the real short-lived store (DynamoDB Local), because only there are the CHECK
constraints, the conditional writes and the committed gate row real:

  * every event is stored as a note and never warns or ends anything, however
    many arrive;
  * the gate refuses only a session that is over for a reason that is not a
    note;
  * a heartbeat gap and a second device are noted, never an ending;
  * the notes are written once the session ends, and reach the V-HINT payload
    through the loader the route uses.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone

import pytest
from fastapi import HTTPException
from sqlalchemy import select, text

from app.models.proctoring import (
    OUTCOME_ABANDONED,
    OUTCOME_ACTIVE,
    OUTCOME_COMPLETED,
    OUTCOME_TECHNICAL_FAILURE,
    OUTCOME_TERMINATED_INTEGRITY,
    OUTCOME_TERMINATED_WARNINGS,
)
from app.schemas.assessments import AnswerBehaviourIn
from app.schemas.proctoring import EventBatchIn, EventIn
from app.services.proctoring import behaviour, catalog, gate, ingestion, state
from app.services.proctoring import report as proctoring_report
from app.services.proctoring.config import get_config
from harness.tenant_cleanup import purge_tenants_sql

CONFIG = get_config()
MS = 1000


@pytest.fixture(autouse=True)
def _no_merge_window(monkeypatch):
    """Tests drive separate acts back to back; the merge window runs on the
    store's own clock, so it is switched off except where it is the subject."""
    real = state.start_cooldown

    async def _start_cooldown(session_id, key, seconds):
        if key != ingestion._AWAY_WINDOW:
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


async def _seed(
    factory,
    fx: _Fx,
    *,
    outcome: str = OUTCOME_ACTIVE,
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
                    outcome=outcome,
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


def _batch(*events: tuple[str, int | None] | tuple[str, int | None, dict]) -> EventBatchIn:
    now = datetime.now(timezone.utc)
    return EventBatchIn(
        events=[
            EventIn(
                event_type=event[0], occurred_at=now, duration_ms=event[1],
                metadata=event[2] if len(event) > 2 else {},
            )
            for event in events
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
# 1. EVERY EVENT IS A NOTE
# ══════════════════════════════════════════════════════════════════════════


async def _in_session(factory, fx: _Fx, work):
    from app.core.db import superadmin_scope

    async with factory() as s:
        async with s.begin():
            async with superadmin_scope(s):
                return await work(s, await _load(s, fx))


@pytest.mark.asyncio
async def test_every_event_is_stored_as_a_note_and_warns_nobody() -> None:
    engine, factory = await _factory_or_skip()
    fx = _Fx()
    try:
        await _seed(factory, fx)

        async def work(s, ps):
            out = await ingestion.ingest(
                s, ps, _batch(
                    ("WINDOW_FOCUS_LOST", 9_000),
                    ("BLOCKED_ACTION_ATTEMPTED", None, {"action": "paste"}),
                    ("SECOND_VOICE_HEARD", None),
                    ("MULTIPLE_DISPLAYS_DETECTED", None),
                ),
                now=datetime.now(timezone.utc),
            )
            assert (out.accepted, out.status, out.refused) == (4, OUTCOME_ACTIVE, [])
            assert set(type(out).model_fields) == {"accepted", "status", "refused"}
            rows = await _events(s, fx)
            assert {r.event_type for r in rows} == {
                "WINDOW_FOCUS_LOST", "BLOCKED_ACTION_ATTEMPTED", "SECOND_VOICE_HEARD",
                "MULTIPLE_DISPLAYS_DETECTED",
            }
            assert {(r.path, r.warning_issued, r.warning_number) for r in rows} == {
                (catalog.PATH_NOTED, False, None)
            }
            assert ps.warnings_used == 0

        await _in_session(factory, fx, work)
    finally:
        await _cleanup(factory, fx)
        await engine.dispose()


@pytest.mark.asyncio
async def test_one_refused_event_does_not_discard_the_valid_ones_beside_it() -> None:
    engine, factory = await _factory_or_skip()
    fx = _Fx()
    try:
        await _seed(factory, fx)

        async def work(s, ps):
            now = datetime.now(timezone.utc).isoformat()
            batch = EventBatchIn(events=[
                {"event_type": "WINDOW_FOCUS_LOST", "occurred_at": now, "duration_ms": 9_000},
                {"event_type": "SECOND_DEVICE_DETECTED", "occurred_at": now},
                {"event_type": "FACE_ABSENT_BRIEF", "occurred_at": now},
                {"nonsense": True},
            ])
            out = await ingestion.ingest(s, ps, batch, now=datetime.now(timezone.utc))
            assert out.accepted == 1
            assert out.refused == ["SECOND_DEVICE_DETECTED", "FACE_ABSENT_BRIEF", "invalid"]

        await _in_session(factory, fx, work)
    finally:
        await _cleanup(factory, fx)
        await engine.dispose()


@pytest.mark.asyncio
async def test_no_number_of_notes_ends_the_conversation() -> None:
    """Owner, 2026-12-28: these never end the conversation."""
    engine, factory = await _factory_or_skip()
    fx = _Fx()
    try:
        await _seed(factory, fx)
        from app.models.assessment import AssessmentConversation

        async def work(s, ps):
            for _ in range(12):
                await ingestion.ingest(
                    s, ps, _batch(
                        ("WINDOW_FOCUS_LOST", 60_000), ("FULLSCREEN_EXITED", 60_000),
                        ("BLOCKED_ACTION_ATTEMPTED", None, {"action": "paste"}),
                        ("SECOND_VOICE_HEARD", None), ("INTEGRITY_CHECK_WARNING", 120_000),
                    ),
                    now=datetime.now(timezone.utc),
                )
            for kind in sorted(catalog.CONDUCT_EVENTS):
                await ingestion.apply_server_event(s, ps, kind, now=datetime.now(timezone.utc))
            assert ps.outcome == OUTCOME_ACTIVE and ps.ended_at is None
            conversation = await s.get(AssessmentConversation, fx.conv_id)
            assert await gate.require_active(s, conversation) is ps
            assert len(await _events(s, fx)) == 62

        await _in_session(factory, fx, work)
    finally:
        await _cleanup(factory, fx)
        await engine.dispose()


@pytest.mark.asyncio
async def test_a_server_event_cannot_be_written_under_a_client_identifier() -> None:
    engine, factory = await _factory_or_skip()
    fx = _Fx()
    try:
        await _seed(factory, fx)

        async def work(s, ps):
            with pytest.raises(ValueError):
                await ingestion.apply_server_event(
                    s, ps, "WINDOW_FOCUS_LOST", now=datetime.now(timezone.utc)
                )

        await _in_session(factory, fx, work)
    finally:
        await _cleanup(factory, fx)
        await engine.dispose()


@pytest.mark.asyncio
async def test_an_over_limit_batch_is_refused_rather_than_stored() -> None:
    engine, factory = await _factory_or_skip()
    fx = _Fx()
    try:
        await _seed(factory, fx)

        async def work(s, ps):
            await state.count_in_minute(
                ps.id, datetime.now(timezone.utc), catalog.CLIENT_RATE_LIMIT_PER_MINUTE
            )
            with pytest.raises(ingestion.RateLimited):
                await ingestion.ingest(
                    s, ps, _batch(("WINDOW_FOCUS_LOST", 9_000)), now=datetime.now(timezone.utc)
                )
            assert await _events(s, fx) == []

        await _in_session(factory, fx, work)
    finally:
        await _cleanup(factory, fx)
        await engine.dispose()


# ══════════════════════════════════════════════════════════════════════════
# 2. WHAT THE GATE REFUSES
# ══════════════════════════════════════════════════════════════════════════


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "outcome",
    [OUTCOME_COMPLETED, OUTCOME_ABANDONED, OUTCOME_TECHNICAL_FAILURE,
     OUTCOME_TERMINATED_INTEGRITY, OUTCOME_TERMINATED_WARNINGS],
)
async def test_an_ended_session_takes_no_further_event_and_the_gate_refuses_it(outcome) -> None:
    """Nothing writes the two `terminated_*` outcomes now; a session that ended
    that way before stays ended."""
    engine, factory = await _factory_or_skip()
    fx = _Fx()
    try:
        await _seed(factory, fx, outcome=outcome)
        from app.models.assessment import AssessmentConversation

        async def work(s, ps):
            with pytest.raises(ingestion.SessionEnded):
                await ingestion.ingest(
                    s, ps, _batch(("WINDOW_FOCUS_LOST", 9_000)), now=datetime.now(timezone.utc)
                )
            conversation = await s.get(AssessmentConversation, fx.conv_id)
            with pytest.raises(HTTPException) as refused:
                await gate.require_active(s, conversation)
            assert refused.value.detail == gate.SESSION_ENDED_DETAIL

        await _in_session(factory, fx, work)
    finally:
        await _cleanup(factory, fx)
        await engine.dispose()


# ══════════════════════════════════════════════════════════════════════════
# 3. HEARTBEAT, GAPS AND A SECOND DEVICE
# ══════════════════════════════════════════════════════════════════════════


@pytest.mark.asyncio
async def test_a_heartbeat_gap_is_noted_and_never_ends_the_session() -> None:
    engine, factory = await _factory_or_skip()
    fx = _Fx()
    try:
        stale = datetime.now(timezone.utc) - timedelta(seconds=CONFIG.heartbeat_gap_seconds * 20)
        await _seed(factory, fx, heartbeat_at=stale)

        async def work(s, ps):
            out = await ingestion.heartbeat(
                s, ps, monitoring={"handlers": True}, now=datetime.now(timezone.utc)
            )
            assert out.status == OUTCOME_ACTIVE
            assert set(type(out).model_fields) == {"status", "server_time", "interval_seconds"}
            assert [r.event_type for r in await _events(s, fx)] == ["MONITORING_INTERRUPTED"]

        await _in_session(factory, fx, work)
    finally:
        await _cleanup(factory, fx)
        await engine.dispose()


@pytest.mark.asyncio
async def test_two_pages_heartbeating_together_are_noted_once_as_a_second_device() -> None:
    engine, factory = await _factory_or_skip()
    fx = _Fx()
    try:
        await _seed(factory, fx)

        async def work(s, ps):
            now = datetime.now(timezone.utc)
            for index, page in enumerate(["page-aaaaaaaa", "page-bbbbbbbb"] * 3):
                await ingestion.heartbeat(
                    s, ps, monitoring={"handlers": True},
                    now=now + timedelta(seconds=index * 2), page_id=page,
                )
            assert [r.event_type for r in await _events(s, fx)] == ["SECOND_DEVICE_DETECTED"]
            assert ps.outcome == OUTCOME_ACTIVE

        await _in_session(factory, fx, work)
    finally:
        await _cleanup(factory, fx)
        await engine.dispose()


# ══════════════════════════════════════════════════════════════════════════
# 4. A WHOLE ANSWER AT ONCE
# ══════════════════════════════════════════════════════════════════════════


@pytest.mark.asyncio
async def test_a_whole_answer_that_arrived_without_typing_is_noted_once() -> None:
    engine, factory = await _factory_or_skip()
    fx = _Fx()
    try:
        await _seed(factory, fx)
        from app.models.assessment import AssessmentConversation

        async def work(s, ps):
            conversation = await s.get(AssessmentConversation, fx.conv_id)
            typed = AnswerBehaviourIn(keydown_offsets_ms=[i * 150 for i in range(20)])
            noted = await behaviour.record_answer_behaviour(
                s, ps, conversation, None, typed, final_length=CONFIG.low_ratio_min_length * 4,
            )
            assert noted is True
            rows = await _events(s, fx)
            assert [r.event_type for r in rows] == ["WHOLE_ANSWER_AT_ONCE"]
            assert rows[0].metadata_json["rules"] == ["text_without_typing"]

        await _in_session(factory, fx, work)
    finally:
        await _cleanup(factory, fx)
        await engine.dispose()


# ══════════════════════════════════════════════════════════════════════════
# 5. THE NOTES AND THEIR PLACE IN THE V-HINT ANALYSIS
# ══════════════════════════════════════════════════════════════════════════


@pytest.mark.asyncio
async def test_the_notes_are_written_once_only_after_the_session_ends() -> None:
    engine, factory = await _factory_or_skip()
    fx = _Fx()
    try:
        await _seed(factory, fx)

        async def work(s, ps):
            now = datetime.now(timezone.utc)
            with pytest.raises(proctoring_report.ReportNotReady):
                await proctoring_report.generate(s, ps)
            await ingestion.ingest(s, ps, _batch(("WINDOW_FOCUS_LOST", 30_000)), now=now)
            await ingestion.ingest(
                s, ps, _batch(("BLOCKED_ACTION_ATTEMPTED", None, {"action": "paste"})), now=now,
            )
            ps.outcome = OUTCOME_COMPLETED
            ps.ended_at = now + timedelta(minutes=30)
            await s.flush()
            first = await proctoring_report.generate(s, ps)
            second = await proctoring_report.generate(s, ps)
            assert first.id == second.id
            content = first.report_content
            assert content["outcome"] == "Conversation completed."
            assert content["findings"]["screen_browser"] == [
                "Left the conversation screen once, for thirty seconds.",
                "Tried to paste text into an answer once.",
            ]
            assert len(content["activity_log"]) == 2

        await _in_session(factory, fx, work)
    finally:
        await _cleanup(factory, fx)
        await engine.dispose()


@pytest.mark.asyncio
async def test_the_notes_reach_the_vhint_payload_through_the_loader() -> None:
    engine, factory = await _factory_or_skip()
    fx = _Fx()
    try:
        await _seed(factory, fx)

        async def work(s, ps):
            assert await proctoring_report.load_report_out(s, fx.link_id) is None
            await ingestion.ingest(
                s, ps, _batch(("SECOND_VOICE_HEARD", None)), now=datetime.now(timezone.utc)
            )
            await ingestion.end_session(
                s, ps, outcome=OUTCOME_ABANDONED, reason_code=None, now=datetime.now(timezone.utc)
            )
            await proctoring_report.generate(s, ps)
            out = await proctoring_report.load_report_out(s, fx.link_id)
            assert out is not None and out.findings.audio == ["Another voice was heard once."]
            assert "not completed" in out.outcome
            from app.services.siddhi import numbers

            assert not numbers.scan(out, path="proctoring")
            assert await proctoring_report.load_report_out(s, uuid.uuid4()) is None

        await _in_session(factory, fx, work)
    finally:
        await _cleanup(factory, fx)
        await engine.dispose()

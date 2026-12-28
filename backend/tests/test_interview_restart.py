"""Assessments already in progress restart as the interview (W-106, design
section 8). Real tables, a second connection for every assertion."""
from __future__ import annotations

import json
import uuid
from datetime import datetime, timedelta, timezone

import pytest

from app.core.db import superadmin_scope
from app.services import answer_classification
from app.services.assessment_conversation import restart
from app.workers import dispatch as dispatch_mod
from app.workers import schedule
from tests import conversation_world as cw
from tests import interview_world as iw
from tests.candidate_session import close_candidate_session, create_candidate_session


@pytest.fixture(autouse=True)
def _coverage_agent(monkeypatch):
    """The conversation agent, scripted (`interview_world.script_agent`)."""
    return iw.script_agent(monkeypatch)


@pytest.fixture(autouse=True)
def _substantive(monkeypatch):
    async def _classify(**kwargs):
        return answer_classification.Classification(
            label="substantive", confidence="high", reason="stub", needs_rechallenge=False,
            scorable=True,
        )

    monkeypatch.setattr(answer_classification, "classify", _classify)


@pytest.fixture
async def candidate():
    if not await cw.reachable():
        pytest.skip("no database reachable")
    schedule.clear_recorded()
    dispatch_mod.clear_recorded()
    factory = cw.sessions()
    person = await create_candidate_session(factory)
    try:
        yield person
    finally:
        await close_candidate_session(factory, person)


async def _older(candidate, *, mode: str, started: bool, completed: bool = False) -> cw.World:
    """An assessment as an earlier format left it: questions of the old types
    with one answer and a message, a case for a paper, a proctoring session."""
    from app.models.assessment import AssessmentAnswer, AssessmentMessage, CandidateQuestion
    from app.models.assessment_paper import AssessmentCase

    factory = cw.sessions()
    world = await cw.seed(
        factory, candidate_id=candidate.candidate_id, plan=cw.PROSE_ONLY, started=started,
    )
    now = datetime.now(timezone.utc)
    columns = {
        "mode": mode, "turn_seq": 3 if started else 0,
        "composition_json": '{"level": "Junior"}' if mode == "paper" else None,
    }
    if started:
        columns |= {"deadline_at": now + timedelta(minutes=30), "prompt_shown_at": now}
    if completed:
        columns |= {"status": "completed", "completed_at": now, "submit_reason": "candidate"}
    await cw.set_conversation(factory, world, **columns)
    async with factory() as s:
        async with s.begin():
            async with superadmin_scope(s):
                if mode == "paper":
                    s.add(AssessmentCase(
                        tenant_id=world.tenant, job_candidate_link_id=world.link, ordinal=1,
                        title="Late", situation="A release slipped.",
                    ))
                if started:
                    question = await s.get(CandidateQuestion, world.questions[0])
                    message = AssessmentMessage(
                        tenant_id=world.tenant, conversation_id=world.conversation, ordinal=1,
                        speaker="candidate", domain="must_have", question_key=str(question.id),
                        content="An old answer.",
                    )
                    s.add(message)
                    await s.flush()
                    s.add(AssessmentAnswer(
                        tenant_id=world.tenant, conversation_id=world.conversation,
                        question_id=question.id, message_id=message.id,
                        question_type=question.question_type, answer_json={"text": "old"},
                        submitted_at=now,
                    ))
    return world


async def _count(world, sql: str) -> int:
    return len(await cw.committed(cw.sessions(), sql, c=str(world.conversation), l=str(world.link)))


async def _reset(world) -> bool:
    from app.models.assessment import AssessmentConversation
    from app.models.candidate import JobCandidateLink

    async with cw.sessions()() as s:
        async with s.begin():
            async with superadmin_scope(s):
                conversation = await s.get(AssessmentConversation, world.conversation)
                link = await s.get(JobCandidateLink, world.link)
                return await restart.reset_if_older(
                    s, conversation, link, now=datetime.now(timezone.utc)
                )


async def _assert_reset(world) -> None:
    row = await cw.conversation_row(cw.sessions(), world)
    assert row.mode == "conversational" and row.started_at is None and row.turn_seq == 0
    assert row.deadline_at is None and row.composition_json is None
    assert row.credit_reconciled_at is None
    assert await _count(world, "SELECT id FROM candidate_questions WHERE job_candidate_link_id = :l") == 0
    assert await _count(world, "SELECT id FROM assessment_cases WHERE job_candidate_link_id = :l") == 0
    assert await _count(world, "SELECT id FROM assessment_messages WHERE conversation_id = :c") == 0
    assert await _count(world, "SELECT id FROM proctoring_sessions WHERE conversation_id = :c") == 0
    assert await _count(world, "SELECT id FROM assessment_answers WHERE conversation_id = :c") == 0
    # Consent is not deleted: the new tick replaces it.
    assert await _count(world, "SELECT id FROM assessment_consents WHERE conversation_id = :c") == 1


@pytest.mark.parametrize(
    ("mode", "started"),
    [("paper", False), ("paper", True), ("conversational", True), ("conversational", False)],
    ids=["invited_paper", "started_paper", "started_old_chat", "invited_old_chat"],
)
async def test_each_state_in_progress_restarts_once(candidate, mode, started) -> None:
    world = await _older(candidate, mode=mode, started=started)
    try:
        assert await _reset(world) is True
        await _assert_reset(world)
        assert await _reset(world) is False, "running it twice changes nothing"
        await _assert_reset(world)
    finally:
        await cw.cleanup(cw.sessions(), world)


async def test_opening_the_consent_screen_restarts_an_older_assessment(candidate) -> None:
    world = await _older(candidate, mode="paper", started=True)
    try:
        with iw.client(candidate) as http:
            consent = iw.ok(http.get(f"{iw.BASE}/conversations/links/{world.link}/consent"))
        assert consent["consent"]["checkbox_label"]
        await _assert_reset(world)
    finally:
        await cw.cleanup(cw.sessions(), world)


@pytest.mark.parametrize("mode", ["paper", "conversational"])
async def test_a_finished_assessment_is_never_touched(candidate, mode) -> None:
    world = await _older(candidate, mode=mode, started=True, completed=True)
    try:
        assert await _reset(world) is False
        row = await cw.conversation_row(cw.sessions(), world)
        assert row.mode == mode and row.started_at is not None and row.status == "completed"
        assert await _count(world, "SELECT id FROM assessment_messages WHERE conversation_id = :c") == 1
    finally:
        await cw.cleanup(cw.sessions(), world)


async def test_a_new_invitation_being_prepared_is_not_older(candidate) -> None:
    world = await iw.seed(cw.sessions(), candidate_id=candidate.candidate_id, level="CXO")
    try:
        await cw.set_conversation(cw.sessions(), world, composition_json=None)
        assert await _reset(world) is False
        assert await _count(world, "SELECT id FROM candidate_questions WHERE job_candidate_link_id = :l") == len(
            world.questions)
    finally:
        await cw.cleanup(cw.sessions(), world)


async def test_a_plan_of_the_fixed_count_engine_is_older(candidate) -> None:
    """A not finished plan written before the coverage engine (no `engine`) is
    reset, so the conversation is prepared again by coverage."""
    world = await iw.seed(cw.sessions(), candidate_id=candidate.candidate_id)
    try:
        await cw.set_conversation(
            cw.sessions(), world, composition_json=json.dumps({"format": "ai_interview_v1", "total": 25, "slots": []}),
        )
        assert await _reset(world) is True
    finally:
        await cw.cleanup(cw.sessions(), world)


async def test_a_restarted_assessment_is_charged_once_when_its_report_is_ready(candidate) -> None:
    """Build document section 11: no credit at completion, failure or
    abandonment; one, once, when the V-HINT report is ready."""
    world = await _older(candidate, mode="paper", started=True)
    try:
        assert await _reset(world) is True
        # What `generation.prepare` writes next, then the candidate sits it.
        ledger = iw.ledger_for(world)
        pool = await iw.add_questions(cw.sessions(), world, iw.chunks(iw.conversation_ids(ledger), 5))
        await cw.set_conversation(
            cw.sessions(), world, composition_json=json.dumps(iw.composition("CXO", pool)),
            coverage_json=json.dumps(ledger),
        )
        await _bind_cycle(world)
        await _proctoring(world, candidate)
        with iw.client(candidate) as http:
            tab = iw.Tab(http, world)
            # The old tick no longer starts anything; the new one does.
            refused = tab.start()
            assert refused.status_code == 409, refused.text
            iw.ok(http.post(
                f"{iw.BASE}/conversations/links/{world.link}/consent", json={"agreed": True}
            ))
            view = iw.ok(tab.start())
            while view["status"] == "active":
                view = iw.ok(tab.respond(iw.FULL))
            iw.ok(tab.start())
        assert view["status"] == "completed"
        charges = "SELECT event_type FROM credit_ledger WHERE job_candidate_link_id = :l"
        assert await cw.committed(cw.sessions(), charges, l=str(world.link)) == []

        from app.models.job import Job
        from app.services import credits

        async def ready(session):
            job = await session.get(Job, world.job)
            return await credits.charge_report(session, tenant_id=world.tenant, link_id=world.link, job=job)

        for _ in range(2):  # the report's transaction, and a rewrite: one charge
            async with cw.sessions()() as session:
                async with session.begin():
                    async with superadmin_scope(session):
                        await ready(session)
        assert [row[0] for row in await cw.committed(cw.sessions(), charges, l=str(world.link))] == [
            "report_ready"
        ]
    finally:
        await cw.cleanup(cw.sessions(), world)


async def _bind_cycle(world) -> None:
    from app.services import evaluation_cycles
    from tests import evaluation_fixtures

    cycle_id = await evaluation_fixtures.freeze(world.job)
    await iw.run(
        cw.sessions(), "UPDATE job_candidate_links SET evaluation_cycle_id = :c WHERE id = :l",
        c=str(cycle_id), l=str(world.link),
    )
    async with cw.sessions()() as s:
        async with superadmin_scope(s):
            found = await evaluation_cycles.for_application(s, world.link)
    await cw.set_conversation(
        cw.sessions(), world, questions_contract_digest=found.contract_digest,
        skill_snapshot_id=None, contract_digest=None,
    )


async def _proctoring(world, candidate) -> None:
    from app.models.proctoring import OUTCOME_ACTIVE, ProctoringSession

    now = datetime.now(timezone.utc)
    async with cw.sessions()() as s:
        async with s.begin():
            async with superadmin_scope(s):
                s.add(ProctoringSession(
                    id=uuid.uuid4(), tenant_id=world.tenant, conversation_id=world.conversation,
                    job_candidate_link_id=world.link, candidate_id=candidate.candidate_id,
                    job_id=world.job, consented_at=now, started_at=now, outcome=OUTCOME_ACTIVE,
                ))

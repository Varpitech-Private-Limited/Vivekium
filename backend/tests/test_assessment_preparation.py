"""Preparing a candidate's assessment: the incident of 2026-12-20, end to end.

A candidate's start dispatched question generation, the browser then polled the
rate-limited start every five seconds until it answered 429 for ever, and the
generation run held one transaction across two minutes of model calls until
the cluster's idle-in-transaction timeout killed it, so the questions were
never written and the page said "preparing" for ever.

These walk the real routes with a real candidate session and the real task
body against Postgres; only the model is scripted. The worker's connections
carry a ONE SECOND idle-in-transaction timeout and the question writer takes
longer than that, so a run that held its transaction across the call is
killed here exactly as it was in production.
"""
from __future__ import annotations

import asyncio
import json
from datetime import datetime, timedelta, timezone

import pytest

from app.core import kv
from app.core.config import Settings, get_settings
from app.services import llm_router, locks
from app.services.assessment_conversation import turns
from app.services.assessment_conversation import generation
from app.workers import dispatch as dispatch_mod
from app.workers import runtime
from app.workers.tasks_questions import generate_candidate_questions
from harness.doubles import interview_model
from tests import conversation_world as cw
from tests import evaluation_fixtures
from tests import interview_world as iw
from tests.candidate_session import close_candidate_session, create_candidate_session

GENERATE = "pickready.generate_candidate_questions"


@pytest.fixture
async def candidate():
    if not await cw.reachable():
        pytest.skip("no database reachable")
    factory = cw.sessions()
    person = await create_candidate_session(factory)
    try:
        yield person
    finally:
        await close_candidate_session(factory, person)


def _short_idle_timeout(monkeypatch) -> None:
    """Every worker connection ends a transaction left idle for one second."""
    real = runtime.new_engine

    def _engine(**kwargs):
        kwargs["connect_args"]["server_settings"]["idle_in_transaction_session_timeout"] = "1000"
        return real(**kwargs)

    monkeypatch.setattr(runtime, "new_engine", _engine)


class _SlowRouter:
    """The scripted vendor, slower than the timeout. Installed UNDER the real
    `invoke_llm`, so the product's own REL-D12 commit runs before each call."""

    def __init__(self) -> None:
        self.calls: list[str] = []

    async def inner(self, task_type, messages, *args, **kwargs):
        self.calls.append(task_type)
        await asyncio.sleep(1.5)
        return json.dumps(interview_model.ANSWERS[task_type](json.loads(messages[1]["content"])))


def _preparation(http, world):
    response = http.get(f"{cw.BASE}/conversations/links/{world.link}/readiness")
    assert response.status_code == 200, response.text
    return response.json()


async def test_start_prepares_and_the_poll_says_ready(
    candidate, monkeypatch
) -> None:
    cw.quiet_models(monkeypatch)
    _short_idle_timeout(monkeypatch)
    router = _SlowRouter()
    monkeypatch.setattr(llm_router, "_invoke_llm_inner", router.inner)
    factory = cw.sessions()
    world = await _world(candidate)
    try:
        with iw.client(candidate) as http:
            started = http.post(f"{cw.BASE}/conversations/links/{world.link}/start")
            assert started.status_code == 409, started.text
            assert dispatch_mod.recorded_names().count(GENERATE) == 1
            assert _preparation(http, world)["state"] == "preparing"

            # The worker runs the dispatched task: past the idle timeout, intact.
            await asyncio.to_thread(generate_candidate_questions, str(world.link))
            assert router.calls
            assert _preparation(http, world)["state"] == "ready"

        row = await cw.conversation_row(factory, world)
        assert row.questions_failed_at is None and row.mode == "conversational"
    finally:
        await cw.cleanup(factory, world)


_PROJECT_READ_NOW = (
    "INSERT INTO candidate_projects (id, candidate_id, name, description, submission_kind, status, processed_at) "
    "VALUES (gen_random_uuid(), :c, 'Shop', 'A shop.', 'files', 'processed', clock_timestamp())"
)


async def test_a_project_read_while_the_paper_is_written_is_not_lost(candidate, monkeypatch) -> None:
    """The run read the projects at its start, so its paper does not know this
    one, however much later the paper was saved. It is written again, once, and
    no sooner than the window between two paid runs."""
    cw.quiet_models(monkeypatch)
    factory = cw.sessions()
    world = await _world(candidate)
    given = []

    async def _model(task_type, messages, *args, **kwargs):
        if not given:
            given.append(True)
            await asyncio.to_thread(_give_project, candidate.candidate_id)
        return json.dumps(interview_model.ANSWERS[task_type](json.loads(messages[1]["content"])))

    def _give_project(candidate_id) -> None:
        asyncio.run(iw.run(cw.sessions(), _PROJECT_READ_NOW, c=str(candidate_id)))

    monkeypatch.setattr(llm_router, "_invoke_llm_inner", _model)
    try:
        with iw.client(candidate) as http:
            assert http.post(f"{cw.BASE}/conversations/links/{world.link}/start").status_code == 409
            assert _preparation(http, world)["state"] == "preparing"
            await asyncio.to_thread(generate_candidate_questions, str(world.link))
            assert given
            assert _preparation(http, world)["state"] == "preparing", "the paper does not know the project"
            assert dispatch_mod.recorded_names().count(GENERATE) == 1, "paced"
            await cw.set_conversation(
                factory, world, questions_requested_at=datetime.now(timezone.utc) - timedelta(minutes=11)
            )
            assert _preparation(http, world)["state"] == "preparing"
            assert dispatch_mod.recorded_names().count(GENERATE) == 2
            await asyncio.to_thread(generate_candidate_questions, str(world.link))
            assert _preparation(http, world)["state"] == "ready"
            assert dispatch_mod.recorded_names().count(GENERATE) == 2, "one project, one rewrite"
    finally:
        await iw.run(factory, "DELETE FROM candidate_projects WHERE candidate_id = :c", c=str(candidate.candidate_id))
        await cw.cleanup(factory, world)


async def test_a_killed_run_has_let_go_before_the_page_offers_try_again(candidate, monkeypatch) -> None:
    """Past the run's own deadline, short of the window the page waits."""
    settings = get_settings()
    kept: list[int] = []
    real = kv.set_if_absent

    async def _record(key, value, seconds):
        if key.startswith(f"lease:{locks.QUESTIONS}:"):
            kept.append(seconds)
        return await real(key, value, seconds)

    async def _nothing(session, conversation):
        return None

    monkeypatch.setattr(kv, "set_if_absent", _record)
    monkeypatch.setattr(generation, "prepare", _nothing)
    factory = cw.sessions()
    world = await _world(candidate)
    try:
        await asyncio.to_thread(generate_candidate_questions, str(world.link))
    finally:
        await cw.cleanup(factory, world)
    assert len(kept) == 1
    assert settings.assessment_paper_deadline_seconds + 60 <= kept[0] <= settings.assessment_question_redispatch_seconds - 60


def test_a_deadline_the_lease_cannot_hold_is_refused_at_boot() -> None:
    with pytest.raises(ValueError, match="two minutes below"):
        Settings(assessment_paper_deadline_seconds=500, assessment_question_redispatch_seconds=600)


async def test_a_failed_preparation_is_terminal_until_the_candidate_tries_again(
    candidate, monkeypatch
) -> None:
    cw.quiet_models(monkeypatch)

    async def _broken(session, conversation):
        raise RuntimeError("the generator failed in this test")

    monkeypatch.setattr(generation, "prepare", _broken)
    factory = cw.sessions()
    world = await _world(candidate)
    try:
        with iw.client(candidate) as http:
            http.post(f"{cw.BASE}/conversations/links/{world.link}/start")
            with pytest.raises(RuntimeError):
                await asyncio.to_thread(generate_candidate_questions, str(world.link))
            failed = _preparation(http, world)
            assert failed["state"] == "failed"
            assert failed["message"] == turns.PREPARATION_FAILED_DETAIL
            # Polled again and again: it stays terminal and asks for nothing.
            assert _preparation(http, world)["state"] == "failed"
            assert dispatch_mod.recorded_names().count(GENERATE) == 1

            # "Try again" pressed at once is held for the retry gap: no second
            # paid run, and the page still says failed.
            held = http.post(f"{cw.BASE}/conversations/links/{world.link}/start")
            assert held.status_code == 409
            assert dispatch_mod.recorded_names().count(GENERATE) == 1
            assert _preparation(http, world)["state"] == "failed"

            # After the gap, "Try again" dispatches, inside the redispatch window.
            monkeypatch.setattr(turns, "RETRY_GAP_SECONDS", 0)
            retried = http.post(f"{cw.BASE}/conversations/links/{world.link}/start")
            assert retried.status_code == 409
            assert dispatch_mod.recorded_names().count(GENERATE) == 2
            assert _preparation(http, world)["state"] == "preparing"
        row = await cw.conversation_row(factory, world)
        assert row.questions_failed_at is None
    finally:
        await cw.cleanup(factory, world)


async def test_a_request_that_never_came_back_turns_terminal(candidate, monkeypatch) -> None:
    """A lost dispatch or a killed worker writes no failure; the window does."""
    cw.quiet_models(monkeypatch)
    factory = cw.sessions()
    world = await _world(candidate)
    try:
        long_ago = datetime.now(timezone.utc) - timedelta(hours=1)
        await cw.set_conversation(factory, world, questions_requested_at=long_ago)
        with iw.client(candidate) as http:
            assert _preparation(http, world)["state"] == "failed"
    finally:
        await cw.cleanup(factory, world)


async def test_an_application_no_run_has_matched_waits_for_the_company(candidate, monkeypatch) -> None:
    """Invited before cycles on a job that kept no contract. Nothing the
    candidate does can help, so the page says whose step it is and asks for no
    run; once AI Matching has taken them in, the next look writes the paper."""
    cw.quiet_models(monkeypatch)
    factory = cw.sessions()
    world = await cw.seed(factory, candidate_id=candidate.candidate_id, plan=())
    try:
        with iw.client(candidate) as http:
            waiting = _preparation(http, world)
            assert waiting["state"] == "waiting_company"
            assert waiting["message"] == turns.WAITING_FOR_COMPANY_DETAIL
            started = http.post(f"{cw.BASE}/conversations/links/{world.link}/start")
            assert started.status_code == 409
            assert started.json()["detail"] == turns.WAITING_FOR_COMPANY_DETAIL
            assert dispatch_mod.recorded_names().count(GENERATE) == 0

            await evaluation_fixtures.bind(world.link, await evaluation_fixtures.freeze(world.job))
            assert _preparation(http, world)["state"] == "preparing"
            assert dispatch_mod.recorded_names().count(GENERATE) == 1
    finally:
        await cw.cleanup(factory, world)


async def test_polling_the_preparation_is_not_held_to_the_start_limit(candidate, monkeypatch) -> None:
    """The poll a browser makes reads readiness, which outlasts many reads
    without a 429."""
    cw.quiet_models(monkeypatch)
    factory = cw.sessions()
    world = await _world(candidate)
    try:
        with iw.client(candidate) as http:
            http.post(f"{cw.BASE}/conversations/links/{world.link}/start")
            for _ in range(15):
                assert _preparation(http, world)["state"] == "preparing"
    finally:
        await cw.cleanup(factory, world)


async def _world(candidate):
    world = await cw.seed(cw.sessions(), candidate_id=candidate.candidate_id, plan=())
    await evaluation_fixtures.bind(world.link, await evaluation_fixtures.freeze(world.job))
    return world

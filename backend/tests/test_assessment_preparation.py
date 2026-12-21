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
from datetime import datetime, timedelta, timezone

import pytest

from app.services import llm_router
from app.services.assessment_questions import generate as question_generation
from app.workers import dispatch as dispatch_mod
from app.workers import runtime
from app.workers.tasks_questions import generate_candidate_questions
from tests import conversation_world as cw
from tests.candidate_session import close_candidate_session, create_candidate_session
from tests.test_question_generation_contract import Router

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


class _SlowRouter(Router):
    """The scripted vendor, slower than the timeout. Installed UNDER the real
    `invoke_llm`, so the product's own REL-D12 commit runs before each call."""

    async def inner(self, task_type, messages, *args, **kwargs):
        if task_type == "question_generation":
            await asyncio.sleep(1.5)
        return await self(task_type, messages)


def _preparation(http, world):
    response = http.get(f"{cw.BASE}/conversations/links/{world.link}/preparation")
    assert response.status_code == 200, response.text
    return response.json()


async def test_start_prepares_then_the_poll_says_ready_and_the_first_question_opens(
    candidate, monkeypatch
) -> None:
    cw.quiet_models(monkeypatch)
    _short_idle_timeout(monkeypatch)
    router = _SlowRouter()
    monkeypatch.setattr(llm_router, "_invoke_llm_inner", router.inner)
    factory = cw.sessions()
    world = await _world(candidate)
    try:
        with cw.client(candidate) as http:
            started = http.post(f"{cw.BASE}/conversations/links/{world.link}/start")
            assert started.status_code == 200, started.text
            assert started.json()["status"] == "preparing"
            assert dispatch_mod.recorded_names().count(GENERATE) == 1
            assert _preparation(http, world)["status"] == "preparing"

            # The worker runs the dispatched task: past the idle timeout, intact.
            await asyncio.to_thread(generate_candidate_questions, str(world.link))
            assert "question_generation" in {task for task, _ in router.calls}
            assert _preparation(http, world)["status"] == "ready"

            opened = http.post(f"{cw.BASE}/conversations/links/{world.link}/start")
            assert opened.status_code == 200, opened.text
            body = opened.json()
            assert body["status"] == "active"
            assert body["answered_questions"] == 0 and body["total_questions"] > 0
            assert body["turn"] is not None
        row = await cw.conversation_row(factory, world)
        assert row.questions_failed_at is None and row.started_at is not None
    finally:
        await cw.cleanup(factory, world)


async def test_a_failed_preparation_is_terminal_until_the_candidate_tries_again(
    candidate, monkeypatch
) -> None:
    cw.quiet_models(monkeypatch)

    async def _broken(session, job, link):
        raise RuntimeError("the generator failed in this test")

    monkeypatch.setattr(question_generation, "generate_candidate_questions", _broken)
    factory = cw.sessions()
    world = await _world(candidate)
    try:
        with cw.client(candidate) as http:
            http.post(f"{cw.BASE}/conversations/links/{world.link}/start")
            with pytest.raises(RuntimeError):
                await asyncio.to_thread(generate_candidate_questions, str(world.link))
            failed = _preparation(http, world)
            assert failed == {
                "status": "failed",
                "message": "We could not prepare your assessment. Please try again in a few minutes.",
            }
            # Polled again and again: it stays terminal and asks for nothing.
            assert _preparation(http, world)["status"] == "failed"
            assert dispatch_mod.recorded_names().count(GENERATE) == 1

            # "Try again" pressed at once is held for the retry gap: no second
            # paid run, and the page still says failed.
            held = http.post(f"{cw.BASE}/conversations/links/{world.link}/start")
            assert held.status_code == 200
            assert dispatch_mod.recorded_names().count(GENERATE) == 1
            assert _preparation(http, world)["status"] == "failed"

            # After the gap, "Try again" dispatches, inside the redispatch window.
            from app.api import assessment_conversation as conversation_api

            monkeypatch.setattr(conversation_api, "RETRY_GAP_SECONDS", 0)
            retried = http.post(f"{cw.BASE}/conversations/links/{world.link}/start")
            assert retried.status_code == 200 and retried.json()["status"] == "preparing"
            assert dispatch_mod.recorded_names().count(GENERATE) == 2
            assert _preparation(http, world)["status"] == "preparing"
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
        with cw.client(candidate) as http:
            assert _preparation(http, world)["status"] == "failed"
    finally:
        await cw.cleanup(factory, world)


async def test_polling_the_preparation_is_not_held_to_the_start_limit(candidate, monkeypatch) -> None:
    """The start allows ten a minute; the poll a browser makes must outlast
    that many reads without a 429."""
    cw.quiet_models(monkeypatch)
    factory = cw.sessions()
    world = await _world(candidate)
    try:
        with cw.client(candidate) as http:
            http.post(f"{cw.BASE}/conversations/links/{world.link}/start")
            for _ in range(15):
                assert _preparation(http, world)["status"] == "preparing"
    finally:
        await cw.cleanup(factory, world)


async def _world(candidate):
    return await cw.seed(cw.sessions(), candidate_id=candidate.candidate_id, plan=())

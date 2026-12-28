"""A candidate is never stopped for want of credits (final build document,
2026-12-27, section 11).

Credits are used only when a V-HINT report is ready. An empty balance does
not refuse the first start, a running assessment always finishes, and a
demonstration tenant behaves the same. The report waits for credits instead
(`tests/test_credits_by_level.py`).
"""
from __future__ import annotations

import pytest

from tests import conversation_world as cw
from tests import interview_world as iw
from tests.candidate_session import close_candidate_session, create_candidate_session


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


async def test_a_first_start_with_no_credits_is_not_refused(candidate, monkeypatch) -> None:
    factory = cw.sessions()
    world = await iw.seed(factory, candidate_id=candidate.candidate_id, demo=False)
    try:
        with iw.client(candidate) as http:
            started = http.post(f"{iw.BASE}/conversations/links/{world.link}/start")
        assert started.status_code == 200, started.text
        assert (await cw.conversation_row(factory, world)).started_at is not None
    finally:
        await cw.cleanup(factory, world)


async def test_a_demonstration_tenant_is_never_refused(candidate, monkeypatch) -> None:
    factory = cw.sessions()
    world = await iw.seed(factory, candidate_id=candidate.candidate_id, demo=True)
    try:
        with iw.client(candidate) as http:
            started = http.post(f"{iw.BASE}/conversations/links/{world.link}/start")
        assert started.status_code == 200, started.text
        assert (await cw.conversation_row(factory, world)).started_at is not None
    finally:
        await cw.cleanup(factory, world)


async def test_a_running_assessment_is_never_stopped_over_credit(candidate, monkeypatch) -> None:
    """Refusing the reload would strand a candidate half way through."""
    factory = cw.sessions()
    world = await iw.seed(factory, candidate_id=candidate.candidate_id, demo=True)
    try:
        with iw.client(candidate) as http:
            iw.ok(http.post(f"{iw.BASE}/conversations/links/{world.link}/start"))
            await iw.run(
                factory, "UPDATE tenants SET is_demo = false WHERE id = :t", t=str(world.tenant)
            )
            resumed = http.post(f"{iw.BASE}/conversations/links/{world.link}/start")
        assert resumed.status_code == 200, resumed.text
        assert resumed.json()["status"] == "active"
    finally:
        await cw.cleanup(factory, world)

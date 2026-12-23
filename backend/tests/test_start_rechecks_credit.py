"""The first start asks again whether the employer can pay; a running one always finishes.

The invitation checked the balance, but days can pass between an invitation and
the click, and other assessments finish and are charged in between. So the
FIRST start re-checks (`credits.can_start_assessment`) before anything is
locked or stamped, and refuses with a sentence that names no billing term: the
balance is the employer's business, and the candidate is simply told the
assessment cannot start yet. A conversation that has already started is never
stopped over credit (it is charged even into the negative, CLAUDE.md
2026-07-28), and a demonstration tenant is never refused.
"""
from __future__ import annotations

import pytest

from app.services.entitlements import START_ASSESSMENT_DETAIL as START_CREDIT_DETAIL
from tests import conversation_world as cw
from tests import paper_world as pw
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


async def test_an_unpayable_first_start_is_refused_and_writes_nothing(
    candidate, monkeypatch
) -> None:
    cw.quiet_models(monkeypatch)
    factory = cw.sessions()
    world = await pw.seed(factory, candidate_id=candidate.candidate_id, demo=False)
    try:
        with cw.client(candidate) as http:
            refused = http.post(f"{pw.BASE}/{world.link}/start")
        assert refused.status_code == 402, refused.text
        assert refused.json()["detail"] == START_CREDIT_DETAIL
        for word in ("credit", "balance", "billing", "subscription"):
            assert word not in START_CREDIT_DETAIL.lower()

        row = await cw.conversation_row(factory, world)
        assert row.started_at is None
        assert row.skill_snapshot_id is None, "the contract was locked for a start that was refused"
        snapshots = await cw.committed(
            factory, "SELECT id FROM job_skill_snapshots WHERE job_id = :j", j=str(world.job)
        )
        assert snapshots == []
    finally:
        await cw.cleanup(factory, world)


async def test_a_demonstration_tenant_is_never_refused(candidate, monkeypatch) -> None:
    cw.quiet_models(monkeypatch)
    factory = cw.sessions()
    world = await pw.seed(factory, candidate_id=candidate.candidate_id, demo=True)
    try:
        with cw.client(candidate) as http:
            started = http.post(f"{pw.BASE}/{world.link}/start")
        assert started.status_code == 200, started.text
        assert (await cw.conversation_row(factory, world)).started_at is not None
    finally:
        await cw.cleanup(factory, world)


async def test_a_running_assessment_is_never_stopped_over_credit(candidate, monkeypatch) -> None:
    """The work is under way and will be charged; refusing the reload would
    strand a candidate half way through."""
    cw.quiet_models(monkeypatch)
    factory = cw.sessions()
    world = await pw.seed(factory, candidate_id=candidate.candidate_id, demo=True)
    try:
        with cw.client(candidate) as http:
            pw.ok(http.post(f"{pw.BASE}/{world.link}/start"))
            await pw.run(
                factory, "UPDATE tenants SET is_demo = false WHERE id = :t", t=str(world.tenant)
            )
            resumed = http.post(f"{pw.BASE}/{world.link}/start")
        assert resumed.status_code == 200, resumed.text
        assert resumed.json()["state"] == "in_progress"
    finally:
        await cw.cleanup(factory, world)


async def test_the_start_does_not_count_its_own_invitation_twice(candidate, monkeypatch) -> None:
    """W-47: open invitations are reserved against the pool, and the one
    being started is among them. One credit pays for exactly this one start."""
    from app.core.db import superadmin_scope
    from app.models.billing import SUBUNITS_PER_CREDIT
    from app.services import credits

    cw.quiet_models(monkeypatch)
    factory = cw.sessions()
    world = await pw.seed(factory, candidate_id=candidate.candidate_id, demo=False)
    try:
        async with factory() as s:
            async with s.begin():
                async with superadmin_scope(s):
                    await credits.grant(
                        s, tenant_id=world.tenant, subunits=SUBUNITS_PER_CREDIT,
                        idempotency_key=f"start-own-{world.tenant}",
                    )
        with cw.client(candidate) as http:
            started = http.post(f"{pw.BASE}/{world.link}/start")
        assert started.status_code == 200, started.text
    finally:
        await cw.cleanup(factory, world)

"""Access is not credit: `entitlements.restriction_reason` against a real ledger.

Owner spec 2026-09-29, sections 2.10 and 25, as amended by the final build
document (2026-12-27, section 11): credits are used only when a V-HINT report
is ready, so nothing that involves a candidate is gated. This file pins:

* the two remaining actions at a funded and an empty balance, with the exact
  sentence each refusal carries, in credits;
* a demonstration tenant is never refused;
* an unknown action RAISES rather than reading as "allowed", and the
  candidate actions (send, start) no longer exist;
* the job gate routes through it, and the invitation and start paths ask no
  credit question at all.
"""
from __future__ import annotations

import ast
import pathlib
import uuid

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.core.config import get_settings
from app.models.billing import SUBUNITS_PER_CREDIT
from app.services import credits, entitlements

BACKEND = pathlib.Path(__file__).resolve().parents[1]


async def _factory_or_skip():
    engine = create_async_engine(get_settings().database_url)
    try:
        async with engine.connect():
            pass
    except Exception:  # noqa: BLE001 -- no database reachable
        await engine.dispose()
        pytest.skip("no database reachable")
    return engine, async_sessionmaker(engine, expire_on_commit=False)


async def _tenant(session, *, demo: bool = False) -> uuid.UUID:
    tenant_id = uuid.uuid4()
    await session.execute(
        text(
            "INSERT INTO tenants (id, name, domain, spf_dkim_status, is_demo) "
            "VALUES (:id, :name, :domain, 'pending', :demo)"
        ),
        {
            "id": str(tenant_id),
            "name": f"Entitlement Test {tenant_id.hex[:8]}",
            "domain": f"{tenant_id.hex[:12]}.entitle.test",
            "demo": demo,
        },
    )
    return tenant_id


def test_an_unknown_action_raises() -> None:
    import asyncio

    with pytest.raises(ValueError):
        asyncio.run(entitlements.restriction_reason(None, uuid.uuid4(), "read_reports"))


def test_the_candidate_actions_are_gone() -> None:
    assert entitlements.ACTIONS == {
        entitlements.ACTION_CREATE_JOB,
        entitlements.ACTION_BILLABLE_AI_WORK,
    }
    for gone in ("send_assessment", "start_assessment"):
        import asyncio

        with pytest.raises(ValueError):
            asyncio.run(entitlements.restriction_reason(None, uuid.uuid4(), gone))


def test_refusals_speak_of_credits() -> None:
    for sentence in (entitlements.CREATE_JOB_DETAIL, entitlements.BILLABLE_AI_WORK_DETAIL):
        assert "credits" in sentence and "report" not in sentence.lower()


@pytest.mark.asyncio
async def test_each_action_against_a_funded_and_an_empty_pool() -> None:
    engine, factory = await _factory_or_skip()
    try:
        async with factory() as session:
            await session.execute(text("SELECT set_config('app.bypass_rls', 'on', false)"))
            tenant = await _tenant(session)

            # Empty: both actions refused, each with its own sentence.
            reason = entitlements.restriction_reason
            assert await reason(session, tenant, entitlements.ACTION_CREATE_JOB) == (
                entitlements.CREATE_JOB_DETAIL
            )
            assert await reason(session, tenant, entitlements.ACTION_BILLABLE_AI_WORK) == (
                entitlements.BILLABLE_AI_WORK_DETAIL
            )

            await credits.grant(
                session, tenant_id=tenant, subunits=SUBUNITS_PER_CREDIT,
                idempotency_key=f"entitle-grant-{tenant}",
            )
            assert await reason(session, tenant, entitlements.ACTION_CREATE_JOB) is None
            assert await reason(session, tenant, entitlements.ACTION_BILLABLE_AI_WORK) is None

            await session.rollback()
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_a_demonstration_tenant_is_never_refused() -> None:
    engine, factory = await _factory_or_skip()
    try:
        async with factory() as session:
            await session.execute(text("SELECT set_config('app.bypass_rls', 'on', false)"))
            demo = await _tenant(session, demo=True)
            for action in sorted(entitlements.ACTIONS):
                assert await entitlements.restriction_reason(
                    session, demo, action
                ) is None, action
            await session.rollback()
    finally:
        await engine.dispose()


def _calls(path: pathlib.Path, name: str) -> int:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    return sum(
        1
        for node in ast.walk(tree)
        if isinstance(node, ast.Call)
        and (getattr(node.func, "attr", None) == name or getattr(node.func, "id", None) == name)
    )


def test_only_the_job_gate_asks_and_no_candidate_path_does() -> None:
    """One wording per refusal (rule 5): the job gate asks `restriction_reason`
    and no balance function itself; the invitation and the start of an
    interview ask no credit question at all (final build document, section
    11: sending and starting use no credits and are never refused)."""
    jobs = BACKEND / "app/api/jobs.py"
    assert _calls(jobs, "restriction_reason") >= 1
    assert _calls(jobs, "has_positive_balance") == 0
    for relative in (
        "app/services/assessment_conversation/turns.py",
        "app/services/assessment_invitations.py",
    ):
        path = BACKEND / relative
        for question in ("restriction_reason", "has_positive_balance", "waits_for_credits"):
            assert _calls(path, question) == 0, (relative, question)

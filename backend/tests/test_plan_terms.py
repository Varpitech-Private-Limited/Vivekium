"""The plan terms a customer buys under (C-11), proved against the database.

Fixed reports per plan; unused reports last three months from purchase, except
the Trial's, which last one calendar month (final build document, section 11);
a customer may renew or upgrade at any time;
Trial is sold once per company, ever.
Every purchase here is the free checkout (`PAYMENTS_ENABLED` off), so nothing
can reach the payment gateway.
"""
from __future__ import annotations

import asyncio
import logging
from datetime import timedelta
from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from sqlalchemy import text

from app.api import billing as billing_api
from app.core.config import get_settings
from app.models.billing import SUBUNITS_PER_CREDIT
from app.models.tenant import Tenant
from app.schemas.billing import CreditPurchaseIn
from app.services import credit_lots, credit_packs, credits, razorpay
from tests.test_billing import _factory_or_skip, _tenant

#: C-11, typed here on purpose: plan id to the reports it grants.
REPORTS = {"trial": 20, "starter": 48, "growth": 110, "scale": 260, "pro": 550}


@pytest.fixture(autouse=True)
def _no_gateway(monkeypatch) -> None:
    async def refuse(**_kwargs):
        raise AssertionError("a plan-terms test reached the payment gateway")

    monkeypatch.setattr(razorpay, "create_order", refuse)
    monkeypatch.setattr(get_settings(), "payments_enabled", False)
    monkeypatch.setattr(
        "app.workers.dispatch.dispatch_after_commit", lambda *_a, **_k: None
    )


async def _bypass(session) -> None:
    await session.execute(text("SELECT set_config('app.bypass_rls', 'on', false)"))


async def _company(session) -> Tenant:
    await _bypass(session)
    return await session.get(Tenant, await _tenant(session))


async def _reports(session, tenant: Tenant) -> int:
    await credit_lots.expire_due(session, tenant.id)
    return await credits.balance_subunits(session, tenant.id) // SUBUNITS_PER_CREDIT


async def _age_lots(session, tenant: Tenant, by: timedelta) -> None:
    """Move every lot into the past, as though it had been bought earlier."""
    await session.execute(
        text(
            "UPDATE credit_lots SET issued_at = issued_at - CAST(:by AS interval), "
            "expires_at = expires_at - CAST(:by AS interval) WHERE tenant_id = :t"
        ),
        {"by": by, "t": str(tenant.id)},
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("plan_id,reports", REPORTS.items())
async def test_each_plan_grants_its_fixed_reports(plan_id, reports) -> None:
    engine, factory = await _factory_or_skip()
    try:
        async with factory() as session:
            tenant = await _company(session)
            purchase = await credit_packs.grant_free_purchase(
                session, tenant, None, plan_id
            )
            assert purchase.credits_purchased == reports
            assert purchase.total_inr == 0
            assert await _reports(session, tenant) == reports
            await session.rollback()
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_unused_reports_last_three_months_from_purchase() -> None:
    engine, factory = await _factory_or_skip()
    try:
        async with factory() as session:
            tenant = await _company(session)
            purchase = await credit_packs.grant_free_purchase(
                session, tenant, None, "starter"
            )
            (lot,) = await credit_lots.live_lots(session, tenant.id)
            assert abs(lot.issued_at - purchase.paid_at) < timedelta(minutes=1)
            assert lot.expires_at == credit_lots.expiry_for(lot.issued_at)
            assert purchase.credit_validity_months == 3

            term = lot.expires_at - lot.issued_at
            await _age_lots(session, tenant, term - timedelta(days=1))
            assert await _reports(session, tenant) == 48  # the last day still counts
            await _age_lots(session, tenant, timedelta(days=1, minutes=1))
            assert await _reports(session, tenant) == 0
            await session.rollback()
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_renewing_and_upgrading_add_reports_on_their_own_term() -> None:
    """Bought mid-term, a plan adds to what is left; it neither resets nor
    extends the reports already held."""
    engine, factory = await _factory_or_skip()
    try:
        async with factory() as session:
            tenant = await _company(session)
            for plan_id in ("starter", "starter"):
                await credit_packs.grant_free_purchase(session, tenant, None, plan_id)
            await _age_lots(session, tenant, timedelta(days=60))
            before = {
                lot.lot_id: lot.expires_at
                for lot in await credit_lots.live_lots(session, tenant.id)
            }
            await credit_packs.grant_free_purchase(session, tenant, None, "starter")
            await credit_packs.grant_free_purchase(session, tenant, None, "growth")
            assert await _reports(session, tenant) == 48 + 48 + 48 + 110

            lots = await credit_lots.live_lots(session, tenant.id)
            assert {
                lot.lot_id: lot.expires_at for lot in lots if lot.lot_id in before
            } == before
            # Forty days on, the first two plans are past their term.
            await _age_lots(session, tenant, timedelta(days=40))
            assert await _reports(session, tenant) == 48 + 110
            await session.rollback()
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_the_api_grants_one_free_plan_per_company() -> None:
    """While payments are off a checkout charges nothing, so it is granted
    once per company: a second of any plan would be free credits on demand."""
    engine, factory = await _factory_or_skip()
    try:
        async with factory() as session:
            tenant = await _company(session)
            user = SimpleNamespace(user_id=None, tenant_id=tenant.id)
            trial = CreditPurchaseIn(plan_id="trial")
            first = await billing_api.create_credit_purchase(trial, user, session)
            assert first.settled and first.credits == 20
            for plan_id in ("trial", "growth", "starter"):
                with pytest.raises(HTTPException) as refused:
                    await billing_api.create_credit_purchase(
                        CreditPurchaseIn(plan_id=plan_id), user, session
                    )
                assert refused.value.status_code == 422
                assert refused.value.detail == credit_packs.FREE_GRANT_USED
            assert await _reports(session, tenant) == 20
            await session.rollback()
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_two_trials_at_once_settle_only_one() -> None:
    """A double click, or two admins: the second waits and is refused."""
    engine, factory = await _factory_or_skip()
    try:
        async with factory() as session:
            tenant_id = (await _company(session)).id
            await session.commit()

        async def buy() -> str:
            async with factory() as session:
                await _bypass(session)
                tenant = await session.get(Tenant, tenant_id)
                try:
                    await credit_packs.grant_free_purchase(
                        session, tenant, None, "trial"
                    )
                except ValueError as exc:
                    return str(exc)
                # Hold the settled Trial uncommitted while the other one asks.
                await asyncio.sleep(0.3)
                await session.commit()
                return "bought"

        assert sorted(await asyncio.gather(buy(), buy())) == sorted(
            ["bought", credit_packs.TRIAL_ALREADY_BOUGHT]
        )
        async with factory() as session:
            await _bypass(session)
            assert await _reports(session, await session.get(Tenant, tenant_id)) == 20
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_the_trial_lasts_one_calendar_month_and_expiry_is_a_new_ledger_entry() -> None:
    engine, factory = await _factory_or_skip()
    try:
        async with factory() as session:
            tenant = await _company(session)
            trial = await credit_packs.grant_free_purchase(session, tenant, None, "trial")
            await credit_packs.grant_free_purchase(session, tenant, None, "starter")
            assert (trial.credit_validity_days, trial.credit_validity_months) == (None, 1)
            assert credit_packs.validity_phrase(trial) == "1 month"
            trial_lot, starter_lot = await credit_lots.live_lots(session, tenant.id)
            assert trial_lot.expires_at == credit_lots.expiry_for(trial_lot.issued_at, 1)
            assert starter_lot.expires_at == credit_lots.expiry_for(starter_lot.issued_at)

            term = trial_lot.expires_at - trial_lot.issued_at
            await _age_lots(session, tenant, term - timedelta(days=1))
            assert await _reports(session, tenant) == 20 + 48  # the last day still counts
            await _age_lots(session, tenant, timedelta(days=1, minutes=1))
            assert await _reports(session, tenant) == 48  # past the month

            rows = (
                await session.execute(
                    text(
                        "SELECT event_type, subunits_delta FROM credit_ledger "
                        "WHERE tenant_id = :t ORDER BY created_at, id"
                    ),
                    {"t": str(tenant.id)},
                )
            ).all()
            # Append-only: both grants are still there, the expiry is a third row.
            assert sorted(rows) == sorted(
                [
                    ("grant", 20 * SUBUNITS_PER_CREDIT),
                    ("grant", 48 * SUBUNITS_PER_CREDIT),
                    ("expiry", -20 * SUBUNITS_PER_CREDIT),
                ]
            )
            await session.rollback()
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_a_second_paid_trial_order_is_not_granted(caplog) -> None:
    """Two Trial orders opened before either was paid: the first to settle
    grants, the second is logged for a refund and grants nothing."""
    engine, factory = await _factory_or_skip()
    try:
        async with factory() as session:
            tenant = await _company(session)
            plan = await session.get(credit_packs.BillingPlan, "trial")
            orders = []
            for n in (1, 2):
                order = credit_packs._new_purchase(tenant, None, plan)
                order.razorpay_order_id = f"order_{tenant.id.hex[:8]}_{n}"
                session.add(order)
                orders.append(order)
            await session.flush()

            assert await credit_packs.settle_purchase(session, orders[0], "pay_A")
            with caplog.at_level(logging.ERROR):
                assert not await credit_packs.settle_purchase(session, orders[1], "pay_B")
            assert "second_trial_payment_needs_refund" in caplog.text
            assert orders[1].status == "created" and orders[1].invoice_number is None
            assert await _reports(session, tenant) == 20
            # Re-delivering the first payment is not mistaken for a second Trial.
            caplog.clear()
            assert not await credit_packs.settle_purchase(session, orders[0], "pay_A")
            assert "second_trial_payment_needs_refund" not in caplog.text
            await session.rollback()
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_the_trial_is_quoted_unavailable_once_bought() -> None:
    engine, factory = await _factory_or_skip()
    try:
        async with factory() as session:
            tenant = await _company(session)
            before = (await credit_packs.quote(session, tenant))[0]
            assert (before.id, before.available) == ("trial", True)
            assert before.validity_months == 1
            await credit_packs.grant_free_purchase(session, tenant, None, "trial")
            quotes = await credit_packs.quote(session, tenant)
            assert [(q.id, q.available) for q in quotes] == [
                ("trial", False), ("starter", True), ("growth", True),
                ("scale", True), ("pro", True),
            ]
            assert {q.validity_months for q in quotes[1:]} == {3}
            await session.rollback()
    finally:
        await engine.dispose()

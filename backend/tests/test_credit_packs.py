"""C-11 plan checkout (Buy Now with a plan id), tax and idempotent settlement."""
from __future__ import annotations

import hashlib
import hmac
import uuid

import pytest
from sqlalchemy import text

from app.models.billing import BillingPlan, SUBUNITS_PER_CREDIT
from app.models.tenant import Tenant
from app.services import credit_packs, credits, razorpay
from tests.test_billing import _factory_or_skip, _tenant


def test_gst_is_eighteen_percent_rounded_half_up() -> None:
    plan = BillingPlan(id="trial", name="Trial", credits=20, price_inr=9_999,
                       one_time=True, popular=False, position=1)
    assert (plan.gst_inr, plan.total_inr) == (1_800, 11_799)


def test_order_signature_signs_order_then_payment(monkeypatch) -> None:
    monkeypatch.setattr(razorpay, "config", lambda: razorpay.RazorpayConfig("key", "secret", "webhook"))
    signature = hmac.new(b"secret", b"order_1|pay_1", hashlib.sha256).hexdigest()
    assert razorpay.verify_order_signature(order_id="order_1", payment_id="pay_1", signature=signature)
    assert not razorpay.verify_order_signature(order_id="order_1", payment_id="pay_1", signature="bad")


def _fake_orders(monkeypatch) -> list[dict]:
    calls: list[dict] = []

    async def create_order(**kwargs):
        calls.append(kwargs)
        return {"id": f"order_{uuid.uuid4().hex[:12]}"}

    monkeypatch.setattr(razorpay, "create_order", create_order)
    return calls


@pytest.mark.asyncio
async def test_buy_now_charges_the_plan_and_grants_its_reports_once(monkeypatch) -> None:
    calls = _fake_orders(monkeypatch)
    engine, factory = await _factory_or_skip()
    try:
        async with factory() as session:
            await session.execute(text("SELECT set_config('app.bypass_rls', 'on', false)"))
            tenant_id = await _tenant(session)
            tenant = await session.get(Tenant, tenant_id)
            purchase = await credit_packs.create_purchase(session, tenant, None, plan_id="growth")
            assert (purchase.pack_slug, purchase.credits_purchased) == ("growth", 110)
            assert (purchase.subtotal_inr, purchase.gst_inr, purchase.total_inr) == (52_800, 9_504, 62_304)
            assert calls[0]["amount_paise"] == 62_304 * 100
            assert await credits.balance_subunits(session, tenant_id) == 0
            assert await credit_packs.settle_purchase(session, purchase, "pay_D1")
            assert not await credit_packs.settle_purchase(session, purchase, "pay_D1")
            assert await credits.balance_subunits(session, tenant_id) == 110 * SUBUNITS_PER_CREDIT
            await session.rollback()
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_a_captured_retry_settles_an_order_an_earlier_attempt_failed(monkeypatch) -> None:
    """SEC-A03: Checkout retries inside one order. payment.failed marks the row
    failed; the later captured payment must still grant, exactly once."""
    _fake_orders(monkeypatch)
    engine, factory = await _factory_or_skip()
    try:
        async with factory() as session:
            await session.execute(text("SELECT set_config('app.bypass_rls', 'on', false)"))
            tenant_id = await _tenant(session)
            tenant = await session.get(Tenant, tenant_id)
            purchase = await credit_packs.create_purchase(session, tenant, None, plan_id="growth")
            await session.execute(
                text("UPDATE credit_purchases SET status = 'failed' WHERE id = :id"),
                {"id": str(purchase.id)},
            )
            assert await credit_packs.settle_purchase(session, purchase, "pay_RETRY")
            assert not await credit_packs.settle_purchase(session, purchase, "pay_RETRY")
            assert await credits.balance_subunits(session, tenant_id) == 110 * SUBUNITS_PER_CREDIT
            await session.rollback()
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_trial_is_bought_once_and_unknown_plans_are_refused(monkeypatch) -> None:
    _fake_orders(monkeypatch)
    engine, factory = await _factory_or_skip()
    try:
        async with factory() as session:
            await session.execute(text("SELECT set_config('app.bypass_rls', 'on', false)"))
            tenant_id = await _tenant(session)
            tenant = await session.get(Tenant, tenant_id)
            with pytest.raises(ValueError, match="Unknown plan"):
                await credit_packs.create_purchase(session, tenant, None, plan_id="starter_pack_75")
            trial = await credit_packs.create_purchase(session, tenant, None, plan_id="trial")
            assert trial.total_inr == 11_799
            assert [q.available for q in await credit_packs.quote(session, tenant)] == [True] * 5
            assert await credit_packs.settle_purchase(session, trial, "pay_T1")
            quotes = await credit_packs.quote(session, tenant)
            assert [(q.id, q.available) for q in quotes][0] == ("trial", False)
            assert all(q.available for q in quotes[1:])
            with pytest.raises(ValueError, match="available once for each company"):
                await credit_packs.create_purchase(session, tenant, None, plan_id="trial")
            await session.rollback()
    finally:
        await engine.dispose()

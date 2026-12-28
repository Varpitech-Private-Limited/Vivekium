"""Legacy monthly terms (existing subscribers, T-04)."""
from __future__ import annotations

import hashlib
import hmac

from app.services.monthly_plans import PLANS
from app.services import razorpay
import pytest
from sqlalchemy import select, text
from app.models.billing import SUBUNITS_PER_CREDIT, BillingTransaction
from app.models.tenant import Tenant
from app.services import credits, monthly_plans
from tests.test_billing import _factory_or_skip, _tenant


def test_four_monthly_prices_and_allowances() -> None:
    assert [(p.slug, p.assessments, p.price_inr) for p in PLANS] == [
        ("starter", 75, 24_000),
        ("growth", 200, 55_000),
        ("scale", 500, 120_000),
        ("pro", 1_200, 240_000),
    ]
    assert [p.rollover_months for p in PLANS] == [3] * 4
    assert [p.total_inr for p in PLANS] == [28_320, 64_900, 141_600, 283_200]


@pytest.mark.asyncio
async def test_captured_monthly_charge_grants_once_and_records_invoice() -> None:
    engine, factory = await _factory_or_skip()
    try:
        async with factory() as session:
            await session.execute(text("SELECT set_config('app.bypass_rls', 'on', false)"))
            tenant_id = await _tenant(session)
            tenant = await session.get(Tenant, tenant_id)
            tenant.razorpay_subscription_id = f"sub_{tenant_id.hex[:12]}"
            tenant.current_plan_slug = "starter"
            assert await monthly_plans.settle_charge(
                session, tenant=tenant, subscription_id=tenant.razorpay_subscription_id,
                payment_id=f"pay_{tenant_id.hex[:12]}", amount_inr=28_320,
            )
            assert not await monthly_plans.settle_charge(
                session, tenant=tenant, subscription_id=tenant.razorpay_subscription_id,
                payment_id=f"pay_{tenant_id.hex[:12]}", amount_inr=28_320,
            )
            await session.flush()
            assert await credits.balance_subunits(session, tenant_id) == 75 * SUBUNITS_PER_CREDIT
            charges = (await session.execute(select(BillingTransaction).where(
                BillingTransaction.tenant_id == tenant_id,
                BillingTransaction.transaction_type == "subscription_charge",
            ))).scalars().all()
            assert len(charges) == 1
            assert charges[0].invoice_number.startswith("RP-")
            assert charges[0].subtotal_inr == 24_000
            assert charges[0].gst_inr == 4_320
            await session.rollback()
    finally:
        await engine.dispose()

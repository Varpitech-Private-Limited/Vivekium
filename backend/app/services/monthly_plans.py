"""Legacy monthly subscriptions, kept for companies that already hold one.

New monthly subscriptions are no longer sold: the C-11 plans in
`billing_plans` replaced them (C-10, V-48). An existing subscriber keeps the
terms below for every renewal charge until the transition terms are decided
(OPEN T-04). Every paid monthly charge grants the plan's allowance as a
three-month credit lot; one completed assessment spends one credit.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.billing import (
    CREDIT_VALIDITY_MONTHS, GST_RATE_PERCENT, SUBUNITS_PER_CREDIT,
    BillingTransaction,
)
from app.models.tenant import Tenant
from app.services import credits


@dataclass(frozen=True)
class MonthlyPlan:
    slug: str
    name: str
    assessments: int
    price_inr: int

    @property
    def gst_inr(self) -> int:
        return (self.price_inr * GST_RATE_PERCENT + 50) // 100

    @property
    def total_inr(self) -> int:
        return self.price_inr + self.gst_inr

    @property
    def rollover_months(self) -> int:
        return CREDIT_VALIDITY_MONTHS


PLANS: tuple[MonthlyPlan, ...] = (
    MonthlyPlan("starter", "Starter", 75, 24_000),
    MonthlyPlan("growth", "Growth", 200, 55_000),
    MonthlyPlan("scale", "Scale", 500, 120_000),
    MonthlyPlan("pro", "Pro", 1_200, 240_000),
)
BY_SLUG = {plan.slug: plan for plan in PLANS}


async def settle_charge(
    session: AsyncSession, *, tenant: Tenant, subscription_id: str,
    payment_id: str, amount_inr: int, current_end: int | None = None,
    gateway_plan_id: str | None = None,
) -> bool:
    """Grant one month on a captured gateway charge, once per payment id."""
    if tenant.razorpay_subscription_id != subscription_id:
        raise ValueError("Subscription does not belong to this company")
    charged_slug = tenant.current_plan_slug
    if gateway_plan_id:
        charged_slug = (await session.execute(
            text("SELECT slug FROM monthly_gateway_plans WHERE razorpay_plan_id = :id"),
            {"id": gateway_plan_id},
        )).scalar_one_or_none()
    plan = BY_SLUG.get(charged_slug or "")
    if plan is None:
        raise ValueError("Subscription has no published plan")
    if amount_inr != plan.total_inr:
        raise ValueError("Captured payment amount does not match the plan")
    granted = await credits.grant(
        session, tenant_id=tenant.id,
        subunits=plan.assessments * SUBUNITS_PER_CREDIT,
        idempotency_key=f"subscription:{payment_id}",
        metadata={"plan_slug": plan.slug, "subscription_id": subscription_id,
                  "payment_id": payment_id},
    )
    if not granted:
        return False
    now = datetime.now(timezone.utc)
    invoice_sequence = (await session.execute(
        text("SELECT nextval('credit_invoice_seq')")
    )).scalar_one()
    session.add(BillingTransaction(
        tenant_id=tenant.id, razorpay_payment_id=payment_id,
        razorpay_subscription_id=subscription_id, plan_slug=plan.slug,
        assessments_granted=plan.assessments, subtotal_inr=plan.price_inr,
        gst_inr=plan.gst_inr, amount_inr=amount_inr,
        invoice_number=f"RP-{now.year}-{int(invoice_sequence):06d}",
        status="success", transaction_type="subscription_charge",
    ))
    tenant.current_plan_slug = plan.slug
    if tenant.pending_plan_slug == plan.slug:
        tenant.pending_plan_slug = None
    tenant.subscription_status = "active"
    if tenant.subscription_started_at is None:
        tenant.subscription_started_at = datetime.now(timezone.utc)
    if current_end:
        tenant.subscription_current_end = datetime.fromtimestamp(current_end, tz=timezone.utc)
    from app.workers.dispatch import dispatch_after_commit
    dispatch_after_commit(session, "pickready.release_held_assessments", args=[str(tenant.id)])
    return True


def render_charge_invoice_pdf(charge: BillingTransaction, tenant: Tenant) -> bytes:
    """The GST tax invoice for a stored subscription charge, in the same
    template as a plan purchase."""
    from app.core.config import get_settings
    from app.services import credit_packs, gst_invoice

    invoice = gst_invoice.build_invoice(
        number=charge.invoice_number,
        issued=gst_invoice.issue_date(charge.created_at),
        bill_to=credit_packs.bill_to(tenant),
        lines=[
            gst_invoice.LineInput(
                f"Vivekium reports: {charge.plan_slug.title()} monthly plan",
                charge.assessments_granted,
                charge.subtotal_inr * 100,
            )
        ],
        grand_total_inr=charge.amount_inr,
        terms=(
            "Unused reports expire three months after purchase. Payment is due in "
            "full at purchase. This is a computer-generated invoice."
        ),
    )
    return gst_invoice.render_pdf(
        invoice, gst_invoice.supplier_from_settings(get_settings())
    )

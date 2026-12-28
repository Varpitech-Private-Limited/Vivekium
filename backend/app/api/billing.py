"""C-11 plans, legacy monthly subscriptions and the credit ledger API.

Route shape:

    GET  /billing/public/plans        anyone: the C-11 price list (V-48)
    GET  /billing/overview             customer: balance, usage, history
    GET  /billing/ledger               customer: paginated credit statement
    GET  /billing/plans                customer: every plan priced for them
    POST /billing/purchase             customer: Buy Now with a plan id
    POST /billing/purchase/verify      customer: verify the Checkout handler
    GET  /billing/purchases            customer: purchase history
    GET  /billing/purchases/{id}/invoice  customer: the GST invoice PDF
    GET  /billing/details              customer: the bill-to block of the invoice
    PUT  /billing/details              customer: set it (manage_billing)
    GET  /billing/provider/overview    Provider Portal: balances across customers

Plan purchases and legacy monthly charges each have one idempotent
settlement path. New monthly subscriptions are no longer sold (C-10, C-11);
an existing subscription keeps its paid period and its management routes
until the transition terms are decided (OPEN T-04).

The browser receives the Razorpay KEY ID on the response that opens Checkout
(`/purchase`) and on `/overview`. There is no separate public config route.
"""
from __future__ import annotations

import logging
import uuid
from datetime import datetime, timezone
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from app.api.deps import (
    CurrentUser,
    get_superadmin_db,
    get_tenant_db,
    require_capability,
)
from app.core import config
from app.core.config import get_settings
from app.core.db import get_session
from app.models.billing import (
    CREDIT_VALIDITY_MONTHS,
    GST_RATE_PERCENT,
    PURCHASE_PAID,
    SUBUNITS_PER_CREDIT,
    BillingTransaction,
    CreditLedgerEntry,
    CreditPurchase,
)
from app.models.tenant import Tenant
from app.schemas.billing import (
    BillingDetailsIn,
    BillingDetailsOut,
    BillingOverviewOut,
    StateOut,
    CreditLedgerEntryOut,
    CreditLotOut,
    PlanOut,
    PlanQuoteOut,
    PlanQuotesOut,
    PublicPlansOut,
    CreditPurchaseCreatedOut,
    CreditPurchaseIn,
    CreditPurchaseOut,
    CreditPurchaseVerifyIn,
    CreditSummaryOut,
    CreditChipOut,
    CreditExpiryOut,
    CreditHintOut,
    JobLevelOut,
    ProviderBillingRowOut,
    TransactionOut,
    UsageBreakdownOut,
)
from app.services import capabilities as caps
from app.services import credit_packs, credits, gst_invoice, monthly_plans, razorpay
from app.services import demo_access
from app.services.audit import audit

log = logging.getLogger(__name__)

router = APIRouter()


@router.get("/public/plans", response_model=PublicPlansOut)
async def public_plans(
    response: Response, session: AsyncSession = Depends(get_session, scope="function")
) -> PublicPlansOut:
    """The published C-11 price list: the one source every price shown reads."""
    response.headers["Cache-Control"] = "public, max-age=300"
    return PublicPlansOut(
        plans=[
            PlanOut(
                id=plan.id, name=plan.name, credits=plan.credits,
                price_inr=plan.price_inr, gst_inr=plan.gst_inr,
                total_inr=plan.total_inr, one_time=plan.one_time,
                popular=plan.popular,
                validity_months=credit_packs.validity_months(plan),
            )
            for plan in await credit_packs.plans(session)
        ],
        gst_rate_percent=GST_RATE_PERCENT,
    )


@router.get("/monthly/current")
async def current_monthly_plan(
    user: CurrentUser = Depends(require_capability(caps.VIEW_BILLING)),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> dict:
    tenant = await _tenant_or_404(session, user.tenant_id)
    return {
        "plan_slug": tenant.current_plan_slug,
        "pending_plan_slug": tenant.pending_plan_slug,
        "status": tenant.subscription_status,
        "current_end": tenant.subscription_current_end,
    }


@router.get("/monthly/charges")
async def monthly_charges(
    user: CurrentUser = Depends(require_capability(caps.VIEW_BILLING)),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> list[dict]:
    rows = (await session.execute(
        select(BillingTransaction)
        .where(BillingTransaction.tenant_id == user.tenant_id,
               BillingTransaction.transaction_type == "subscription_charge")
        .order_by(BillingTransaction.created_at.desc()).limit(100)
    )).scalars().all()
    return [
        {"id": row.id, "plan_slug": row.plan_slug,
         "assessments_granted": row.assessments_granted,
         "subtotal_inr": row.subtotal_inr, "gst_inr": row.gst_inr,
         "amount_inr": row.amount_inr, "invoice_number": row.invoice_number,
         "created_at": row.created_at}
        for row in rows
    ]


async def _invoice_pdf(invoice: gst_invoice.Invoice) -> bytes:
    """Rendered off the event loop, from values alone: no row reaches the thread.
    The settings are read where they live, as the services read them."""
    supplier = gst_invoice.supplier_from_settings(config.get_settings())
    return await run_in_threadpool(gst_invoice.render_pdf, invoice, supplier)


@router.get("/monthly/charges/{charge_id}/invoice")
async def download_monthly_invoice(
    charge_id: uuid.UUID,
    user: CurrentUser = Depends(require_capability(caps.VIEW_BILLING)),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> Response:
    charge = (await session.execute(
        select(BillingTransaction).where(
            BillingTransaction.id == charge_id,
            BillingTransaction.tenant_id == user.tenant_id,
            BillingTransaction.transaction_type == "subscription_charge",
            BillingTransaction.status == "success",
        )
    )).scalars().first()
    if charge is None:
        raise HTTPException(status_code=404, detail="No invoice for this charge")
    tenant = await _tenant_or_404(session, user.tenant_id)
    pdf = await _invoice_pdf(monthly_plans.charge_invoice(charge, tenant))
    return Response(
        content=pdf,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{charge.invoice_number}.pdf"'},
    )


@router.post("/monthly/cancel")
async def cancel_monthly(
    user: CurrentUser = Depends(require_capability(caps.MANAGE_BILLING)),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> dict:
    tenant = await _tenant_or_404(session, user.tenant_id)
    _refuse_public_demo_gateway(tenant)
    if not tenant.razorpay_subscription_id or tenant.subscription_status != "active":
        raise HTTPException(status_code=409, detail="No active subscription")
    await razorpay.cancel_subscription(tenant.razorpay_subscription_id)
    tenant.subscription_status = "cancelling"
    return {"status": "cancelling", "current_end": tenant.subscription_current_end}

# ── Customer: overview ───────────────────────────────────────────────────────

_DEFICIT_MESSAGE = (
    "Your credit balance is below zero, because reports that became ready at "
    "the same time used more credits than were left. Buy a plan to cover it; "
    "reports for new assessments wait until credits are added."
)

#: Shown when the balance reads zero. Says what stops and what continues.
_EXHAUSTED_MESSAGE = (
    "Your credits are used up. New jobs cannot be created. Assessments "
    "continue, and each finished candidate's V-HINT report is prepared as "
    "soon as credits are added. Buy a plan to continue."
)


def _warning_message(level: int, balance: Decimal) -> str | None:
    """The two-tier alert copy, composed server-side so the banner and the
    email describe one situation one way."""
    if level <= 0:
        return None
    if level >= 2:
        return (
            f"Only {balance} credits remaining. V-HINT reports wait once the "
            "credits are used up. Buy a plan now."
        )
    return (
        f"Credits running low. You have {balance} credits remaining. Buy a "
        "plan to keep reports arriving without a wait."
    )


async def _uploads_this_month(session: AsyncSession, tenant_id: uuid.UUID) -> int:
    """Candidates added to jobs this calendar month: the fair-use record of
    free uploads. Counted from the rows themselves, never a counter."""
    from app.models.candidate import JobCandidateLink

    return int(
        (
            await session.execute(
                select(func.count()).where(
                    JobCandidateLink.tenant_id == tenant_id,
                    JobCandidateLink.created_at >= func.date_trunc("month", func.now()),
                )
            )
        ).scalar_one()
    )


async def _summary_out(session: AsyncSession, tenant_id: uuid.UUID) -> CreditSummaryOut:
    summary = await credits.summarize(session, tenant_id)
    reserved = await credits.reserved_subunits(session, tenant_id)
    return CreditSummaryOut(
        balance_subunits=summary.balance_subunits,
        balance_credits=summary.balance_credits,
        subunits_per_credit=SUBUNITS_PER_CREDIT,
        granted_subunits=summary.granted_subunits,
        consumed_subunits=summary.consumed_subunits,
        rollover_subunits=summary.rollover_subunits,
        rollover_credits=credits.credits_from_subunits(summary.rollover_subunits),
        expired_subunits=summary.expired_subunits,
        expired_credits=credits.credits_from_subunits(summary.expired_subunits),
        non_expiring_subunits=summary.non_expiring_subunits,
        non_expiring_credits=credits.credits_from_subunits(
            summary.non_expiring_subunits
        ),
        expiring_soon_subunits=summary.expiring_soon_subunits,
        expiring_soon_credits=credits.credits_from_subunits(
            summary.expiring_soon_subunits
        ),
        expiring_soon_days=credits.EXPIRING_SOON_DAYS,
        next_expiry_at=summary.next_expiry_at,
        credit_validity_months=CREDIT_VALIDITY_MONTHS,
        lots=[
            CreditLotOut(
                lot_id=lot.lot_id,
                issued_at=lot.issued_at,
                expires_at=lot.expires_at,
                remaining_subunits=lot.remaining_subunits,
                remaining_credits=credits.credits_from_subunits(
                    lot.remaining_subunits
                ),
            )
            for lot in summary.lots
        ],
        usage_this_month_subunits=UsageBreakdownOut(**summary.month_by_event),
        in_deficit=summary.in_deficit,
        deficit_message=_DEFICIT_MESSAGE if summary.in_deficit else None,
        exhausted=summary.exhausted,
        low_balance=summary.low_balance,
        balance_fraction=summary.balance_fraction,
        warning_level=summary.warning_level,
        warning_1_threshold_credits=credits.WARNING_1_CREDITS,
        warning_2_threshold_credits=credits.WARNING_2_CREDITS,
        reports_waiting_for_credits=await credits.waiting_reports(session, tenant_id),
        reserved_credits=credits.credits_from_subunits(reserved),
        available_credits=credits.credits_from_subunits(summary.balance_subunits - reserved),
        uploads_this_month=await _uploads_this_month(session, tenant_id),
        alert_message=(
            _EXHAUSTED_MESSAGE
            if summary.exhausted
            else _warning_message(summary.warning_level, summary.balance_credits)
        ),
        unlimited=summary.unlimited,
    )


def _expiries(summary: credits.BalanceSummary) -> list[CreditExpiryOut]:
    """Credits grouped by the date they end, nearest first."""
    by_date: dict[datetime, int] = {}
    for lot in summary.lots:
        if lot.expires_at is not None:
            by_date[lot.expires_at] = by_date.get(lot.expires_at, 0) + lot.remaining_subunits
    return [
        CreditExpiryOut(expires_at=at, credits=credits.credits_from_subunits(units))
        for at, units in sorted(by_date.items())
    ]


@router.get("/credit-chip", response_model=CreditChipOut)
async def credit_chip(
    user: CurrentUser = Depends(require_capability(caps.VIEW_BILLING)),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> CreditChipOut:
    """The top-right corner: balance, days to the nearest expiry, every
    expiry date, and reports waiting for credits (final build document,
    section 11). Polled by the page, so it follows each report that is ready."""
    summary = await credits.summarize(session, user.tenant_id)
    reserved = await credits.reserved_subunits(session, user.tenant_id)
    expiries = _expiries(summary)
    days_left = None
    if expiries:
        seconds = (expiries[0].expires_at - datetime.now(timezone.utc)).total_seconds()
        days_left = max(0, int(seconds // 86400))
    return CreditChipOut(
        # What can still be spent: the balance less what reports being
        # prepared already hold.
        balance_credits=credits.credits_from_subunits(summary.balance_subunits - reserved),
        days_left=days_left,
        expiries=expiries,
        reports_waiting_for_credits=await credits.waiting_reports(session, user.tenant_id),
        unlimited=summary.unlimited,
    )


@router.get("/credit-hint", response_model=CreditHintOut)
async def credit_hint(
    level: str = Query(..., max_length=16),
    user: CurrentUser = Depends(require_capability(caps.VIEW_BILLING)),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> CreditHintOut:
    """While a job is created: credits for one report at `level`, and how many
    reports the balance allows at that level."""
    try:
        per_report = credits.credits_for_level(level)
    except ValueError:
        raise HTTPException(status_code=422, detail="Unknown job level.") from None
    summary = await credits.summarize(session, user.tenant_id)
    available = summary.balance_subunits - await credits.reserved_subunits(session, user.tenant_id)
    whole = max(0, available // SUBUNITS_PER_CREDIT)
    return CreditHintOut(
        level=level,
        credits_per_report=per_report,
        balance_credits=credits.credits_from_subunits(available),
        reports_allowed=whole // per_report,
        unlimited=summary.unlimited,
        levels=[
            JobLevelOut(level=name, credits_per_report=cost)
            for name, cost in credits.JOB_LEVEL_CREDITS.items()
        ],
    )


def _refuse_public_demo_gateway(tenant: Tenant) -> None:
    if tenant.public_demo:
        raise HTTPException(
            status_code=409,
            detail="Demo workspaces do not use a payment gateway.",
        )


async def _tenant_or_404(session: AsyncSession, tenant_id: uuid.UUID) -> Tenant:
    tenant = (
        await session.execute(select(Tenant).where(Tenant.id == tenant_id))
    ).scalars().first()
    if tenant is None:
        raise HTTPException(status_code=404, detail="Customer not found")
    return tenant


@router.get("/overview", response_model=BillingOverviewOut)
async def billing_overview(
    user: CurrentUser = Depends(require_capability(caps.VIEW_BILLING)),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> BillingOverviewOut:
    await _tenant_or_404(session, user.tenant_id)
    ledger = (
        await session.execute(
            select(CreditLedgerEntry)
            .where(CreditLedgerEntry.tenant_id == user.tenant_id)
            .order_by(CreditLedgerEntry.created_at.desc())
            .limit(25)
        )
    ).scalars().all()
    transactions = (
        await session.execute(
            select(BillingTransaction)
            .where(BillingTransaction.tenant_id == user.tenant_id)
            .order_by(BillingTransaction.created_at.desc())
            .limit(25)
        )
    ).scalars().all()

    return BillingOverviewOut(
        credits=await _summary_out(session, user.tenant_id),
        razorpay_key_id=razorpay.config().key_id or None,
        recent_ledger=[
            CreditLedgerEntryOut(
                id=row.id,
                event_type=row.event_type,
                subunits_delta=row.subunits_delta,
                credits_delta=credits.credits_from_subunits(row.subunits_delta),
                created_at=row.created_at,
                job_candidate_link_id=row.job_candidate_link_id,
            )
            for row in ledger
        ],
        transactions=[TransactionOut.model_validate(row) for row in transactions],
    )


@router.get("/ledger", response_model=list[CreditLedgerEntryOut])
async def billing_ledger(
    skip: int = Query(0, ge=0),
    limit: int = Query(25, ge=1, le=100),
    user: CurrentUser = Depends(require_capability(caps.VIEW_BILLING)),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> list[CreditLedgerEntryOut]:
    rows = (
        await session.execute(
            select(CreditLedgerEntry)
            .where(CreditLedgerEntry.tenant_id == user.tenant_id)
            .order_by(CreditLedgerEntry.created_at.desc(), CreditLedgerEntry.id)
            .offset(skip)
            .limit(limit)
        )
    ).scalars().all()
    return [
        CreditLedgerEntryOut(
            id=row.id,
            event_type=row.event_type,
            subunits_delta=row.subunits_delta,
            credits_delta=credits.credits_from_subunits(row.subunits_delta),
            created_at=row.created_at,
            job_candidate_link_id=row.job_candidate_link_id,
        )
        for row in rows
    ]


# ── Razorpay errors ──────────────────────────────────────────────────────────

def razorpay_or_503(exc: Exception) -> HTTPException:
    """The answer a browser gets for a gateway failure: a fixed sentence. The
    gateway's own text names accounts and internals, so only its error CLASS
    is logged and none of it is returned."""
    if isinstance(exc, razorpay.RazorpayNotConfigured):
        return HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Payments are not configured on this server yet.",
        )
    log.warning("billing.gateway_error class=%s", type(exc).__name__)
    return HTTPException(
        status_code=status.HTTP_502_BAD_GATEWAY,
        detail="The payment service could not be reached. Please try again in a moment.",
    )


# ── The published plans, priced for the signed-in company ───────────────────

@router.get("/plans", response_model=PlanQuotesOut)
async def plan_quotes(
    user: CurrentUser = Depends(require_capability(caps.VIEW_BILLING)),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> PlanQuotesOut:
    """Every published plan priced for this company, before checkout."""
    tenant = await _tenant_or_404(session, user.tenant_id)
    quotes = await credit_packs.quote(session, tenant)
    return PlanQuotesOut(
        plans=[PlanQuoteOut(**q.__dict__) for q in quotes],
        gst_rate_percent=GST_RATE_PERCENT,
    )


async def _grant_free(
    session: AsyncSession, tenant: Tenant, user: CurrentUser, plan_id: str
) -> CreditPurchaseCreatedOut:
    """Buy Now while real payments are off: grant the plan, charge nothing,
    once per company (`credit_packs.require_no_free_grant`)."""
    try:
        await credit_packs.require_no_free_grant(session, tenant)
        purchase = await credit_packs.grant_free_purchase(
            session, tenant, user.user_id, plan_id
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    await audit(
        session, tenant_id=tenant.id, actor_user_id=user.user_id,
        action="credit_purchase_free_granted", target_type="credit_purchase",
        target_id=purchase.id,
        metadata={"pack_slug": purchase.pack_slug, "credits": purchase.credits_purchased},
    )
    return CreditPurchaseCreatedOut(
        purchase_id=purchase.id,
        razorpay_order_id=purchase.razorpay_order_id,
        razorpay_key_id="",
        settled=True,
        total_inr=0,
        credits=purchase.credits_purchased,
        bonus_credits=purchase.bonus_credits,
        subtotal_inr=0,
        setup_fee_inr=0,
        gst_inr=0,
    )


@router.post("/purchase", response_model=CreditPurchaseCreatedOut)
async def create_credit_purchase(
    body: CreditPurchaseIn,
    user: CurrentUser = Depends(require_capability(caps.MANAGE_BILLING)),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> CreditPurchaseCreatedOut:
    """Buy Now: validate the plan id and mint its Razorpay Order.

    Credits are NOT granted here: a created Order is an intent to pay, and
    the grant happens on payment confirmation. The rule violations (unknown
    plan, a second Trial) are 422s with the service's own message, so the
    page can show the reason verbatim.
    """
    tenant = await _tenant_or_404(session, user.tenant_id)
    if not get_settings().payments_enabled:
        return await _grant_free(session, tenant, user, body.plan_id)
    _refuse_public_demo_gateway(tenant)
    try:
        purchase = await credit_packs.create_purchase(
            session,
            tenant,
            user.user_id,
            plan_id=body.plan_id,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except (razorpay.RazorpayError, razorpay.RazorpayNotConfigured) as exc:
        raise razorpay_or_503(exc) from exc

    await audit(
        session, tenant_id=tenant.id, actor_user_id=user.user_id,
        action="credit_purchase_created", target_type="credit_purchase",
        target_id=purchase.id,
        metadata={
            "pack_slug": purchase.pack_slug,
            "credits": purchase.credits_purchased,
            "total_inr": purchase.total_inr,
            "razorpay_order_id": purchase.razorpay_order_id,
        },
    )
    return CreditPurchaseCreatedOut(
        purchase_id=purchase.id,
        razorpay_order_id=purchase.razorpay_order_id,
        razorpay_key_id=razorpay.config().key_id,
        total_inr=purchase.total_inr,
        credits=purchase.credits_purchased,
        bonus_credits=purchase.bonus_credits,
        subtotal_inr=purchase.subtotal_inr,
        setup_fee_inr=purchase.setup_fee_inr,
        gst_inr=purchase.gst_inr,
    )


@router.post("/demo/purchase", response_model=BillingOverviewOut)
async def demo_credit_purchase(
    body: CreditPurchaseIn,
    user: CurrentUser = Depends(require_capability(caps.MANAGE_BILLING)),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> BillingOverviewOut:
    """Settle a published plan without calling Razorpay.

    404 while demo mode is off. 409 for any tenant that is not a public
    demo workspace. The grant is the same settle_purchase path as a paid pack.
    """
    demo_access.require_enabled()
    tenant = await _tenant_or_404(session, user.tenant_id)
    if tenant.public_demo is not True:
        raise HTTPException(
            status_code=409,
            detail="Demo workspaces do not use a payment gateway.",
        )
    try:
        purchase = await credit_packs.simulate_demo_purchase(
            session, tenant, user.user_id, body.plan_id
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    await audit(
        session, tenant_id=tenant.id, actor_user_id=user.user_id,
        action="credit_purchase_demo_settled", target_type="credit_purchase",
        target_id=purchase.id,
        metadata={
            "pack_slug": purchase.pack_slug,
            "credits": purchase.credits_purchased,
            "payment": "simulated",
        },
    )
    return await billing_overview(user=user, session=session)


@router.post("/purchase/verify", response_model=BillingOverviewOut)
async def verify_credit_purchase(
    body: CreditPurchaseVerifyIn,
    user: CurrentUser = Depends(require_capability(caps.MANAGE_BILLING)),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> BillingOverviewOut:
    """Verify the Checkout handler payload for an Order and settle.

    The customer sees their credits the moment Checkout closes instead of
    staring at the old balance until the webhook lands. Settlement is
    idempotent, so whichever of this and the webhook runs second is a no-op.
    """
    tenant = await _tenant_or_404(session, user.tenant_id)
    _refuse_public_demo_gateway(tenant)
    if not razorpay.verify_order_signature(
        order_id=body.razorpay_order_id,
        payment_id=body.razorpay_payment_id,
        signature=body.razorpay_signature,
    ):
        raise HTTPException(status_code=400, detail="Payment could not be verified")

    purchase = (
        await session.execute(
            select(CreditPurchase).where(
                CreditPurchase.razorpay_order_id == body.razorpay_order_id
            )
        )
    ).scalars().first()
    # The tenant-scoped session's RLS already filters to the caller's rows,
    # but the ownership check is stated explicitly: the signature proves
    # Razorpay issued the payment, not that the order is the caller's.
    if purchase is None or purchase.tenant_id != user.tenant_id:
        raise HTTPException(status_code=404, detail="No such purchase")

    settled = await credit_packs.settle_purchase(
        session, purchase, body.razorpay_payment_id
    )
    await audit(
        session, tenant_id=user.tenant_id, actor_user_id=user.user_id,
        action="credit_purchase_verified", target_type="credit_purchase",
        target_id=purchase.id,
        metadata={"settled": settled, "payment_id": body.razorpay_payment_id},
    )
    return await billing_overview(user=user, session=session)


@router.get("/purchases", response_model=list[CreditPurchaseOut])
async def list_credit_purchases(
    limit: int = Query(default=100, ge=1, le=500),
    user: CurrentUser = Depends(require_capability(caps.VIEW_BILLING)),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> list[CreditPurchaseOut]:
    """The tenant's purchase history, newest first — §7.4's transaction view,
    and where the §7.3 invoice download links come from. Bounded like every
    other list route: the newest hundred purchases cover years of buying at
    any plausible cadence, and the ceiling keeps the page alive past that."""
    rows = (
        await session.execute(
            select(CreditPurchase)
            .where(CreditPurchase.tenant_id == user.tenant_id)
            .order_by(CreditPurchase.created_at.desc())
            .limit(limit)
        )
    ).scalars().all()
    return [CreditPurchaseOut.model_validate(row) for row in rows]


def _details_out(tenant: Tenant) -> BillingDetailsOut:
    return BillingDetailsOut(
        legal_name=tenant.billing_legal_name or tenant.name,
        address=tenant.billing_address or "",
        gstin=tenant.gstin or "",
        state_code=tenant.billing_state_code or "",
        states=[StateOut(code=c, name=n) for c, n in gst_invoice.STATES.items()],
    )


@router.get("/details", response_model=BillingDetailsOut)
async def get_billing_details(
    user: CurrentUser = Depends(require_capability(caps.VIEW_BILLING)),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> BillingDetailsOut:
    return _details_out(await _tenant_or_404(session, user.tenant_id))


@router.put("/details", response_model=BillingDetailsOut)
async def put_billing_details(
    body: BillingDetailsIn,
    user: CurrentUser = Depends(require_capability(caps.MANAGE_BILLING)),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> BillingDetailsOut:
    """Set the legal name, address, GSTIN and state an invoice is addressed to."""
    tenant = await _tenant_or_404(session, user.tenant_id)
    previous_gstin = tenant.gstin
    tenant.billing_legal_name = body.legal_name
    tenant.billing_address = body.address
    tenant.gstin = body.gstin or None
    tenant.billing_state_code = body.state_code
    await session.flush()
    metadata: dict[str, object] = {"state_code": body.state_code, "has_gstin": bool(body.gstin)}
    if previous_gstin != tenant.gstin:
        # The GSTIN is the identifier a Trial is matched on: every change is
        # on the record, from what to what (a GSTIN is printed on invoices,
        # not a secret).
        metadata["gstin_changed"] = {"from": previous_gstin, "to": tenant.gstin}
    await audit(
        session, tenant_id=tenant.id, actor_user_id=user.user_id,
        action="billing_details_updated", target_type="tenant", target_id=tenant.id,
        metadata=metadata,
    )
    return _details_out(tenant)


@router.get("/purchases/{purchase_id}/invoice")
async def download_credit_invoice(
    purchase_id: uuid.UUID,
    user: CurrentUser = Depends(require_capability(caps.VIEW_BILLING)),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> Response:
    """The GST invoice PDF, downloadable at any time (§7.3).

    404 for anything that is not the caller's own PAID purchase: an unpaid
    purchase has no invoice (§9: no invoice on a failed payment), and a
    non-existent one and another tenant's must be indistinguishable.
    """
    purchase = (
        await session.execute(
            select(CreditPurchase).where(CreditPurchase.id == purchase_id)
        )
    ).scalars().first()
    if (
        purchase is None
        or purchase.tenant_id != user.tenant_id
        or purchase.status != PURCHASE_PAID
    ):
        raise HTTPException(status_code=404, detail="No invoice for this purchase")
    tenant = await _tenant_or_404(session, user.tenant_id)
    pdf = await _invoice_pdf(
        credit_packs.purchase_invoice(
            purchase, tenant, await credit_packs.plan_name(session, purchase.pack_slug)
        )
    )
    filename = f"{purchase.invoice_number or purchase.id}.pdf"
    return Response(
        content=pdf,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


# ── Provider Portal: billing overview across customers ───────────────────────

@router.get("/provider/overview", response_model=list[ProviderBillingRowOut])
async def provider_billing_overview(
    skip: int = Query(0, ge=0),
    limit: int = Query(25, ge=1, le=100),
    session: AsyncSession = Depends(get_superadmin_db, scope="function"),
) -> list[ProviderBillingRowOut]:
    """Every customer's credit balance.

    One query with a LEFT JOIN and a grouped ledger sum, not a per-customer
    balance lookup: 30 customers must not become 31 round trips.
    """
    balances = (
        select(
            CreditLedgerEntry.tenant_id.label("tenant_id"),
            func.coalesce(func.sum(CreditLedgerEntry.subunits_delta), 0).label("balance"),
        )
        .group_by(CreditLedgerEntry.tenant_id)
        .subquery()
    )
    rows = (
        await session.execute(
            select(
                Tenant.id,
                Tenant.name,
                func.coalesce(balances.c.balance, 0),
            )
            .select_from(Tenant)
            .outerjoin(balances, balances.c.tenant_id == Tenant.id)
            .order_by(Tenant.name)
            .offset(skip)
            .limit(limit)
        )
    ).all()
    return [
        ProviderBillingRowOut(
            tenant_id=tenant_id,
            customer_name=name,
            balance_subunits=int(balance),
            balance_credits=credits.credits_from_subunits(int(balance)),
            in_deficit=int(balance) < 0,
        )
        for tenant_id, name, balance in rows
    ]

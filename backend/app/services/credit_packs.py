"""C-11 plan checkout, settlement and GST invoices.

The Trial is valid for one calendar month from purchase and can be bought once per
company, ever: the same company is recognised by its name, its email domain
or its GST number, across accounts (final build document, section 11). It
has no carry forward and no extension, and two reminders go out, 7 days and 1
day before it ends. Every other plan's unused credits carry forward for three
months.

A plan is a fixed number of credits for a price excluding GST, read from
`billing_plans` (the single price source, V-48). A V-HINT report uses 1, 2 or
4 credits by job level. Each purchase is one Razorpay Order; the credits
arrive as a credit lot only on payment (or through the free checkout).
Historical purchase rows keep their original invoice amounts and terms.
Settlement is idempotent across Checkout verification and webhook delivery.
"""
from __future__ import annotations

import logging
import re
import uuid
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.billing import (
    CREDIT_VALIDITY_MONTHS,
    LEGACY_STARTER_TOPUP_SLUG,
    PRICE_PER_CREDIT_INR,
    PURCHASE_CREATED,
    PURCHASE_FAILED,
    PURCHASE_PAID,
    SUBUNITS_PER_CREDIT,
    BillingPlan,
    BillingTransaction,
    CreditPurchase,
)
from app.models.tenant import Tenant
from app.services import credits, gst_invoice, locks, razorpay

log = logging.getLogger(__name__)

#: The one refusal for every Trial refusal, this company's own or another
#: account's: it names no company and hints at none.
TRIAL_ALREADY_BOUGHT = "The Trial is available once for each company."
#: The Trial reminders: days before the end at which each goes out.
TRIAL_REMINDER_DAYS: tuple[int, ...] = (7, 1)
TRIAL_REMINDER_TASK = "pickready.send_trial_reminders"
UNKNOWN_PLAN = "Unknown plan."
FREE_GRANT_USED = (
    "This company has already received its free plan. More credits can be "
    "bought once payments open."
)


@dataclass(frozen=True)
class PlanQuote:
    """One C-11 plan priced for THIS tenant, stated before payment."""

    id: str
    name: str
    credits: int
    price_inr: int
    gst_inr: int
    total_inr: int
    one_time: bool
    popular: bool
    #: False only for a one-time plan this company has already bought.
    available: bool
    #: Calendar months the granted credits stay spendable: 1 for the Trial,
    #: 3 for the paid plans.
    validity_months: int


def validity_months(plan: BillingPlan) -> int:
    """Calendar months the plan's credits last: the Trial's one, else three."""
    return plan.validity_months or CREDIT_VALIDITY_MONTHS


async def plans(session: AsyncSession) -> list[BillingPlan]:
    """The published plans, in list order."""
    return list(
        (
            await session.execute(
                select(BillingPlan)
                .where(BillingPlan.active.is_(True))
                .order_by(BillingPlan.position)
            )
        ).scalars()
    )


async def plan_name(session: AsyncSession, plan_id: str) -> str | None:
    """The plan's name for an invoice line; None for a pre-C-11 purchase."""
    plan = await session.get(BillingPlan, plan_id)
    return plan.name if plan is not None else None


async def _bought(
    session: AsyncSession,
    tenant_id: uuid.UUID,
    plan_id: str,
    *,
    excluding: uuid.UUID | None = None,
) -> bool:
    row = (
        await session.execute(
            text(
                "SELECT 1 FROM credit_purchases WHERE tenant_id = :t "
                "AND pack_slug = :p AND status = :paid "
                "AND id <> CAST(:x AS uuid) LIMIT 1"
            ),
            {
                "t": str(tenant_id), "p": plan_id, "paid": PURCHASE_PAID,
                "x": str(excluding or uuid.UUID(int=0)),
            },
        )
    ).first()
    return row is not None


#: Free and shared mail families: a domain anybody can sign up on identifies
#: no company, so it is never a Trial key. Matched under ANY country suffix
#: (gmail.com, yahoo.co.in, outlook.in, ...). Migration 0173 holds a dated copy.
FREE_MAIL_FAMILIES: tuple[str, ...] = (
    "gmail.", "googlemail.", "yahoo.", "ymail.", "rocketmail.", "hotmail.", "live.",
    "outlook.", "msn.", "aol.", "gmx.", "yandex.", "mail.", "zoho.", "zohomail.",
    "proton.", "protonmail.", "icloud.", "rediffmail.",
)
#: Free hosts that are not a family under a country suffix.
FREE_MAIL_HOSTS: frozenset[str] = frozenset({"me.com", "mac.com", "pm.me"})
#: Trailing words a company name carries for its legal form.
COMPANY_SUFFIXES: frozenset[str] = frozenset({"private", "pvt", "limited", "ltd", "llp"})


def is_free_mail_host(domain: str) -> bool:
    domain = domain.strip().lower()
    return domain in FREE_MAIL_HOSTS or domain.startswith(FREE_MAIL_FAMILIES)


def normalised_company_name(name: str | None) -> str:
    """Lowercase, punctuation to spaces, legal-form suffixes removed:
    "Acme Pvt. Ltd." and "ACME Private Limited" are both "acme"."""
    words = re.sub(r"[^a-z0-9]+", " ", (name or "").lower()).split()
    while words and words[-1] in COMPANY_SUFFIXES:
        words.pop()
    return " ".join(words)


@dataclass(frozen=True)
class TrialKeys:
    """What identifies a company for the once-per-company Trial. Only the
    verified, non-free registration email domain refuses; the normalised name
    and the GSTIN are recorded for a person to review, never a block."""

    domain: str
    name: str
    gstin: str

    @property
    def lock_subjects(self) -> list[str]:
        return [f"domain:{self.domain}"] if self.domain else []


@asynccontextmanager
async def _cross_tenant(session: AsyncSession):
    """Lift the RLS bypass flag for the reads inside, transaction-local, and
    put the previous value back however they end."""
    previous = (
        await session.execute(text("SELECT current_setting('app.bypass_rls', true)"))
    ).scalar()
    await session.execute(text("SELECT set_config('app.bypass_rls', 'on', true)"))
    try:
        yield
    finally:
        await session.execute(
            text("SELECT set_config('app.bypass_rls', :v, true)"), {"v": previous or ""}
        )


async def trial_keys(session: AsyncSession, tenant: Tenant) -> TrialKeys:
    """The company's Trial keys. The domain is the one the registration's
    email proved at code verification (`company_registrations`, readable only
    in the bypass scope); a company created another way has none."""
    async with _cross_tenant(session):
        email = (
            await session.execute(
                text(
                    "SELECT email FROM company_registrations WHERE tenant_id = :t "
                    "AND email_verified_at IS NOT NULL ORDER BY email_verified_at DESC LIMIT 1"
                ),
                {"t": str(tenant.id)},
            )
        ).scalar()
    domain = (email or "").rpartition("@")[2].strip().lower()
    return TrialKeys(
        domain="" if not domain or is_free_mail_host(domain) else domain,
        name=normalised_company_name(tenant.name),
        gstin=(tenant.gstin or "").strip().upper(),
    )


async def _lock_trial_identity(session: AsyncSession, keys: TrialKeys) -> None:
    """Serialise Trial decisions on the company's refusing key across
    accounts: the verified domain (the subjects are sorted, should a key ever
    be added)."""
    for subject in keys.lock_subjects:
        await locks.advisory_xact_lock(session, locks.TRIAL_IDENTITY, subject)


_OTHER_TRIALS = """
    SELECT p.id, p.tenant_id
      FROM credit_purchases p
      JOIN billing_plans b ON b.id = p.pack_slug AND b.one_time
     WHERE p.status = :paid
       AND p.tenant_id <> CAST(:me AS uuid)
       AND p.id <> CAST(:exclude AS uuid)
"""


async def trial_used_elsewhere(
    session: AsyncSession, keys: TrialKeys, tenant_id: uuid.UUID, *, excluding: uuid.UUID | None = None
) -> bool:
    """Has another account bought the Trial with the same verified, non-free
    registration email domain? Asked only at checkout and settlement, under
    `_lock_trial_identity`; the quote never asks it. One yes or no. A name
    match never refuses (`_review_matches`)."""
    if not keys.domain:
        return False
    async with _cross_tenant(session):
        row = (
            await session.execute(
                text(
                    _OTHER_TRIALS + " AND p.trial_domain_key = :domain LIMIT 1"
                ),
                {
                    "paid": PURCHASE_PAID, "me": str(tenant_id),
                    "exclude": str(excluding or uuid.UUID(int=0)),
                    "domain": keys.domain,
                },
            )
        ).first()
    return row is not None


async def _review_matches(
    session: AsyncSession, keys: TrialKeys, tenant_id: uuid.UUID, purchase_id: uuid.UUID
) -> list[tuple[str, uuid.UUID]]:
    """Another account's paid Trial with the same GSTIN or the same normalised
    name: (what matched, that purchase). Never a block (a GSTIN one company
    types, or a name, can belong to another company), only a review."""
    found: list[tuple[str, uuid.UUID]] = []
    async with _cross_tenant(session):
        for match, column, value in (("gstin", "buyer_gstin", keys.gstin), ("name", "trial_name_key", keys.name)):
            if not value:
                continue
            other = (
                await session.execute(
                    text(_OTHER_TRIALS + f" AND p.{column} = :value LIMIT 1"),
                    {"paid": PURCHASE_PAID, "me": str(tenant_id), "exclude": str(purchase_id), "value": value},
                )
            ).scalar()
            if other is not None:
                found.append((match, other))
    return found


async def quote(session: AsyncSession, tenant: Tenant) -> list[PlanQuote]:
    """Price every published plan for this tenant."""
    quotes: list[PlanQuote] = []
    for plan in await plans(session):
        # This company's own purchases only: the quote asks nothing about
        # other accounts.
        bought = plan.one_time and await _bought(session, tenant.id, plan.id)
        quotes.append(
            PlanQuote(
                id=plan.id,
                name=plan.name,
                credits=plan.credits,
                price_inr=plan.price_inr,
                gst_inr=plan.gst_inr,
                total_inr=plan.total_inr,
                one_time=plan.one_time,
                popular=plan.popular,
                available=not bought,
                validity_months=validity_months(plan),
            )
        )
    return quotes


async def _purchasable(
    session: AsyncSession, tenant: Tenant, plan_id: str
) -> BillingPlan:
    plan = await session.get(BillingPlan, plan_id)
    if plan is None or not plan.active:
        raise ValueError(UNKNOWN_PLAN)
    if plan.one_time:
        # Held to commit: the second of two racing free checkouts waits, then
        # sees the first one's settled Trial.
        await locks.advisory_xact_lock(session, locks.ONE_TIME_PLAN, tenant.id)
        keys = await trial_keys(session, tenant)
        await _lock_trial_identity(session, keys)
        # Two gateway Trial orders opened before either is paid are both
        # allowed here; `settle_purchase` grants only the first to be paid.
        if await _bought(session, tenant.id, plan.id) or await trial_used_elsewhere(
            session, keys, tenant.id
        ):
            raise ValueError(TRIAL_ALREADY_BOUGHT)
    return plan


def _new_purchase(
    tenant: Tenant,
    user_id: uuid.UUID | None,
    plan: BillingPlan,
    *,
    free: bool = False,
) -> CreditPurchase:
    return CreditPurchase(
        # Assigned eagerly (the mixin's default only fires at flush) because
        # the id doubles as the Razorpay receipt, before any flush.
        id=uuid.uuid4(),
        tenant_id=tenant.id,
        created_by=user_id,
        pack_slug=plan.id,
        credits_purchased=plan.credits,
        bonus_credits=0,
        # A free grant records what was charged: nothing. The invoice must not
        # state money that never moved.
        subtotal_inr=0 if free else plan.price_inr,
        setup_fee_inr=0,
        setup_fee_waived=False,
        gst_inr=0 if free else plan.gst_inr,
        total_inr=0 if free else plan.total_inr,
        status=PURCHASE_CREATED,
        credit_validity_months=validity_months(plan),
        credit_validity_days=None,
    )


async def create_purchase(
    session: AsyncSession,
    tenant: Tenant,
    user_id: uuid.UUID | None,
    *,
    plan_id: str,
) -> CreditPurchase:
    """Validate the plan, create its Razorpay Order, store the row.

    Raises ValueError with a client-worthy message on any rule violation;
    the API maps it to a 422. The row is written with status `created` and
    grants NOTHING: credits arrive only through `settle_purchase`, on payment
    confirmation.
    """
    plan = await _purchasable(session, tenant, plan_id)
    purchase = _new_purchase(tenant, user_id, plan)
    # The receipt is our purchase id, so the Razorpay dashboard and our table
    # cross-reference by inspection. The order is created BEFORE the row is
    # flushed so a gateway failure leaves nothing behind to reconcile.
    order = await razorpay.create_order(
        amount_paise=purchase.total_inr * razorpay.PAISE_PER_RUPEE,
        receipt=str(purchase.id),
        notes={"tenant_id": str(tenant.id), "plan_id": plan.id},
    )
    purchase.razorpay_order_id = order["id"]
    session.add(purchase)
    await session.flush()
    return purchase


async def simulate_demo_purchase(
    session: AsyncSession,
    tenant: Tenant,
    created_by: uuid.UUID | None,
    plan_id: str,
) -> CreditPurchase:
    """Insert a plan purchase and settle it without calling Razorpay.

    The order id is assigned after the first flush so it can carry the row
    id, and the grant still happens only inside settle_purchase.
    """
    if tenant.public_demo is not True:
        raise ValueError("Demo workspaces do not use a payment gateway.")
    return await _grant_without_payment(session, tenant, created_by, plan_id, "demo")


async def require_no_free_grant(session: AsyncSession, tenant: Tenant) -> None:
    """ONE FREE GRANT PER COMPANY, for the checkout that runs while payments
    are off. Registration is free then, so a grant that could be repeated
    would be an unlimited supply of credits for anybody who registered.
    Raises ValueError with the sentence the page shows. Takes the per-company
    plan lock first, so two racing checkouts cannot both see "none yet".
    """
    await locks.advisory_xact_lock(session, locks.ONE_TIME_PLAN, tenant.id)
    granted = (
        await session.execute(
            text(
                "SELECT 1 FROM credit_purchases WHERE tenant_id = :t "
                "AND status = :paid AND razorpay_order_id LIKE 'free\\_%' LIMIT 1"
            ),
            {"t": str(tenant.id), "paid": PURCHASE_PAID},
        )
    ).first()
    if granted is not None:
        raise ValueError(FREE_GRANT_USED)


async def grant_free_purchase(
    session: AsyncSession,
    tenant: Tenant,
    created_by: uuid.UUID | None,
    plan_id: str,
) -> CreditPurchase:
    """Settle a plan with no payment at all (`PAYMENTS_ENABLED` off). The
    purchase row says nothing was charged; the grant still happens only inside
    settle_purchase, so credits, lots, invoice number and emails are the paid
    path's own."""
    return await _grant_without_payment(session, tenant, created_by, plan_id, "free")


async def _grant_without_payment(
    session: AsyncSession,
    tenant: Tenant,
    created_by: uuid.UUID | None,
    plan_id: str,
    kind: str,
) -> CreditPurchase:
    plan = await _purchasable(session, tenant, plan_id)
    purchase = _new_purchase(tenant, created_by, plan, free=True)
    session.add(purchase)
    await session.flush()
    purchase.razorpay_order_id = f"{kind}_{purchase.id}"
    await session.flush()
    settled = await settle_purchase(
        session, purchase, payment_id=f"{kind}-pay-{purchase.id}"
    )
    if settled is not True:
        raise RuntimeError("Purchase did not settle.")
    return purchase


async def settle_purchase(
    session: AsyncSession, purchase: CreditPurchase, payment_id: str | None
) -> bool:
    """Grant the credits and finalise the invoice. Idempotent; returns True
    only for the ONE call that settles.

    The browser's verify call and the webhook both land here — routinely for
    the same payment, and the webhook possibly more than once (§9 duplicate
    row). The winner is decided by the database: the status flip happens in
    the same UPDATE that checks it, so every other caller sees zero rows and
    returns False having written nothing.

    A `failed` purchase can still settle (SEC-A03): Razorpay Checkout retries
    inside the same order, so a declined first attempt marks the row failed and
    the captured retry arrives afterwards. This function is only reached from a
    captured payment, so money taken always wins over an earlier failure.

    The one exception is a second Trial. Two Trial orders can be open at once
    and both paid; the first to settle is granted and the second is not, so a
    company never holds two. That second payment is money taken for nothing, and
    it is logged at error level for a refund.
    """
    plan = await session.get(BillingPlan, purchase.pack_slug)
    buyer = await session.get(Tenant, purchase.tenant_id)
    keys = await trial_keys(session, buyer) if buyer is not None else TrialKeys("", "", "")
    trial = plan is not None and plan.one_time
    if trial:
        await locks.advisory_xact_lock(session, locks.ONE_TIME_PLAN, purchase.tenant_id)
        await _lock_trial_identity(session, keys)
        # Asked again under the identity locks: another account of the same
        # company may have settled its Trial since this order was opened. A
        # payment captured for it is logged below for the refund.
        if await _bought(
            session, purchase.tenant_id, plan.id, excluding=purchase.id
        ) or await trial_used_elsewhere(session, keys, purchase.tenant_id, excluding=purchase.id):
            log.error(
                "billing.second_trial_payment_needs_refund purchase=%s tenant=%s payment=%s",
                purchase.id, purchase.tenant_id, payment_id,
            )
            return False
    won = (
        await session.execute(
            text(
                "UPDATE credit_purchases SET status = :paid, buyer_gstin = :gstin, "
                "trial_domain_key = :domain, trial_name_key = :name "
                "WHERE id = :id AND status IN (:created, :failed) RETURNING id"
            ),
            {
                "paid": PURCHASE_PAID,
                "created": PURCHASE_CREATED,
                "failed": PURCHASE_FAILED,
                "id": str(purchase.id),
                # The GSTIN this invoice prints, and the Trial's identity keys.
                "gstin": keys.gstin or None,
                "domain": (keys.domain or None) if trial else None,
                "name": (keys.name or None) if trial else None,
            },
        )
    ).first()
    if won is None:
        return False

    # Belt and braces: the grant's idempotency key is derived from the order
    # id, so even a settle that somehow won twice could not double-grant.
    await credits.grant(
        session,
        tenant_id=purchase.tenant_id,
        subunits=(purchase.credits_purchased + purchase.bonus_credits)
        * SUBUNITS_PER_CREDIT,
        idempotency_key=f"credit-pack:{purchase.razorpay_order_id}",
        metadata={
            "pack_slug": purchase.pack_slug,
            "credits_purchased": purchase.credits_purchased,
            "bonus_credits": purchase.bonus_credits,
            "razorpay_order_id": purchase.razorpay_order_id,
        },
        validity_days=purchase.credit_validity_days,
        validity_months=purchase.credit_validity_months,
    )

    if trial:
        # Allowed, and put in front of a person: the same GSTIN or the same
        # company name on another account's Trial. The credits are granted.
        from app.services.audit import audit

        for match, other in await _review_matches(session, keys, purchase.tenant_id, purchase.id):
            log.warning(
                "trial.review %s_match purchase=%s tenant=%s other_purchase=%s",
                match, purchase.id, purchase.tenant_id, other,
            )
            await audit(
                session, tenant_id=purchase.tenant_id, actor_user_id=None,
                action=f"trial_review_{match}_match", target_type="credit_purchase",
                target_id=purchase.id, metadata={"match": match, "other_purchase_id": str(other)},
            )

    # Rule 1 + Rule 6 on the tenant, in one statement. trial_used goes TRUE on
    # any first settled purchase (trial or not: either way the trial window is
    # over). setup_fee_paid goes TRUE unconditionally — charged on this
    # invoice, waived on this invoice, or already TRUE from an earlier one.
    # Raw SQL because `tenants` is global and this runs from tenant-scoped and
    # webhook (public) sessions alike.
    await session.execute(
        text(
            "UPDATE tenants SET trial_used = TRUE, setup_fee_paid = TRUE, "
            "setup_fee_waived = setup_fee_waived OR :waived WHERE id = :tid"
        ),
        {"waived": purchase.setup_fee_waived, "tid": str(purchase.tenant_id)},
    )

    # Sequential GST invoice number (§7.3). nextval() is race-free under
    # concurrent settlements; the year makes the series human-auditable
    # against a filing period.
    now = datetime.now(timezone.utc)
    seq = (
        await session.execute(text("SELECT nextval('credit_invoice_seq')"))
    ).scalar_one()
    purchase.status = PURCHASE_PAID
    purchase.razorpay_payment_id = payment_id
    purchase.invoice_number = f"RP-{now.year}-{int(seq):06d}"
    purchase.paid_at = now

    session.add(
        BillingTransaction(
            tenant_id=purchase.tenant_id,
            razorpay_payment_id=payment_id,
            amount_inr=purchase.total_inr,
            status="success",
            transaction_type="credit_pack",
            notes=f"Plan {purchase.pack_slug}: "
            f"{purchase.credits_purchased} + {purchase.bonus_credits} bonus",
        )
    )
    await session.flush()

    # Both after the COMMIT (CLAUDE.md rule 4). The invoice email renders the
    # PDF from this purchase row and the release re-checks this grant's
    # balance, so a task started before the commit could read neither; and a
    # settlement whose transaction rolls back must announce nothing. They used
    # to be plain dispatches inside a broad `except`, which both fired before
    # the rows existed and hid a programming error as a log line.
    #
    # A lost invoke after the commit is logged by the dispatcher and never
    # fails the settlement. The held-report release is repaired by the hourly
    # `pickready.release_held_assessments` sweep (`workers/schedule.py`); the
    # invoice stays downloadable from the billing page whatever happens to
    # the email.
    from app.workers.dispatch import dispatch_after_commit

    dispatch_after_commit(
        session, "pickready.send_credit_invoice_email", args=[str(purchase.id)]
    )
    # The release of reports waiting for credits is dispatched by the grant.
    if plan is not None and plan.one_time:
        # The Trial's two reminders, each at its known moment.
        from app.services.credit_lots import expiry_for
        from app.workers.schedule import schedule_once_after_commit

        ends = (
            now + timedelta(days=purchase.credit_validity_days)
            if purchase.credit_validity_days
            else expiry_for(now, purchase.credit_validity_months or 1)
        )
        for days in TRIAL_REMINDER_DAYS:
            schedule_once_after_commit(
                session, TRIAL_REMINDER_TASK, ends - timedelta(days=days)
            )
    return True


@dataclass(frozen=True)
class TrialReminder:
    purchase_id: uuid.UUID
    tenant_id: uuid.UUID
    days_before: int
    ends_at: datetime


async def due_trial_reminders(
    session: AsyncSession, now: datetime | None = None
) -> list[TrialReminder]:
    """Stamp and return every Trial reminder that is due now: the 1-day one
    inside the last day, else the 7-day one inside the last week. Each is
    stamped by an UPDATE that only an unstamped row passes, so a reminder is
    returned once however often the sweep runs. A Trial already inside its
    last day gets only the 1-day reminder; the 7-day one is stamped with it."""
    now = now or datetime.now(timezone.utc)
    rows = (
        await session.execute(
            text(
                """
                SELECT id, tenant_id, ends_at FROM (
                    SELECT p.id, p.tenant_id, p.trial_reminder_1_sent_at,
                           p.paid_at + CASE
                               WHEN p.credit_validity_days IS NOT NULL
                               THEN make_interval(days => p.credit_validity_days)
                               ELSE make_interval(months => COALESCE(p.credit_validity_months, 1))
                           END AS ends_at
                      FROM credit_purchases p
                      JOIN billing_plans b ON b.id = p.pack_slug AND b.one_time
                     WHERE p.status = :paid AND p.paid_at IS NOT NULL
                ) trial
                 WHERE ends_at > :now
                   AND ends_at <= :now + make_interval(days => :week)
                   AND trial_reminder_1_sent_at IS NULL
                """
            ),
            {"paid": PURCHASE_PAID, "now": now, "week": TRIAL_REMINDER_DAYS[0]},
        )
    ).all()
    due: list[TrialReminder] = []
    for purchase_id, tenant_id, ends_at in rows:
        last_day = ends_at - now <= timedelta(days=TRIAL_REMINDER_DAYS[-1])
        stamp = (
            "trial_reminder_1_sent_at = :now, "
            "trial_reminder_7_sent_at = COALESCE(trial_reminder_7_sent_at, :now) "
            "WHERE id = :id AND trial_reminder_1_sent_at IS NULL"
            if last_day
            else "trial_reminder_7_sent_at = :now "
            "WHERE id = :id AND trial_reminder_7_sent_at IS NULL"
        )
        won = (
            await session.execute(
                text(f"UPDATE credit_purchases SET {stamp} RETURNING id"),
                {"now": now, "id": str(purchase_id)},
            )
        ).first()
        if won is not None:
            due.append(
                TrialReminder(
                    purchase_id=purchase_id,
                    tenant_id=tenant_id,
                    days_before=TRIAL_REMINDER_DAYS[-1] if last_day else TRIAL_REMINDER_DAYS[0],
                    ends_at=ends_at,
                )
            )
    return due


# ── GST invoice PDF (§5.2 / §7.3) ────────────────────────────────────────────


def validity_phrase(purchase: CreditPurchase) -> str | None:
    """The term the purchase was sold under: "1 month", "3 months", "30 days",
    or None for a purchase that predates plans and never expires. Read from
    the ROW, never from a constant, so an old invoice keeps the term it was
    issued with."""
    if purchase.credit_validity_days is not None:
        return f"{purchase.credit_validity_days} days"
    if purchase.credit_validity_months is not None:
        months = purchase.credit_validity_months
        return f"{months} month" if months == 1 else f"{months} months"
    return None


def bill_to(tenant: Tenant, gstin: str | None) -> gst_invoice.BillTo:
    """The buyer block: name and address from the company's billing details,
    the GSTIN as stored on the purchase at settlement (`buyer_gstin`), the
    same value the Trial review reads."""
    return gst_invoice.BillTo(
        name=tenant.billing_legal_name or tenant.name,
        address=tenant.billing_address or "",
        gstin=gstin or "",
        state_code=tenant.billing_state_code or "",
    )


def render_invoice_pdf(
    purchase: CreditPurchase, tenant: Tenant, plan_name: str | None = None
) -> bytes:
    """`purchase_invoice` as a PDF."""
    from app.core.config import get_settings

    return gst_invoice.render_pdf(
        purchase_invoice(purchase, tenant, plan_name),
        gst_invoice.supplier_from_settings(get_settings()),
    )


def purchase_invoice(
    purchase: CreditPurchase, tenant: Tenant, plan_name: str | None = None
) -> gst_invoice.Invoice:
    """The GST tax invoice for a settled purchase (§5.2, §7.3).

    Amounts, terms and the GSTIN come from the STORED purchase row
    (`buyer_gstin`, written at settlement). The name and address are read
    live: a company that completes them later gets them on the invoice.
    """
    if plan_name is not None:
        description = f"Vivekium credits: {plan_name}"
    elif purchase.pack_slug == LEGACY_STARTER_TOPUP_SLUG:
        description = "Starter top-up: 75 completed assessments"
    else:
        # Preserve the description of historical invoices as sold.
        description = (
            f"Vivekium Intelligence Report Credits "
            f"({purchase.credits_purchased} x Rs. {PRICE_PER_CREDIT_INR})"
        )
    lines = [
        gst_invoice.LineInput(description, purchase.credits_purchased, purchase.subtotal_inr * 100)
    ]
    if purchase.bonus_credits:
        # Rule 3: the bonus is a gift, never a discount: it appears at zero and
        # the purchased credits above stay at full price.
        lines.append(
            gst_invoice.LineInput("Bonus credits (free)", purchase.bonus_credits, 0)
        )
    if purchase.setup_fee_inr:
        lines.append(gst_invoice.LineInput("Account setup fee (one-time)", 1, purchase.setup_fee_inr * 100))
    elif purchase.setup_fee_waived:
        lines.append(gst_invoice.LineInput("Account setup fee (waived, early client)", 1, 0))

    phrase = validity_phrase(purchase)
    terms = (
        "Credits never expire."
        if phrase is None
        else f"Unused credits are valid for {phrase} from the date of this invoice."
    ) + " Payment is due in full at purchase. This is a computer-generated invoice."
    return gst_invoice.build_invoice(
        number=purchase.invoice_number or "",
        issued=gst_invoice.issue_date(purchase.paid_at or purchase.created_at),
        bill_to=bill_to(tenant, purchase.buyer_gstin),
        lines=lines,
        grand_total_inr=purchase.total_inr,
        terms=terms,
    )

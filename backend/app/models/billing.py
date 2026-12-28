"""C-11 plans, legacy monthly allowances and the credit ledger.

Historical one-time purchase rows remain readable at their original terms.

Two deliberate departures from the original spec's literal DDL, both forced
by rules this codebase already lives under:

1. A **customer IS a `tenants` row**, not a `companies` row (claude.md,
   Provider Portal rules): `companies` is the client-authored,
   candidate-facing page and does not exist until the client signs in, while
   `tenants` carries the customer identity from onboarding. Billing state
   therefore hangs off `tenants`.

2. The spec's ``credit_ledger.related_application_id REFERENCES applications``
   maps to `job_candidate_links` here, which is this schema's application row.
"""
import uuid
from datetime import datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, CreatedAtMixin, UUIDPKMixin

# ── Credit arithmetic ────────────────────────────────────────────────────────
# Every quantity is an INTEGER number of sub-units so no balance ever carries a
# float. One credit is 60 sub-units (a ledger convention from the first credit
# model, kept so historical rows read unchanged). One report used to be one
# credit, so converting report balances to credits is the identity (owner,
# final build document 2026-12-27, section 11).
SUBUNITS_PER_CREDIT = 60

EVENT_GRANT = "grant"
#: Historical: a completed assessment charged before the charge moved to the
#: ready report. No new row is written with it.
EVENT_COMPLETED = "completed_assessment"
EVENT_INCOMPLETE = "incomplete_assessment"
EVENT_NO_SHOW = "no_show"
EVENT_OLD_PROFILE_REVIEW = "old_profile_review"
EVENT_ADJUSTMENT = "adjustment"
#: A credit lot reaching its expiry with sub-units still on it. Written by
#: `credit_lots.expire_due`, one row per lot, so the balance stays the plain
#: SUM of the ledger. Reported on its own line, never as "used".
EVENT_EXPIRY = "expiry"
#: A V-HINT report became ready and visible to the company: the one moment
#: credits are used (final build document, section 11).
EVENT_REPORT_READY = "report_ready"
#: A credit returned for a report that failed or never became ready.
EVENT_REPORT_REFUND = "report_refund"

LEDGER_EVENT_TYPES: tuple[str, ...] = (
    EVENT_GRANT,
    EVENT_COMPLETED,
    EVENT_INCOMPLETE,
    EVENT_NO_SHOW,
    EVENT_OLD_PROFILE_REVIEW,
    EVENT_ADJUSTMENT,
    EVENT_EXPIRY,
    EVENT_REPORT_READY,
    EVENT_REPORT_REFUND,
)

#: The events that pay for one application's report, and its refund. Their
#: sum per application is what that application has paid so far.
REPORT_PAYMENT_EVENTS: tuple[str, ...] = (
    EVENT_COMPLETED,
    EVENT_REPORT_READY,
    EVENT_REPORT_REFUND,
)

ROLE_STEM = "STEM"
ROLE_NON_STEM = "NON_STEM"

#: Credits for one V-HINT report at each job level (final build document,
#: section 2). The level and its credits are fixed on the job at publish.
JOB_LEVEL_CREDITS: dict[str, int] = {
    "Entry Level": 1,
    "Junior": 1,
    "Managerial": 2,
    "Leadership": 4,
    "CXO": 4,
}


def credits_for_level(level: str) -> int:
    """Credits one V-HINT report uses at this job level. An unknown level
    raises: a typo must never price a report."""
    try:
        return JOB_LEVEL_CREDITS[level]
    except KeyError:
        raise ValueError(f"unknown job level: {level!r}") from None


class BillingTransaction(Base, UUIDPKMixin, CreatedAtMixin):
    """One Razorpay money event. `razorpay_payment_id` is UNIQUE so a webhook
    Razorpay delivers twice (which it will — at-least-once delivery) cannot
    double-grant credits."""

    __tablename__ = "billing_transactions"
    __table_args__ = (
        UniqueConstraint(
            "razorpay_payment_id", name="uq_billing_transactions_payment"
        ),
        Index("ix_billing_transactions_tenant_at", "tenant_id", "created_at"),
    )

    tenant_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False
    )
    razorpay_payment_id: Mapped[str | None] = mapped_column(String(100))
    razorpay_subscription_id: Mapped[str | None] = mapped_column(String(100))
    plan_slug: Mapped[str | None] = mapped_column(String(20))
    assessments_granted: Mapped[int | None] = mapped_column(Integer)
    subtotal_inr: Mapped[int | None] = mapped_column(Integer)
    gst_inr: Mapped[int | None] = mapped_column(Integer)
    invoice_number: Mapped[str | None] = mapped_column(String(40))
    amount_inr: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    status: Mapped[str] = mapped_column(String(20), nullable=False)
    transaction_type: Mapped[str] = mapped_column(String(30), nullable=False)
    notes: Mapped[str | None] = mapped_column(Text)


class CreditLedgerEntry(Base, UUIDPKMixin, CreatedAtMixin):
    """Append-only credit history. The balance is SUM(subunits_delta), never a
    mutable column: a disputed invoice needs the transactions, not a number.

    `idempotency_key` is UNIQUE and is what makes every writer safe to retry —
    one completed assessment charges once no matter how many times the
    task is redelivered.
    """

    __tablename__ = "credit_ledger"
    __table_args__ = (
        UniqueConstraint("idempotency_key", name="uq_credit_ledger_idempotency"),
        Index("ix_credit_ledger_tenant_at", "tenant_id", "created_at"),
        Index("ix_credit_ledger_tenant_event", "tenant_id", "event_type"),
    )

    tenant_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False
    )
    event_type: Mapped[str] = mapped_column(String(40), nullable=False)
    subunits_delta: Mapped[int] = mapped_column(Integer, nullable=False)
    # The spec calls this `related_application_id`; an application in this
    # schema is a `job_candidate_links` row.
    job_candidate_link_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("job_candidate_links.id", ondelete="SET NULL")
    )
    idempotency_key: Mapped[str] = mapped_column(String(200), nullable=False)
    metadata_json: Mapped[dict | None] = mapped_column(JSONB)


class OldProfileReview(Base, UUIDPKMixin, CreatedAtMixin):
    """First open of an Old Profile by a recruiter, per (tenant, link, user).

    The charge is per REVIEW, not per click: the UNIQUE constraint means the
    same recruiter reopening the same profile twenty times is billed once, which
    is what "20 profiles use 1 credit" has to mean for the number to be fair.
    """

    __tablename__ = "old_profile_reviews"
    __table_args__ = (
        UniqueConstraint(
            "job_candidate_link_id",
            "reviewer_user_id",
            name="uq_old_profile_review_link_reviewer",
        ),
        Index("ix_old_profile_reviews_tenant", "tenant_id", "created_at"),
    )

    tenant_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False
    )
    job_candidate_link_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("job_candidate_links.id", ondelete="CASCADE"),
        nullable=False,
    )
    reviewer_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )


class WebhookEvent(Base, UUIDPKMixin, CreatedAtMixin):
    """Razorpay delivers at least once. This is the dedupe table: the handler
    inserts the provider's event id first and does nothing if it already
    exists, so a replayed `payment.captured` cannot settle a purchase twice."""

    __tablename__ = "webhook_events"
    __table_args__ = (
        UniqueConstraint("provider", "event_id", name="uq_webhook_events_provider_id"),
    )

    provider: Mapped[str] = mapped_column(String(30), nullable=False, default="razorpay")
    event_id: Mapped[str] = mapped_column(String(200), nullable=False)
    event_type: Mapped[str] = mapped_column(String(80), nullable=False)
    processed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    payload_json: Mapped[dict | None] = mapped_column(JSONB)


# ── Credit-pack purchases (Master Directive Part 5) ──────────────────────────

#: Historical unit rate, retained only for rendering invoices issued before
#: monthly pricing. New sales use the C-11 plans (`BillingPlan`).
PRICE_PER_CREDIT_INR = 600
#: 18% GST, collected on every transaction and remitted (Rule 7). Stored per
#: purchase in rupees, computed from the subtotal at purchase time.
GST_RATE_PERCENT = 18
#: The Starter top-up sold before the C-11 plans. Kept only so invoices issued
#: for it keep their original description.
LEGACY_STARTER_TOPUP_SLUG = "starter_pack_75"


class BillingPlan(Base):
    """One C-11 plan: a fixed number of credits for a price excluding GST.

    The single price source (V-48). Seeded by migration
    `0140_credits_billing_plans`; the application only reads it. The id is
    what Buy Now carries and what a purchase stores as `pack_slug`.
    """

    __tablename__ = "billing_plans"

    id: Mapped[str] = mapped_column(String(20), primary_key=True)
    name: Mapped[str] = mapped_column(String(40), nullable=False)
    #: Credits the plan grants (migration 0173; `reports` is the old column, dropped later).
    credits: Mapped[int] = mapped_column(Integer, nullable=False)
    price_inr: Mapped[int] = mapped_column(Integer, nullable=False)
    #: A one-time plan (the Trial, shown as First Time Purchase) can be bought
    #: once per company, ever.
    one_time: Mapped[bool] = mapped_column(Boolean, nullable=False)
    popular: Mapped[bool] = mapped_column(Boolean, nullable=False)
    position: Mapped[int] = mapped_column(Integer, nullable=False, unique=True)
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    #: Calendar months the credits stay spendable, for a plan that overrides
    #: the three-month carry forward. Only the Trial has one (1, migration
    #: 0173); NULL means `CREDIT_VALIDITY_MONTHS`.
    validity_months: Mapped[int | None] = mapped_column(Integer)

    @property
    def gst_inr(self) -> int:
        """18% of the price, rounded half-up to whole rupees."""
        return (self.price_inr * GST_RATE_PERCENT + 50) // 100

    @property
    def total_inr(self) -> int:
        return self.price_inr + self.gst_inr


# ── Credit validity (change request 25) ──────────────────────────────────
#: How long a NEW grant stays spendable. Owner ruling: this applies to new
#: grants ONLY. Every credit granted before the lot model shipped keeps the
#: "never expire" promise printed on tax invoices already issued, and is
#: represented as a lot with a NULL `expires_at` rather than by a branch in
#: code -- which is the whole reason the expiry is a nullable COLUMN and not a
#: computed `issued_at + 3 months`.
CREDIT_VALIDITY_MONTHS = 3

PURCHASE_CREATED = "created"
PURCHASE_PAID = "paid"
PURCHASE_FAILED = "failed"


class CreditPurchase(Base, UUIDPKMixin, CreatedAtMixin):
    """One credit-pack purchase, from Razorpay Order to GST invoice.

    The row is created BEFORE payment (status `created`) so the webhook and
    the browser's verify call race safely: whichever arrives first flips the
    status to `paid` inside the same statement that checks it, and the credit
    grant's idempotency key is derived from the order id, so the loser of the
    race grants nothing twice. `razorpay_order_id` is UNIQUE for the same
    reason `billing_transactions.razorpay_payment_id` is.

    Every rupee figure is stored EXCLUSIVE of GST except `total_inr`, and the
    GST amount is its own column: the §5.2 invoice shows each line separately
    and a stored breakdown cannot drift from a recomputed one.
    """

    __tablename__ = "credit_purchases"
    __table_args__ = (
        UniqueConstraint("razorpay_order_id", name="uq_credit_purchases_order"),
        Index("ix_credit_purchases_tenant_at", "tenant_id", "created_at"),
    )

    tenant_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False
    )
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL")
    )
    pack_slug: Mapped[str] = mapped_column(String(30), nullable=False)
    credits_purchased: Mapped[int] = mapped_column(Integer, nullable=False)
    bonus_credits: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    #: The plan price excluding GST, as sold.
    subtotal_inr: Mapped[int] = mapped_column(Integer, nullable=False)
    #: Historical setup fee amount; all new sales store zero.
    setup_fee_inr: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    setup_fee_waived: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False
    )
    gst_inr: Mapped[int] = mapped_column(Integer, nullable=False)
    total_inr: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default=PURCHASE_CREATED
    )
    razorpay_order_id: Mapped[str | None] = mapped_column(String(100))
    razorpay_payment_id: Mapped[str | None] = mapped_column(String(100))
    #: Sequential GST invoice number, assigned when the purchase settles.
    invoice_number: Mapped[str | None] = mapped_column(String(40))
    paid_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    #: How many months the credits on THIS invoice stay spendable, as the
    #: customer was told at the time. NULL means never expires, and every
    #: purchase made before change request 25 carries NULL.
    #:
    #: Stored rather than read from the constant for the reason the whole
    #: invoice renderer exists: a customer re-downloading a two-year-old
    #: invoice must see the terms they actually bought under, not today's.
    credit_validity_months: Mapped[int | None] = mapped_column(Integer)
    #: The Trial's term in days, as sold. When set it is the term and months is
    #: NULL; see `credit_packs.validity_phrase`.
    credit_validity_days: Mapped[int | None] = mapped_column(Integer)
    #: When each Trial reminder went out (7 days and 1 day before the end,
    #: migration 0173). NULL until sent; the sweep sends each once.
    trial_reminder_7_sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    #: The buyer's GSTIN as this invoice prints it, written at settlement
    #: (migration 0173). A Trial elsewhere with the same GSTIN is reviewed,
    #: never refused.
    buyer_gstin: Mapped[str | None] = mapped_column(String(20))
    #: A paid Trial's identity keys, written at settlement: the verified
    #: registration email domain (free mail hosts excluded) and the
    #: normalised company name. A Trial under another account with either is
    #: refused (`credit_packs.trial_used_elsewhere`).
    trial_domain_key: Mapped[str | None] = mapped_column(String(255))
    trial_name_key: Mapped[str | None] = mapped_column(String(255))
    trial_reminder_1_sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class ReportCreditReservation(Base, UUIDPKMixin, CreatedAtMixin):
    """The credits one report being prepared holds (migration 0173). Reserved
    at the grading gate under a per-company lock, settled by the charge when
    the report is written, released when it fails. Active while neither end
    is set; the available balance is the ledger less the active ones."""

    __tablename__ = "report_credit_reservations"
    __table_args__ = (
        UniqueConstraint("job_candidate_link_id", name="uq_report_credit_reservations_link"),
    )

    tenant_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False
    )
    job_candidate_link_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("job_candidate_links.id", ondelete="CASCADE"),
        nullable=False,
    )
    job_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False
    )
    credits: Mapped[int] = mapped_column(Integer, nullable=False)
    settled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    released_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class ReportCreditWait(Base, UUIDPKMixin, CreatedAtMixin):
    """A finished assessment whose V-HINT report waits for credits (migration
    0173). One row per application: `created_at` is when it started waiting,
    `released_at` when credits allowed its report to be prepared. The
    candidate is never stopped; only the report waits."""

    __tablename__ = "report_credit_waits"
    __table_args__ = (
        UniqueConstraint("job_candidate_link_id", name="uq_report_credit_waits_link"),
        Index("ix_report_credit_waits_tenant_open", "tenant_id", "released_at"),
    )

    tenant_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False
    )
    job_candidate_link_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("job_candidate_links.id", ondelete="CASCADE"),
        nullable=False,
    )
    job_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False
    )
    job_level: Mapped[str | None] = mapped_column(String(16))
    credits_needed: Mapped[int] = mapped_column(Integer, nullable=False)
    released_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


# ── Credit lots: FIFO draw-down with expiry (change request 25) ──────────────


class CreditLot(Base, UUIDPKMixin, CreatedAtMixin):
    """One grant's worth of credits, with its own expiry and its own remainder.

    The ledger alone cannot answer "which credits expire when". It is a flat
    list of signed deltas with no batch and no linkage recording which grant a
    debit drew from, so FIFO is not reconstructible from it after the fact.
    This table is that missing half: a grant creates exactly one lot, a
    consumption draws from the oldest valid lot first, and `credit_lot_draws`
    records every draw so a disputed statement can be walked back to the batch
    it came out of.

    `expires_at IS NULL` MEANS NEVER EXPIRES, and that is load-bearing rather
    than a convenience. Every credit granted before this shipped is backfilled
    as a NULL-expiry lot, because "Credits never expire." is printed on GST
    invoices already issued to paying customers. Representing the promise as
    data rather than as a date comparison against a cut-off means the owner's
    "new grants only" ruling is enforced by the row, not by a branch somebody
    can later simplify away.

    `remaining_subunits` is a counter, which the ledger deliberately is not.
    The two are kept honest by construction rather than by trust: a draw writes
    the lot decrement and the ledger debit in ONE transaction, an expiry writes
    the lot zeroing and an `expiry` ledger row in ONE transaction, and
    `tests/test_credit_lots.py` asserts the balance and the live lot sum agree
    after every operation.
    """

    __tablename__ = "credit_lots"
    __table_args__ = (
        UniqueConstraint("ledger_entry_id", name="uq_credit_lots_ledger_entry"),
        CheckConstraint(
            "original_subunits > 0", name="ck_credit_lots_original_positive"
        ),
        CheckConstraint(
            "remaining_subunits >= 0 AND remaining_subunits <= original_subunits",
            name="ck_credit_lots_remaining_in_range",
        ),
        # An expired lot has nothing left on it, by definition: expiry writes
        # the ledger debit for whatever was left and zeroes the row in the same
        # statement. A row carrying both a stamp and a remainder would mean the
        # customer's balance and their expiry notice disagree.
        CheckConstraint(
            "expired_at IS NULL OR remaining_subunits = 0",
            name="ck_credit_lots_expired_is_empty",
        ),
        # The FIFO order, as an index, so "oldest valid lot first" is a range
        # scan rather than a sort of the tenant's whole grant history. `id`
        # breaks a tie between two lots issued in the same transaction, which
        # makes the order TOTAL: without it the draw order is unstable and two
        # runs over identical data can disagree about which lot was spent.
        Index(
            "ix_credit_lots_tenant_fifo",
            "tenant_id",
            "issued_at",
            "id",
        ),
    )

    tenant_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False
    )
    #: The grant entry this lot was created from. UNIQUE, so a redelivered
    #: grant cannot mint a second lot even if the ledger's own idempotency
    #: guard were somehow bypassed.
    ledger_entry_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("credit_ledger.id", ondelete="CASCADE")
    )
    issued_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    #: NULL means never expires. See the class docstring.
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    expired_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    original_subunits: Mapped[int] = mapped_column(Integer, nullable=False)
    remaining_subunits: Mapped[int] = mapped_column(Integer, nullable=False)
    source: Mapped[str] = mapped_column(String(40), nullable=False)


class CreditLotDraw(Base, UUIDPKMixin, CreatedAtMixin):
    """One consumption's draw against one lot. A consumption spanning two lots
    writes two rows.

    This is what makes the FIFO auditable after the fact rather than merely
    correct at the time. Without it a customer asking "which of my batches paid
    for this assessment" gets an answer reconstructed by replaying the whole
    ledger against the expiry rules as they stand TODAY, which is a different
    question from what actually happened.

    It carries its own `tenant_id` for the reason `support_messages` does: an
    RLS policy that reaches the boundary through a JOIN evaluates against rows
    the session may not be able to see, so the INSERT is admitted and only a
    later read refuses it.
    """

    __tablename__ = "credit_lot_draws"
    __table_args__ = (
        CheckConstraint("subunits > 0", name="ck_credit_lot_draws_positive"),
        Index("ix_credit_lot_draws_tenant_at", "tenant_id", "created_at"),
        Index("ix_credit_lot_draws_lot", "lot_id"),
        Index("ix_credit_lot_draws_entry", "ledger_entry_id"),
    )

    tenant_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False
    )
    lot_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("credit_lots.id", ondelete="CASCADE"),
        nullable=False,
    )
    ledger_entry_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("credit_ledger.id", ondelete="CASCADE"),
        nullable=False,
    )
    subunits: Mapped[int] = mapped_column(Integer, nullable=False)

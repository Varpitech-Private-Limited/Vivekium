"""Billing and credit-ledger schemas: credits, packs, purchases, invoices.

Per-credit only. The monthly subscription schemas (plans, subscribe, the
subscription checkout payload) were deleted with the subscription model on
2026-09-29 (owner spec, section 23).

Balances cross this boundary in BOTH units on purpose. `balance_subunits` is
the exact integer the ledger holds and is what any arithmetic must use;
`balance_credits` is the rounded 2-decimal figure the page renders (spec §3.4).
Sending only the rounded value would make the frontend do credit arithmetic on
a float, which is the exact failure mode the sub-unit system exists to prevent.
"""
import uuid
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.services.gst_invoice import GSTIN_PATTERN, STATES

__all__ = [
    "BillingDetailsIn",
    "BillingDetailsOut",
    "CreditChipOut",
    "CreditExpiryOut",
    "CreditHintOut",
    "CreditLotOut",
    "JobLevelOut",
    "BillingOverviewOut",
    "CreditLedgerEntryOut",
    "CreditPurchaseCreatedOut",
    "CreditPurchaseIn",
    "CreditPurchaseOut",
    "CreditPurchaseVerifyIn",
    "CreditSummaryOut",
    "ProviderBillingRowOut",
    "TransactionOut",
    "UsageBreakdownOut",
]


class UsageBreakdownOut(BaseModel):
    """This month's consumption, per event type, in both units."""

    completed_assessment: int = 0
    #: V-HINT reports that became ready this month (the one charge).
    report_ready: int = 0
    #: Credits returned for reports that failed or never became ready.
    report_refund: int = 0
    incomplete_assessment: int = 0
    no_show: int = 0
    old_profile_review: int = 0
    adjustment: int = 0


class CreditLotOut(BaseModel):
    """One batch of credits with its own expiry, for the billing page's
    validity table.

    `expires_at` of None means never expires, which is every credit granted
    before change request 25. The client must render that as a statement
    rather than as a blank cell: a missing date beside a balance reads as
    missing data, and this one is a promise.
    """

    lot_id: uuid.UUID
    issued_at: datetime
    expires_at: datetime | None
    remaining_subunits: int
    remaining_credits: Decimal


class CreditSummaryOut(BaseModel):
    balance_subunits: int
    balance_credits: Decimal
    subunits_per_credit: int
    granted_subunits: int
    consumed_subunits: int
    #: Everything that happened before this calendar month's first day, which
    #: is what the billing page labels "Carried over from last month".
    #:
    #: NAME AND MEANING BOTH UNCHANGED by change request 25's three-month
    #: validity window. This field shipped two months earlier, is rendered on a
    #: page customers read today, and has nothing to do with expiry. Pointing
    #: it at "credits within their validity window" would have silently
    #: changed a number already on a screen. The validity story is told by the
    #: separate, distinctly named fields below.
    rollover_subunits: int
    rollover_credits: Decimal
    # ── Credit validity (change request 25) ──────────────────────────────────
    #: Removed by lots reaching their expiry, ever. Its OWN figure rather than
    #: part of `consumed_subunits`: the page labels that "Used to date", and
    #: folding expiry into it would bill the customer in the UI for
    #: assessments nobody ran.
    expired_subunits: int = 0
    expired_credits: Decimal = Decimal("0.00")
    #: The part of the balance that never expires: credits granted before
    #: change request 25, which keep the promise printed on their invoices.
    #: This is what lets the page say "X of your credits never expire" instead
    #: of flipping a sentence that is still true for many customers.
    non_expiring_subunits: int = 0
    non_expiring_credits: Decimal = Decimal("0.00")
    #: The part expiring within `expiring_soon_days`, and the earliest date any
    #: live batch expires.
    expiring_soon_subunits: int = 0
    expiring_soon_credits: Decimal = Decimal("0.00")
    expiring_soon_days: int = 30
    next_expiry_at: datetime | None = None
    #: How long a NEW grant stays spendable, so the client can state the term
    #: without hardcoding the product's number.
    credit_validity_months: int = 3
    #: Every batch with credits still on it, oldest first.
    lots: list["CreditLotOut"] = []
    usage_this_month_subunits: UsageBreakdownOut
    in_deficit: bool
    #: Plain-language reason shown on the billing page when invitations are
    #: paused. None when there is nothing to explain.
    deficit_message: str | None = None
    # ── Zero-balance and low-balance alerts (spec §11) ───────────────────────
    # Three states, and they are deliberately three fields rather than one enum:
    # a client renders a blocking dialog for one and a dismissible banner for
    # another, and an enum would make every consumer re-derive which is which.
    #
    #: The pool reads zero or worse. Job creation is BLOCKED; assessments
    #: continue and their reports wait for credits.
    exhausted: bool = False
    #: Below the warning threshold but not yet exhausted. The customer is asked
    #: to acknowledge and top up so service continues without interruption.
    low_balance: bool = False
    #: 0.0 to 1.0 of the granted pool, for the meter beside the warning.
    balance_fraction: float = 0.0
    # ── Two-tier absolute warnings (Master Directive Part 5 §4) ─────────────
    #: 0 none, 1 LOW (balance <= 20 credits), 2 CRITICAL (<= 10). Tier 2
    #: renders as a PERSISTENT banner with urgent top-up styling.
    warning_level: int = 0
    warning_1_threshold_credits: int = 20
    warning_2_threshold_credits: int = 10
    #: Finished assessments whose V-HINT report waits for credits.
    reports_waiting_for_credits: int = 0
    #: Credits held by reports being prepared, and what can still be spent.
    reserved_credits: Decimal = Decimal("0")
    available_credits: Decimal = Decimal("0")
    #: Candidates added this month. Uploads are free, under fair use: the
    #: usage is shown and has no limit (final build document, section 11).
    uploads_this_month: int = 0
    #: Plain-language copy for whichever alert is showing. Resolved server-side
    #: so the API, the on-screen dialog and the 402 refusal cannot describe the
    #: same situation three different ways.
    alert_message: str | None = None
    #: A permanent demonstration company. Every figure above is still real
    #: usage; only the BALANCE should be presented as unlimited, because a demo
    #: tenant that has run assessments sums to a negative ledger and the page is
    #: meant to read as fully paid. Invitations are never gated for these.
    unlimited: bool = False


class CreditLedgerEntryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    event_type: str
    subunits_delta: int
    credits_delta: Decimal
    created_at: datetime
    job_candidate_link_id: uuid.UUID | None = None


class TransactionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    razorpay_payment_id: str | None
    amount_inr: int
    status: str
    transaction_type: str
    created_at: datetime


class BillingOverviewOut(BaseModel):
    """The balance, the usage and the recent history /org/billing renders.

    One round trip rather than several: each call pays the same auth and RLS
    setup cost, and the page has no state in which it wants the balance
    without the usage.
    """

    credits: CreditSummaryOut
    razorpay_key_id: str | None
    recent_ledger: list[CreditLedgerEntryOut]
    transactions: list[TransactionOut]


# ── Credit-pack purchases (Master Directive Part 5) ──────────────────────────

class PlanOut(BaseModel):
    """One C-11 plan as published (V-48: the billing API is the price source).

    Prices are whole rupees; `price_inr` excludes GST. A plan's figures are
    prices, never scores, so they are the one place numbers leave billing.
    """

    id: str
    name: str
    credits: int
    price_inr: int
    gst_inr: int
    total_inr: int
    one_time: bool
    popular: bool
    #: Calendar months the granted credits stay spendable: 1 for the Trial, 3
    #: for the paid plans.
    validity_months: int


class CreditExpiryOut(BaseModel):
    """Credits that end on one date."""

    expires_at: datetime
    credits: Decimal


class CreditChipOut(BaseModel):
    """The top-right corner of every company page: "84 credits | 62 days left
    | Buy plans". Credits and days are the company's own balance, never a
    candidate figure."""

    balance_credits: Decimal
    #: Whole days until the nearest expiry; None when no credit expires.
    days_left: int | None
    #: Every date some credits end on, nearest first (shown on click).
    expiries: list[CreditExpiryOut]
    reports_waiting_for_credits: int
    unlimited: bool


class JobLevelOut(BaseModel):
    level: str
    credits_per_report: int


class CreditHintOut(BaseModel):
    """While a job is created: the credits one report uses at the chosen level
    and how many reports the balance allows."""

    level: str
    credits_per_report: int
    balance_credits: Decimal
    reports_allowed: int
    unlimited: bool
    levels: list[JobLevelOut]


class PlanQuoteOut(PlanOut):
    """A plan priced for THIS tenant: a one-time plan already bought is not
    available again."""

    available: bool


class PublicPlansOut(BaseModel):
    plans: list[PlanOut]
    gst_rate_percent: int


class PlanQuotesOut(BaseModel):
    plans: list[PlanQuoteOut]
    gst_rate_percent: int


class CreditPurchaseIn(BaseModel):
    """Buy Now: the plan id from the published list."""

    plan_id: str = Field(min_length=1, max_length=20)


class CreditPurchaseCreatedOut(BaseModel):
    """What the browser needs to open Razorpay Checkout for the Order, plus
    the stored breakdown so the confirmation screen shows the same figures
    the invoice will."""

    purchase_id: uuid.UUID
    razorpay_order_id: str
    razorpay_key_id: str
    #: True when the plan was granted at once with no payment
    #: (`PAYMENTS_ENABLED` off): the browser skips Checkout.
    settled: bool = False
    total_inr: int
    credits: int
    bonus_credits: int
    subtotal_inr: int
    setup_fee_inr: int
    gst_inr: int


class CreditPurchaseVerifyIn(BaseModel):
    """The handler payload Razorpay Checkout returns for an ORDERS payment.

    Signed as ``order_id|payment_id`` (see services/razorpay.verify_order_signature).
    """

    razorpay_order_id: str = Field(min_length=1, max_length=100)
    razorpay_payment_id: str = Field(min_length=1, max_length=100)
    razorpay_signature: str = Field(min_length=1, max_length=200)


class CreditPurchaseOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    pack_slug: str
    credits_purchased: int
    bonus_credits: int
    subtotal_inr: int
    setup_fee_inr: int
    gst_inr: int
    total_inr: int
    status: str
    invoice_number: str | None = None
    created_at: datetime
    paid_at: datetime | None = None


class ProviderBillingRowOut(BaseModel):
    """One customer's credit balance in the Provider Portal overview."""

    tenant_id: uuid.UUID
    customer_name: str
    balance_subunits: int
    balance_credits: Decimal
    in_deficit: bool


class StateOut(BaseModel):
    code: str
    name: str


class BillingDetailsOut(BaseModel):
    """What a GST invoice says about the company: the bill-to block."""

    legal_name: str
    address: str
    gstin: str
    state_code: str
    states: list[StateOut]


class BillingDetailsIn(BaseModel):
    legal_name: str = Field(min_length=1, max_length=255)
    address: str = Field(min_length=1, max_length=500)
    #: Optional: a company without a GSTIN is invoiced as unregistered.
    gstin: str = Field(default="", max_length=15)
    state_code: str = Field(min_length=2, max_length=2)

    @model_validator(mode="after")
    def _consistent(self) -> "BillingDetailsIn":
        self.legal_name = self.legal_name.strip()
        self.address = self.address.strip()
        self.gstin = self.gstin.strip().upper()
        if not self.legal_name or not self.address:
            raise ValueError("The legal name and address cannot be blank.")
        if self.state_code not in STATES:
            raise ValueError("Choose a state from the list.")
        if self.gstin:
            if not GSTIN_PATTERN.match(self.gstin):
                raise ValueError("The GSTIN is not in the 15 character GST format.")
            if self.gstin[:2] != self.state_code:
                raise ValueError("The state must match the first two digits of the GSTIN.")
        return self

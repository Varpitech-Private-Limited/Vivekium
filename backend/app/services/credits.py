"""The credit ledger (killer-spec Part 3).

Three rules hold this module together, and every function here exists to keep
one of them true:

1. **No floats, ever.** A V-HINT report that becomes ready uses 1, 2 or 4
   credits by the job's level, fixed on the job at publish (final build
   document, sections 2 and 11). Nothing else uses credits: not an upload, a
   match, an email, a start or a completion. The ledger stores credits in 60
   integer sub-units; the only division formats a balance for DISPLAY, with
   Decimal.

2. **The balance is the ledger.** `SUM(subunits_delta)`, never a mutable
   counter. A customer disputing their usage gets a statement, not a number.

3. **Every write is idempotent.** A platform redelivers, Razorpay redelivers, a
   recruiter double-clicks. Each entry carries a UNIQUE `idempotency_key`, so
   the second attempt is a no-op instead of a second charge.
"""
from __future__ import annotations

import logging
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Any

from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.billing import (
    CREDIT_VALIDITY_MONTHS,
    EVENT_EXPIRY,
    EVENT_GRANT,
    EVENT_REPORT_READY,
    JOB_LEVEL_CREDITS,
    REPORT_PAYMENT_EVENTS,
    SUBUNITS_PER_CREDIT,
    CreditLedgerEntry,
    credits_for_level,
)
from app.services import credit_lots

log = logging.getLogger(__name__)

#: How far ahead the billing page and the usage summary call a lot "expiring
#: soon". Thirty days because a customer who needs to use or replace credits
#: has to be told while there is still a hiring cycle left to use them in; a
#: seven-day notice on a three-month window is an invoice, not a warning.
EXPIRING_SOON_DAYS = 30

__all__ = [
    "SUBUNITS_PER_CREDIT",
    "CREDIT_VALIDITY_MONTHS",
    "EVENT_EXPIRY",
    "JOB_LEVEL_CREDITS",
    "write_entry",
    "EVENT_GRANT",
    "BalanceSummary",
    "balance_subunits",
    "charge_report",
    "credits_for_level",
    "credits_from_subunits",
    "debit",
    "fix_job_credit_cost",
    "grant",
    "has_positive_balance",
    "is_billing_exempt",
    "job_level",
    "report_cost_subunits",
    "available_subunits",
    "release_reservation",
    "reserve_report",
    "reserved_subunits",
    "summarize",
]


def credits_from_subunits(subunits: int) -> Decimal:
    """Sub-units to display credits, rounded to 2 decimals (spec §3.4) and
    whole when they are whole, since every sentence says "20 credits".

    Decimal, not float: 20 sub-units is exactly 0.33 credits here, and a
    statement that adds up is the whole point of the ledger.
    """
    return display_amount(Decimal(subunits) / Decimal(SUBUNITS_PER_CREDIT))


def display_amount(amount: Decimal) -> Decimal:
    value = amount.quantize(Decimal("0.01"))
    return value.quantize(Decimal(1)) if value == value.to_integral_value() else value


@dataclass(frozen=True)
class BalanceSummary:
    """What the Company Workspace billing page renders."""

    balance_subunits: int
    granted_subunits: int
    consumed_subunits: int
    #: event_type -> sub-units consumed, this billing month.
    month_by_event: dict[str, int]
    #: Sub-units carried in from before this month's first grant.
    #:
    #: NAME KEPT DELIBERATELY. This field predates the three-month expiry by
    #: two months, is serialised as `rollover_subunits`/`rollover_credits`,
    #: is typed in `frontend/lib/types.ts` and is rendered on the billing page
    #: as "Carried over from last month". It has NOTHING to do with the
    #: three-month validity window, and re-pointing a shipped field at a new
    #: meaning would silently change a number a customer is already reading.
    #: The expiry story is told by the separate `lots` / `non_expiring_*` /
    #: `expiring_soon_*` fields below.
    rollover_subunits: int
    in_deficit: bool
    #: Sub-units removed by lots reaching their expiry, ever. Its own line
    #: rather than part of `consumed_subunits`, because the billing page labels
    #: that figure "Used to date" and folding expiry into it would bill the
    #: customer in the UI for assessments nobody ran.
    expired_subunits: int = 0
    #: The part of the balance that never expires: the credits granted before
    #: change request 25, which keep the promise printed on their invoices.
    non_expiring_subunits: int = 0
    #: The part of the balance sitting in lots that expire within
    #: `EXPIRING_SOON_DAYS`, and the earliest of those expiry dates.
    expiring_soon_subunits: int = 0
    next_expiry_at: datetime | None = None
    #: Every live lot, oldest first, for the expiry table on the billing page.
    lots: tuple[credit_lots.LotView, ...] = ()
    #: A permanent demonstration company. The billing page still renders every
    #: figure above -- usage is real and the statement adds up -- but the
    #: BALANCE is presented as unlimited rather than as the ledger sum, which
    #: for a demo tenant that has run assessments is a negative number on a page
    #: that is supposed to read as fully paid.
    unlimited: bool = False

    @property
    def balance_credits(self) -> Decimal:
        return credits_from_subunits(self.balance_subunits)

    @property
    def exhausted(self) -> bool:
        """The pool reads zero or worse: new work is blocked (spec §11).

        Distinct from `in_deficit`, and the difference is the threshold. A
        completed assessment is charged even into the negative, so `in_deficit`
        is about work already performed; this is about work about to be started,
        and at exactly zero there is nothing left to start it with.
        """
        return not self.unlimited and self.balance_subunits <= 0

    @property
    def warning_level(self) -> int:
        """The Master Directive Part 5 §4 alert tier: 0 none, 1 LOW (balance
        at or below 20 credits), 2 CRITICAL (at or below 10).

        ABSOLUTE thresholds, replacing the old granted-fraction rule: §4.1
        names 20 and 10 as fixed system values that are not configurable and
        must not be adjusted without a product decision.

        Zero for a customer who was never granted anything: a brand-new
        account with an empty ledger is not "running low", it has not started,
        and an urgent top-up warning on first sign-in is noise that teaches
        people to dismiss the one that matters.
        """
        if self.unlimited or self.granted_subunits <= 0:
            return 0
        if self.balance_subunits <= WARNING_2_CREDITS * SUBUNITS_PER_CREDIT:
            return 2
        if self.balance_subunits <= WARNING_1_CREDITS * SUBUNITS_PER_CREDIT:
            return 1
        return 0

    @property
    def low_balance(self) -> bool:
        """True at either warning tier but not yet exhausted. Kept under its
        established name for every existing consumer; the threshold behind it
        is now the directive's absolute 20-credit line."""
        return not self.exhausted and self.warning_level >= 1

    @property
    def balance_fraction(self) -> float:
        """How much of the granted pool is left, 0.0 to 1.0.

        For the progress meter beside the warning. Never a figure shown to a
        CANDIDATE; the no-numbers rule is about rated output reaching a client,
        and a customer reading their own credit balance is the one place in the
        product where a number is the whole point.
        """
        if self.granted_subunits <= 0:
            return 0.0
        return max(0.0, min(1.0, self.balance_subunits / self.granted_subunits))


async def balance_subunits(session: AsyncSession, tenant_id: uuid.UUID) -> int:
    """Current balance. Always the SUM — there is no cached column to trust."""
    total = (
        await session.execute(
            select(func.coalesce(func.sum(CreditLedgerEntry.subunits_delta), 0)).where(
                CreditLedgerEntry.tenant_id == tenant_id
            )
        )
    ).scalar_one()
    return int(total or 0)


async def write_entry(
    session: AsyncSession,
    *,
    tenant_id: uuid.UUID,
    event_type: str,
    subunits_delta: int,
    idempotency_key: str,
    job_candidate_link_id: uuid.UUID | None = None,
    metadata: dict[str, Any] | None = None,
) -> CreditLedgerEntry | None:
    """Append one entry, or return None if this exact event was already written.

    Public rather than private because `credit_lots.expire_due` writes the
    `expiry` debit through it. That is deliberate and is the point of the whole
    design: expiry is a LEDGER EVENT like any other, written the same way, with
    the same idempotency guard, so the balance never needs a second definition
    that knows about lots.

    The dedupe is the UNIQUE constraint, not a prior SELECT: two workers racing
    the same event would both see "not present" and both insert. A SAVEPOINT
    keeps the caller's transaction usable when the constraint fires — without
    it the whole surrounding unit of work (a completed assessment, a webhook)
    would be poisoned by an error that means "already done".
    """
    entry = CreditLedgerEntry(
        tenant_id=tenant_id,
        event_type=event_type,
        subunits_delta=subunits_delta,
        job_candidate_link_id=job_candidate_link_id,
        idempotency_key=idempotency_key,
        metadata_json=metadata,
    )
    try:
        async with session.begin_nested():
            session.add(entry)
            await session.flush()
    except IntegrityError:
        return None
    return entry


async def grant(
    session: AsyncSession,
    *,
    tenant_id: uuid.UUID,
    subunits: int,
    idempotency_key: str,
    metadata: dict[str, Any] | None = None,
    validity_days: int | None = None,
    validity_months: int | None = None,
) -> bool:
    """Add granted credits. False when already granted.

    `validity_months` is the Trial's one calendar month; None is the
    three-month rule. `validity_days` only for a purchase sold in days.

    SUPERSEDES the original "nothing ever expires" rule, NARROWLY. Every grant
    written from here opens a `credit_lots` row carrying a three-month expiry,
    per the owner's change-request-25 ruling. The ruling is "new grants only",
    and the enforcement of that half is NOT here: it is migration 0111, which
    backfilled every grant that already existed as a lot with a NULL expiry.
    Credits sold under the old promise keep it, because that promise is printed
    on tax invoices already issued.

    The lot is opened in the SAME transaction as the ledger entry, and only for
    the call that actually wrote one. A redelivered webhook gets `entry is
    None` from the idempotency guard and returns before reaching the lot, so a
    replayed grant cannot mint a second batch of expiring credits.
    """
    if subunits <= 0:
        raise ValueError("A grant must be positive")
    # Charges the ledger already took that no lot paid for (`consume` is never
    # refused). Read BEFORE the grant lands: the new lot must not hold credits
    # the ledger has spent, or its expiry would debit the customer twice.
    uncovered = max(
        0,
        await _live_lot_total(session, tenant_id)
        - await balance_subunits(session, tenant_id),
    )
    entry = await write_entry(
        session,
        tenant_id=tenant_id,
        event_type=EVENT_GRANT,
        subunits_delta=subunits,
        idempotency_key=idempotency_key,
        metadata=metadata,
    )
    if entry is None:
        return False
    await credit_lots.open_lot(
        session,
        tenant_id=tenant_id,
        ledger_entry_id=entry.id,
        subunits=subunits,
        validity_days=validity_days,
        validity_months=validity_months,
    )
    if uncovered:
        # The draw is booked against the grant's own entry: the debits it settles
        # were written, and logged as `charge_exceeded_lots`, long before.
        await credit_lots.draw_fifo(
            session,
            tenant_id=tenant_id,
            ledger_entry_id=entry.id,
            subunits=min(uncovered, subunits),
        )
    # Master Directive Part 5 Rule 5: every purchase resets BOTH warning
    # flags, so Warning 1 fires again when the new combined balance drops back
    # to 20 and Warning 2 again at 10.
    await session.execute(
        text(
            "UPDATE tenants SET credit_warning_1_sent = FALSE, "
            "credit_warning_2_sent = FALSE WHERE id = :tid"
        ),
        {"tid": str(tenant_id)},
    )
    # Credits added: every report waiting for credits is prepared now, after
    # the commit (final build document, section 11). The hourly sweep repairs
    # a lost invoke.
    from app.workers.dispatch import dispatch_after_commit

    dispatch_after_commit(
        session, "pickready.release_held_assessments", args=[str(tenant_id)]
    )
    return True


async def _live_lot_total(session: AsyncSession, tenant_id: uuid.UUID) -> int:
    """Sub-units still held by lots that have not expired."""
    return int(
        (
            await session.execute(
                text(
                    "SELECT COALESCE(SUM(remaining_subunits), 0) FROM credit_lots "
                    "WHERE tenant_id = :tid AND (expires_at IS NULL OR expires_at > now())"
                ),
                {"tid": str(tenant_id)},
            )
        ).scalar_one()
    )


async def job_level(session: AsyncSession, job_id: uuid.UUID) -> str | None:
    """The job's level in today's names, or None before one is chosen."""
    from app.models.vhint import JobVHintSettings

    settings = (
        await session.execute(
            select(JobVHintSettings).where(JobVHintSettings.job_id == job_id)
        )
    ).scalars().first()
    return settings.job_grade if settings is not None else None


async def fix_job_credit_cost(session: AsyncSession, job: Any) -> int:
    """Fix the credits one report of this job uses, from its level, at publish.

    The level and its credits are fixed when the job is published (final
    build document, section 2), so a report is priced by what the job was
    published as, never by a later edit. A job published with no level is
    priced as one credit, the lowest level, and the gap is logged.
    """
    level = await job_level(session, job.id)
    if level is None:
        log.warning("credits.job_level_missing_at_publish job=%s", job.id)
        cost = min(JOB_LEVEL_CREDITS.values())
    else:
        cost = credits_for_level(level)
    job.credit_cost_per_report = Decimal(cost)
    return cost


def report_cost_subunits(job: Any) -> int:
    """Sub-units one ready report of this job uses (fixed at publish)."""
    return int(Decimal(job.credit_cost_per_report)) * SUBUNITS_PER_CREDIT


async def _paid_for_link(session: AsyncSession, link_id: uuid.UUID) -> tuple[int, int]:
    """(net sub-units paid for this application's report, refunds so far).
    Net below zero means its report is paid for, under either the historical
    completion charge or the ready-report charge."""
    row = (
        await session.execute(
            select(
                func.coalesce(func.sum(CreditLedgerEntry.subunits_delta), 0),
                func.count().filter(CreditLedgerEntry.subunits_delta > 0),
            ).where(
                CreditLedgerEntry.job_candidate_link_id == link_id,
                CreditLedgerEntry.event_type.in_(REPORT_PAYMENT_EVENTS),
            )
        )
    ).one()
    return int(row[0] or 0), int(row[1] or 0)


async def _sent_by(session: AsyncSession, link_id: uuid.UUID) -> str | None:
    """The person who sent this application its assessment, for the record."""
    found = (
        await session.execute(
            text(
                "SELECT invited_by FROM assessment_conversations "
                "WHERE job_candidate_link_id = :l AND invited_by IS NOT NULL "
                "ORDER BY created_at DESC LIMIT 1"
            ),
            {"l": str(link_id)},
        )
    ).scalar()
    return str(found) if found else None


async def charge_report(
    session: AsyncSession,
    *,
    tenant_id: uuid.UUID,
    link_id: uuid.UUID,
    job: Any,
) -> bool:
    """Use the job's credits for one V-HINT report that is now ready.

    Called in the transaction that writes the report, so the charge and the
    report commit together: a report that fails is never charged. Once per
    application: a report rewritten for new settings, or one already paid for
    at completion before this rule, is not charged again. Never refused: the
    report is already written, and the balance may go below zero, which the
    next hold prevents. The row records the job, its level, the credits and
    who sent the assessment (final build document, section 15).
    """
    net, refunds = await _paid_for_link(session, link_id)
    if net < 0:
        return False
    cost = report_cost_subunits(job)
    charged = await debit(
        session,
        tenant_id=tenant_id,
        subunits=cost,
        idempotency_key=f"report-ready:{link_id}" + (f":{refunds}" if refunds else ""),
        job_candidate_link_id=link_id,
        metadata={
            "job_id": str(job.id),
            "job_level": await job_level(session, job.id),
            "credits": cost // SUBUNITS_PER_CREDIT,
            "sent_by": await _sent_by(session, link_id),
        },
    )
    if charged:
        await session.execute(
            text(
                "UPDATE report_credit_waits SET released_at = now() "
                "WHERE job_candidate_link_id = :l AND released_at IS NULL"
            ),
            {"l": str(link_id)},
        )
        # The reservation becomes the charge, in the report's own transaction.
        # A reservation released by an earlier failure is settled too: its
        # release ends with the charge, never beside it.
        await session.execute(
            text(
                "UPDATE report_credit_reservations SET settled_at = now(), released_at = NULL "
                "WHERE job_candidate_link_id = :l AND settled_at IS NULL"
            ),
            {"l": str(link_id)},
        )
    return charged


async def debit(
    session: AsyncSession,
    *,
    tenant_id: uuid.UUID,
    subunits: int,
    idempotency_key: str,
    job_candidate_link_id: uuid.UUID | None = None,
    metadata: dict[str, Any] | None = None,
) -> bool:
    """Write one ready-report debit and draw it from the lots that end first.
    False when this key was already written. Never refused: a shortfall in
    the lots is the balance going below zero, recorded in the log. Expiry is
    materialised first, so the warning tiers read a spendable balance."""
    if subunits <= 0:
        raise ValueError("A debit must be positive")
    await credit_lots.expire_due(session, tenant_id)
    entry = await write_entry(
        session,
        tenant_id=tenant_id,
        event_type=EVENT_REPORT_READY,
        subunits_delta=-subunits,
        idempotency_key=idempotency_key,
        job_candidate_link_id=job_candidate_link_id,
        metadata=metadata,
    )
    if entry is None:
        return False
    drawn = await credit_lots.draw_fifo(
        session, tenant_id=tenant_id, ledger_entry_id=entry.id, subunits=subunits
    )
    if drawn < subunits:
        log.info(
            "credits.charge_exceeded_lots tenant=%s cost=%s drawn=%s",
            tenant_id, subunits, drawn,
        )
    await _sync_warning_flags(session, tenant_id)
    return True


#: A reservation whose report neither became ready nor failed within this long
#: is abandoned: it no longer holds credits (the V-HINT sweep's own window).
RESERVATION_ABANDONED_AFTER = timedelta(days=7)

#: Reservations that still hold credits: neither settled by a ready report nor
#: released by a failure, and younger than the abandonment bound.
_ACTIVE_RESERVATION = (
    "settled_at IS NULL AND released_at IS NULL AND created_at > now() - make_interval(days => :abandon)"
)


async def reserved_subunits(session: AsyncSession, tenant_id: uuid.UUID) -> int:
    """Sub-units held by reports being prepared and not yet ready."""
    return int(
        (
            await session.execute(
                text(
                    "SELECT COALESCE(SUM(credits), 0) FROM report_credit_reservations "
                    f"WHERE tenant_id = :t AND {_ACTIVE_RESERVATION}"
                ),
                {"t": str(tenant_id), "abandon": RESERVATION_ABANDONED_AFTER.days},
            )
        ).scalar_one()
    ) * SUBUNITS_PER_CREDIT


async def available_subunits(session: AsyncSession, tenant_id: uuid.UUID) -> int:
    """The balance a company can still spend: the ledger less what reports
    being prepared already hold. What the corner and the job hint show."""
    return await balance_subunits(session, tenant_id) - await reserved_subunits(session, tenant_id)


async def reserve_report(
    session: AsyncSession,
    *,
    tenant_id: uuid.UUID,
    link_id: uuid.UUID,
    job: Any,
) -> bool:
    """Reserve one report's credits before its grading starts. True when the
    work may proceed; False when the report must wait for credits.

    Atomic per company: an advisory lock on the tenant, held to the caller's
    commit, so two candidates finishing at once with credits for one cannot
    both pass; the second reads the first one's reservation. The reservation
    is settled by `charge_report` in the transaction that writes the report,
    and released by `release_reservation` when the report fails, so a failed
    or abandoned report uses nothing. The candidate is never stopped; a
    report that cannot be reserved waits (dated, once per application) and a
    grant orders it again (final build document, section 11).
    """
    from app.services import locks

    if await is_billing_exempt(session, tenant_id):
        return True
    net, _refunds = await _paid_for_link(session, link_id)
    if net < 0:
        return True
    await locks.advisory_xact_lock(session, locks.CREDIT_GATE, tenant_id)
    held = (
        await session.execute(
            text(
                "SELECT 1 FROM report_credit_reservations "
                f"WHERE job_candidate_link_id = :l AND {_ACTIVE_RESERVATION}"
            ),
            {"l": str(link_id), "abandon": RESERVATION_ABANDONED_AFTER.days},
        )
    ).first()
    if held is not None:
        return True
    await credit_lots.expire_due(session, tenant_id)
    cost = report_cost_subunits(job)
    level = await job_level(session, job.id)
    if await available_subunits(session, tenant_id) >= cost:
        # A reservation released or abandoned earlier is renewed in place.
        await session.execute(
            text(
                "INSERT INTO report_credit_reservations "
                "(id, tenant_id, job_candidate_link_id, job_id, credits) "
                "VALUES (gen_random_uuid(), :t, :l, :j, :c) "
                "ON CONFLICT (job_candidate_link_id) DO UPDATE SET credits = :c, "
                "created_at = now(), released_at = NULL, settled_at = NULL"
            ),
            {"t": str(tenant_id), "l": str(link_id), "j": str(job.id), "c": cost // SUBUNITS_PER_CREDIT},
        )
        await session.execute(
            text(
                "UPDATE report_credit_waits SET released_at = now() "
                "WHERE job_candidate_link_id = :l AND released_at IS NULL"
            ),
            {"l": str(link_id)},
        )
        return True
    await session.execute(
        text(
            "INSERT INTO report_credit_waits "
            "(id, tenant_id, job_candidate_link_id, job_id, job_level, credits_needed) "
            "VALUES (gen_random_uuid(), :t, :l, :j, :lvl, :c) "
            "ON CONFLICT (job_candidate_link_id) DO UPDATE SET released_at = NULL "
            "WHERE report_credit_waits.released_at IS NOT NULL"
        ),
        {
            "t": str(tenant_id), "l": str(link_id), "j": str(job.id),
            "lvl": level, "c": cost // SUBUNITS_PER_CREDIT,
        },
    )
    log.info("credits.report_waiting tenant=%s link=%s", tenant_id, link_id)
    return False


async def release_reservation(session: AsyncSession, link_id: uuid.UUID) -> bool:
    """Free the credits a report held when the report failed. True when a
    reservation was released; a settled one is never touched."""
    released = (
        await session.execute(
            text(
                "UPDATE report_credit_reservations SET released_at = now() "
                "WHERE job_candidate_link_id = :l AND settled_at IS NULL "
                "AND released_at IS NULL RETURNING id"
            ),
            {"l": str(link_id)},
        )
    ).first()
    if released is not None:
        log.info("credits.reservation_released link=%s", link_id)
    return released is not None


async def waiting_reports(session: AsyncSession, tenant_id: uuid.UUID) -> int:
    """Reports waiting for credits now."""
    return int(
        (
            await session.execute(
                text(
                    "SELECT count(*) FROM report_credit_waits "
                    "WHERE tenant_id = :t AND released_at IS NULL"
                ),
                {"t": str(tenant_id)},
            )
        ).scalar_one()
    )


async def is_billing_exempt(session: AsyncSession, tenant_id: uuid.UUID) -> bool:
    """A permanent demonstration company (`is_demo`) or an internal company
    (`billing_exemption = 'internal'`), exempt from every billing REFUSAL.
    The one answer: every gate asks this, none re-derives it.

    Read straight from `tenants`, which is a global table with no RLS policy, so
    this answers correctly from a tenant-scoped session and from a webhook's
    bypass scope alike.

    Exemption covers refusals and alarms ONLY. Usage is still written to the
    ledger, because the requirement is that the billing UI and the billing logic
    keep working for these tenants, and a billing page with no usage on it
    demonstrates nothing.
    """
    flag = (
        await session.execute(
            text(
                "SELECT is_demo OR billing_exemption = 'internal' "
                "FROM tenants WHERE id = :tid"
            ),
            {"tid": str(tenant_id)},
        )
    ).scalar()
    return bool(flag)


# ── Zero-balance gating ──────────────────────────────────────────────────────
# Creating a job is refused at a zero balance. Nothing that involves a
# candidate is: a candidate is never stopped for want of credits, and only the
# report waits (`reserve_report`).

# ── Two-tier warning alerts (Master Directive Part 5 §4) ─────────────────────
#: Warning 1, LOW BALANCE: fires when the balance falls to or below this many
#: credits. FIXED SYSTEM VALUE — not configurable by the client, not to be
#: adjusted without a product decision (§4.1).
WARNING_1_CREDITS = 20
#: Warning 2, CRITICAL BALANCE: persistent banner + email (+ SMS where
#: configured) at or below this many credits.
WARNING_2_CREDITS = 10


async def _sync_warning_flags(session: AsyncSession, tenant_id: uuid.UUID) -> None:
    """Stamp the warning-sent flags and queue the alert email on transition.

    Runs after every deduction. Each tier's email goes out exactly once per
    purchase cycle: the flag is checked and set in the same statement, so a
    burst of concurrent completions cannot double-send, and `grant` resets
    both flags (Rule 5) so the system starts fresh after each top-up.

    The email is a task dispatched after the commit (the outbox row commits or
    rolls back with the deduction), so an outage never turns a credit deduction
    into an error and a rolled-back deduction never sends.
    """
    from app.workers.dispatch import dispatch_after_commit

    if await is_billing_exempt(session, tenant_id):
        return
    balance = await balance_subunits(session, tenant_id)
    for level, threshold_credits, flag_column in (
        (2, WARNING_2_CREDITS, "credit_warning_2_sent"),
        (1, WARNING_1_CREDITS, "credit_warning_1_sent"),
    ):
        if balance > threshold_credits * SUBUNITS_PER_CREDIT:
            continue
        transitioned = (
            await session.execute(
                text(
                    f"UPDATE tenants SET {flag_column} = TRUE "
                    f"WHERE id = :tid AND {flag_column} = FALSE RETURNING id"
                ),
                {"tid": str(tenant_id)},
            )
        ).first()
        if transitioned is None:
            continue
        # After the commit, through the outbox: a rolled-back deduction sends
        # nothing, and a lost send is re-driven by the sweep.
        dispatch_after_commit(
            session,
            "pickready.send_credit_warning_email",
            args=[str(tenant_id), level],
        )
        break  # the deeper tier subsumes the shallower one for this event


async def has_positive_balance(session: AsyncSession, tenant_id: uuid.UUID) -> bool:
    """May this customer START new work? (spec §11)

    Strictly greater than zero, and that is deliberate: at exactly zero there is
    nothing left to spend, and letting one more assessment start would be a
    credit spent from an empty pool.

    A demonstration tenant is always true, checked FIRST: a demo company that
    has run assessments has a negative ledger like any other, and asking the
    balance first would gate the one set of accounts that must never be gated.
    """
    if await is_billing_exempt(session, tenant_id):
        return True
    await credit_lots.expire_due(session, tenant_id)
    return await balance_subunits(session, tenant_id) > 0


async def summarize(session: AsyncSession, tenant_id: uuid.UUID) -> BalanceSummary:
    """Balance, this month's usage by event type, the rollover, and the lots.

    Expires anything due BEFORE reading, so the balance on the billing page is
    exact at the moment it is rendered rather than exact only as often as the
    sweep runs. The write is idempotent and is a no-op indexed scan in the
    normal case; the sweep exists for tenants nobody is looking at.
    """
    await credit_lots.expire_due(session, tenant_id)
    rows = (
        await session.execute(
            select(
                CreditLedgerEntry.event_type,
                func.sum(CreditLedgerEntry.subunits_delta),
            )
            .where(CreditLedgerEntry.tenant_id == tenant_id)
            .group_by(CreditLedgerEntry.event_type)
        )
    ).all()
    granted = sum(int(total) for event, total in rows if event == EVENT_GRANT)
    expired = -sum(int(total) for event, total in rows if event == EVENT_EXPIRY)
    consumed = -sum(
        int(total)
        for event, total in rows
        if event not in (EVENT_GRANT, EVENT_EXPIRY)
    )

    # "This month" is the calendar month, matching the monthly billing cycle.
    month_rows = (
        await session.execute(
            select(
                CreditLedgerEntry.event_type,
                func.sum(CreditLedgerEntry.subunits_delta),
            )
            .where(
                CreditLedgerEntry.tenant_id == tenant_id,
                CreditLedgerEntry.event_type != EVENT_GRANT,
                CreditLedgerEntry.created_at
                >= func.date_trunc("month", func.now()),
            )
            .group_by(CreditLedgerEntry.event_type)
        )
    ).all()
    month_by_event = {event: -int(total) for event, total in month_rows}

    # Rollover: everything that happened before this month's first day. That is
    # exactly the balance the customer carried in, which is the number the
    # "nothing expires" promise is about.
    rollover = int(
        (
            await session.execute(
                select(
                    func.coalesce(func.sum(CreditLedgerEntry.subunits_delta), 0)
                ).where(
                    CreditLedgerEntry.tenant_id == tenant_id,
                    CreditLedgerEntry.created_at
                    < func.date_trunc("month", func.now()),
                )
            )
        ).scalar_one()
        or 0
    )

    balance = granted - consumed - expired
    demo = await is_billing_exempt(session, tenant_id)
    in_deficit = balance < 0 and not demo

    lots = await credit_lots.live_lots(session, tenant_id)
    non_expiring = sum(lot.remaining_subunits for lot in lots if lot.expires_at is None)
    horizon = datetime.now(timezone.utc) + timedelta(days=EXPIRING_SOON_DAYS)
    expiring_soon = sum(
        lot.remaining_subunits
        for lot in lots
        if lot.expires_at is not None and lot.expires_at <= horizon
    )
    dated = [lot.expires_at for lot in lots if lot.expires_at is not None]
    return BalanceSummary(
        balance_subunits=balance,
        granted_subunits=granted,
        consumed_subunits=consumed,
        month_by_event=month_by_event,
        rollover_subunits=rollover,
        in_deficit=in_deficit,
        unlimited=demo,
        expired_subunits=expired,
        non_expiring_subunits=non_expiring,
        expiring_soon_subunits=expiring_soon,
        next_expiry_at=min(dated) if dated else None,
        lots=tuple(lots),
    )

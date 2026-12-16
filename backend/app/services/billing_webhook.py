"""Apply one signature-verified Razorpay event (rebuild task 3.10).

The receiver function (`workers/entrypoints/webhooks`) checks the signature and
queues; the worker task `pickready.razorpay_event` opens a bypass session and
calls `apply_event`. The tenant is unknown until the order or subscription row
is found, so the bypass scope is the only one that can resolve it; every query
below filters by the gateway's own id.

`EventNotReady` is raised where the old route answered 503: the event cannot be
settled yet (a subscription charge arriving before its subscription is
recorded, or a charge not captured). The task fails, the transaction rolls
back WITH its dedupe row, and SQS offers the message again.
"""
from __future__ import annotations

import logging
import uuid

from sqlalchemy import select, text
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.billing import (
    PURCHASE_CREATED,
    PURCHASE_FAILED,
    CreditPurchase,
    WebhookEvent,
)
from app.models.tenant import Tenant
from app.services import credit_packs, monthly_plans, razorpay

log = logging.getLogger(__name__)

#: The Orders events a credit purchase needs, and nothing else. Every other
#: event Razorpay may deliver is recorded (dedupe row) and answered "ignored".
_HANDLED_EVENTS = {
    "payment.captured",
    "order.paid",
    "payment.failed",
    "subscription.charged",
    "subscription.cancelled",
    "subscription.halted",
}


class EventNotReady(RuntimeError):
    """The event cannot be settled yet; the message is offered again."""


async def _mark_processed(session: AsyncSession, event_id: str) -> None:
    await session.execute(
        text(
            "UPDATE webhook_events SET processed_at = now() "
            "WHERE provider = 'razorpay' AND event_id = :eid"
        ),
        {"eid": event_id},
    )


async def apply_event(session: AsyncSession, *, event_id: str, body: dict) -> str:
    """Record and act on one event. Returns ok, duplicate, ignored or unmatched."""
    event_type = str(body.get("event") or "")

    # Dedupe FIRST. Razorpay delivers at least once, and a replayed event must
    # do nothing the first delivery has not already done.
    #
    # ON CONFLICT ON THE ONE CONSTRAINT, NEVER A CAUGHT EXCEPTION. A caught
    # failure here once told Razorpay the event was handled while a paid
    # purchase was settled by nothing. Stating the no-op in SQL means the
    # database absorbs the duplicate and nothing else; every other failure
    # propagates and the message is retried.
    inserted = (
        await session.execute(
            pg_insert(WebhookEvent)
            .values(
                id=uuid.uuid4(),
                provider="razorpay",
                event_id=event_id,
                event_type=event_type,
                payload_json=body,
            )
            .on_conflict_do_nothing(constraint="uq_webhook_events_provider_id")
            .returning(WebhookEvent.id)
        )
    ).scalar_one_or_none()
    if inserted is None:
        return "duplicate"

    if event_type not in _HANDLED_EVENTS:
        return "ignored"

    payload = body.get("payload") or {}
    payment_entity = ((payload.get("payment") or {}).get("entity")) or {}
    order_entity = ((payload.get("order") or {}).get("entity")) or {}
    subscription_entity = ((payload.get("subscription") or {}).get("entity")) or {}

    if event_type.startswith("subscription."):
        subscription_id = subscription_entity.get("id")
        tenant = (
            await session.execute(
                select(Tenant).where(Tenant.razorpay_subscription_id == subscription_id)
            )
        ).scalars().first() if subscription_id else None
        if tenant is None:
            log.warning("billing.subscription_unmatched id=%s", subscription_id or "")
            if event_type == "subscription.charged":
                raise EventNotReady("Subscription is not recorded yet")
            return "unmatched"
        if event_type == "subscription.charged":
            if (payment_entity.get("status") != "captured"
                    or payment_entity.get("currency") != "INR"
                    or not payment_entity.get("id")
                    or int(payment_entity.get("amount") or 0) % razorpay.PAISE_PER_RUPEE):
                raise EventNotReady("Charge is not captured")
            try:
                await monthly_plans.settle_charge(
                    session, tenant=tenant, subscription_id=subscription_id,
                    payment_id=payment_entity["id"],
                    amount_inr=int(payment_entity["amount"]) // razorpay.PAISE_PER_RUPEE,
                    current_end=subscription_entity.get("current_end"),
                    gateway_plan_id=subscription_entity.get("plan_id"),
                )
            except ValueError as exc:
                # A charge that cannot be matched to a plan never settles on a
                # retry either; a signed event must not loop to the DLQ
                # (SEC-A05). Recorded as unmatched, with the reason, to chase.
                log.error(
                    "billing.charge_unmatched event=%s payment=%s reason=%s",
                    event_type, payment_entity["id"], exc,
                )
                await _mark_processed(session, event_id)
                return "unmatched"
        elif event_type == "subscription.cancelled":
            tenant.subscription_status = "cancelled"
        elif event_type == "subscription.halted":
            tenant.subscription_status = "halted"
        await _mark_processed(session, event_id)
        return "ok"

    # ── Credit-pack purchases first (Master Directive Part 5 §3.3 step 5) ────
    # A payment.captured / order.paid / payment.failed whose order id matches
    # a credit_purchases row belongs to the pack flow, whatever else the event
    # carries. Resolved by order id, not by tenant: the WebhookEvent dedupe
    # above plus settle_purchase's own status-flip idempotency give the §9
    # duplicate-webhook guarantee twice over.
    order_id = payment_entity.get("order_id") or order_entity.get("id")
    if order_id:
        purchase = (
            await session.execute(
                select(CreditPurchase).where(CreditPurchase.razorpay_order_id == order_id)
            )
        ).scalars().first()
        if purchase is not None:
            if event_type in {"payment.captured", "order.paid"}:
                await credit_packs.settle_purchase(session, purchase, payment_entity.get("id"))
            elif event_type == "payment.failed":
                # §9: no credits, no invoice. Marked failed only while still
                # `created`: a purchase the settle path already won stays
                # paid, and a captured retry on the same order still settles it (SEC-A03).
                await session.execute(
                    text(
                        "UPDATE credit_purchases SET status = :failed "
                        "WHERE id = :id AND status = :created"
                    ),
                    {"failed": PURCHASE_FAILED, "created": PURCHASE_CREATED, "id": str(purchase.id)},
                )
            await _mark_processed(session, event_id)
            return "ok"
    # A payment event naming no credit purchase of ours: an order created
    # outside this product, or one whose purchase row was never written.
    # Recorded (the dedupe row above), because a retry would find the same
    # nothing; logged with identifiers only so it can be chased.
    log.warning("billing.webhook_unmatched event=%s order=%s", event_type, order_id or "")
    return "unmatched"

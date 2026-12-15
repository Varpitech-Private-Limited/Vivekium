"""The two tasks the webhook receiver queues (rebuild task 3.10).

`workers/entrypoints/webhooks` checks the sender and queues one of these; the
worker runs it. The receiver imports this module so `registry.resolve` finds
both names without importing every task's dependencies; `workers/tasks.py`
imports it too, which is the registration for the worker.

Both open the bypass session: the tenant is unknown until the row the event
names is found (an order, a subscription, a thread token), so no tenant
session can be opened first. A failure raises, the transaction rolls back with
its dedupe row, and the message is offered again.
"""
from __future__ import annotations

from app.workers.registry import Queue, task

RAZORPAY_EVENT = "pickready.razorpay_event"
INBOUND_EMAIL = "pickready.inbound_reply"
MAILBOX_PUSH = "pickready.mailbox_push"


@task(
    name=RAZORPAY_EVENT,
    queue=Queue.WAITING_PERSON,
    rls="bypass",
    rls_reason=(
        "a payment event names an order or subscription, not a tenant; the "
        "tenant is found from that gateway id, which needs the bypass scope"
    ),
    summary="Record and settle one signature-verified Razorpay event.",
)
def razorpay_event(event_id: str, body: dict) -> dict:
    from app.services import billing_webhook
    from app.workers.runtime import _run, worker_session

    async def _task() -> dict:
        async with worker_session() as session:
            status = await billing_webhook.apply_event(session, event_id=event_id, body=body)
            await session.commit()
        return {"status": status}

    return _run(_task())


@task(
    name=INBOUND_EMAIL,
    queue=Queue.WAITING_PERSON,
    rls="bypass",
    rls_reason=(
        "an emailed reply names a thread token or a BGV reference, not a "
        "tenant; the token is the authorization and the row it finds names "
        "the tenant"
    ),
    summary="Route one relayed email reply into the thread or inquiry it answers.",
)
def inbound_email(reply: dict) -> dict:
    from app.schemas.verification import InboundEmailIn
    from app.services import inbound_mail
    from app.workers.runtime import _run, worker_session

    async def _task() -> dict:
        async with worker_session() as session:
            matched = await inbound_mail.route_reply(session, InboundEmailIn.model_validate(reply))
            await session.commit()
        return {"matched": matched}

    return _run(_task())


@task(
    name=MAILBOX_PUSH,
    queue=Queue.WAITING_PERSON,
    rls="bypass",
    rls_reason=(
        "a push notification names a mailbox address or a subscription id, "
        "not a tenant; the connection found from it names the tenant"
    ),
    summary="Turn one mailbox push notification into a sync of that mailbox.",
)
def mailbox_push(provider: str, key: str, client_state: str | None = None) -> dict:
    """The notification is never trusted for content: it only says WHICH
    mailbox to re-read. Gmail names the address; Graph names the subscription
    and carries the `clientState` secret we set, checked here."""
    from app.workers.dispatch import dispatch
    from app.workers.runtime import _run, worker_session

    async def _task() -> dict:
        import hmac

        from sqlalchemy import select

        from app.models.mailbox import MAILBOX_ACTIVE, MailboxConnection

        query = select(MailboxConnection).where(
            MailboxConnection.provider == provider,
            MailboxConnection.status == MAILBOX_ACTIVE,
        )
        if provider == "google":
            query = query.where(MailboxConnection.email == key.strip().lower())
        else:
            query = query.where(MailboxConnection.watch_external_id == key)
        async with worker_session() as session:
            connections = (await session.execute(query)).scalars().all()
        # An address can be live in two tenants after an account was re-created
        # (a new provider subject): sync every match, never fail on two.
        queued = 0
        for connection in connections:
            if provider == "microsoft" and not hmac.compare_digest(
                (client_state or "").encode(), (connection.watch_client_state or "").encode()
            ):
                continue
            dispatch("pickready.sync_mailbox", args=[str(connection.id)])
            queued += 1
        return {"status": "queued" if queued else "ignored", "count": queued}

    return _run(_task())

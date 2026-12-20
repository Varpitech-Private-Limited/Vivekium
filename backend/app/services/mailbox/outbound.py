"""Delivers one already-recorded `email_log` row through the tenant's mailbox.

Called by `pickready.send_lifecycle_email` after it has CLAIMED the row, for a
row that carries `mailbox_connection_id`. It does what the SES branch does and
no more: send exactly what was recorded, then settle the row, the thread
message that mirrors it, and the audit trail.

The connection is re-loaded here at send time, and must be this row's tenant's
and `active`. That is the security boundary (the queue-time choice is only a
hint), exactly as for a corporate sender: a mailbox disconnected or revoked
between queue and send fails the email honestly.
"""
from __future__ import annotations

import logging
from datetime import datetime, timezone

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.conversation import DELIVERY_FAILED, DELIVERY_SENT
from app.models.email_log import STATUS_FAILED, STATUS_QUEUED, STATUS_SENT, EmailLog
from app.models.mailbox import MAILBOX_ACTIVE, MAILBOX_NEEDS_REAUTH, MailboxConnection
from app.models.tenant import Tenant
from app.services import email_outbox
from app.services.audit import audit
from app.services.delivery_errors import TransientDeliveryError
from app.services.email_sender_resolution import SOURCE_COMPANY_MAILBOX
from app.services.email_render import text_to_html
from app.services.mailbox import crypto, service
from app.services.mailbox.base import (
    AuthRevoked,
    OutboundMessage,
    PermanentError,
    RateLimited,
    TransientError,
)
from app.services.mailbox.registry import ProviderNotConfigured

logger = logging.getLogger(__name__)

#: `email_log.transport` per provider.
TRANSPORT_BY_PROVIDER = {"google": "gmail", "microsoft": "graph"}


async def _fail(session: AsyncSession, row: EmailLog, error: str, **audit_meta) -> dict:
    row.status = STATUS_FAILED
    row.error = error
    row.failed_at = datetime.now(timezone.utc)
    await email_outbox.settle_thread_message(session, row.id, state=DELIVERY_FAILED, detail=error)
    await audit(
        session,
        tenant_id=row.tenant_id,
        actor_user_id=None,
        action="lifecycle_email_failed",
        target_type="email_log",
        target_id=row.id,
        metadata={"email_type": row.email_type, "error": error, **audit_meta},
    )
    await session.commit()
    return {"status": "failed", "error": error}


async def deliver(session: AsyncSession, row: EmailLog) -> dict:
    connection = await session.get(MailboxConnection, row.mailbox_connection_id)
    if connection is None or connection.tenant_id != row.tenant_id:
        return await _fail(session, row, "mailbox_missing")
    if connection.status == MAILBOX_NEEDS_REAUTH:
        return await _fail(session, row, service.REAUTH_ERROR)
    if connection.status != MAILBOX_ACTIVE:
        return await _fail(session, row, "mailbox_disconnected")

    tenant = await session.get(Tenant, row.tenant_id)
    message = OutboundMessage(
        to=(row.recipient_email,),
        subject=row.subject,
        html=text_to_html(row.body, tenant.name if tenant else None),
        text=row.body,
        reference=str(row.id),
        from_name=tenant.name if tenant else None,
    )
    try:
        sent = await service.send(session, connection, message)
    except AuthRevoked:
        # `service.send` already moved the connection to needs_reauth.
        return await _fail(session, row, service.REAUTH_ERROR, provider=connection.provider)
    except (crypto.TokenSealError, ProviderNotConfigured) as err:
        logger.error("mailbox.send_unconfigured error=%s", type(err).__name__)
        return await _fail(session, row, "mailbox_unconfigured", provider=connection.provider)
    except PermanentError as err:
        return await _fail(session, row, err.code, provider=connection.provider)
    except (RateLimited, TransientError) as err:
        # Put the claim back so the retry can take it; the runtime owns backoff.
        row.status = STATUS_QUEUED
        row.claimed_at = None
        await session.commit()
        raise TransientDeliveryError(
            connection.provider, None, err.code, "mailbox send deferred"
        ) from err

    row.status = STATUS_SENT
    row.sent_at = datetime.now(timezone.utc)
    row.error = None
    row.transport = TRANSPORT_BY_PROVIDER[connection.provider]
    row.from_email = connection.email
    row.from_source = SOURCE_COMPANY_MAILBOX
    row.provider_message_id = sent.provider_message_id
    row.provider_thread_id = sent.provider_thread_id
    await email_outbox.settle_thread_message(session, row.id, state=DELIVERY_SENT, detail=None)
    await audit(
        session,
        tenant_id=row.tenant_id,
        actor_user_id=None,
        action="lifecycle_email_sent",
        target_type="email_log",
        target_id=row.id,
        # No recipient, subject or body: the email_log row is that record.
        metadata={
            "email_type": row.email_type,
            "transport": row.transport,
            "mailbox_connection_id": str(connection.id),
        },
    )
    await session.commit()
    return {"status": "sent"}

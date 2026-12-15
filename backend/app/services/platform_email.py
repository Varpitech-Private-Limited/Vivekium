"""The one door for platform email, and the providers behind it.

Register I-60: Google Workspace SMTP relay (`google_smtp`) is the primary.
Amazon SES (`ses`) is the failover (`EMAIL_FAILOVER_PROVIDER`), used for a
message only when the primary DEFINITELY did not accept it. A message is never
sent through both: an error that leaves it unknown whether Google accepted the
message (`DeliveryUncertain`) and every recipient-level refusal stop here and
never reach SES.

Company mailboxes (`services/mailbox`) are a different system and never pass
through here. Design: docs/architecture/EMAIL_DELIVERY.md.

SECURITY (ESD section 16): no body, code or token is logged here.
"""
from __future__ import annotations

import base64
import hashlib
import logging
import re
from email.mime.application import MIMEApplication
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.utils import formataddr, make_msgid
from contextvars import ContextVar
from typing import Any

from app.core import kv
from app.core.config import PLATFORM_EMAIL_DOMAIN, get_settings
from app.services import ses_service, smtp_relay
from app.services.delivery_errors import DeliveryError, PermanentDeliveryError, TransientDeliveryError

logger = logging.getLogger(__name__)

__all__ = [
    "company_sender_allowed",
    "on_platform_domain",
    "primary",
    "send_email_async",
    "suppress",
    "suppressed_reason",
    "transport",
]

#: One address, no display name, no list, nothing that could end a header.
_ONE_ADDRESS = re.compile(r'^[^@\s<>",;]+@[^@\s<>",;]+\.[^@\s<>",;]+$')

_SUPPRESSED = "email_suppressed"
# shortcut: a suppression expires and lives in the key store; move it to a
# table if the owner needs to list or lift one by hand.
_SUPPRESSION_TTL = 90 * 24 * 3600


#: The provider that last carried, or last tried, a message in this task.
_provider_used: ContextVar[str | None] = ContextVar("email_provider_used", default=None)

#: Provider-level refusals: nothing was accepted, so the failover may try.
_FAILOVER_CAUSES = frozenset({"relay_refused", "auth", "quota", "iam_denied"})


def primary() -> str:
    return get_settings().email_provider


def transport() -> str:
    """The provider that carried the message just sent (or last tried), as
    recorded on `email_log.transport`; the primary before any send."""
    return _provider_used.get() or primary()


def on_platform_domain(address: str) -> bool:
    return address.strip().lower().rpartition("@")[2] == PLATFORM_EMAIL_DOMAIN


def company_sender_allowed(address: str) -> bool:
    """Whether a company's registered sender may be the From: only when SES is
    the primary (the relay accepts our domain alone), and never on our own
    domain, which would let a company write as Vivekium."""
    return primary() == "ses" and not on_platform_domain(address)


def _sender_allowed(address: str) -> bool:
    """The primary's own limit. SES answers for itself (verified identities);
    the relay accepts our domain only."""
    return primary() == "ses" or on_platform_domain(address)


def _fail_over(err: DeliveryError) -> bool:
    """True when the primary certainly did not accept the message."""
    return isinstance(err, TransientDeliveryError) or err.cause in _FAILOVER_CAUSES


def _key(address: str) -> str:
    return hashlib.sha256(address.strip().lower().encode("utf-8")).hexdigest()


async def suppressed_reason(address: str) -> str | None:
    """`bounce`, `complaint` or None."""
    try:
        return await kv.get(_SUPPRESSED, _key(address))
    except kv.KvUnavailable:
        # Recorded degradation: a missed suppression costs one bounce, a
        # blocked send costs a person their security code.
        logger.warning("email.suppression_unreadable")
        return None


async def suppress(address: str, reason: str) -> None:
    """Stop mailing an address after a permanent bounce or a complaint. A
    complaint never downgrades a bounce."""
    if reason == "complaint" and await suppressed_reason(address) == "bounce":
        return
    try:
        await kv.set(_SUPPRESSED, reason, _SUPPRESSION_TTL, sk=_key(address))
    except kv.KvUnavailable:
        logger.warning("email.suppression_not_recorded reason=%s", reason)


def _one_line(value: str) -> str:
    """Header text with every line break folded away (header injection)."""
    return " ".join(str(value).split())


def build_message(
    from_email: str,
    from_name: str,
    to: str,
    subject: str,
    html: str,
    text: str | None = None,
    attachments: list[dict] | None = None,
    reply_to: str | None = None,
) -> tuple[bytes, str]:
    """(MIME bytes with CRLF line ends, Message-ID).

    multipart/alternative when a text part is supplied, wrapped in
    multipart/mixed when there are attachments
    ([{"filename": str, "content": <base64 str>}], e.g. the .ics of an invite).
    """
    message_id = make_msgid(domain=PLATFORM_EMAIL_DOMAIN)
    if text:
        body: MIMEMultipart | MIMEText = MIMEMultipart("alternative")
        body.attach(MIMEText(text, "plain", "utf-8"))
        body.attach(MIMEText(html, "html", "utf-8"))
    else:
        body = MIMEText(html, "html", "utf-8")

    if attachments:
        root: MIMEMultipart | MIMEText = MIMEMultipart("mixed")
        root.attach(body)
        for att in attachments:
            raw = att["content"]
            data = base64.b64decode(raw) if isinstance(raw, str) else raw
            name = _one_line(att["filename"]).replace('"', "")
            part = MIMEApplication(data, Name=name)
            part["Content-Disposition"] = f'attachment; filename="{name}"'
            root.attach(part)
    else:
        root = body

    root["From"] = formataddr((_one_line(from_name), from_email))
    root["To"] = to
    root["Subject"] = _one_line(subject)
    root["Message-ID"] = message_id
    if reply_to:
        root["Reply-To"] = _one_line(reply_to)
    # smtplib sends bytes as they are, so the line ends are made CRLF here.
    return root.as_bytes(policy=root.policy.clone(linesep="\r\n")), message_id


def _refuse(error_name: str, cause: str, message: str, hint: str) -> PermanentDeliveryError:
    return PermanentDeliveryError(primary(), None, error_name, message, hint=hint, cause=cause)


async def send_email_async(
    from_email: str,
    from_name: str,
    to: str,
    subject: str,
    html: str,
    text: str | None = None,
    attachments: list[dict] | None = None,
    reply_to: str | None = None,
    correlation: dict[str, Any] | None = None,
    security: bool = False,
) -> str | None:
    """Send one email: the primary provider, then the failover only if the
    primary certainly did not accept it. Returns the provider's message id (for
    SMTP, our own Message-ID); `transport()` names which one carried it.
    Acceptance, never proof of delivery.

    Raises PermanentDeliveryError or TransientDeliveryError.
    """
    to = (to or "").strip()
    if not _ONE_ADDRESS.match(to):
        raise _refuse(
            "InvalidRecipient", "invalid_recipient",
            "the recipient is not one email address", "Correct the recipient address.",
        )
    if not _ONE_ADDRESS.match(from_email) or not _sender_allowed(from_email):
        raise _refuse(
            "SenderNotAllowed", "sender_not_allowed",
            "the From address is not on the permitted domain",
            f"Platform mail is sent from @{PLATFORM_EMAIL_DOMAIN} only.",
        )
    reason = await suppressed_reason(to)
    # A complaint never locks a person out of their own security codes.
    if reason == "bounce" or (reason == "complaint" and not security):
        raise _refuse(
            "RecipientSuppressed", "recipient_suppressed",
            f"the recipient is suppressed after a {reason}",
            "Ask the person for a working address.",
        )

    raw, message_id = build_message(
        from_email, from_name, to, subject, html, text, attachments, reply_to=reply_to
    )
    settings = get_settings()
    first = settings.email_provider
    backup = settings.email_failover_provider
    _provider_used.set(None)
    try:
        return await _carry(first, from_email, to, raw, message_id, correlation)
    except DeliveryError as err:
        if not backup or not _fail_over(err):
            raise
        logger.warning(
            "email.failover from=%s to=%s error=%s cause=%s",
            first, backup, err.error_name, err.cause,
        )
        failed = err
    try:
        return await _carry(backup, from_email, to, raw, message_id, correlation)
    except TransientDeliveryError:
        raise  # both are down: the task retries, Google first again
    except DeliveryError:
        # The failover cannot help (it refused the message itself), so the
        # primary's error is the one that decides retry or not.
        raise failed from None


async def _carry(
    provider: str, from_email: str, to: str, raw: bytes, message_id: str,
    correlation: dict[str, Any] | None,
) -> str | None:
    """One provider, one attempt. Returns the id the provider's events use."""
    _provider_used.set(provider)
    if provider == "ses":
        return await ses_service.send(from_email, to, raw, correlation)
    try:
        await smtp_relay.send(from_email, to, raw)
    except PermanentDeliveryError as err:
        if err.cause == "recipient_rejected":
            await suppress(to, "bounce")
        raise
    return message_id

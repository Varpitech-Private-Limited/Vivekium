"""Google Workspace SMTP relay: STARTTLS on 587 (register I-60).

Only `services/platform_email` calls this. Authentication is the allowlisted
egress address (`EMAIL_SMTP_AUTH_MODE=ip`) or SMTP AUTH (`password`). TLS with
certificate verification is not optional.

One connection per message.
# shortcut: a frozen Lambda kills a kept socket; reuse within one batch if
# volume ever nears the relay's per-connection limits.

THE ONE AMBIGUITY. Once the body starts to go, a dropped connection leaves it
unknown whether Google accepted the message. That is `DeliveryUncertain`:
permanent, so nothing resends it on its own.
"""
from __future__ import annotations

import asyncio
import logging
import smtplib
import ssl

from app.core.config import PLATFORM_EMAIL_DOMAIN, get_settings
from app.services.delivery_errors import (
    DeliveryError,
    PermanentDeliveryError,
    TransientDeliveryError,
    scrub_addresses,
)

logger = logging.getLogger(__name__)

PROVIDER = "google_smtp"
_TIMEOUT_SECONDS = 20

#: Enhanced status codes that mean "this recipient address is dead".
_DEAD_RECIPIENT = ("5.1.1 ", "5.1.2 ", "5.1.3 ", "5.1.6 ", "5.1.10 ")

_HINTS = {
    "relay_refused": (
        "Allowlist the egress address in the Google Admin SMTP relay service "
        "(docs/operations/EMAIL_DELIVERY.md)."
    ),
    "auth": "Check EMAIL_SMTP_USERNAME and EMAIL_SMTP_PASSWORD.",
    "quota": "The Google Workspace sending limit is reached.",
    "recipient_rejected": "The recipient address does not exist.",
    "uncertain": "Check Google's Email Log Search before sending again.",
}


def _cause(code: int, text: str, step: str) -> str:
    low = text.lower()
    if code == 535:
        return "auth"
    if "limit" in low:  # before "relay": "Daily SMTP relay limit exceeded"
        return "quota"
    # Google words its relay refusals "Invalid credentials for relay" and
    # "Mail relay denied". A bare 5.7.x also covers content and policy
    # rejections, which SES would refuse too, so it is not matched.
    if "relay" in low:
        return "relay_refused"
    if step == "rcpt" and text.startswith(_DEAD_RECIPIENT):
        return "recipient_rejected"
    return "other"


def _refusal(code: int, reply: bytes | str, step: str) -> DeliveryError:
    """A server reply as the delivery taxonomy: 5xx is final, the rest retries."""
    text = reply.decode("utf-8", "replace") if isinstance(reply, bytes) else str(reply)
    text = scrub_addresses(text)[:500]
    cause = _cause(code, text, step)
    failure = PermanentDeliveryError if 500 <= code < 600 else TransientDeliveryError
    return failure(
        PROVIDER, code, f"SMTP{code}", text, hint=_HINTS.get(cause, ""), cause=cause
    )


def _send_sync(from_email: str, to: str, raw: bytes) -> None:
    settings = get_settings()
    smtp: smtplib.SMTP | None = None
    step = "connect"
    try:
        smtp = smtplib.SMTP(
            settings.email_smtp_host,
            settings.email_smtp_port,
            local_hostname=PLATFORM_EMAIL_DOMAIN,
            timeout=_TIMEOUT_SECONDS,
        )
        step = "starttls"
        smtp.starttls(context=ssl.create_default_context())
        smtp.ehlo()
        if settings.email_smtp_auth_mode == "password":
            step = "auth"
            smtp.login(settings.email_smtp_username, settings.email_smtp_password)
        step = "mail"
        code, reply = smtp.mail(from_email)
        if code != 250:
            raise _refusal(code, reply, step)
        step = "rcpt"
        code, reply = smtp.rcpt(to)
        if code not in (250, 251):
            raise _refusal(code, reply, step)
        step = "data"
        code, reply = smtp.data(raw)
        if code == -1:
            raise smtplib.SMTPServerDisconnected("unreadable reply to the message")
        if code != 250:
            raise _refusal(code, reply, step)
    except DeliveryError:
        raise
    except smtplib.SMTPResponseException as exc:
        raise _refusal(exc.smtp_code, exc.smtp_error, step) from None
    except OSError as exc:  # SMTPException and SSLError are both OSError
        if step == "data":
            raise PermanentDeliveryError(
                PROVIDER, None, "DeliveryUncertain",
                "the connection dropped while the message was being sent",
                hint=_HINTS["uncertain"], cause="uncertain",
            ) from exc
        raise TransientDeliveryError(
            PROVIDER, None, type(exc).__name__, scrub_addresses(str(exc))[:500],
            hint="Connection or TLS failure, retrying with backoff.",
        ) from exc
    finally:
        if smtp is not None:
            # QUIT is a courtesy. Its failure must never turn an accepted
            # message into a retried one.
            try:
                smtp.quit()
            except OSError:
                logger.debug("email.smtp_quit_failed")
            finally:
                smtp.close()


async def send(from_email: str, to: str, raw: bytes) -> None:
    """Hand one MIME message to the relay. Returning means Google ACCEPTED it."""
    await asyncio.to_thread(_send_sync, from_email, to, raw)
    logger.info("email.delivery status=sent provider=%s", PROVIDER)

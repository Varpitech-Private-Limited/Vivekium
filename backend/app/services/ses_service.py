"""Amazon SES transport. FUTURE / PENDING APPROVAL (register I-60).

Used only when `EMAIL_PROVIDER=ses`, and only by `services/platform_email`,
which builds and validates the message. AWS has not granted SES production
access: in the sandbox only verified recipients are accepted.

This module owns the SES send and SES-specific failure classification.

The boto3 client is built with explicit connect/read timeouts and a bounded
retry count, same as `workers/dispatch`: botocore's default is a 60-second
connect timeout with retries stacked on top, and an endpoint that HANGS
defeats every try/except around the call.

SECURITY (ESD section 16): no credential lives here (boto3 resolves the task
role), and no message body, OTP or recipient list is ever logged.
"""
from __future__ import annotations

import asyncio
import logging
import re
from typing import Any

from app.core.config import get_settings
from app.services.delivery_errors import (
    PermanentDeliveryError,
    TransientDeliveryError,
    scrub_addresses,
)

logger = logging.getLogger(__name__)

#: SES error codes that mean "this exact message will fail forever": the
#: identity is not verified, the account is paused, or SES rejected the
#: message outright. Retrying cannot help; fail fast with an ACTION hint.
_PERMANENT_CODES: frozenset[str] = frozenset(
    {
        "MessageRejected",
        "MailFromDomainNotVerifiedException",
        "EmailAddressNotVerifiedException",
        "AccountSendingPausedException",
        "AccountSuspendedException",
        "SendingPausedException",
        "NotFoundException",
        "BadRequestException",
        "AccessDenied",
        "AccessDeniedException",
        "InvalidParameterValue",
        "ValidationError",
    }
)

_client: Any = None

#: SES message tags are STRICTLY [A-Za-z0-9_-], at most 256 characters, and a
#: message carries at most 50. A tag whose value breaks that makes SES reject
#: the WHOLE send, so a value that does not fit is dropped rather than
#: sanitised into something that no longer identifies anything. Every id this
#: product correlates on is a UUID, which already qualifies.
_TAG_SAFE = re.compile(r"^[A-Za-z0-9_-]{1,256}$")

#: The correlation keys carried onto SES, in the order they are emitted. Names
#: match the columns they came from so an operator reading an SES event and an
#: operator reading `email_log` are looking at the same words.
_TAG_KEYS: tuple[str, ...] = (
    "tenant_id",
    "sender_id",
    "candidate_id",
    "job_id",
    "notification_id",
)


def _message_tags(correlation: dict[str, Any] | None) -> list[dict[str, str]]:
    """SES message tags for the ids this product correlates a send on.

    Silently dropping an unusable value is deliberate and is the safe
    direction: a malformed tag fails the entire send, and an email that did
    not go out is a worse outcome than an event that has to be matched on its
    message id alone -- which is what the webhook does anyway.
    """
    if not correlation:
        return []
    tags: list[dict[str, str]] = []
    for key in _TAG_KEYS:
        value = correlation.get(key)
        if value is None:
            continue
        text = str(value)
        if _TAG_SAFE.match(text):
            tags.append({"Name": key, "Value": text})
    return tags


def _cause(code: str, message: str, from_email: str) -> str:
    """A fixed word for a refusal, derived from the raw text and safe to log."""
    if code.startswith("AccessDenied"):
        return "iam_denied"
    low = message.lower()
    if "not verified" in low:
        return "sender_not_verified" if from_email.lower() in low else "recipient_not_verified"
    if code in {"Throttling", "TooManyRequestsException", "LimitExceededException"} or "quota" in low:
        return "quota"
    return "other"


def _permanent_hint(cause: str) -> str:
    """What to do about a permanent SES refusal, by its cause."""
    if cause == "iam_denied":
        return (
            "IAM refused the send. ACTION: the function role needs ses:SendEmail "
            "and ses:SendRawEmail on the From identity, the configuration set "
            "and, while the account is in the SES sandbox, the recipient's "
            "identity (infra/modules/functions/iam.tf)."
        )
    if cause == "recipient_not_verified":
        return (
            "SES sandbox: the recipient is not a verified identity. ACTION: "
            "verify the recipient address in SES (ap-south-1), or get SES "
            "production access."
        )
    return (
        "SES permanently rejected the message. ACTION: verify the From identity "
        "(domain or address) in this SES account and region, and check the "
        "account is not paused or sandboxed."
    )


def _ses_client():
    """One `sesv2` client per process, bounded like every boto3 client in
    this codebase (the dispatch lesson: an unbounded client hangs)."""
    global _client
    if _client is None:
        import boto3
        from botocore.config import Config

        settings = get_settings()
        _client = boto3.client(
            "sesv2",
            region_name=settings.aws_region,
            config=Config(
                connect_timeout=5,
                read_timeout=15,
                retries={"max_attempts": 2, "mode": "standard"},
            ),
        )
    return _client


def reset_client() -> None:
    """Drop the cached client. Used by tests and after a credential change."""
    global _client
    _client = None


async def send(
    from_email: str, to: str, raw: bytes, correlation: dict[str, Any] | None = None
) -> str | None:
    """Send one built MIME message through SES. Returns the SES MessageId.

    Raises PermanentDeliveryError or TransientDeliveryError from the shared
    taxonomy; never logs a body.
    """
    client = _ses_client()

    from botocore.exceptions import (  # imported here like boto3 itself
        BotoCoreError,
        ClientError,
        ConnectionError as BotoConnectionError,
    )

    # THE CONFIGURATION SET IS WHAT TURNS A SEND INTO A TRACKED SEND. SES
    # publishes SEND/DELIVERY/BOUNCE/COMPLAINT only for messages sent under a
    # set that carries an event destination; without it the message still
    # arrives and no event ever comes back, so every row would sit at `sent`
    # for ever. Production refuses to send without it (an untracked send is
    # a silent degradation); elsewhere it is omitted when unset, because
    # naming a set that does not exist makes SES reject the message outright.
    settings = get_settings()
    send_kwargs: dict[str, Any] = {
        "FromEmailAddress": from_email,
        "Destination": {"ToAddresses": [to]},
        "Content": {"Raw": {"Data": raw}},
    }
    configuration_set = (settings.ses_configuration_set or "").strip()
    if configuration_set:
        send_kwargs["ConfigurationSetName"] = configuration_set
    elif settings.is_production:
        raise PermanentDeliveryError(
            "ses", None, "ConfigurationSetMissing",
            "SES_CONFIGURATION_SET is not set",
            hint=(
                "Production sends only under the SES configuration set. ACTION: "
                "set SES_CONFIGURATION_SET (Terraform sets it from the mail module)."
            ),
        )
    # CORRELATION TRAVELS WITH THE MESSAGE, so an event arriving minutes later
    # can be attributed without a second lookup. SES echoes these tags on every
    # event for this message.
    tags = _message_tags(correlation)
    if tags:
        send_kwargs["EmailTags"] = tags

    try:
        # boto3 is synchronous; a thread keeps the worker's event loop free.
        response = await asyncio.to_thread(client.send_email, **send_kwargs)
    except ClientError as exc:
        code = str(exc.response.get("Error", {}).get("Code", ""))
        raw_message = str(exc.response.get("Error", {}).get("Message", ""))[:500]
        cause = _cause(code, raw_message, from_email)
        # SES quotes addresses (and identity ARNs that end in one); none of
        # them reaches an exception, a log or an audit row.
        provider_message = scrub_addresses(raw_message)
        status = exc.response.get("ResponseMetadata", {}).get("HTTPStatusCode")
        # `from None`: the chained ClientError would print the raw message.
        if code in _PERMANENT_CODES:
            raise PermanentDeliveryError(
                "ses", status, code, provider_message, hint=_permanent_hint(cause), cause=cause,
            ) from None
        # Throttling, quota, 5xx and anything unclassified: give a retry a
        # chance rather than dropping the message.
        raise TransientDeliveryError(
            "ses", status, code or type(exc).__name__, provider_message,
            hint="Transient SES failure, retrying with backoff.", cause=cause,
        ) from None
    except (BotoConnectionError, BotoCoreError, OSError) as exc:
        raise TransientDeliveryError(
            "ses", None, type(exc).__name__, str(exc) or repr(exc),
            hint="Network/connection error reaching SES, retrying with backoff.",
        ) from exc

    message_id = str(response.get("MessageId", "")) or None
    logger.info("email.delivery status=sent provider=ses")  # no to, no body
    return message_id

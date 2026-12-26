"""The SES delivery-event webhook: SNS posts delivery, bounce, complaint and
reject events here and `email_log` is updated by `provider_message_id`.

It used to live inside the corporate-sender router, which was removed on
2026-12-16 (W-45). The events never depended on registered senders:
they exist because SES carries platform mail and the recorded fallback for a
company with no connected mailbox (register I-60). The public URL is kept,
`/api/v1/email-senders/events/ses`, because the SNS subscription in
`infra/production` posts to it.

Active only while SES is the primary or the failover provider; with
`ses_sns_topic_arn` empty the endpoint refuses everything.
"""
from __future__ import annotations

import base64
import json
import logging
import time
import uuid
from datetime import datetime, timezone
from urllib.parse import urlparse

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy import text as sa_text
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_public_db
from app.core.config import get_settings
from app.models.email_log import (
    EMAIL_TYPE_BGV_VERIFICATION,
    STATUS_BOUNCED,
    STATUS_COMPLAINT,
    STATUS_DELIVERED,
    STATUS_FAILED,
    STATUS_QUEUED,
    STATUS_SENT,
    EmailLog,
)
from app.services import platform_email
from app.services.rate_limit import rate_limit
from app.workers.dispatch import dispatch_after_commit

logger = logging.getLogger(__name__)

router = APIRouter()

#: The URL SNS is subscribed to (`infra/production/main.tf`). Not renamed with
#: the sender feature: changing it means re-subscribing the topic.
EVENTS_PATH = "/email-senders/events/ses"


# ── SES delivery events over SNS (spec section 8) ────────────────────────────
#
# SNS delivers a JSON document over HTTPS with its own signature scheme. The
# endpoint is unauthenticated by necessity (SNS holds no Vivekium session),
# so THREE independent checks gate every message before a row is touched:
# the TopicArn must equal `ses_sns_topic_arn` exactly (empty setting = refuse
# everything), the signing certificate must come from an https URL on
# sns.<region>.amazonaws.com, and the RSA signature over the canonical string
# must verify against that certificate. Anything failing any check is a 403
# with nothing revealed about why.

_SNS_NOTIFICATION_FIELDS = ("Message", "MessageId", "Subject", "Timestamp", "TopicArn", "Type")
_SNS_CONFIRMATION_FIELDS = (
    "Message", "MessageId", "SubscribeURL", "Timestamp", "Token", "TopicArn", "Type"
)


def _sns_canonical_string(payload: dict) -> bytes:
    fields = (
        _SNS_CONFIRMATION_FIELDS
        if payload.get("Type") in {"SubscriptionConfirmation", "UnsubscribeConfirmation"}
        else _SNS_NOTIFICATION_FIELDS
    )
    parts: list[str] = []
    for field in fields:
        value = payload.get(field)
        if value is None:
            continue
        parts.append(field)
        parts.append(str(value))
    return ("\n".join(parts) + "\n").encode("utf-8")


# SEC-A08: the mail-events topic lives in the deployment region (ap-south-1;
# ap-south-2 was the pilot), and SNS serves its signing certificate and
# confirmation link from that region's host. A fixed allow-list, not a pattern,
# so the host of every fetched URL is a constant (CodeQL py/full-ssrf).
_SNS_HOSTS = ("sns.ap-south-1.amazonaws.com", "sns.ap-south-2.amazonaws.com")


def _sns_url(raw: str) -> str | None:
    """The URL to fetch for an SNS-supplied link, or None if it is not SNS's.

    Only an https URL on an `sns.<region>.amazonaws.com` host may supply the
    signing certificate or the confirmation link; anything else is an attacker
    choosing their own key. The URL is REBUILT from a fixed scheme and host
    suffix plus the validated region and the path, never fetched as given.
    The host must be one of `_SNS_HOSTS` exactly (SEC-A08), so
    `sns.<bucket>.s3.amazonaws.com` (a bucket anyone can create) and every
    other region do not pass; no userinfo and no port.
    """
    parsed = urlparse(raw)
    if parsed.scheme != "https" or parsed.port is not None or parsed.username is not None:
        return None
    query = f"?{parsed.query}" if parsed.query else ""
    for host in _SNS_HOSTS:
        if parsed.hostname == host:
            return f"https://{host}{parsed.path}{query}"
    return None


def _cert_url_is_trusted(cert_url: str) -> bool:
    return _sns_url(cert_url) is not None


# SEC-A08: every event used to re-fetch the signing certificate. Bounded
# in-process cache keyed by the REBUILT url, so only an already-trusted SNS
# host can ever fill it.
_CERT_CACHE_MAX = 64
_CERT_CACHE_TTL_SECONDS = 24 * 60 * 60
_CERT_CACHE: dict[str, tuple[float, object]] = {}


def _cached_cert(cert_url: str):
    entry = _CERT_CACHE.get(cert_url)
    if entry is None:
        return None
    stored_at, cert = entry
    if time.monotonic() - stored_at > _CERT_CACHE_TTL_SECONDS:
        del _CERT_CACHE[cert_url]
        return None
    return cert


def _remember_cert(cert_url: str, cert: object) -> None:
    if cert_url not in _CERT_CACHE and len(_CERT_CACHE) >= _CERT_CACHE_MAX:
        # Evict the oldest entry; dicts keep insertion order.
        del _CERT_CACHE[next(iter(_CERT_CACHE))]
    _CERT_CACHE[cert_url] = (time.monotonic(), cert)


async def _verify_sns_signature(payload: dict) -> bool:
    """Fetch the signing certificate (bounded) and verify the RSA signature.
    SignatureVersion 1 is SHA1withRSA, 2 is SHA256withRSA.

    EVERY REFUSAL IS LOGGED WITH ITS REASON, and only the failures a hostile or
    broken message can cause are caught. The caller answers 403 with nothing
    revealed, which is right for the sender and useless to an operator: this
    handler used to catch EVERYTHING around the signature check and log
    nothing, so a real SES topic whose events all stopped verifying (a rotated
    certificate, a canonical string built from the wrong field list) looked
    exactly like a quiet mailbox. A programming error is not a bad signature
    and is left to propagate, so it surfaces as a 500 SNS retries rather than
    as a refusal nobody can see.
    """
    import httpx
    from cryptography.exceptions import InvalidSignature
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.asymmetric import padding
    from cryptography.x509 import load_pem_x509_certificate

    cert_url = _sns_url(str(payload.get("SigningCertURL", "")))
    if cert_url is None:
        logger.warning("ses_events.sns_signature_invalid reason=untrusted_cert_url")
        return False
    try:
        signature = base64.b64decode(str(payload.get("Signature", "")))
    except (ValueError, TypeError) as exc:
        logger.warning(
            "ses_events.sns_signature_invalid reason=%s", type(exc).__name__
        )
        return False

    cert = _cached_cert(cert_url)
    if cert is None:
        try:
            async with httpx.AsyncClient(timeout=httpx.Timeout(5.0)) as client:
                response = await client.get(cert_url)
                response.raise_for_status()
                cert = load_pem_x509_certificate(response.content)
        except (httpx.HTTPError, ValueError) as exc:
            # HTTPError covers the transport, the timeout and a non-2xx answer;
            # ValueError is what the loader raises for bytes that are not a PEM
            # certificate.
            logger.warning(
                "ses_events.sns_cert_fetch_failed reason=%s", type(exc).__name__
            )
            return False
        _remember_cert(cert_url, cert)

    algorithm = (
        hashes.SHA256()
        if str(payload.get("SignatureVersion", "1")) == "2"
        else hashes.SHA1()
    )
    try:
        cert.public_key().verify(
            signature, _sns_canonical_string(payload), padding.PKCS1v15(), algorithm
        )
    except (InvalidSignature, ValueError, TypeError) as exc:
        # InvalidSignature is the forged or altered message. TypeError is a
        # certificate whose key is not RSA, whose `verify` takes different
        # arguments; ValueError is a malformed signature length.
        logger.warning(
            "ses_events.sns_signature_invalid reason=%s", type(exc).__name__
        )
        return False
    return True


def _extract_ses_event(message: dict) -> tuple[str | None, str | None]:
    """(event kind, provider message id) from an SES event document. SES event
    publishing writes `eventType`; the older notification shape writes
    `notificationType`. Both carry mail.messageId."""
    kind = str(message.get("eventType") or message.get("notificationType") or "").lower()
    message_id = (message.get("mail") or {}).get("messageId")
    return (kind or None), (str(message_id) if message_id else None)


#: TERMINAL RANK, and the reason out-of-order events cannot corrupt a row.
#: SNS makes no ordering promise, so a DELIVERY published before a BOUNCE can
#: arrive after it. Ranking the outcomes and refusing to move DOWN means the
#: worst thing that happened to a message is what the row remembers, whatever
#: order the events land in. Equal rank never overwrites either, which is what
#: makes a redelivered duplicate a no-op rather than a rewrite.
_OUTCOME_RANK: dict[str, int] = {
    STATUS_QUEUED: 0,
    STATUS_SENT: 1,
    STATUS_DELIVERED: 2,
    # A complaint means it ARRIVED and the recipient reported it, so it
    # outranks delivery. A bounce and a hard failure outrank everything: those
    # are the states a human has to act on.
    STATUS_COMPLAINT: 3,
    STATUS_BOUNCED: 4,
    STATUS_FAILED: 4,
}


def _failure_reason(kind: str, message: dict) -> str | None:
    """A short, human-readable cause for the outcomes that have one.

    Drawn from SES's own structured fields rather than a dump of the event,
    and bounded: this column is read by staff in the portal, and an event
    document carries the full recipient list and the message headers.
    """
    if kind == "bounce":
        block = message.get("bounce") or {}
        detail = " / ".join(
            part for part in (
                str(block.get("bounceType") or "").strip(),
                str(block.get("bounceSubType") or "").strip(),
            ) if part
        )
        return (f"Bounce: {detail}" if detail else "Bounce")[:500]
    if kind == "complaint":
        detail = str((message.get("complaint") or {}).get(
            "complaintFeedbackType") or "").strip()
        return (f"Complaint: {detail}" if detail else "Complaint")[:500]
    if kind == "reject":
        detail = str((message.get("reject") or {}).get("reason") or "").strip()
        return (f"Rejected by SES: {detail}" if detail else "Rejected by SES")[:500]
    if kind == "renderingfailure":
        detail = str((message.get("failure") or {}).get("errorMessage") or "").strip()
        return (
            f"Template rendering failed: {detail}" if detail
            else "Template rendering failed"
        )[:500]
    if kind == "deliverydelay":
        detail = str((message.get("deliveryDelay") or {}).get("delayType") or "").strip()
        return (f"Delivery delayed: {detail}" if detail else "Delivery delayed")[:500]
    return None


def _bounce_is_permanent(message: dict) -> bool:
    """Whether SES said the address is dead, rather than momentarily unusable.

    `Permanent` is a receiver saying the mailbox does not exist; `Transient` is
    a full mailbox or a throttled server, which SES is still retrying and which
    a candidate cannot fix by correcting anything. Telling somebody to change a
    working address because their former HR manager's inbox was full for an
    hour is worse than saying nothing: they contact the employer, the employer
    says the address is fine, and the product has spent the candidate's
    credibility on a delay it caused.

    `Undetermined` is read as NOT permanent, the safe direction: it is the
    state where SES itself could not classify the refusal.
    """
    return str((message.get("bounce") or {}).get("bounceType") or "") == "Permanent"


async def _alert_candidate_of_bgv_bounce(
    session: AsyncSession, row, verification_id: uuid.UUID
) -> None:
    """Email 4 of the brief: the BGV request could not be delivered.

    The candidate is asked to sign in and correct the HR address; the address
    itself travels PARTIALLY MASKED (`bgv_form.masked_email`), never in full.
    Silent when the verification has already been answered, which is the case
    where a second recipient on the same message bounced and the employer had
    already replied from another.
    """
    from app.services import bgv_form

    match = (
        (
            await session.execute(
                sa_text(
                    "SELECT c.full_name, c.email AS candidate_email, "
                    " e.hr_email, e.id AS employment_id "
                    "FROM bgv_verifications v "
                    "JOIN candidate_employments e "
                    "  ON e.id = v.candidate_employment_id "
                    "JOIN candidates c ON c.id = v.candidate_id "
                    "WHERE v.id = :vid AND v.responded_at IS NULL"
                ),
                {"vid": str(verification_id)},
            )
        )
        .mappings()
        .first()
    )
    if match is None or not match["candidate_email"]:
        return
    from app.services import bgv_delivery

    # The address that actually bounced, which is the candidate's correction
    # when they have already made one. Masking the declaration instead would
    # show them the address they replaced and read as if the correction was
    # never applied.
    failed_address = await bgv_delivery.effective_hr_email(
        session, uuid.UUID(str(match["employment_id"]))
    )
    # AFTER the commit that records the bounce: the email tells the candidate
    # the delivery failed, and a rolled-back webhook must not say so. A lost
    # invoke costs this email only; the candidate portal's employment card
    # reads the bounce from the table (`bgv_delivery`), not from the email.
    dispatch_after_commit(
        session,
        "pickready.send_email",
        args=[
            str(row.tenant_id),
            match["candidate_email"],
            "bgv_bounced",
            {
                "candidate_name": match["full_name"] or "Sir or Madam",
                "masked_hr_email": bgv_form.masked_email(
                    failed_address or match["hr_email"]
                ),
            },
        ],
    )


@router.post(
    EVENTS_PATH,
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(rate_limit("ses_events", limit=300, window=60))],
)
async def ses_event_webhook(
    request: Request,
    session: AsyncSession = Depends(get_public_db, scope="function"),
) -> dict:
    """Record one SES delivery/bounce/complaint event against its email_log
    row. Idempotent: SNS delivers at least once, and re-stamping the same
    timestamp field is harmless."""
    settings = get_settings()
    # Inactive unless SES is the primary or the failover: empty refuses
    # everything (I-60).
    in_use = "ses" in (settings.email_provider, settings.email_failover_provider)
    expected_topic = settings.ses_sns_topic_arn.strip() if in_use else ""
    try:
        payload = json.loads((await request.body()).decode("utf-8"))
    except (ValueError, UnicodeDecodeError) as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid payload"
        ) from exc

    if (
        not expected_topic
        or str(payload.get("TopicArn", "")) != expected_topic
        or not await _verify_sns_signature(payload)
    ):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Refused")

    message_type = str(payload.get("Type", ""))
    if message_type == "SubscriptionConfirmation":
        # Confirm by visiting the SubscribeURL, which is signed into the
        # message we just verified. Refusing to confirm would leave the topic
        # pending forever; confirming an unverified message is what the
        # signature check above prevents.
        import httpx

        subscribe_url = _sns_url(str(payload.get("SubscribeURL", "")))
        if subscribe_url is None:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Refused")
        async with httpx.AsyncClient(timeout=httpx.Timeout(5.0)) as client:
            await client.get(subscribe_url)
        return {"status": "confirmed"}

    if message_type != "Notification":
        return {"status": "ignored"}

    try:
        message = json.loads(str(payload.get("Message", "")))
    except ValueError:
        return {"status": "ignored"}
    kind, provider_message_id = _extract_ses_event(message)
    if kind is None or provider_message_id is None:
        return {"status": "ignored"}

    row = (
        await session.execute(
            # Locked: two parallel SNS deliveries of one bounce must not both
            # see `bounced_at IS NULL` and both alert the candidate (REL-D07).
            select(EmailLog)
            .where(EmailLog.provider_message_id == provider_message_id)
            .with_for_update()
        )
    ).scalar_one_or_none()
    if row is None:
        # An event for a message this product did not record. Acknowledge so
        # SNS stops redelivering; there is nothing to update.
        return {"status": "unmatched"}

    now = datetime.now(timezone.utc)

    # THE TIMESTAMP AND THE STATUS ARE DECIDED SEPARATELY, on purpose. A
    # timestamp records that the thing happened at all and is written once
    # (`or now`, so a duplicate never moves it). The status is the row's
    # single summary and is rank-guarded below, so a late DELIVERY cannot
    # erase a BOUNCE that has already been recorded.
    outcome: str | None = None
    if kind == "send":
        # SES ACCEPTED the message. Not delivery, and the two must never blur:
        # `sent` is what the send path already wrote, so this only ever
        # confirms it.
        outcome = STATUS_SENT
    elif kind == "delivery":
        row.delivered_at = row.delivered_at or now
        outcome = STATUS_DELIVERED
        # THE EMPLOYER'S THREE DAYS START HERE, not at send. A request still in
        # a provider's retry queue is one the HR team cannot act on, so the
        # chase and the form link both key off this stamp
        # (`services/bgv_delivery.clock_start`).
        if row.bgv_verification_id is not None:
            from app.services import bgv_delivery

            await bgv_delivery.mark_delivered(
                session, verification_id=row.bgv_verification_id, at=now
            )
    elif kind == "bounce":
        if _bounce_is_permanent(message):
            await platform_email.suppress(row.recipient_email, "bounce")
        # Vivekium feature 4, bounce detection: a BGV request that bounced is
        # an address the candidate must fix NOW, not something to wait out for
        # three days.
        #
        # THE VERIFICATION IS RESOLVED BY THE BINDING, never by the recipient
        # address. This used to match `candidate_employments.hr_email` within
        # the tenant, newest send first, limit one, so two open verifications
        # sharing one HR mailbox (one HR manager confirming two candidates at
        # the same company, which is the normal case at a large employer)
        # resolved to whichever went out last: the wrong candidate was told to
        # correct an address that worked, and nothing recorded the mistake. A
        # row with no binding is left UNATTRIBUTED and logged, because
        # attributing it to the most similar message is exactly the defect.
        #
        # PERMANENT ONLY. A transient bounce is a full mailbox or a throttled
        # server that SES is still retrying, and a candidate cannot fix it by
        # correcting an address that is already right.
        #
        # Acted on ONCE, on the first bounce record (`bounced_at is None`):
        # SNS delivers at least once, so a redelivery is the default.
        if row.email_type == EMAIL_TYPE_BGV_VERIFICATION and row.bounced_at is None:
            if not _bounce_is_permanent(message):
                logger.info(
                    "bgv.transient_bounce email_log=%s  -  not alerting, SES is "
                    "still retrying",
                    row.id,
                )
            elif row.bgv_verification_id is None:
                logger.warning(
                    "bgv.bounce_unattributed email_log=%s  -  this row carries no "
                    "verification binding, so the candidate cannot be told which "
                    "employer to correct",
                    row.id,
                )
            else:
                from app.services import bgv_delivery

                await bgv_delivery.mark_bounced(
                    session,
                    verification_id=row.bgv_verification_id,
                    at=now,
                    reason=_failure_reason(kind, message),
                )
                await _alert_candidate_of_bgv_bounce(
                    session, row, row.bgv_verification_id
                )
        row.bounced_at = row.bounced_at or now
        outcome = STATUS_BOUNCED
    elif kind == "complaint":
        await platform_email.suppress(row.recipient_email, "complaint")
        row.complained_at = row.complained_at or now
        outcome = STATUS_COMPLAINT
    elif kind in {"reject", "renderingfailure"}:
        # SES never handed it to a receiver. Terminal, and a real failure.
        row.failed_at = row.failed_at or now
        outcome = STATUS_FAILED
    elif kind == "deliverydelay":
        # NOT TERMINAL. SES is still retrying, and calling this a failure
        # would tell a recruiter a candidate was never contacted while the
        # message is still in flight. Record the reason, move no status.
        row.error = _failure_reason(kind, message) or row.error
        await session.flush()
        return {"status": "recorded"}
    else:
        return {"status": "ignored"}

    reason = _failure_reason(kind, message)
    if reason:
        row.error = reason
    # STRICTLY GREATER, so a duplicate event is a no-op and an out-of-order
    # one cannot demote the row.
    if _OUTCOME_RANK.get(outcome, 0) > _OUTCOME_RANK.get(row.status, 0):
        row.status = outcome
    await session.flush()
    return {"status": "recorded"}

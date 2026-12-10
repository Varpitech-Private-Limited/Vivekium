"""The webhook receiver (rebuild task 3.10): check the sender, queue, answer.

Razorpay and the inbound-mail relay give up quickly, and a paused database
takes about 15 seconds to resume (CLOUD_WORKLOADS group 1). So their two paths
land here, on a function that touches no database: it checks the signature or
the relay secret, sends ONE task message, and answers in well under a second.
The worker runs the task (`workers/tasks_webhooks`), where the dedupe row and
the settlement live.

CloudFront sends exactly the two paths below to this function; every other
`/api/*` path goes to the api. The public URLs did not change when the
receiver arrived, so Razorpay's dashboard setting stays as it was.

ANSWERS
-------
- 200 `queued`: authenticated and handed to the worker.
- 400: Razorpay signature wrong, or a body that is not JSON.
- 403: the relay secret is wrong (or unset in production).
- 503: our misconfiguration (no Razorpay webhook secret) or the queue refused
  the message. The sender retries a 5xx, so the event survives the window.

A replayed delivery is queued again with the same body and delivery id; the
worker's `webhook_events` row (Razorpay) and the conversation's
`inbound_message_id` (mail) make the second one a no-op. Razorpay signs no
timestamp, so the receiver cannot refuse a replay by age.
"""
from __future__ import annotations

import base64
import hmac
import json
import logging
from typing import Any

from pydantic import ValidationError

from app.core.config import get_settings
from app.core.logging import configure_logging
from app.schemas.verification import InboundEmailIn
from app.services import razorpay
from app.workers import dispatch, tasks_webhooks

configure_logging()
logger = logging.getLogger(__name__)

RAZORPAY_PATH = "/api/v1/billing/webhook/razorpay"
INBOUND_PATH = "/api/v1/verification/inbound-email"

#: The header the inbound-mail relay presents. Named rather than reused from a
#: standard auth header so a stray `Authorization` from a proxy cannot satisfy
#: it by accident.
INBOUND_SECRET_HEADER = "x-readypick-webhook-secret"


def _queue(name: str, kwargs: dict[str, Any]) -> tuple[int, dict]:
    try:
        dispatch.dispatch(name, kwargs=kwargs)
    except dispatch.DispatchError as exc:
        logger.error("webhooks.queue_refused task=%s error=%s", name, exc)
        return 503, {"detail": "Could not queue the event"}
    return 200, {"status": "queued"}


def _razorpay(headers: dict[str, str], raw: bytes) -> tuple[int, dict]:
    # AN ABSENT SECRET REFUSES. Accepting an unsigned payment event grants
    # credits and cannot be taken back; a check that cannot run has failed.
    if not razorpay.config().webhook_secret:
        logger.error("webhooks.razorpay_secret_missing, refusing every webhook")
        return 503, {"detail": "Webhook verification is not configured"}
    if not razorpay.verify_webhook_signature(
        raw_body=raw, signature=headers.get("x-razorpay-signature", "")
    ):
        return 400, {"detail": "Invalid webhook signature"}
    try:
        body = json.loads(raw)
    except ValueError:
        return 400, {"detail": "Malformed webhook payload"}
    if not isinstance(body, dict):
        return 400, {"detail": "Malformed webhook payload"}
    # Razorpay's delivery id header is the stable per-delivery identity; the
    # payload carries no event id of its own.
    event_id = headers.get("x-razorpay-event-id") or f"{body.get('event')}:{body.get('created_at')}"
    return _queue(tasks_webhooks.RAZORPAY_EVENT, {"event_id": event_id, "body": body})


def _relay_admitted(headers: dict[str, str]) -> bool:
    """Our own relay made the call. `compare_digest`, never `==`, which leaks
    the secret's prefix to anyone willing to time requests."""
    settings = get_settings()
    expected = settings.inbound_webhook_secret
    if not expected and settings.is_production:
        logger.warning("webhooks.inbound_refused reason=no_inbound_webhook_secret_in_production")
        return False
    if not expected:
        # Open when unset, on a laptop only; said every time so it is seen.
        logger.warning("webhooks.inbound_unauthenticated reason=no_inbound_webhook_secret_configured")
        return True
    if not hmac.compare_digest(headers.get(INBOUND_SECRET_HEADER, ""), expected):
        logger.warning("webhooks.inbound_refused reason=bad_relay_secret")
        return False
    return True


def _inbound(headers: dict[str, str], raw: bytes) -> tuple[int, dict]:
    if not _relay_admitted(headers):
        # 403 rather than 401: there is no scheme to negotiate.
        return 403, {"detail": "Not permitted."}
    try:
        reply = InboundEmailIn.model_validate_json(raw)
    except ValidationError:
        return 400, {"detail": "Malformed reply payload"}
    # Only what routing reads: HTML and provider extras (attachments) would
    # push a real reply past the SQS message limit and fail every retry.
    kept = set(InboundEmailIn.model_fields) - {"html"}
    return _queue(
        tasks_webhooks.INBOUND_EMAIL,
        {"reply": reply.model_dump(mode="json", by_alias=True, include=kept)},
    )


_ROUTES = {RAZORPAY_PATH: _razorpay, INBOUND_PATH: _inbound}


def receive(method: str, path: str, headers: dict[str, str], raw: bytes) -> tuple[int, dict]:
    """One request in, (status, answer) out. Header names are lower case."""
    route = _ROUTES.get(path)
    if route is None:
        return 404, {"detail": "Not Found"}
    if method != "POST":
        return 405, {"detail": "Method Not Allowed"}
    return route(headers, raw)


def lambda_handler(event: dict[str, Any], context: Any) -> dict[str, Any]:
    """A function URL event (payload 2.0), as CloudFront forwards it."""
    raw = (event.get("body") or "").encode("utf-8")
    if event.get("isBase64Encoded"):
        raw = base64.b64decode(raw)
    headers = {k.lower(): v for k, v in (event.get("headers") or {}).items()}
    status, answer = receive(
        event["requestContext"]["http"]["method"], event.get("rawPath", ""), headers, raw
    )
    return {
        "statusCode": status,
        "headers": {"content-type": "application/json"},
        "body": json.dumps(answer),
    }

"""The Cal.com webhook: product demo bookings (`services/demo_bookings`).

Served by the api function. Cal.com signs the raw body with the secret typed
into its webhook form; with `cal_webhook_secret` empty every call is refused.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import logging

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_public_db
from app.core.config import get_settings
from app.services import demo_bookings
from app.services.rate_limit import rate_limit

logger = logging.getLogger(__name__)

router = APIRouter()

SIGNATURE_HEADER = "x-cal-signature-256"
MAX_BODY_BYTES = 256 * 1024


async def _bounded_body(request: Request) -> bytes:
    raw = bytearray()
    async for chunk in request.stream():
        raw += chunk
        if len(raw) > MAX_BODY_BYTES:
            raise HTTPException(status_code=413, detail="Payload too large")
    return bytes(raw)


def _signed(raw: bytes, signature: str) -> bool:
    secret = get_settings().cal_webhook_secret.strip()
    if not secret:
        return False
    expected = hmac.new(secret.encode(), raw, hashlib.sha256).hexdigest()
    # Bytes: compare_digest raises on a non-ASCII str.
    return hmac.compare_digest(expected.encode(), signature.encode())


@router.post(
    "/webhooks/cal",
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(rate_limit("cal_events", limit=300, window=60))],
)
async def cal_event_webhook(
    request: Request,
    session: AsyncSession = Depends(get_public_db, scope="function"),
) -> dict:
    """Record one signed booking event. Logs the event name and outcome only."""
    raw = await _bounded_body(request)
    if not _signed(raw, request.headers.get(SIGNATURE_HEADER, "")):
        logger.warning("cal_events.refused reason=signature")
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Refused")
    try:
        body = json.loads(raw)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid payload"
        ) from exc
    if not isinstance(body, dict):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid payload")

    name = str(body.get("triggerEvent"))[:60]
    if name == demo_bookings.MEETING_ENDED:
        outcome = await demo_bookings.meeting_ended(session, body)
    elif name in demo_bookings.STATUS_FOR_EVENT:
        event = demo_bookings.parse(name, body)
        outcome = "incomplete" if event is None else await demo_bookings.apply(session, event)
    else:
        outcome = "ignored"
    logger.log(
        logging.WARNING if outcome == "incomplete" else logging.INFO,
        "cal_events.received event=%r outcome=%s", name, outcome,
    )
    return {"status": outcome}

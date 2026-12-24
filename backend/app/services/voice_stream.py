"""Spoken answers: a presigned Amazon Transcribe streaming URL (W-106).

The browser streams PCM audio straight to Amazon Transcribe over a WebSocket
and shows the words as they arrive; the candidate edits them and sends the
answer as text. This module only signs the URL that opens that socket. Audio
never touches the backend, disk, S3, a log or a table.

THE URL IS A BEARER TOKEN. It carries a SigV4 signature (and, on Lambda, the
runtime role's session token), so it is never logged. It lives
`voice_stream_url_ttl_seconds`; Transcribe only checks it when the socket
opens, so an open stream runs on until the browser closes it.

CAPS, PER INTERVIEW (design section 7). `voice_stream_per_minute` URLs a
minute, and `voice_stream_minutes_per_interview` minutes of issued stream
time, each URL counting `voice_stream_max_seconds`. Both counters live in the
short-lived store (`core/kv.py`); when it cannot answer the URL is issued and
the degradation is logged, the same rule as `services/rate_limit.py`.

THE SERVER DECIDES WHETHER AN ANSWER WAS SPOKEN. Each issue is recorded
against the conversation's turn (`was_issued_for_turn`), so `respond` treats an
answer as voice only when a stream was opened for that very turn, never because
the client says so. Voice text never feeds the fast typing rules.
"""
from __future__ import annotations

import asyncio
import logging
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

import boto3
from botocore.auth import SigV4QueryAuth
from botocore.awsrequest import AWSRequest

from app.core import kv
from app.core.config import get_settings
from app.services import rate_limit

logger = logging.getLogger(__name__)

SAMPLE_RATE = 16000
MEDIA_ENCODING = "pcm"
#: How long the issued-minutes counter outlives the last issue. An interview
#: runs 60 minutes plus paused time; a day covers any reload or pause.
_MINUTES_TTL_SECONDS = 24 * 3600
#: How long the record that a turn was issued a stream is kept.
_TURN_TTL_SECONDS = 2 * 3600


class VoiceStreamBusy(Exception):
    """A cap for this interview is spent; the candidate types or tries later."""


class VoiceStreamUnavailable(Exception):
    """The URL cannot be signed (no runtime credentials)."""


@dataclass(frozen=True)
class StreamGrant:
    url: str
    expires_at: datetime
    max_seconds: int
    language_code: str
    sample_rate: int


def is_available() -> bool:
    """Whether the mic is offered at all. Off is honest: the answer is typed."""
    return bool(get_settings().transcribe_streaming_enabled)


def _endpoint(region: str, language_code: str) -> str:
    # The :8443 port is part of the signed host.
    return (
        f"wss://transcribestreaming.{region}.amazonaws.com:8443"
        f"/stream-transcription-websocket?language-code={language_code}"
        f"&media-encoding={MEDIA_ENCODING}&sample-rate={SAMPLE_RATE}"
    )


def presign(region: str, language_code: str, expires: int) -> str:
    """The signed WebSocket URL, with the default boto3 credentials (on Lambda
    the runtime role, whose session token rides along as X-Amz-Security-Token)."""
    credentials = boto3.Session().get_credentials()
    if credentials is None:
        raise VoiceStreamUnavailable("no AWS credentials to sign a Transcribe stream")
    request = AWSRequest(method="GET", url=_endpoint(region, language_code))
    SigV4QueryAuth(
        credentials.get_frozen_credentials(), "transcribe", region, expires=expires
    ).add_auth(request)
    return request.url


async def _issued_seconds(conversation_id: uuid.UUID, seconds: int) -> int | None:
    """Add one stream's seconds to the interview's total; None when the store
    cannot answer."""
    try:
        return await kv.add(
            f"voice_stream_seconds:{conversation_id}", seconds, _MINUTES_TTL_SECONDS
        )
    except kv.KvUnavailable as exc:
        logger.warning(
            "voice_stream.store_unavailable conversation_id=%s err=%s",
            conversation_id, type(exc).__name__,
        )
        return None


def _turn_key(conversation_id: uuid.UUID) -> str:
    return f"voice:issued:{conversation_id}"


async def _mark_turn(conversation_id: uuid.UUID, turn_seq: int) -> None:
    try:
        await kv.set(_turn_key(conversation_id), "1", _TURN_TTL_SECONDS, sk=str(turn_seq))
    except kv.KvUnavailable as exc:
        logger.warning(
            "voice_stream.turn_unrecorded conversation_id=%s turn_seq=%d err=%s",
            conversation_id, turn_seq, type(exc).__name__,
        )


async def was_issued_for_turn(conversation_id: uuid.UUID, turn_seq: int) -> bool:
    """Whether a stream URL was issued for this conversation's turn.

    When the store cannot answer, False with the degradation logged: the
    answer is then treated as typed, which is what the client cannot fake.
    """
    try:
        return await kv.get(_turn_key(conversation_id), sk=str(turn_seq)) is not None
    except kv.KvUnavailable as exc:
        logger.warning(
            "voice_stream.turn_unknown conversation_id=%s turn_seq=%d err=%s",
            conversation_id, turn_seq, type(exc).__name__,
        )
        return False


async def issue(conversation_id: uuid.UUID, turn_seq: int) -> StreamGrant:
    """One stream URL for this interview's open turn, inside its caps.

    Raises `VoiceStreamBusy` past a cap and `VoiceStreamUnavailable` when the
    URL cannot be signed. The caller has already checked that the interview is
    the candidate's own and active, and that streaming is enabled.
    """
    settings = get_settings()
    decision = await rate_limit.check(
        "voice_stream", str(conversation_id),
        limit=settings.voice_stream_per_minute, window=60,
    )
    if not decision.allowed:
        logger.warning("voice_stream.refused conversation_id=%s cap=per_minute", conversation_id)
        raise VoiceStreamBusy()
    total = await _issued_seconds(conversation_id, settings.voice_stream_max_seconds)
    if total is not None and total > settings.voice_stream_minutes_per_interview * 60:
        logger.warning("voice_stream.refused conversation_id=%s cap=minutes", conversation_id)
        raise VoiceStreamBusy()
    ttl = settings.voice_stream_url_ttl_seconds
    url = await asyncio.to_thread(
        presign, settings.transcribe_region, settings.transcribe_language_code, ttl
    )
    await _mark_turn(conversation_id, turn_seq)
    logger.info("voice_stream.issued conversation_id=%s turn_seq=%d", conversation_id, turn_seq)
    return StreamGrant(
        url=url,
        expires_at=datetime.now(timezone.utc) + timedelta(seconds=ttl),
        max_seconds=settings.voice_stream_max_seconds,
        language_code=settings.transcribe_language_code,
        sample_rate=SAMPLE_RATE,
    )


def record_limit_hit(
    conversation_id: uuid.UUID, tenant_id: uuid.UUID, reason: str, code: str | None
) -> None:
    """The browser was refused by Transcribe (LimitExceededException or a
    refused stream). One structured line the CloudWatch metric filter counts;
    no audio, no transcript, no URL."""
    logger.warning(
        "voice_stream_limit_hit conversation_id=%s tenant_id=%s reason=%s code=%s",
        conversation_id, tenant_id, reason, code or "-",
    )

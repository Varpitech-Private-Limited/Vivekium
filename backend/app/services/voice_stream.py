"""Spoken answers: a presigned Amazon Transcribe streaming URL (W-106).

The browser streams PCM audio straight to Amazon Transcribe over a WebSocket
and shows the words as they arrive; the candidate edits them and sends the
answer as text. This module only signs the URL that opens that socket
(`issue_transcribe`). Audio never touches the backend, disk, S3, a log or a
table.

THE URL IS A BEARER TOKEN. It carries a SigV4 signature (and, on Lambda, the
runtime role's session token), so it is never logged. It lives
`voice_stream_url_ttl_seconds` (5 s), which only has to cover the WebSocket
handshake; Transcribe checks it when the socket opens, and an open stream runs
until the browser closes it.

THE CAPS BOUND THE URLS WE ISSUE, NOT THE SOCKETS OPENED WITH THEM. Across the
account, at most `voice_stream_account_grants_per_10_minutes` in any ten
minutes, and one tenant at most `voice_stream_tenant_grants_per_10_minutes` of
them; these are checked first. Per interview: at most one URL outstanding
inside its lifetime, `voice_stream_grants_per_turn` for one turn,
`voice_stream_grants_per_interview` in all, `voice_stream_per_minute` a minute,
and `voice_stream_minutes_per_interview` minutes of issued stream time (each URL
counts `voice_stream_max_seconds`). A refused grant charges nothing: the
account and tenant counts it took are given back. The counters live in the
short-lived store (`core/kv.py`, DynamoDB). THEY FAIL CLOSED: when the store
cannot answer, no URL is issued (`VoiceStreamUnavailable`).

RESIDUAL RISK, ACCEPTED: one URL can be replayed within its TTL to open more
than one socket, and a granted socket runs until AWS's own session limit,
because nothing on our side can cut it; the stream length is the browser's to
keep. The bounds are the 5 s TTL, the grant caps above, the account's 25
concurrent stream quota in ap-south-1, the Amazon Transcribe budget alert
(`infra/production/budget.tf`), and Sarvam through a server relay as the primary
provider, with direct Transcribe only the fallback (register W-107).

THE SERVER DECIDES WHETHER AN ANSWER WAS SPOKEN. Each issue is recorded
against the conversation's turn (`was_issued_for_turn`), so `respond` treats an
answer as voice only when a stream was issued for that very turn, never because
the client says so. Voice text never feeds the fast typing rules.
"""
from __future__ import annotations

import asyncio
import hashlib
import logging
import time
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

import boto3
from botocore.auth import SigV4QueryAuth
from botocore.awsrequest import AWSRequest

from app.core import kv
from app.core.config import get_settings

logger = logging.getLogger(__name__)

SAMPLE_RATE = 16000
MEDIA_ENCODING = "pcm"
#: How long the per-interview counters and the turn record outlive the last
#: issue. An interview runs 60 minutes plus paused time.
_COUNTER_TTL_SECONDS = 2 * 3600
_MINUTE = 60
#: The account and tenant windows: ten one-minute buckets, each kept for the
#: window.
_WINDOW_SECONDS = 600
_ACCOUNT_KEY = "voice:transcribe_grants"
_TENANT_KEY = "voice:tenant_grants"
#: The clock the windows are counted on; a test moves it.
_clock = time.time


class VoiceStreamBusy(Exception):
    """A cap for this interview is spent; the candidate types or tries later."""


class VoiceStreamUnavailable(Exception):
    """No URL can be issued: the store cannot count it, or nothing can sign it."""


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


def _turn_key(conversation_id: uuid.UUID) -> str:
    return f"voice:issued:{conversation_id}"


async def _window(pk: str, now: int, amount: int) -> int:
    """Add `amount` to this minute's bucket of `pk` and return the total of the
    last ten minutes. Adding zero reads a bucket without changing it."""
    minute = now // _MINUTE
    buckets = range(minute - _WINDOW_SECONDS // _MINUTE + 1, minute + 1)
    counts = await asyncio.gather(
        *(
            kv.add(pk, amount if bucket == minute else 0, _WINDOW_SECONDS, sk=str(bucket))
            for bucket in buckets
        )
    )
    return sum(counts)


async def _give_back(pk: str, now: int) -> None:
    await kv.add(pk, -1, _WINDOW_SECONDS, sk=str(now // _MINUTE))


def conversation_hash(conversation_id: uuid.UUID) -> str:
    """A short, stable stand-in for the id in the grant trail."""
    return hashlib.sha256(str(conversation_id).encode()).hexdigest()[:16]


async def _count_interview(conversation_id: uuid.UUID, turn_seq: int, now: int) -> str | None:
    """The interview's own caps. The cap that refused, or None."""
    settings = get_settings()
    cid = str(conversation_id)
    if not await kv.set_if_absent(
        f"voice:outstanding:{cid}", "1", settings.voice_stream_url_ttl_seconds
    ):
        return "outstanding"
    in_minute = await kv.add(
        f"voice:minute:{cid}", 1, _MINUTE - now % _MINUTE, sk=str(now // _MINUTE)
    )
    if in_minute > settings.voice_stream_per_minute:
        return "per_minute"
    for_turn = await kv.add(
        f"voice:turn_grants:{cid}", 1, _COUNTER_TTL_SECONDS, sk=str(turn_seq)
    )
    if for_turn > settings.voice_stream_grants_per_turn:
        return "per_turn"
    in_interview = await kv.add(f"voice:grants:{cid}", 1, _COUNTER_TTL_SECONDS)
    if in_interview > settings.voice_stream_grants_per_interview:
        return "per_interview"
    seconds = await kv.add(
        f"voice:seconds:{cid}", settings.voice_stream_max_seconds, _COUNTER_TTL_SECONDS
    )
    if seconds > settings.voice_stream_minutes_per_interview * 60:
        return "minutes"
    return None


async def _count(conversation_id: uuid.UUID, tenant_id: uuid.UUID, turn_seq: int) -> str | None:
    """Take one grant against every cap, the account and the tenant first. The
    cap that refused it, or None; a refusal gives back what it took from the
    account and the tenant. Raises `kv.KvUnavailable` when the store cannot
    answer."""
    settings = get_settings()
    now = int(_clock())
    tenant_key = f"{_TENANT_KEY}:{tenant_id}"
    if await _window(_ACCOUNT_KEY, now, 1) > settings.voice_stream_account_grants_per_10_minutes:
        await _give_back(_ACCOUNT_KEY, now)
        return "account"
    if await _window(tenant_key, now, 1) > settings.voice_stream_tenant_grants_per_10_minutes:
        await _give_back(tenant_key, now)
        await _give_back(_ACCOUNT_KEY, now)
        return "tenant"
    refused = await _count_interview(conversation_id, turn_seq, now)
    if refused is not None:
        await _give_back(tenant_key, now)
        await _give_back(_ACCOUNT_KEY, now)
        return refused
    await kv.set(_turn_key(conversation_id), "1", _COUNTER_TTL_SECONDS, sk=str(turn_seq))
    return None


async def issue_transcribe(
    conversation_id: uuid.UUID, tenant_id: uuid.UUID, turn_seq: int
) -> StreamGrant:
    """One Amazon Transcribe stream URL for this interview's open turn.

    Raises `VoiceStreamBusy` past a cap and `VoiceStreamUnavailable` when the
    grant cannot be counted or signed. The caller has already checked that the
    interview is the candidate's own and answerable, and that streaming is on.
    """
    settings = get_settings()
    try:
        refused = await _count(conversation_id, tenant_id, turn_seq)
    except kv.KvUnavailable as exc:
        logger.warning(
            "voice_stream.store_unavailable conversation_id=%s err=%s",
            conversation_id, type(exc).__name__,
        )
        raise VoiceStreamUnavailable("the voice counters cannot be read") from exc
    if refused is not None:
        logger.warning("voice_stream.refused conversation_id=%s cap=%s", conversation_id, refused)
        raise VoiceStreamBusy(refused)
    ttl = settings.voice_stream_url_ttl_seconds
    url = await asyncio.to_thread(
        presign, settings.transcribe_region, settings.transcribe_language_code, ttl
    )
    logger.info(
        "voice_transcribe_grant conversation_hash=%s turn_seq=%d",
        conversation_hash(conversation_id), turn_seq,
    )
    return StreamGrant(
        url=url,
        expires_at=datetime.now(timezone.utc) + timedelta(seconds=ttl),
        max_seconds=settings.voice_stream_max_seconds,
        language_code=settings.transcribe_language_code,
        sample_rate=SAMPLE_RATE,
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

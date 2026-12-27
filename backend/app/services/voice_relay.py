"""The Sarvam AI streaming relay for spoken answers (AI_INTERVIEW_DESIGN 7.1).

Sarvam's realtime speech to text has no short-lived browser token and a Lambda
function URL cannot hold a WebSocket, so the backend relays:

* `POST voice/stream` writes a single-use relay session here (`create_session`).
* The browser posts 250 ms PCM16 chunks to the audio route (`append_chunk`);
  each lands in the short-lived store (`core/kv.py`) for at most 120 s.
* The voice-relay function serves the events route: it claims the session once
  (`claim`), opens Sarvam with the key in a header, forwards the chunks in
  order and streams NDJSON lines back (`stream_events`).

HELD FOR THE REVIEW, THEN DELETED (Final Build Document section 5). Each chunk
the relay forwards is also kept, under the conversation and turn
(`held_pk`), so a line the candidate marks "Heard wrongly" can be changed
into text once more (`transcribe_held`). `voice_audio.close_review` deletes
every held chunk once the review ends; the store's expiry, `HELD_TTL_SECONDS`,
is only the backstop if that deletion never runs.

The key, the provider URL, audio and transcripts are never logged. A relay
failure the client should recover from on Amazon Transcribe ends the stream
with `{"type": "error", "fallback": true}` and logs one `voice_provider_fallback`
line with a reason code; three such failures in five minutes put Sarvam in a
five-minute cool-down, during which `pick_provider` answers Transcribe.
"""
from __future__ import annotations

import asyncio
import base64
import contextlib
import hashlib
import hmac
import json
import logging
import secrets
import time
import uuid
from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import Any, Literal
from urllib.parse import urlencode

from websockets.asyncio.client import ClientConnection, connect
from websockets.exceptions import ConnectionClosed, InvalidStatus, WebSocketException

from app.core import kv
from app.core.config import get_settings

logger = logging.getLogger(__name__)

# The websockets library logs handshake headers (the key) at DEBUG. Its
# connection gets this logger instead: outside the logging tree, so no config
# can turn it on, and above every level, so nothing is ever formatted.
_SOCKET_LOGGER = logging.Logger("voice_relay.socket", level=logging.CRITICAL + 1)

Provider = Literal["sarvam", "transcribe"]

SAMPLE_RATE = 16000
#: Sarvam's own ceiling for one audio message, and the audio route's.
MAX_CHUNK_BYTES = 16000
CHUNKS_PER_SECOND = 4
CHUNK_TTL_SECONDS = 120
TOKEN_TTL_SECONDS = 60
POLL_SECONDS = 0.1
PING_SECONDS = 5.0
NO_AUDIO_SECONDS = 20.0
DRAIN_SECONDS = 2.0
CONNECT_TIMEOUT_SECONDS = 5.0
FAILURE_WINDOW_SECONDS = 300
FAILURE_LIMIT = 3
COOLDOWN_SECONDS = 300

#: 10 ms of PCM16: the smallest audio chunk taken.
MIN_CHUNK_BYTES = 320
#: How often the relay checks that its session is still the open one.
SESSION_CHECK_SECONDS = 1.0

#: The stored value of the end marker. Three characters is never base64 output.
END_MARKER = "end"

#: Failures no candidate can cause with what they send: only these count
#: towards the cool-down. Every other fallback is logged and not counted.
COOLDOWN_REASONS = frozenset({"connect_failed", "auth", "quota", "provider_internal"})

_PREFIX = "voice-relay"
_META = "meta"
_TOKEN = "token"
_COOLDOWN_KEY = f"{_PREFIX}:cooldown"
#: How long the record that a turn's audio was forwarded is kept: as long as
#: the interview's voice counters (`voice_stream`).
USED_TTL_SECONDS = 6 * 3600
#: How long a relay failure the server saw lets its turn fall back to Transcribe.
FAILED_TTL_SECONDS = 120
#: The backstop expiry of a held chunk: the conversation (90 minutes), two
#: returns within 24 hours, and the review. The review deletes them first.
HELD_TTL_SECONDS = 26 * 3600
#: How many held chunks one read takes.
HELD_PAGE = 500


class SessionNotFound(Exception):
    """No open relay session for this conversation and candidate."""


class ChunkRefused(Exception):
    """A chunk outside the session's caps."""


@dataclass(frozen=True)
class RelaySession:
    session_id: str
    conversation_id: str
    user_id: str
    turn_seq: int
    max_seconds: int


@dataclass(frozen=True)
class _Failure:
    reason: str
    fallback: bool


def _session_pk(session_id: str) -> str:
    return f"{_PREFIX}:{session_id}"


def _audio_pk(session_id: str) -> str:
    return f"{_PREFIX}:{session_id}:audio"


def _open_pk(conversation_id: str, user_id: str) -> str:
    """Which relay session is the open one for this candidate and conversation."""
    return f"{_PREFIX}:open:{conversation_id}:{user_id}"


def held_pk(conversation_id: str, turn_seq: int) -> str:
    """Where the chunks of one turn's spoken answer are held for the review."""
    return f"voice-held:{conversation_id}:{turn_seq}"


def held_index_pk(conversation_id: str) -> str:
    """Every turn of the conversation that has held audio, one item each."""
    return f"voice-held-index:{conversation_id}"


def _closed_turn_pk(conversation_id: str, turn_seq: int) -> str:
    return f"voice-turn-closed:{conversation_id}:{turn_seq}"


def _open_conversation_pk(conversation_id: str) -> str:
    """The relay session open on this conversation, whoever opened it."""
    return f"{_PREFIX}:open-conversation:{conversation_id}"


def _digest(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def used_key(conversation_id: str, turn_seq: int) -> str:
    """Set once the relay forwarded audio for this turn (`voice_stream.was_spoken_for_turn`)."""
    return f"voice:used:{conversation_id}:{turn_seq}"


def uncertain_key(conversation_id: str, turn_seq: int) -> str:
    """The final segments of this turn the recogniser was unsure of
    (`VOICE_UNCERTAIN_SPANS`), for the grader to read leniently."""
    return f"voice:uncertain:{conversation_id}:{turn_seq}"


#: A final segment whose recogniser confidence is below this is uncertain.
UNCERTAIN_BELOW = 0.6
#: The most uncertain segments kept for one turn.
MAX_UNCERTAIN = 20


def _uncertain(message: dict[str, Any]) -> bool:
    """Whether a final carries a recogniser confidence below `UNCERTAIN_BELOW`.
    shortcut: reads a top-level numeric `confidence` only; the provider's
    field is not verified live, so a final without one is never uncertain."""
    confidence = message.get("confidence")
    return isinstance(confidence, (int, float)) and not isinstance(confidence, bool) and confidence < UNCERTAIN_BELOW


async def take_uncertain(conversation_id: uuid.UUID, turn_seq: int) -> list[str]:
    """This turn's uncertain segments, taken once. [] when there are none or
    the store cannot answer (logged)."""
    try:
        raw = await kv.get_and_delete(uncertain_key(str(conversation_id), turn_seq))
    except kv.KvUnavailable:
        logger.warning("voice_relay.uncertain_unknown reason=store_unavailable")
        return []
    try:
        found = json.loads(raw) if raw else []
    except ValueError:
        return []
    return [str(text) for text in found if isinstance(text, str)] if isinstance(found, list) else []


async def _keep_uncertain(relay: RelaySession, segments: list[str]) -> None:
    """Add this session's uncertain segments to its turn's record. The text
    lives in the store as long as the turn's voice records, never in a log."""
    if not segments or not get_settings().voice_uncertain_spans:
        return
    key = uncertain_key(relay.conversation_id, relay.turn_seq)
    try:
        held = json.loads(await kv.get(key) or "[]")
        await kv.set(key, json.dumps([*held, *segments][-MAX_UNCERTAIN:], ensure_ascii=False), USED_TTL_SECONDS)
    except (kv.KvUnavailable, ValueError) as exc:
        logger.warning("voice_relay.uncertain_not_kept reason=%s", type(exc).__name__)


def failed_key(conversation_id: str, turn_seq: int) -> str:
    """Set when the relay itself saw this turn's session fail (`_fail`)."""
    return f"voice:failed:{conversation_id}:{turn_seq}"


async def take_failure(conversation_id: uuid.UUID, turn_seq: int) -> bool:
    """Whether the relay saw this turn's session fail, taken once. False,
    logged, when the store cannot answer."""
    try:
        return await kv.get_and_delete(failed_key(str(conversation_id), turn_seq)) is not None
    except kv.KvUnavailable:
        logger.warning("voice_relay.failure_unknown reason=store_unavailable")
        return False


def max_chunks(max_seconds: int) -> int:
    return max_seconds * CHUNKS_PER_SECOND


# ---------------------------------------------------------------------------
# Provider choice and cool-down

async def sarvam_cooling_down() -> bool:
    return await kv.get(_COOLDOWN_KEY) is not None


async def pick_provider(requested: Provider | None) -> Provider:
    """Sarvam unless the client asks for Transcribe, Sarvam is off, or Sarvam is
    in its cool-down. A store that cannot answer means the relay cannot carry
    audio either, so that is Transcribe too, logged."""
    if requested == "transcribe" or not get_settings().sarvam_enabled:
        return "transcribe"
    try:
        cooling = await sarvam_cooling_down()
    except kv.KvUnavailable:
        logger.warning("voice_provider_fallback reason=store_unavailable")
        return "transcribe"
    if cooling:
        logger.info("voice_relay.cooldown provider=transcribe")
        return "transcribe"
    return "sarvam"


def _window() -> int:
    # shortcut: fixed five-minute buckets, so three failures that straddle a
    # bucket edge do not trip; use a sliding window if that ever matters.
    return int(time.time()) // FAILURE_WINDOW_SECONDS


async def record_failure(reason: str, user_id: str) -> None:
    """One relay failure the client falls back from, always logged.

    Only a failure in COOLDOWN_REASONS counts towards the cool-down, and each
    candidate counts once per window, so Sarvam cools down only when three
    different candidates hit a provider-side failure within the window."""
    logger.warning("voice_provider_fallback reason=%s", reason)
    if reason not in COOLDOWN_REASONS:
        return
    window = _window()
    try:
        first = await kv.set_if_absent(
            f"{_PREFIX}:failed:{window}", "1", 2 * FAILURE_WINDOW_SECONDS, sk=user_id
        )
        if not first:
            return
        failures = await kv.add(f"{_PREFIX}:failures:{window}", 1, 2 * FAILURE_WINDOW_SECONDS)
        if failures >= FAILURE_LIMIT:
            await kv.set(_COOLDOWN_KEY, "1", COOLDOWN_SECONDS)
            logger.warning("voice_relay.cooldown_started failures=%d", failures)
    except kv.KvUnavailable:
        logger.warning("voice_relay.cooldown_unrecorded reason=store_unavailable")


def record_client_fallback(code: str | None) -> None:
    """The browser fell back on a failure only it saw (the events stream did
    not open, an audio post failed). Logged with the alarmed line; never
    counted towards the cool-down, since a candidate can report anything."""
    logger.warning("voice_provider_fallback reason=client code=%s", code or "-")


# ---------------------------------------------------------------------------
# Sessions and chunks

async def create_session(
    conversation_id: uuid.UUID, user_id: uuid.UUID, turn_seq: int, max_seconds: int
) -> tuple[RelaySession, str]:
    """A new relay session and its single-use events token. It replaces the
    candidate's previous session on this conversation, which is closed."""
    relay = RelaySession(
        session_id=uuid.uuid4().hex,
        conversation_id=str(conversation_id),
        user_id=str(user_id),
        turn_seq=turn_seq,
        max_seconds=max_seconds,
    )
    token = secrets.token_urlsafe(32)
    pk = _session_pk(relay.session_id)
    meta = json.dumps({
        "conversation_id": relay.conversation_id,
        "user_id": relay.user_id,
        "turn_seq": relay.turn_seq,
        "max_seconds": relay.max_seconds,
    })
    # Open for the whole stream plus the token's window to be claimed in.
    lifetime = max_seconds + TOKEN_TTL_SECONDS
    await kv.set(pk, meta, lifetime, sk=_META)
    await kv.set(pk, _digest(token), TOKEN_TTL_SECONDS, sk=_TOKEN)
    pointer = _open_pk(relay.conversation_id, relay.user_id)
    previous = await kv.get(pointer)
    await kv.set(pointer, relay.session_id, lifetime)
    await kv.set(_open_conversation_pk(relay.conversation_id), relay.session_id, lifetime)
    # Closing the previous one only frees its storage early: the pointer alone
    # already refuses it everywhere (`_open_session`).
    if previous is not None and previous != relay.session_id:
        await close_session(previous)
    return relay, token


async def _open_session(session_id: str) -> RelaySession | None:
    """The session, only while it is the candidate's current one on its
    conversation. The pointer is authoritative: two grants that raced each
    other both wrote a record, and only the one the pointer names is open."""
    raw = await kv.get(_session_pk(session_id), sk=_META)
    if raw is None:
        return None
    relay = RelaySession(session_id=session_id, **json.loads(raw))
    if await kv.get(_open_pk(relay.conversation_id, relay.user_id)) != session_id:
        return None
    return relay


async def claim(session_id: str, token: str) -> RelaySession | None:
    """The open session, once: the token is gone after the first claim, right
    or wrong (only the holder of the events URL knows the session id)."""
    stored = await kv.get_and_delete(_session_pk(session_id), sk=_TOKEN)
    if stored is None or not hmac.compare_digest(stored, _digest(token)):
        return None
    return await _open_session(session_id)


async def append_chunk(
    session_id: str,
    conversation_id: uuid.UUID,
    user_id: uuid.UUID,
    seq: int,
    body: bytes,
    end: bool,
) -> None:
    """Store one chunk (or the end marker) for the relay to forward.

    SessionNotFound for anyone but the session's own candidate and
    conversation, or a session that has closed. A repeated sequence number is
    a retry and changes nothing."""
    relay = await _open_session(session_id)
    if (
        relay is None
        or relay.conversation_id != str(conversation_id)
        or relay.user_id != str(user_id)
    ):
        raise SessionNotFound
    if seq < 0 or seq > max_chunks(relay.max_seconds):
        raise ChunkRefused("sequence outside the session")
    if len(body) > MAX_CHUNK_BYTES:
        raise ChunkRefused("chunk too large")
    if end:
        if body:
            raise ChunkRefused("the end marker carries no audio")
    elif len(body) < MIN_CHUNK_BYTES or len(body) % 2:
        raise ChunkRefused("a chunk is whole PCM16 samples, at least 10 ms")
    value = END_MARKER if end else base64.b64encode(body).decode()
    await kv.set_if_absent(_audio_pk(session_id), value, CHUNK_TTL_SECONDS, sk=f"{seq:06d}")


async def close_session(session_id: str) -> None:
    """Close the session and drop any audio still held."""
    try:
        await kv.delete_prefix(_session_pk(session_id), "")
        await kv.delete_prefix(_audio_pk(session_id), "")
    except kv.KvUnavailable:
        # The items expire within CHUNK_TTL_SECONDS on their own.
        logger.warning("voice_relay.close_incomplete reason=store_unavailable")


# ---------------------------------------------------------------------------
# The relay

def _provider_url() -> str:
    settings = get_settings()
    query = urlencode({
        "language_code": settings.sarvam_language_code,
        "model": settings.sarvam_model,
        "mode": settings.sarvam_mode,
        "sample_rate": SAMPLE_RATE,
        "encoding": "linear16",
    })
    return f"{settings.sarvam_stream_url}?{query}"


def _close_failure(code: int | None) -> _Failure | None:
    """What a provider close means. None is a normal end."""
    if code in (1000, 1001):
        return None
    if code == 1003:
        return _Failure("quota", True)
    if code == 1008:
        return _Failure("no_audio", False)
    if code == 1011:
        return _Failure("provider_internal", True)
    return _Failure("connection_lost", True)


async def _listen(
    ws: ClientConnection, out: asyncio.Queue[dict[str, Any]], uncertain: list[str] | None = None,
) -> _Failure | None:
    """Map provider events to lines until the provider ends. None is a normal end.
    A final the recogniser was unsure of is also kept in `uncertain`; the
    line sent to the browser carries the text only, never the confidence."""
    try:
        async for raw in ws:
            if not isinstance(raw, str):
                continue
            try:
                message = json.loads(raw)
            except json.JSONDecodeError:
                return _Failure("bad_message", True)
            event = message.get("event")
            if event in ("transcript.partial", "transcript.final"):
                text = str(message.get("text") or "")
                if text.strip():
                    kind = "partial" if event == "transcript.partial" else "final"
                    out.put_nowait({"type": kind, "text": text})
                    if kind == "final" and uncertain is not None and _uncertain(message):
                        uncertain.append(" ".join(text.split()))
            elif event == "error":
                code = str(message.get("code") or "unknown")
                if code == "invalid_subscription_key":
                    return _Failure("auth", True)
                if message.get("is_fatal"):
                    return _Failure(f"provider_{code}", True)
                logger.info("voice_relay.provider_notice code=%s", code)
            elif event == "session.end":
                return None
    except ConnectionClosed as exc:
        return _close_failure(exc.rcvd.code if exc.rcvd else None)
    return None


async def _pump(ws: ClientConnection, relay: RelaySession) -> str:
    """Forward the stored chunks in sequence order. Returns why it stopped:
    `end` (the client's marker), `max_length`, `no_audio` or `superseded` (a
    newer grant closed this session)."""
    loop = asyncio.get_running_loop()
    started = last_audio = checked = loop.time()
    after, expected = "", 0
    pk = _audio_pk(relay.session_id)
    held, stamp = held_pk(relay.conversation_id, relay.turn_seq), f"{int(time.time() * 1000):013d}"
    while True:
        now = loop.time()
        if now - started >= relay.max_seconds:
            return "max_length"
        if now - last_audio >= NO_AUDIO_SECONDS:
            return "no_audio"
        if now - checked >= SESSION_CHECK_SECONDS:
            checked = now
            if await _open_session(relay.session_id) is None:
                return "superseded"
            if await kv.get(_closed_turn_pk(relay.conversation_id, relay.turn_seq)) is not None:
                return "superseded"
        for sk, value in await kv.items_after(pk, after, 20):
            if int(sk) != expected:
                break  # a gap: wait for the missing chunk
            after, expected = sk, expected + 1
            if value == END_MARKER:
                return "end"
            await ws.send(json.dumps({"event": "audio_input", "audio": value}))
            if expected == 1:
                # The index names every turn with held audio, so the deletion finds them all.
                await kv.set(held_index_pk(relay.conversation_id), "1", HELD_TTL_SECONDS, sk=f"{relay.turn_seq:06d}")
            await kv.set(held, value, HELD_TTL_SECONDS, sk=f"{stamp}:{expected - 1:06d}")
            if expected == 1:
                await kv.set(used_key(relay.conversation_id, relay.turn_seq), "1", USED_TTL_SECONDS)
            last_audio = loop.time()
        await asyncio.sleep(POLL_SECONDS)


async def _connect() -> ClientConnection:
    return await connect(
        _provider_url(),
        additional_headers={"api-subscription-key": get_settings().sarvam_api_key.strip()},
        open_timeout=CONNECT_TIMEOUT_SECONDS,
        logger=_SOCKET_LOGGER,
    )


async def _drive(
    relay: RelaySession, out: asyncio.Queue[dict[str, Any]], uncertain: list[str] | None = None,
) -> None:
    """Run one relay session, ending `out` with exactly one `end` or `error`."""
    try:
        ws = await _connect()
    except InvalidStatus as exc:
        status = exc.response.status_code
        reason = "auth" if status in (401, 403) else "quota" if status == 429 else "connect_failed"
        await _fail(out, relay, _Failure(reason, True))
        return
    except (OSError, TimeoutError, WebSocketException):
        await _fail(out, relay, _Failure("connect_failed", True))
        return
    async with ws:
        listen = asyncio.create_task(_listen(ws, out, uncertain))
        pump = asyncio.create_task(_pump(ws, relay))
        try:
            await asyncio.wait({listen, pump}, return_when=asyncio.FIRST_COMPLETED)
            if pump.done():
                failure = _pump_failure(pump)
                if failure is not None:
                    listen.cancel()
                    await _fail(out, relay, failure)
                    return
                with contextlib.suppress(ConnectionClosed):
                    await ws.send(json.dumps({"event": "end"}))
                # The candidate stopped: finals still on their way are kept, and
                # a provider error now changes nothing for them.
                with contextlib.suppress(TimeoutError):
                    await asyncio.wait_for(listen, DRAIN_SECONDS)
                reason = pump.result()
                out.put_nowait({"type": "end", "reason": reason})
                return
            pump.cancel()
            # Sarvam ends a session only after our end, so any end before it is a fault.
            failure = listen.result() or _Failure("provider_closed", True)
            if failure.fallback:
                await _fail(out, relay, failure)
            else:
                out.put_nowait({"type": "error", "fallback": False, "reason": failure.reason})
        finally:
            for task in (listen, pump):
                task.cancel()


def _pump_failure(pump: asyncio.Task[str]) -> _Failure | None:
    exc = pump.exception()
    if exc is None:
        return None
    if isinstance(exc, kv.KvUnavailable):
        return _Failure("store_unavailable", True)
    if isinstance(exc, ConnectionClosed):
        return _close_failure(exc.rcvd.code if exc.rcvd else None) or _Failure("connection_lost", True)
    raise exc


async def _fail(
    out: asyncio.Queue[dict[str, Any]], relay: RelaySession, failure: _Failure
) -> None:
    await record_failure(failure.reason, relay.user_id)
    try:
        await kv.set(failed_key(relay.conversation_id, relay.turn_seq), failure.reason, FAILED_TTL_SECONDS)
    except kv.KvUnavailable:
        logger.warning("voice_relay.failure_not_recorded reason=store_unavailable")
    out.put_nowait({"type": "error", "fallback": True, "reason": failure.reason})


def _line(payload: dict[str, Any]) -> bytes:
    return (json.dumps(payload, ensure_ascii=False) + "\n").encode()


async def stream_events(relay: RelaySession) -> AsyncIterator[bytes]:
    """The NDJSON lines of one claimed session: partials, finals, a ping every
    5 s, then one `end` or `error`. The session is closed however it ends,
    including when the browser goes away."""
    out: asyncio.Queue[dict[str, Any]] = asyncio.Queue()
    uncertain: list[str] = []
    driver = asyncio.create_task(_drive(relay, out, uncertain))
    try:
        while True:
            try:
                payload = await asyncio.wait_for(out.get(), PING_SECONDS)
            except TimeoutError:
                if driver.done() and out.empty():
                    # The driver ended without its last line: an unexpected error.
                    exc = driver.exception()
                    logger.error(
                        "voice_relay.crashed err=%s", type(exc).__name__ if exc else "no_line"
                    )
                    await record_failure("relay_error", relay.user_id)
                    yield _line({"type": "error", "fallback": True, "reason": "relay_error"})
                    return
                yield _line({"type": "ping"})
                continue
            yield _line(payload)
            if payload["type"] in ("end", "error"):
                return
    finally:
        driver.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await driver
        await _keep_uncertain(relay, uncertain)
        await close_session(relay.session_id)


# ---------------------------------------------------------------------------
# The held audio of the review

async def held_chunks(conversation_id: str, turn_seq: int) -> list[str]:
    """The held chunks of one turn's spoken answer, in the order spoken."""
    pk, after = held_pk(conversation_id, turn_seq), ""
    chunks: list[str] = []
    while True:
        page = await kv.items_after(pk, after, HELD_PAGE)
        if not page:
            return chunks
        chunks.extend(value for _sk, value in page)
        after = page[-1][0]


async def close_turn(conversation_id: str, turn_seq: int) -> None:
    """The turn is answered: a relay still forwarding its audio stops, and
    holds nothing more."""
    await kv.set(_closed_turn_pk(conversation_id, turn_seq), "1", HELD_TTL_SECONDS)


async def close_conversation(conversation_id: str) -> None:
    """Close the relay session open on this conversation, before a deletion."""
    pointer = _open_conversation_pk(conversation_id)
    session_id = await kv.get(pointer)
    if session_id is not None:
        await close_session(session_id)
        await kv.delete(pointer)


async def held_turns(conversation_id: str) -> list[int]:
    """Every turn the index says has held audio."""
    pk, after = held_index_pk(conversation_id), ""
    turns: list[int] = []
    while True:
        page = await kv.items_after(pk, after, HELD_PAGE)
        if not page:
            return turns
        turns.extend(int(sk) for sk, _value in page)
        after = page[-1][0]


async def delete_held(conversation_id: str, turns: list[int]) -> dict[str, int]:
    """Close the open relay session, then delete the held chunks of these
    turns and of every turn the index names, then the index. Returns how many
    chunks each turn had (a turn with none is left out)."""
    await close_conversation(conversation_id)
    every = sorted({*turns, *await held_turns(conversation_id)})
    counts = {str(turn): await kv.delete_prefix(held_pk(conversation_id, turn), "") for turn in every}
    await kv.delete_prefix(held_index_pk(conversation_id), "")
    return {turn: count for turn, count in counts.items() if count}


async def transcribe_held(conversation_id: str, turn_seq: int) -> str | None:
    """Change one turn's held audio into text once more, with Sarvam. None
    when there is no audio or the provider failed (logged with a reason,
    never the audio or the text)."""
    chunks = await held_chunks(conversation_id, turn_seq)
    if not chunks:
        return None
    out: asyncio.Queue[dict[str, Any]] = asyncio.Queue()
    try:
        ws = await _connect()
        async with ws:
            listen = asyncio.create_task(_listen(ws, out))
            for value in chunks:
                await ws.send(json.dumps({"event": "audio_input", "audio": value}))
            await ws.send(json.dumps({"event": "end"}))
            failure = await asyncio.wait_for(listen, CONNECT_TIMEOUT_SECONDS + len(chunks) / CHUNKS_PER_SECOND)
    except (OSError, TimeoutError, WebSocketException) as exc:
        logger.warning("voice_relay.recheck_failed reason=%s", type(exc).__name__)
        return None
    if failure is not None:
        logger.warning("voice_relay.recheck_failed reason=%s", failure.reason)
        return None
    finals = []
    while not out.empty():
        line = out.get_nowait()
        if line.get("type") == "final":
            finals.append(str(line["text"]).strip())
    return " ".join(part for part in finals if part) or None

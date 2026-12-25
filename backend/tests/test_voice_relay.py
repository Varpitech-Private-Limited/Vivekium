"""The Sarvam relay (`services/voice_relay.py`, `api/voice_relay.py`), against
DynamoDB Local and a fake Sarvam WebSocket server on localhost.

No real Sarvam call is made here: the fake speaks the protocol the coordinator
measured live on 2026-12-25 (session.begin, transcript.partial/final, error,
session.end, close codes 1003/1008/1011).
"""
from __future__ import annotations

import asyncio
import base64
import json
import logging
import uuid
from collections.abc import AsyncIterator, Awaitable, Callable

import httpx
import pytest
from websockets.asyncio.server import ServerConnection, serve

from app.core import kv
from app.core.config import get_settings
from app.main import app
from app.services import voice_relay
from tests.candidate_session import (
    CandidateSession,
    close_candidate_session,
    create_candidate_session,
)
from tests.portal_fixtures import engine_and_factory

pytestmark = pytest.mark.usefixtures("state_table")

TEST_KEY = "sk_test_relay_key_never_logged_0123456789"

Handler = Callable[[ServerConnection], Awaitable[None]]

# The fake server's own DEBUG log prints the headers it received, the key
# included. It is test scaffolding, so it is kept out of the records the
# assertions read: only the relay's own logging is under test.
_SERVER_LOG = logging.Logger("fake_sarvam", level=logging.CRITICAL + 1)


@pytest.fixture(autouse=True)
async def _clean_cooldown() -> AsyncIterator[None]:
    async def clean() -> None:
        window = voice_relay._window()  # noqa: SLF001
        await kv.delete(voice_relay._COOLDOWN_KEY)  # noqa: SLF001
        await kv.delete(f"voice-relay:failures:{window}")
        await kv.delete_prefix(f"voice-relay:failed:{window}", "")

    await clean()
    yield
    await clean()


@pytest.fixture
def fast(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(voice_relay, "POLL_SECONDS", 0.02)
    monkeypatch.setattr(voice_relay, "PING_SECONDS", 0.2)
    monkeypatch.setattr(voice_relay, "DRAIN_SECONDS", 0.5)
    monkeypatch.setattr(voice_relay, "CONNECT_TIMEOUT_SECONDS", 1.0)


def _use_provider(monkeypatch: pytest.MonkeyPatch, url: str, key: str = TEST_KEY) -> None:
    settings = get_settings().model_copy(
        update={"sarvam_api_key": key, "sarvam_stream_url": url, "voice_primary_provider": "sarvam"}
    )
    monkeypatch.setattr(voice_relay, "get_settings", lambda: settings)


async def _fake_sarvam(handler: Handler, monkeypatch: pytest.MonkeyPatch, seen: dict):
    async def wrapped(ws: ServerConnection) -> None:
        seen["key"] = ws.request.headers.get("api-subscription-key")
        seen["path"] = ws.request.path
        await handler(ws)

    server = await serve(wrapped, "127.0.0.1", 0, logger=_SERVER_LOG)
    port = server.sockets[0].getsockname()[1]
    _use_provider(monkeypatch, f"ws://127.0.0.1:{port}/speech-to-text-realtime/ws")
    return server


async def _session(max_seconds: int = 30):
    conversation, user = uuid.uuid4(), uuid.uuid4()
    relay, token = await voice_relay.create_session(conversation, user, 3, max_seconds)
    return relay, token, conversation, user


async def _post(relay, conversation, user, seq: int, body: bytes = b"", end: bool = False):
    await voice_relay.append_chunk(relay.session_id, conversation, user, seq, body, end)


async def _lines(relay) -> list[dict]:
    return [json.loads(raw) async for raw in voice_relay.stream_events(relay)]


def _pcm(i: int) -> bytes:
    return bytes([i % 256]) * 8000


# --------------------------------------------------------------------------- kv


async def test_items_after_reads_in_order_from_after_the_key_and_skips_expired() -> None:
    pk = f"test:{uuid.uuid4()}"
    for seq in (2, 0, 1, 3):
        await kv.set(pk, f"v{seq}", 60, sk=f"{seq:06d}")
    kv._client().put_item(  # noqa: SLF001
        TableName=kv._table(),  # noqa: SLF001
        Item={"pk": {"S": pk}, "sk": {"S": "000004"}, "v": {"S": "old"}, "expires_at": {"N": "1"}},
    )
    assert await kv.items_after(pk, "", 10) == [
        ("000000", "v0"), ("000001", "v1"), ("000002", "v2"), ("000003", "v3"),
    ]
    assert await kv.items_after(pk, "000001", 1) == [("000002", "v2")]
    assert await kv.items_after(pk, "000003", 10) == []


# ---------------------------------------------------------------- the session


async def test_a_session_is_claimed_once_and_a_wrong_or_reused_token_is_refused() -> None:
    relay, token, conversation, user = await _session()
    assert await voice_relay.claim(relay.session_id, "not-the-token-at-all") is None
    # A wrong guess burns the token: only the events URL's holder knows the id.
    assert await voice_relay.claim(relay.session_id, token) is None

    relay, token, conversation, user = await _session()
    claimed = await voice_relay.claim(relay.session_id, token)
    assert claimed == relay
    assert claimed.conversation_id == str(conversation) and claimed.user_id == str(user)
    assert await voice_relay.claim(relay.session_id, token) is None


async def test_chunk_caps_are_enforced() -> None:
    relay, _, conversation, user = await _session(max_seconds=2)
    await _post(relay, conversation, user, 0, _pcm(0))
    await _post(relay, conversation, user, 0, _pcm(9))  # a retry changes nothing
    stored = await kv.items_after(voice_relay._audio_pk(relay.session_id), "", 5)  # noqa: SLF001
    assert stored == [("000000", base64.b64encode(_pcm(0)).decode())]
    with pytest.raises(voice_relay.ChunkRefused):
        await _post(relay, conversation, user, 9, _pcm(1))  # 2 s is 8 chunks plus the end
    with pytest.raises(voice_relay.ChunkRefused):
        await _post(relay, conversation, user, 1, b"x" * (voice_relay.MAX_CHUNK_BYTES + 1))
    with pytest.raises(voice_relay.ChunkRefused):
        await _post(relay, conversation, user, 1, _pcm(1), end=True)
    with pytest.raises(voice_relay.ChunkRefused):
        await _post(relay, conversation, user, 1, b"")
    with pytest.raises(voice_relay.ChunkRefused):
        await _post(relay, conversation, user, 1, b"x" * (voice_relay.MIN_CHUNK_BYTES - 2))
    with pytest.raises(voice_relay.ChunkRefused):
        await _post(relay, conversation, user, 1, b"x" * 801)  # half a sample
    await _post(relay, conversation, user, 1, b"x" * voice_relay.MIN_CHUNK_BYTES)
    await _post(relay, conversation, user, 2, end=True)
    await voice_relay.close_session(relay.session_id)
    with pytest.raises(voice_relay.SessionNotFound):
        await _post(relay, conversation, user, 1, _pcm(1))
    assert await kv.items_after(voice_relay._audio_pk(relay.session_id), "", 5) == []  # noqa: SLF001


async def test_a_new_grant_closes_the_candidates_previous_session() -> None:
    conversation, user = uuid.uuid4(), uuid.uuid4()
    first, first_token = await voice_relay.create_session(conversation, user, 3, 30)
    other, other_token = await voice_relay.create_session(conversation, uuid.uuid4(), 3, 30)
    second, second_token = await voice_relay.create_session(conversation, user, 3, 30)
    with pytest.raises(voice_relay.SessionNotFound):
        await _post(first, conversation, user, 0, _pcm(0))
    assert await voice_relay.claim(first.session_id, first_token) is None
    await _post(second, conversation, user, 0, _pcm(0))
    assert await voice_relay.claim(second.session_id, second_token) == second
    # Another candidate's session on the same conversation is untouched.
    assert await voice_relay.claim(other.session_id, other_token) == other


async def test_of_two_interleaved_grants_only_the_pointers_session_is_open(monkeypatch, fast) -> None:
    """Both grants read the pointer before either writes it, so neither closes
    the other. The pointer's last writer is the only session that may claim,
    take audio or keep relaying."""
    conversation, user = uuid.uuid4(), uuid.uuid4()
    pointer = voice_relay._open_pk(str(conversation), str(user))  # noqa: SLF001
    arrived = 0
    both_read = asyncio.Event()
    real_get = kv.get

    async def get(pk: str, sk: str = kv.NO_SUB) -> str | None:
        nonlocal arrived
        value = await real_get(pk, sk)
        if pk == pointer and not both_read.is_set():
            arrived += 1
            if arrived == 2:
                both_read.set()
            await both_read.wait()
        return value

    monkeypatch.setattr(voice_relay.kv, "get", get)
    (a, a_token), (b, b_token) = await asyncio.gather(
        voice_relay.create_session(conversation, user, 3, 30),
        voice_relay.create_session(conversation, user, 3, 30),
    )
    monkeypatch.setattr(voice_relay.kv, "get", real_get)
    # Neither saw the other, so nothing was closed: the old check alone would pass both.
    assert await kv.get(voice_relay._session_pk(a.session_id), sk="meta") is not None  # noqa: SLF001
    assert await kv.get(voice_relay._session_pk(b.session_id), sk="meta") is not None  # noqa: SLF001

    current = await kv.get(pointer)
    (newer, newer_token), (older, older_token) = (
        ((a, a_token), (b, b_token)) if current == a.session_id else ((b, b_token), (a, a_token))
    )
    assert await voice_relay.claim(older.session_id, older_token) is None
    with pytest.raises(voice_relay.SessionNotFound):
        await _post(older, conversation, user, 0, _pcm(0))
    await _post(newer, conversation, user, 0, _pcm(0))
    assert await voice_relay.claim(newer.session_id, newer_token) == newer

    # A relay for the older session stops at its next check.
    monkeypatch.setattr(voice_relay, "SESSION_CHECK_SECONDS", 0.1)
    server = await _fake_sarvam(_quiet, monkeypatch, {})
    try:
        lines = await asyncio.wait_for(_lines(older), 5)
    finally:
        server.close()
    assert lines[-1] == {"type": "end", "reason": "superseded"}


async def test_a_running_relay_stops_when_a_newer_grant_supersedes_it(monkeypatch, fast) -> None:
    monkeypatch.setattr(voice_relay, "SESSION_CHECK_SECONDS", 0.1)
    server = await _fake_sarvam(_quiet, monkeypatch, {})
    try:
        relay, token, conversation, user = await _session()
        claimed = await voice_relay.claim(relay.session_id, token)

        async def supersede() -> None:
            await asyncio.sleep(0.3)
            await voice_relay.create_session(conversation, user, 3, 30)

        lines, _ = await asyncio.wait_for(asyncio.gather(_lines(claimed), supersede()), 5)
    finally:
        server.close()
    assert lines[-1] == {"type": "end", "reason": "superseded"}


# ------------------------------------------------------------------ the routes


@pytest.fixture
async def http() -> AsyncIterator[httpx.AsyncClient]:
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        yield client


@pytest.fixture
async def two_candidates() -> AsyncIterator[tuple[CandidateSession, CandidateSession]]:
    engine, factory = engine_and_factory()
    first = await create_candidate_session(factory)
    second = await create_candidate_session(factory)
    try:
        yield first, second
    finally:
        await close_candidate_session(factory, first)
        await close_candidate_session(factory, second)
        await engine.dispose()


def _audio_url(conversation, relay) -> str:
    return f"/api/v2/assessments/conversations/{conversation}/voice/sessions/{relay.session_id}/audio"


async def test_the_audio_route_is_404_to_anyone_but_the_sessions_candidate(http, two_candidates) -> None:
    owner, stranger = two_candidates
    conversation = uuid.uuid4()
    relay, _ = await voice_relay.create_session(conversation, owner.user_id, 3, 30)
    headers = {"X-Chunk-Seq": "0", "Content-Type": "application/octet-stream"}

    async def post(who: CandidateSession, url: str, body: bytes, **extra: str) -> int:
        http.cookies.clear()
        for name, value in who.cookies().items():
            http.cookies.set(name, value)
        return (await http.post(url, content=body, headers={**headers, **extra})).status_code

    assert await post(stranger, _audio_url(conversation, relay), _pcm(0)) == 404
    assert await post(owner, _audio_url(uuid.uuid4(), relay), _pcm(0)) == 404
    unknown = f"/api/v2/assessments/conversations/{conversation}/voice/sessions/{uuid.uuid4().hex}/audio"
    assert await post(owner, unknown, _pcm(0)) == 404

    assert await post(owner, _audio_url(conversation, relay), _pcm(0)) == 204
    assert await post(owner, _audio_url(conversation, relay), b"x" * 16001, **{"X-Chunk-Seq": "1"}) == 413
    assert await post(owner, _audio_url(conversation, relay), b"", **{"X-Chunk-Seq": "1", "X-Chunk-End": "1"}) == 204
    http.cookies.clear()
    assert (await http.post(_audio_url(conversation, relay), content=_pcm(0), headers=headers)).status_code == 401


async def test_the_events_route_claims_once_and_streams_ndjson(http, monkeypatch, fast) -> None:
    client = http
    seen: dict = {}

    async def handler(ws: ServerConnection) -> None:
        async for raw in ws:
            if json.loads(raw)["event"] == "end":
                await ws.send(json.dumps({"event": "transcript.final", "utterance_idx": 0, "text": "hello"}))
                await ws.send(json.dumps({"event": "session.end"}))
                return

    server = await _fake_sarvam(handler, monkeypatch, seen)
    try:
        relay, token, conversation, user = await _session()
        await _post(relay, conversation, user, 0, _pcm(0))
        await _post(relay, conversation, user, 1, end=True)
        url = f"/api/voice-relay/sessions/{relay.session_id}/events"
        # The token travels in a header, never the query string.
        assert (await client.get(url, params={"token": token})).status_code == 422
        response = await client.get(url, headers={"X-Voice-Token": token})
        assert response.status_code == 200
        assert response.headers["content-type"].startswith("application/x-ndjson")
        lines = [json.loads(line) for line in response.text.splitlines()]
        assert {"type": "final", "text": "hello"} in lines
        assert lines[-1] == {"type": "end", "reason": "end"}
        assert TEST_KEY not in response.text
        assert (await client.get(url, headers={"X-Voice-Token": token})).status_code == 404
    finally:
        server.close()


# -------------------------------------------------------------------- the relay


async def test_partials_and_finals_are_mapped_in_order_and_the_end_drains(monkeypatch, fast, caplog) -> None:
    caplog.set_level(logging.DEBUG)
    seen: dict = {"audio": []}

    async def handler(ws: ServerConnection) -> None:
        await ws.send(json.dumps({"event": "session.begin"}))
        async for raw in ws:
            message = json.loads(raw)
            if message["event"] == "audio_input":
                seen["audio"].append(base64.b64decode(message["audio"])[0])
                n = len(seen["audio"])
                await ws.send(json.dumps({"event": "transcript.partial", "utterance_idx": 0, "text": f"p{n}"}))
                if n == 2:
                    await ws.send(json.dumps({"event": "transcript.final", "utterance_idx": 0, "text": "నేను Python"}))
            elif message["event"] == "end":
                await ws.send(json.dumps({"event": "transcript.final", "utterance_idx": 1, "text": "tail"}))
                await ws.send(json.dumps({"event": "session.end"}))
                return

    server = await _fake_sarvam(handler, monkeypatch, seen)
    try:
        relay, token, conversation, user = await _session()
        # Posted out of order: the relay forwards in sequence order.
        await _post(relay, conversation, user, 2, _pcm(2))
        await _post(relay, conversation, user, 0, _pcm(0))
        await _post(relay, conversation, user, 1, _pcm(1))
        await _post(relay, conversation, user, 3, end=True)
        lines = await _lines(await voice_relay.claim(relay.session_id, token))
    finally:
        server.close()

    assert seen["key"] == TEST_KEY
    assert "model=saaras%3Av4" in seen["path"] and "mode=codemix" in seen["path"]
    assert "language_code=auto" in seen["path"] and "sample_rate=16000" in seen["path"]
    assert seen["audio"] == [0, 1, 2]
    texts = [line for line in lines if line["type"] in ("partial", "final")]
    assert texts == [
        {"type": "partial", "text": "p1"},
        {"type": "partial", "text": "p2"},
        {"type": "final", "text": "నేను Python"},
        {"type": "partial", "text": "p3"},
        {"type": "final", "text": "tail"},
    ]
    assert lines[-1] == {"type": "end", "reason": "end"}
    logged = "\n".join(record.getMessage() for record in caplog.records)
    assert TEST_KEY not in logged and "నేను" not in logged and "api.sarvam.ai" not in logged
    # The session is closed: no further audio is taken.
    with pytest.raises(voice_relay.SessionNotFound):
        await _post(relay, conversation, user, 4, _pcm(4))


async def _run_against(handler: Handler, monkeypatch, *, chunks: int = 1, end: bool = False,
                       max_seconds: int = 30) -> list[dict]:
    server = await _fake_sarvam(handler, monkeypatch, {})
    try:
        relay, token, conversation, user = await _session(max_seconds=max_seconds)
        for seq in range(chunks):
            await _post(relay, conversation, user, seq, _pcm(seq))
        if end:
            await _post(relay, conversation, user, chunks, end=True)
        return await _lines(await voice_relay.claim(relay.session_id, token))
    finally:
        server.close()


async def test_a_fatal_provider_error_ends_with_fallback(monkeypatch, fast, caplog) -> None:
    caplog.set_level(logging.DEBUG)

    async def handler(ws: ServerConnection) -> None:
        await ws.recv()
        await ws.send(json.dumps({"event": "error", "code": "invalid_request", "is_fatal": True,
                                  "message": "bad"}))
        await ws.wait_closed()

    lines = await _run_against(handler, monkeypatch)
    assert lines[-1] == {"type": "error", "fallback": True, "reason": "provider_invalid_request"}
    assert any("voice_provider_fallback reason=provider_invalid_request" in r.getMessage()
               for r in caplog.records)
    assert TEST_KEY not in "\n".join(r.getMessage() for r in caplog.records)


async def test_a_non_fatal_error_is_noted_and_the_stream_goes_on(monkeypatch, fast) -> None:
    async def handler(ws: ServerConnection) -> None:
        await ws.recv()
        await ws.send(json.dumps({"event": "error", "code": "chunk_too_large", "is_fatal": False}))
        await ws.send(json.dumps({"event": "transcript.final", "text": "still here"}))
        async for raw in ws:
            if json.loads(raw)["event"] == "end":
                await ws.send(json.dumps({"event": "session.end"}))
                return

    lines = await _run_against(handler, monkeypatch, end=True)
    assert {"type": "final", "text": "still here"} in lines
    assert lines[-1] == {"type": "end", "reason": "end"}


@pytest.mark.parametrize(
    ("code", "fallback", "reason"),
    [(1003, True, "quota"), (1011, True, "provider_internal"), (1008, False, "no_audio")],
)
async def test_provider_close_codes(monkeypatch, fast, code, fallback, reason) -> None:
    async def handler(ws: ServerConnection) -> None:
        await ws.recv()
        await ws.close(code, "closing")

    lines = await _run_against(handler, monkeypatch)
    assert lines[-1] == {"type": "error", "fallback": fallback, "reason": reason}


async def test_a_refused_key_or_an_unreachable_provider_falls_back(monkeypatch, fast, caplog) -> None:
    caplog.set_level(logging.DEBUG)

    async def refuse(connection, request):
        return connection.respond(403, "Forbidden\n")

    server = await serve(
        lambda ws: ws.wait_closed(), "127.0.0.1", 0, process_request=refuse, logger=_SERVER_LOG
    )
    port = server.sockets[0].getsockname()[1]
    try:
        _use_provider(monkeypatch, f"ws://127.0.0.1:{port}/ws")
        relay, token, _, _ = await _session()
        lines = await _lines(await voice_relay.claim(relay.session_id, token))
    finally:
        server.close()
    assert lines == [{"type": "error", "fallback": True, "reason": "auth"}]

    server = await serve(lambda ws: ws.wait_closed(), "127.0.0.1", 0, logger=_SERVER_LOG)
    port = server.sockets[0].getsockname()[1]
    server.close()
    await server.wait_closed()
    _use_provider(monkeypatch, f"ws://127.0.0.1:{port}/ws")
    relay, token, _, _ = await _session()
    lines = await _lines(await voice_relay.claim(relay.session_id, token))
    # A refused connection can take seconds on Windows; pings keep the stream open meanwhile.
    assert lines[-1] == {"type": "error", "fallback": True, "reason": "connect_failed"}
    assert all(line == {"type": "ping"} for line in lines[:-1])
    assert TEST_KEY not in "\n".join(r.getMessage() for r in caplog.records)


async def _quiet(ws: ServerConnection) -> None:
    async for raw in ws:
        if json.loads(raw)["event"] == "end":
            await ws.send(json.dumps({"event": "session.end"}))
            return


async def test_the_relay_stops_at_max_seconds(monkeypatch, fast) -> None:
    monkeypatch.setattr(voice_relay, "NO_AUDIO_SECONDS", 30.0)
    lines = await asyncio.wait_for(_run_against(_quiet, monkeypatch, max_seconds=1), 5)
    assert lines[-1] == {"type": "end", "reason": "max_length"}


async def test_the_relay_stops_after_no_audio_and_pings_meanwhile(monkeypatch, fast) -> None:
    monkeypatch.setattr(voice_relay, "NO_AUDIO_SECONDS", 0.6)
    monkeypatch.setattr(voice_relay, "PING_SECONDS", 0.1)
    lines = await asyncio.wait_for(_run_against(_quiet, monkeypatch, chunks=0), 5)
    assert {"type": "ping"} in lines
    assert lines[-1] == {"type": "end", "reason": "no_audio"}


# ------------------------------------------------------------------- cool-down


async def test_three_different_candidates_failing_put_sarvam_in_cooldown(monkeypatch) -> None:
    _use_provider(monkeypatch, "ws://127.0.0.1:9/ws")
    assert await voice_relay.pick_provider(None) == "sarvam"
    assert await voice_relay.pick_provider("transcribe") == "transcribe"
    users = [str(uuid.uuid4()) for _ in range(voice_relay.FAILURE_LIMIT)]
    for user in users[:-1]:
        await voice_relay.record_failure("quota", user)
    assert await voice_relay.pick_provider(None) == "sarvam"
    await voice_relay.record_failure("provider_internal", users[-1])
    assert await voice_relay.pick_provider(None) == "transcribe"


async def test_one_candidate_cannot_trip_the_cooldown(monkeypatch) -> None:
    _use_provider(monkeypatch, "ws://127.0.0.1:9/ws")
    user = str(uuid.uuid4())
    for reason in ("quota", "auth", "connect_failed", "provider_internal", "quota"):
        await voice_relay.record_failure(reason, user)
    assert await voice_relay.pick_provider(None) == "sarvam"


async def test_failures_a_candidate_can_cause_never_count(monkeypatch) -> None:
    _use_provider(monkeypatch, "ws://127.0.0.1:9/ws")
    for reason in (
        "provider_invalid_request", "provider_chunk_too_large", "no_audio",
        "connection_lost", "provider_closed", "bad_message", "store_unavailable", "relay_error",
    ):
        for _ in range(voice_relay.FAILURE_LIMIT):
            await voice_relay.record_failure(reason, str(uuid.uuid4()))
    assert await voice_relay.pick_provider(None) == "sarvam"


async def test_a_refused_key_message_is_an_auth_failure(monkeypatch, fast) -> None:
    async def handler(ws: ServerConnection) -> None:
        await ws.recv()
        await ws.send(json.dumps({"event": "error", "code": "invalid_subscription_key", "is_fatal": False}))
        await ws.wait_closed()

    lines = await _run_against(handler, monkeypatch)
    assert lines[-1] == {"type": "error", "fallback": True, "reason": "auth"}


async def test_no_key_means_transcribe(monkeypatch) -> None:
    _use_provider(monkeypatch, "ws://127.0.0.1:9/ws", key="")
    assert await voice_relay.pick_provider(None) == "transcribe"


# ------------------------------------------------------- use and rate limits


@pytest.mark.parametrize("chunks", [0, 2])
async def test_the_relay_records_that_a_turn_s_audio_was_forwarded(monkeypatch, fast, chunks) -> None:
    async def handler(ws: ServerConnection) -> None:
        async for raw in ws:
            if json.loads(raw)["event"] == "end":
                await ws.send(json.dumps({"event": "session.end"}))
                return

    server = await _fake_sarvam(handler, monkeypatch, {})
    try:
        relay, token, conversation, user = await _session()
        for seq in range(chunks):
            await _post(relay, conversation, user, seq, _pcm(seq))
        await _post(relay, conversation, user, chunks, end=True)
        await _lines(await voice_relay.claim(relay.session_id, token))
    finally:
        server.close()
    used = await kv.get(voice_relay.used_key(str(conversation), 3))
    assert (used is not None) is bool(chunks)


@pytest.fixture
def frozen_clock(monkeypatch):
    """One window for the whole test: the clock stands still (tokens stay valid)."""
    import time

    now = time.time()
    monkeypatch.setattr(time, "time", lambda: now)


async def test_the_events_route_is_limited_per_address_before_any_claim(http, monkeypatch, frozen_clock) -> None:
    from app.api import voice_relay as relay_api

    claims: list[str] = []

    async def _claim(session_id, token):
        claims.append(session_id)
        return None

    monkeypatch.setattr(voice_relay, "claim", _claim)
    address = f"203.0.113.{uuid.uuid4().int % 250}"
    url = f"/api/voice-relay/sessions/{uuid.uuid4().hex}/events"
    headers = {"X-Voice-Token": "t" * 32, "CloudFront-Viewer-Address": f"{address}:443"}
    codes = [(await http.get(url, headers=headers)).status_code for _ in range(relay_api.EVENTS_PER_MINUTE + 1)]
    assert codes == [404] * relay_api.EVENTS_PER_MINUTE + [429]
    assert len(claims) == relay_api.EVENTS_PER_MINUTE, "the refused request claimed nothing"


async def test_the_audio_route_is_limited_per_candidate(http, two_candidates, frozen_clock) -> None:
    from app.api import voice_relay as relay_api

    owner, _ = two_candidates
    conversation = uuid.uuid4()
    relay, _ = await voice_relay.create_session(conversation, owner.user_id, 3, 30)
    for name, value in owner.cookies().items():
        http.cookies.set(name, value)
    codes = [
        (await http.post(_audio_url(conversation, relay), content=_pcm(seq),
                         headers={"X-Chunk-Seq": str(seq), "Content-Type": "application/octet-stream"})).status_code
        for seq in range(relay_api.AUDIO_PER_SECOND + 1)
    ]
    assert codes == [204] * relay_api.AUDIO_PER_SECOND + [429]


async def test_a_failure_the_relay_saw_is_recorded_for_its_turn_and_taken_once(monkeypatch, fast) -> None:
    async def handler(ws: ServerConnection) -> None:
        await ws.recv()
        await ws.send(json.dumps({"event": "error", "code": "invalid_request", "is_fatal": True}))

    server = await _fake_sarvam(handler, monkeypatch, {})
    try:
        relay, token, conversation, user = await _session()
        await _post(relay, conversation, user, 0, _pcm(0))
        lines = await _lines(await voice_relay.claim(relay.session_id, token))
    finally:
        server.close()
    assert lines[-1]["type"] == "error" and lines[-1]["fallback"] is True
    assert await voice_relay.take_failure(conversation, 3)
    assert not await voice_relay.take_failure(conversation, 3)
    assert not await voice_relay.take_failure(conversation, 4)


@pytest.mark.parametrize("on", [True, False])
async def test_uncertain_finals_are_kept_for_the_turn_and_never_sent_as_numbers(monkeypatch, fast, on) -> None:
    """VOICE_UNCERTAIN_SPANS: a final below the recogniser confidence floor is
    kept for its turn (taken once by the engine); the browser line carries the
    text only."""
    async def handler(ws: ServerConnection) -> None:
        await ws.send(json.dumps({"event": "session.begin"}))
        async for raw in ws:
            if json.loads(raw)["event"] == "end":
                await ws.send(json.dumps({"event": "transcript.final", "text": "I used  Kafka streams", "confidence": 0.31}))
                await ws.send(json.dumps({"event": "transcript.final", "text": "for the ledger", "confidence": 0.97}))
                await ws.send(json.dumps({"event": "session.end"}))
                return

    server = await _fake_sarvam(handler, monkeypatch, {})
    settings = voice_relay.get_settings().model_copy(update={"voice_uncertain_spans": on})
    monkeypatch.setattr(voice_relay, "get_settings", lambda: settings)
    try:
        relay, token, conversation, user = await _session()
        await _post(relay, conversation, user, 0, _pcm(0))
        await _post(relay, conversation, user, 1, end=True)
        lines = await _lines(await voice_relay.claim(relay.session_id, token))
    finally:
        server.close()
    finals = [line for line in lines if line["type"] == "final"]
    assert finals == [{"type": "final", "text": "I used  Kafka streams"}, {"type": "final", "text": "for the ledger"}]
    taken = await voice_relay.take_uncertain(conversation, 3)
    assert taken == (["I used Kafka streams"] if on else [])
    assert await voice_relay.take_uncertain(conversation, 3) == [], "taken once"

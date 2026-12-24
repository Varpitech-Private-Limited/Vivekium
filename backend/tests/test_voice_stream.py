"""Spoken answers stream to Amazon Transcribe on a URL the API presigns (W-106).

The URL is SigV4-signed for `transcribe` in ap-south-1, en-IN, PCM 16 kHz,
with the runtime credentials (their session token rides along). It is issued
only for the candidate's own interview while it could take an answer, inside
the per-interview caps, and the caps fail closed. The URL never reaches a log.
Fake credentials throughout: no AWS call is made.
"""
from __future__ import annotations

import json
import logging
import uuid
from urllib.parse import parse_qs, urlsplit

import pytest
from botocore.credentials import Credentials
from sqlalchemy import text

from app.core import kv
from app.core.config import get_settings
from app.core.db import superadmin_scope
from app.services import voice_stream
from tests import conversation_world as cw
from tests.candidate_session import close_candidate_session, create_candidate_session

SECRET = "fake-secret-key-never-logged"
TOKEN = "fake-session-token"
TENANT = uuid.uuid4()


class _Session:
    def get_credentials(self):
        return Credentials("AKIAFAKEFAKEFAKE", SECRET, TOKEN)


@pytest.fixture
def signed(monkeypatch):
    monkeypatch.setattr(voice_stream.boto3, "Session", _Session)
    monkeypatch.setattr(get_settings(), "transcribe_streaming_enabled", True)


@pytest.fixture(autouse=True)
def _own_account_window(monkeypatch):
    """Each test counts account-wide grants on its own key, so the tests of
    one run never spend each other's account window."""
    monkeypatch.setattr(voice_stream, "_ACCOUNT_KEY", f"voice:test_grants:{uuid.uuid4()}")
    monkeypatch.setattr(voice_stream, "_TENANT_KEY", f"voice:test_tenant_grants:{uuid.uuid4()}")


def _query(url: str) -> dict[str, str]:
    return {key: values[0] for key, values in parse_qs(urlsplit(url).query).items()}


def test_the_url_is_a_transcribe_websocket_signed_with_the_runtime_credentials(signed) -> None:
    url = voice_stream.presign("ap-south-1", "en-IN", 5)
    parts = urlsplit(url)
    assert parts.scheme == "wss"
    assert parts.netloc == "transcribestreaming.ap-south-1.amazonaws.com:8443"
    assert parts.path == "/stream-transcription-websocket"
    query = _query(url)
    assert query["language-code"] == "en-IN"
    assert query["media-encoding"] == "pcm"
    assert query["sample-rate"] == "16000"
    assert query["X-Amz-Algorithm"] == "AWS4-HMAC-SHA256"
    assert query["X-Amz-Credential"].endswith("/ap-south-1/transcribe/aws4_request")
    assert query["X-Amz-Expires"] == "5"
    assert query["X-Amz-Security-Token"] == TOKEN
    assert len(query["X-Amz-Signature"]) == 64
    assert SECRET not in url


def test_no_credentials_is_unavailable_never_an_unsigned_url(monkeypatch) -> None:
    class _NoCredentials:
        def get_credentials(self):
            return None

    monkeypatch.setattr(voice_stream.boto3, "Session", _NoCredentials)
    with pytest.raises(voice_stream.VoiceStreamUnavailable):
        voice_stream.presign("ap-south-1", "en-IN", 5)


async def test_the_caps_fail_closed_when_the_store_cannot_answer(signed, monkeypatch) -> None:
    async def _down(*args, **kwargs):
        raise kv.KvUnavailable("test")

    monkeypatch.setattr(kv, "add", _down)
    monkeypatch.setattr(kv, "set_if_absent", _down)
    with pytest.raises(voice_stream.VoiceStreamUnavailable):
        await voice_stream.issue_transcribe(uuid.uuid4(), TENANT, 1)


async def test_the_turn_record_fails_closed_to_typed(monkeypatch) -> None:
    async def _down(*args, **kwargs):
        raise kv.KvUnavailable("test")

    monkeypatch.setattr(kv, "get", _down)
    assert await voice_stream.was_issued_for_turn(uuid.uuid4(), 1) is False


async def test_one_url_outstanding_then_the_per_turn_cap(signed, state_table, monkeypatch) -> None:
    conversation = uuid.uuid4()
    grant = await voice_stream.issue_transcribe(conversation, TENANT, 1)
    assert grant.max_seconds == 300 and grant.sample_rate == 16000
    assert await voice_stream.was_issued_for_turn(conversation, 1)
    assert not await voice_stream.was_issued_for_turn(conversation, 2)
    with pytest.raises(voice_stream.VoiceStreamBusy, match="outstanding"):
        await voice_stream.issue_transcribe(conversation, TENANT, 1)

    async def _always_free(*args, **kwargs):
        return True

    monkeypatch.setattr(kv, "set_if_absent", _always_free)
    await voice_stream.issue_transcribe(conversation, TENANT, 1)
    await voice_stream.issue_transcribe(conversation, TENANT, 1)
    with pytest.raises(voice_stream.VoiceStreamBusy, match="per_turn"):
        await voice_stream.issue_transcribe(conversation, TENANT, 1)


async def test_the_per_minute_cap(signed, state_table, monkeypatch) -> None:
    async def _always_free(*args, **kwargs):
        return True

    monkeypatch.setattr(kv, "set_if_absent", _always_free)
    monkeypatch.setattr(get_settings(), "voice_stream_per_minute", 2)
    conversation = uuid.uuid4()
    await voice_stream.issue_transcribe(conversation, TENANT, 1)
    await voice_stream.issue_transcribe(conversation, TENANT, 2)
    with pytest.raises(voice_stream.VoiceStreamBusy, match="per_minute"):
        await voice_stream.issue_transcribe(conversation, TENANT, 3)


async def test_the_issued_minutes_cap(signed, state_table, monkeypatch) -> None:
    async def _always_free(*args, **kwargs):
        return True

    monkeypatch.setattr(kv, "set_if_absent", _always_free)
    # Ten minutes of issued time is two five-minute streams.
    monkeypatch.setattr(get_settings(), "voice_stream_minutes_per_interview", 10)
    conversation = uuid.uuid4()
    await voice_stream.issue_transcribe(conversation, TENANT, 1)
    await voice_stream.issue_transcribe(conversation, TENANT, 2)
    with pytest.raises(voice_stream.VoiceStreamBusy, match="minutes"):
        await voice_stream.issue_transcribe(conversation, TENANT, 3)


async def test_at_most_four_grants_per_interview(signed, state_table, monkeypatch) -> None:
    async def _always_free(*args, **kwargs):
        return True

    monkeypatch.setattr(kv, "set_if_absent", _always_free)
    conversation = uuid.uuid4()
    for turn in range(1, 5):
        await voice_stream.issue_transcribe(conversation, TENANT, turn)
    with pytest.raises(voice_stream.VoiceStreamBusy, match="per_interview"):
        await voice_stream.issue_transcribe(conversation, TENANT, 5)


async def test_the_account_window_counts_the_last_ten_minutes(signed, state_table, monkeypatch) -> None:
    monkeypatch.setattr(get_settings(), "voice_stream_account_grants_per_10_minutes", 2)
    start = 1_800_000_000.0
    clock = {"now": start}
    monkeypatch.setattr(voice_stream, "_clock", lambda: clock["now"])
    await voice_stream.issue_transcribe(uuid.uuid4(), TENANT, 1)
    clock["now"] = start + 300
    await voice_stream.issue_transcribe(uuid.uuid4(), TENANT, 1)
    # Nine minutes after the first: both still count.
    clock["now"] = start + 540
    with pytest.raises(voice_stream.VoiceStreamBusy, match="account"):
        await voice_stream.issue_transcribe(uuid.uuid4(), TENANT, 1)
    # Eleven minutes after the first: it has left the window.
    clock["now"] = start + 660
    await voice_stream.issue_transcribe(uuid.uuid4(), TENANT, 1)


async def test_an_account_refusal_charges_the_interview_nothing(signed, state_table, monkeypatch) -> None:
    monkeypatch.setattr(get_settings(), "voice_stream_account_grants_per_10_minutes", 1)
    await voice_stream.issue_transcribe(uuid.uuid4(), TENANT, 1)
    conversation = uuid.uuid4()
    with pytest.raises(voice_stream.VoiceStreamBusy, match="account"):
        await voice_stream.issue_transcribe(conversation, TENANT, 1)
    # Nothing was taken: no outstanding URL, no per-turn or per-interview count.
    monkeypatch.setattr(get_settings(), "voice_stream_account_grants_per_10_minutes", 2)
    monkeypatch.setattr(get_settings(), "voice_stream_grants_per_turn", 1)
    monkeypatch.setattr(get_settings(), "voice_stream_grants_per_interview", 1)
    await voice_stream.issue_transcribe(conversation, TENANT, 1)


async def test_one_tenant_holds_at_most_its_share_of_the_account(signed, state_table, monkeypatch) -> None:
    monkeypatch.setattr(get_settings(), "voice_stream_account_grants_per_10_minutes", 3)
    monkeypatch.setattr(get_settings(), "voice_stream_tenant_grants_per_10_minutes", 2)
    busy, other = uuid.uuid4(), uuid.uuid4()
    await voice_stream.issue_transcribe(uuid.uuid4(), busy, 1)
    await voice_stream.issue_transcribe(uuid.uuid4(), busy, 1)
    with pytest.raises(voice_stream.VoiceStreamBusy, match="tenant"):
        await voice_stream.issue_transcribe(uuid.uuid4(), busy, 1)
    # The tenant refusal gave its account count back, so the other tenant
    # gets the account's third grant, and then the account is full.
    await voice_stream.issue_transcribe(uuid.uuid4(), other, 1)
    with pytest.raises(voice_stream.VoiceStreamBusy, match="account"):
        await voice_stream.issue_transcribe(uuid.uuid4(), other, 1)


async def test_an_interview_refusal_gives_back_the_account_and_tenant_counts(
    signed, state_table, monkeypatch
) -> None:
    monkeypatch.setattr(get_settings(), "voice_stream_account_grants_per_10_minutes", 2)
    conversation = uuid.uuid4()
    await voice_stream.issue_transcribe(conversation, TENANT, 1)
    with pytest.raises(voice_stream.VoiceStreamBusy, match="outstanding"):
        await voice_stream.issue_transcribe(conversation, TENANT, 1)
    await voice_stream.issue_transcribe(uuid.uuid4(), TENANT, 1)


def test_the_grant_trail_names_a_hash_never_the_id() -> None:
    conversation = uuid.uuid4()
    hashed = voice_stream.conversation_hash(conversation)
    assert len(hashed) == 16 and str(conversation) not in hashed
    assert hashed == voice_stream.conversation_hash(conversation)


def test_the_signer_never_logs_below_info(monkeypatch) -> None:
    """botocore logs the canonical request and the signature at DEBUG; the
    service's logging keeps that logger at INFO even when LOG_LEVEL is DEBUG."""
    from app.core.logging import configure_logging

    root = logging.getLogger()
    handlers, level = list(root.handlers), root.level
    signer = logging.getLogger("botocore.auth")
    signer_level = signer.level
    monkeypatch.setenv("LOG_LEVEL", "DEBUG")
    try:
        configure_logging()
        assert root.level == logging.DEBUG
        assert signer.getEffectiveLevel() == logging.INFO
    finally:
        root.handlers, root.level = handlers, level
        signer.setLevel(signer_level)


# ── The route ────────────────────────────────────────────────────────────────


@pytest.fixture
async def candidate():
    if not await cw.reachable():
        pytest.skip("no database reachable")
    factory = cw.sessions()
    person = await create_candidate_session(factory)
    try:
        yield person
    finally:
        await close_candidate_session(factory, person)


async def _interview(factory, world, *, fmt: str = "ai_interview_v1") -> None:
    async with factory() as s:
        async with s.begin():
            async with superadmin_scope(s):
                await s.execute(
                    text(
                        "UPDATE assessment_conversations SET composition_json = "
                        "CAST(:c AS jsonb) WHERE id = :cid"
                    ),
                    {"c": json.dumps({"format": fmt}), "cid": str(world.conversation)},
                )


def _stream(http, world):
    return http.post(f"{cw.BASE}/conversations/{world.conversation}/voice/stream")


async def test_the_candidates_own_interview_gets_a_url_and_the_url_is_never_logged(
    candidate, signed, state_table, caplog
) -> None:
    factory = cw.sessions()
    world = await cw.seed(factory, candidate_id=candidate.candidate_id, started=True)
    await _interview(factory, world)
    try:
        # Every logger at DEBUG, except the signer, which the service pins at
        # INFO (`test_the_signer_never_logs_below_info`).
        caplog.set_level(logging.DEBUG)
        caplog.set_level(logging.INFO, logger="botocore.auth")
        with cw.client(candidate) as http:
            out = _stream(http, world)
            assert out.status_code == 200, out.text
            body = out.json()
            assert body["url"].startswith("wss://transcribestreaming.ap-south-1.amazonaws.com:8443/")
            assert body["language_code"] == "en-IN" and body["sample_rate"] == 16000
            again = _stream(http, world)
            assert again.status_code == 429
            assert again.json()["detail"] == (
                "Voice is busy. Type your answer or try the mic again shortly"
            )
        signature = _query(body["url"])["X-Amz-Signature"]
        logged = "\n".join(record.getMessage() for record in caplog.records)
        assert signature not in logged and "X-Amz-" not in logged
    finally:
        await cw.cleanup(factory, world)


async def test_another_candidates_interview_is_not_found(candidate, signed) -> None:
    factory = cw.sessions()
    other = await create_candidate_session(factory)
    world = await cw.seed(factory, candidate_id=other.candidate_id, started=True)
    await _interview(factory, world)
    try:
        with cw.client(candidate) as http:
            assert _stream(http, world).status_code == 404
            limit = http.post(
                f"{cw.BASE}/conversations/{world.conversation}/voice/limit",
                json={"reason": "aws_limit"},
            )
            assert limit.status_code == 404
    finally:
        await cw.cleanup(factory, world)
        await close_candidate_session(factory, other)


@pytest.mark.parametrize("state", ["not_started", "old_format", "completed", "terminated"])
async def test_an_interview_that_takes_no_answer_now_is_refused(candidate, signed, state) -> None:
    factory = cw.sessions()
    world = await cw.seed(
        factory, candidate_id=candidate.candidate_id, started=state != "not_started"
    )
    await _interview(factory, world, fmt="paper" if state == "old_format" else "ai_interview_v1")
    if state in ("completed", "terminated"):
        await cw.set_conversation(factory, world, status=state)
    try:
        with cw.client(candidate) as http:
            assert _stream(http, world).status_code == 409
    finally:
        await cw.cleanup(factory, world)


async def test_voice_off_is_not_found(candidate, monkeypatch) -> None:
    monkeypatch.setattr(get_settings(), "transcribe_streaming_enabled", False)
    factory = cw.sessions()
    world = await cw.seed(factory, candidate_id=candidate.candidate_id, started=True)
    try:
        with cw.client(candidate) as http:
            assert _stream(http, world).status_code == 404
    finally:
        await cw.cleanup(factory, world)


async def test_a_limit_report_is_one_log_line_and_nothing_else(candidate, caplog) -> None:
    factory = cw.sessions()
    world = await cw.seed(factory, candidate_id=candidate.candidate_id, started=True)
    try:
        caplog.set_level(logging.WARNING, logger="app.services.voice_stream")
        with cw.client(candidate) as http:
            out = http.post(
                f"{cw.BASE}/conversations/{world.conversation}/voice/limit",
                json={"reason": "aws_limit", "code": "LimitExceededException"},
            )
            assert out.status_code == 204
            refused = http.post(
                f"{cw.BASE}/conversations/{world.conversation}/voice/limit",
                json={"reason": "aws_limit", "code": "bad value\nforged=line"},
            )
            assert refused.status_code == 422
        [line] = [r.getMessage() for r in caplog.records if "voice_stream_limit_hit" in r.getMessage()]
        assert "reason=aws_limit" in line and "code=LimitExceededException" in line
    finally:
        await cw.cleanup(factory, world)

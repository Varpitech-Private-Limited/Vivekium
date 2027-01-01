"""The old speech routes: one live transcription stream and the limit report
(W-106, W-107).

Only a page opened before the 2027-01-01 deploy calls them; release 2 deletes
them (docs/operations/VOICE_RELEASE_2_REMOVAL.md). A candidate who agreed to
the words in force since then is refused, because those words say Vivekium
receives only the text. Sarvam through the relay when it is on and not cooling
down, else Amazon Transcribe; the client asks for Transcribe itself after a
Sarvam failure.

Only the candidate's own interview: another candidate's or another tenant's
conversation is 404 (the candidate session is RLS-scoped, and the link must
be theirs). A URL is issued only when the interview could take an answer right
now, the same gates `respond` applies: an AI interview, started, not finished
or ended, its proctoring session running, its clock not out and not paused (a
pause while the next question is prepared included). Anything else is 409. The
URL is a bearer token and is never logged (`services/voice_stream.py`).
"""
import logging
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import CurrentUser, get_candidate_db, get_current_candidate
from app.models.assessment import AssessmentConversation, CandidateQuestion
from app.models.candidate import JobCandidateLink
from app.models.dual_mode import FORMAT_AI_INTERVIEW
from app.core.config import get_settings
from app.schemas.assessment_voice import (
    SarvamStreamOut,
    TranscribeStreamOut,
    VoiceLimitIn,
    VoiceStreamIn,
    VoiceStreamOut,
)
from app.services import assessment_consent, candidate_identity, voice_relay, voice_stream
from app.services.assessment_conversation import answer_window, resume_code
from app.services.assessment_conversation import clock as session_clock
from app.services.proctoring import gate as proctoring_gate
from app.services.rate_limit import rate_limit

logger = logging.getLogger(__name__)

router = APIRouter()

NOT_FOUND_DETAIL = "Conversation not found"
VOICE_OFF_DETAIL = "Speaking an answer is not available. Please type it."
NOT_ANSWERABLE_DETAIL = "The microphone is off because no question is waiting for an answer."
NOT_AGREED_DETAIL = "You did not agree to speaking your answers. Please type them."
BUSY_DETAIL = "Voice is busy. Type your answer or try the mic again shortly"


async def _own_conversation(
    session: AsyncSession, user: CurrentUser, conversation_id: uuid.UUID
) -> AssessmentConversation:
    """The signed-in candidate's own conversation, or 404."""
    conversation = await session.get(AssessmentConversation, conversation_id)
    if conversation is None:
        raise HTTPException(status_code=404, detail=NOT_FOUND_DETAIL)
    candidate_id = await candidate_identity.resolve_candidate_id(session, user.user_id)
    link = await session.get(JobCandidateLink, conversation.job_candidate_link_id)
    if candidate_id is None or link is None or link.candidate_id != candidate_id:
        raise HTTPException(status_code=404, detail=NOT_FOUND_DETAIL)
    return conversation


async def _require_answerable(session: AsyncSession, conversation: AssessmentConversation) -> None:
    """409 unless this interview could take an answer right now."""
    refused = HTTPException(status_code=409, detail=NOT_ANSWERABLE_DETAIL)
    if (
        conversation.status != "active"
        or conversation.started_at is None
        or conversation.completed_at is not None
        or (conversation.composition_json or {}).get("format") != FORMAT_AI_INTERVIEW
    ):
        raise refused
    await proctoring_gate.require_active(session, conversation)
    # No stream while a resume code is outstanding or before Ready opened the question.
    await resume_code.require_cleared(conversation.id)
    question = (
        await session.get(CandidateQuestion, uuid.UUID(conversation.pending_question_key))
        if conversation.pending_question_key else None
    )
    timing = None if question is None else answer_window.timing(
        (question.payload_json or {}).get("kind"), follow_up=conversation.pending_kind is not None,
    )
    if timing is not None and not answer_window.is_ready(conversation):
        raise refused
    clock = await session_clock.for_conversation(
        session, conversation, now=datetime.now(timezone.utc)
    )
    if clock.paused or clock.time_is_up:
        raise refused


@router.post(
    "/conversations/{conversation_id}/voice/stream",
    response_model=VoiceStreamOut,
    dependencies=[Depends(rate_limit("assessment_voice_stream", limit=20, window=60))],
)
async def issue_voice_stream(
    conversation_id: uuid.UUID,
    body: VoiceStreamIn | None = None,
    user: CurrentUser = Depends(get_current_candidate),
    session: AsyncSession = Depends(get_candidate_db, scope="function"),
) -> TranscribeStreamOut | SarvamStreamOut:
    """One stream: a Sarvam relay session, or a short-lived Transcribe URL."""
    if not voice_stream.is_available():
        raise HTTPException(status_code=404, detail=VOICE_OFF_DETAIL)
    conversation = await _own_conversation(session, user, conversation_id)
    # The voice tick in the words that said the voice is sent here.
    if not await assessment_consent.voice_agreed(
        session, conversation, version=assessment_consent.SERVER_SPEECH_VERSION
    ):
        raise HTTPException(status_code=409, detail=NOT_AGREED_DETAIL)
    await _require_answerable(session, conversation)
    # The client may ask for Transcribe only to fall back from this turn's
    # Sarvam session (`voice_stream.issue_transcribe`); otherwise the server chooses.
    fallback: voice_stream.Fallback = None
    if body and body.provider == "transcribe":
        if await voice_relay.take_failure(conversation.id, conversation.turn_seq):
            fallback = "observed"
        elif await voice_stream.take_fallback(conversation.id, conversation.turn_seq):
            fallback = "client"
    provider = "transcribe" if fallback else await voice_relay.pick_provider(None)
    if provider == "transcribe" and not get_settings().transcribe_streaming_enabled:
        raise HTTPException(status_code=404, detail=VOICE_OFF_DETAIL)
    try:
        if provider == "sarvam":
            relay = await voice_stream.issue_sarvam(
                conversation.id, user.user_id, conversation.turn_seq
            )
            relay_path = get_settings().voice_relay_path
            return SarvamStreamOut(
                session_id=relay.session_id,
                events_url=f"{relay_path}/sessions/{relay.session_id}/events",
                events_token=relay.events_token,
                audio_url=(
                    f"/api/v2/assessments/conversations/{conversation.id}"
                    f"/voice/sessions/{relay.session_id}/audio"
                ),
                max_seconds=relay.max_seconds,
                sample_rate=relay.sample_rate,
            )
        grant = await voice_stream.issue_transcribe(
            conversation.id,
            conversation.tenant_id,
            conversation.turn_seq,
            fallback=fallback,
        )
    except voice_stream.VoiceStreamBusy as exc:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail=BUSY_DETAIL
        ) from exc
    except voice_stream.VoiceStreamUnavailable as exc:
        logger.error("voice_stream.unavailable conversation_id=%s err=%s", conversation.id, exc)
        raise HTTPException(status_code=503, detail=BUSY_DETAIL) from exc
    return TranscribeStreamOut(
        url=grant.url,
        expires_at=grant.expires_at,
        max_seconds=grant.max_seconds,
        language_code=grant.language_code,
        sample_rate=grant.sample_rate,
    )


@router.post(
    "/conversations/{conversation_id}/voice/limit",
    status_code=204,
    dependencies=[Depends(rate_limit("assessment_voice_limit", limit=20, window=60))],
)
async def report_voice_limit(
    conversation_id: uuid.UUID,
    body: VoiceLimitIn,
    user: CurrentUser = Depends(get_current_candidate),
    session: AsyncSession = Depends(get_candidate_db, scope="function"),
) -> Response:
    """Transcribe refused the browser's stream, or the browser saw the Sarvam
    relay fail: logged and alarmed, nothing stored."""
    conversation = await _own_conversation(session, user, conversation_id)
    if body.reason == "sarvam_error":
        # Logged, never counted towards the Sarvam cool-down: a candidate can
        # say anything here (`voice_relay.record_failure`).
        voice_relay.record_client_fallback(body.code)
    else:
        voice_stream.record_limit_hit(
            conversation.id, conversation.tenant_id, body.reason, body.code
        )
    return Response(status_code=204)

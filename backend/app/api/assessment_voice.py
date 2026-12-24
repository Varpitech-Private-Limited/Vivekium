"""Spoken answers: the Transcribe streaming URL and the limit report (W-106).

Only the candidate's own interview: another candidate's or another tenant's
conversation is 404 (the candidate session is RLS-scoped, and the link must
be theirs). A URL is issued only while the interview is active. The URL is a
bearer token and is never logged (`services/voice_stream.py`).
"""
import logging
import uuid

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import CurrentUser, get_candidate_db, get_current_candidate
from app.models.assessment import AssessmentConversation
from app.models.candidate import JobCandidateLink
from app.schemas.assessment_voice import VoiceLimitIn, VoiceStreamOut
from app.services import candidate_identity, voice_stream
from app.services.rate_limit import rate_limit

logger = logging.getLogger(__name__)

router = APIRouter()

NOT_FOUND_DETAIL = "Conversation not found"
VOICE_OFF_DETAIL = "Speaking an answer is not available. Please type it."
NOT_ACTIVE_DETAIL = "This interview is not in progress, so the microphone is off."
BUSY_DETAIL = "Voice is busy. Type your answer or try the mic again shortly"
UNAVAILABLE_DETAIL = "Voice is not available right now. Please type your answer."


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


@router.post(
    "/conversations/{conversation_id}/voice/stream",
    response_model=VoiceStreamOut,
    dependencies=[Depends(rate_limit("assessment_voice_stream", limit=20, window=60))],
)
async def issue_voice_stream(
    conversation_id: uuid.UUID,
    user: CurrentUser = Depends(get_current_candidate),
    session: AsyncSession = Depends(get_candidate_db, scope="function"),
) -> VoiceStreamOut:
    """A short-lived WebSocket URL for one Transcribe stream."""
    if not voice_stream.is_available():
        raise HTTPException(status_code=404, detail=VOICE_OFF_DETAIL)
    conversation = await _own_conversation(session, user, conversation_id)
    if conversation.status != "active" or conversation.started_at is None:
        raise HTTPException(status_code=409, detail=NOT_ACTIVE_DETAIL)
    try:
        grant = await voice_stream.issue(conversation.id, conversation.turn_seq)
    except voice_stream.VoiceStreamBusy as exc:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail=BUSY_DETAIL
        ) from exc
    except voice_stream.VoiceStreamUnavailable as exc:
        logger.error("voice_stream.unsigned conversation_id=%s err=%s", conversation.id, exc)
        raise HTTPException(status_code=503, detail=UNAVAILABLE_DETAIL) from exc
    return VoiceStreamOut(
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
    """Transcribe refused the browser's stream: logged and alarmed, nothing stored."""
    conversation = await _own_conversation(session, user, conversation_id)
    voice_stream.record_limit_hit(conversation.id, conversation.tenant_id, body.reason, body.code)
    return Response(status_code=204)

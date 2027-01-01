"""The voice kept by interviews that began before 2027-01-01, and its deletion.

NOTHING NEW IS WRITTEN HERE. Since 2027-01-01 the browser turns speech into
text and the server receives the text only (docs/spec/ASSESSMENT_FLOW.md,
"Speaking an answer"). Until then the relay held a spoken answer's chunks for
a review of its text, and grading waited for that review. This module closes
what those interviews left:

* `close_review` deletes the held chunks and any spoken-answer object stored
  before W-106, and stamps the `voice_deletions` row that was open. A
  conversation with no row gets none.
* `due_reviews` is every open row whose conversation has ended, whether or
  not its review time has passed: there is no review screen to wait for. The
  sweep (`workers/tasks_interview`) closes each and asks for the grading that
  waited for it.

The old rows stay readable. Once no row is open and no stored audio is left,
release 2 deletes the close path
(docs/operations/VOICE_RELEASE_2_REMOVAL.md).

THE DELETION FINDS EVERY COPY. The relay's index names each turn with held
audio; `close_review` closes the open relay session, then deletes the held
chunks of every indexed turn, every turn of the conversation and every
spoken one. Erasure and the job and company purges call `purge_held` before
they delete a conversation.

OBJECTS BEFORE ROWS. `voice_answers.conversation_id` is ON DELETE CASCADE, so a
purge that deletes the conversation takes the row, and the row is the only
thing that names a stored object. `undeleted_audio_keys` is what those purges
ask BEFORE they delete a row.
"""
from __future__ import annotations

import logging
import uuid
from datetime import datetime
from typing import Any, Iterable

from fastapi.concurrency import run_in_threadpool
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.models.assessment import AssessmentConversation
from app.models.voice import (
    VOICE_DELETED,
    VOICE_DELETED_AFTER_ABANDON,
    VOICE_NOTHING_TO_DELETE,
    VoiceAnswer,
    VoiceDeletion,
)
from app.services.audit import audit

logger = logging.getLogger(__name__)

#: Where an uploaded spoken answer and its Transcribe result were stored.
VOICE_PREFIX = "voice-answers"


def object_keys(row: VoiceAnswer) -> tuple[str, ...]:
    """Every object one spoken answer stored before W-106 can have left
    behind: the recording and the transcript file Transcribe wrote."""
    if not row.s3_key:
        return ()
    return (row.s3_key, f"{VOICE_PREFIX}/{row.conversation_id}/{row.id}.transcript.json")


async def undeleted_audio_keys(
    session: AsyncSession, conversation_ids: Iterable[uuid.UUID]
) -> list[str]:
    """Every spoken-answer object still in the store for these conversations.

    Asked by a purge BEFORE it deletes the conversations, because the cascade
    takes these rows and with them the only record of the keys.
    """
    ids = list(conversation_ids)
    if not ids:
        return []
    rows = (
        await session.execute(
            select(VoiceAnswer).where(
                VoiceAnswer.conversation_id.in_(ids),
                VoiceAnswer.s3_key.is_not(None),
                VoiceAnswer.audio_deleted_at.is_(None),
            )
        )
    ).scalars().all()
    return [key for row in rows for key in object_keys(row)]


# ── The deletion ─────────────────────────────────────────────────────────────


def provider_retention() -> dict[str, Any]:
    """What the speech services keep, as far as code and configuration can
    say. Neither has a per-request option to keep nothing (checked
    2026-12-28 against Sarvam's realtime API reference and privacy policy,
    and AWS's Transcribe data protection and AI services opt-out pages): it
    is an account setting, which the owner confirms with the two settings."""
    settings = get_settings()
    return {
        "sarvam": {
            "per_request_option": "none",
            "account_opt_out_confirmed": settings.sarvam_data_opt_out_confirmed,
        },
        "transcribe": {
            "per_request_option": "none",
            "ai_services_opt_out_confirmed": settings.aws_ai_opt_out_confirmed,
        },
    }


async def due_reviews(session: AsyncSession, *, limit: int) -> list[uuid.UUID]:
    """Conversations that have ended and whose voice record is still open. A
    review time still running, or a line still marked as being heard again,
    holds nothing up: nothing is left that would use either."""
    return list((await session.execute(
        select(VoiceDeletion.conversation_id)
        .join(AssessmentConversation, AssessmentConversation.id == VoiceDeletion.conversation_id)
        .where(VoiceDeletion.deleted_at.is_(None), AssessmentConversation.submit_reason.is_not(None))
        .order_by(VoiceDeletion.created_at)
        .limit(limit)
    )).scalars())


async def purge_held(conversation_ids: Iterable[uuid.UUID]) -> None:
    """Delete the held voice of these conversations: asked by erasure and
    the job and company purges before they delete the rows."""
    from app.services import voice_relay  # noqa: PLC0415 -- import cycle

    for conversation_id in conversation_ids:
        await voice_relay.delete_held(str(conversation_id), [])


async def close_review(
    session: AsyncSession, conversation: AssessmentConversation, *, now: datetime, abandoned: bool = False,
) -> bool:
    """Delete every voice copy of this conversation and stamp its open record.
    Safe to repeat and to run twice at once: the row lock lets one caller
    close it. Raises when a copy could not be deleted, so the sweep tries
    again; nothing is stamped.

    True when THIS call closed a review that the grading was waiting for, so
    the caller asks for that grading once. False when it was already closed,
    when there was none, and when the record had no review: those interviews
    were sent for grading as they ended (`turns.finish`)."""
    from app.services import assessment_media_retention, voice_relay  # noqa: PLC0415 -- import cycle

    row = (await session.execute(
        select(VoiceDeletion).where(VoiceDeletion.conversation_id == conversation.id).with_for_update()
    )).scalar_one_or_none()
    if row is not None and row.deleted_at is not None:
        return False
    turns = sorted({
        *(int(item["turn_seq"]) for item in (row.spoken if row else [])),
        *range(1, int(conversation.turn_seq or 0) + 1),
    })
    held = await voice_relay.delete_held(str(conversation.id), turns)
    stored = await undeleted_audio_keys(session, [conversation.id])
    if stored:
        outcome = await run_in_threadpool(
            assessment_media_retention.delete_objects, [{"key": key, "kind": "voice"} for key in stored]
        )
        if outcome.failure is not None or not outcome.finished:
            raise RuntimeError(f"voice objects not deleted for {conversation.id}: {outcome.failure}")
        for answer in (await session.execute(
            select(VoiceAnswer).where(VoiceAnswer.conversation_id == conversation.id, VoiceAnswer.s3_key.is_not(None))
        )).scalars():
            answer.audio_deleted_at = now
    if row is None and not stored and not held:
        return False
    result = VOICE_DELETED_AFTER_ABANDON if abandoned else (
        VOICE_DELETED if (any(held.values()) or stored) else VOICE_NOTHING_TO_DELETE
    )
    if row is not None:
        row.deleted_at = now
        row.files = {
            "held_chunks_by_turn": held,
            "stored_objects": stored,
            "relay_working_copies": "removed when each stream closed; they expire within 120 seconds",
            "browser": "audio is streamed and not kept in the browser",
        }
        row.provider_retention = provider_retention()
        row.result = result
    await session.flush()
    await audit(
        session, tenant_id=conversation.tenant_id, actor_user_id=None, action="voice_deleted",
        target_type="assessment_conversation", target_id=conversation.id,
        metadata={"result": result, "turns": len(turns), "stored_objects": len(stored)},
    )
    logger.info("voice.deleted conversation_id=%s result=%s", conversation.id, result)
    return row is not None and row.review_opened_at is not None and not abandoned



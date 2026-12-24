"""Spoken-answer audio stored before W-106: what a purge must still delete.

Spoken answers are streamed to Amazon Transcribe since W-106 and no audio is
uploaded (`services/voice_stream.py`). An answer recorded before it may still
name an object whose deletion never confirmed.

OBJECTS BEFORE ROWS. `voice_answers.conversation_id` is ON DELETE CASCADE, so a
job closure purge or a candidate erasure that deletes the conversation takes the
row, and the row is the only thing that names the object.
`undeleted_audio_keys` is what those purges ask BEFORE they delete a row.
"""
from __future__ import annotations

import uuid
from typing import Iterable

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.voice import VoiceAnswer

#: Where an uploaded spoken answer and its Transcribe result were stored.
VOICE_PREFIX = "voice-answers"


def object_keys(row: VoiceAnswer) -> tuple[str, ...]:
    """Every object one spoken answer can have left behind: the recording and
    the transcript file Transcribe wrote."""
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

"""Spoken answers: the review of their text, then the deletion of the voice.

Final Build Document section 5, "Voice" (owner, 2026-12-28). Speech becomes
text as the candidate speaks (`voice_relay`, `voice_stream`). When the
conversation ends, the full text of the spoken answers is shown once,
read-only, for about ten minutes (`REVIEW_MINUTES`). The candidate may mark a
line "Heard wrongly", and its held audio is changed into text once more,
once (`request_recheck`, `apply_recheck`). Then every voice copy is deleted
(`close_review`): the chunks held for the review, and any spoken-answer
object stored before W-106. No backup is kept. The record of the deletion
(time, copies, the speech services' retention as configured, result) is the
`voice_deletions` row and an audit row. Only once it is stamped does the
candidate read `VOICE_DELETED_TEXT`.

GRADING WAITS FOR THE REVIEW. A conversation with spoken answers is graded
when its review closes (`turns.finish` asks `open_review`), so a line heard
again is graded as heard again. Without spoken answers nothing waits.

A line heard again goes through the same fail-closed screen as an answer
(`turns.screen_recheck`, with no transaction open). On any violation, held or
degraded verdict the original stands (`kept`); one that differs a lot from the
first text is not taken either and is marked for review (`review`). Taken, it
replaces the transcript line and, for a main answer, the answer the grader
reads; for a follow-up it is added beside it (`heard_again`).

THE DELETION FINDS EVERY COPY. The relay's index names each turn with held
audio; `close_review` closes the open relay session, then deletes the held
chunks of every indexed turn, every turn of the conversation and every
spoken one, whether or not a spoken answer was recorded. Erasure and the job
and company purges call `purge_held` before they delete a conversation.

OBJECTS BEFORE ROWS. `voice_answers.conversation_id` is ON DELETE CASCADE, so a
purge that deletes the conversation takes the row, and the row is the only
thing that names a stored object. `undeleted_audio_keys` is what those purges
ask BEFORE they delete a row.
"""
from __future__ import annotations

import logging
import uuid
from datetime import datetime, timedelta
from typing import Any, Iterable

from fastapi import HTTPException, status
from fastapi.concurrency import run_in_threadpool
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm.attributes import flag_modified

from app.core.config import get_settings
from app.models.assessment import AssessmentAnswer, AssessmentConversation, AssessmentMessage
from app.models.voice import (
    VOICE_DELETED,
    VOICE_DELETED_AFTER_ABANDON,
    VOICE_NOTHING_TO_DELETE,
    VoiceAnswer,
    VoiceDeletion,
)
from app.services import conversation_guardrails
from app.services.audit import audit

logger = logging.getLogger(__name__)

#: Where an uploaded spoken answer and its Transcribe result were stored.
VOICE_PREFIX = "voice-answers"
#: How long the spoken text is shown for review.
REVIEW_MINUTES = 10
RECHECK_TASK = "pickready.recheck_voice_line"
VOICE_DELETED_TEXT = "Your voice has been deleted"
REVIEW_CLOSED_DETAIL = "The time to check your spoken answers has ended."
LINE_NOT_SPOKEN_DETAIL = "Only a spoken answer can be heard again."
LINE_ONCE_DETAIL = "This line has already been heard again."

#: `rechecked` entry states.
RECHECKING, RECHECKED, KEPT, NOT_HEARD, REVIEW = "rechecking", "rechecked", "kept", "not_heard", "review"
#: A line heard again sharing less than this share of words with the first
#: text is not taken: it is marked for review and the original stands.
SAME_WORDS_FLOOR = 0.5
#: How long after the review closes the deletion waits for a line still
#: being heard again.
RECHECK_WAIT = timedelta(minutes=5)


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


# ── The record of what was spoken ────────────────────────────────────────────


async def _record(session: AsyncSession, conversation_id: uuid.UUID) -> VoiceDeletion | None:
    return (
        await session.execute(select(VoiceDeletion).where(VoiceDeletion.conversation_id == conversation_id))
    ).scalar_one_or_none()


async def note_spoken(
    session: AsyncSession, conversation: AssessmentConversation, *, ordinal: int, turn_seq: int,
) -> None:
    """A spoken (or partly spoken) answer was recorded as this message."""
    row = await _record(session, conversation.id)
    if row is None:
        row = VoiceDeletion(id=uuid.uuid4(), tenant_id=conversation.tenant_id, conversation_id=conversation.id,
                            spoken=[], rechecked=[])
        session.add(row)
    row.spoken = [*row.spoken, {"ordinal": ordinal, "turn_seq": turn_seq}]
    flag_modified(row, "spoken")
    await session.flush()


async def open_review(session: AsyncSession, conversation: AssessmentConversation, *, now: datetime) -> bool:
    """Open the review when the conversation had spoken answers. True when
    grading must wait for it to close (`turns.finish`)."""
    row = await _record(session, conversation.id)
    if row is None or not row.spoken or row.deleted_at is not None:
        return False
    if row.review_opened_at is None:
        row.review_opened_at = now
        row.review_closes_at = now + timedelta(minutes=REVIEW_MINUTES)
        await session.flush()
        from app.services.assessment_conversation import clock  # noqa: PLC0415 -- import cycle
        from app.workers.schedule import schedule_once_after_commit  # noqa: PLC0415

        schedule_once_after_commit(session, clock.SWEEP_TASK, row.review_closes_at)
    return True


# ── The review ───────────────────────────────────────────────────────────────


def _entry(row: VoiceDeletion, ordinal: int) -> dict[str, Any] | None:
    return next((item for item in row.rechecked if item.get("ordinal") == ordinal), None)


async def review_view(session: AsyncSession, conversation: AssessmentConversation, *, now: datetime) -> dict[str, Any]:
    """What the candidate's review screen shows: their own spoken text, read
    only, which lines were heard again, and the deletion once it happened."""
    row = await _record(session, conversation.id)
    if row is None or not row.spoken:
        return {"state": "none", "lines": [], "closes_at": None, "server_now": now, "deleted_message": None}
    ordinals = [item["ordinal"] for item in row.spoken]
    messages = {
        m.ordinal: m.content for m in (await session.execute(
            select(AssessmentMessage).where(
                AssessmentMessage.conversation_id == conversation.id, AssessmentMessage.ordinal.in_(ordinals),
            )
        )).scalars()
    }
    open_ = row.deleted_at is None and row.review_closes_at is not None and now < row.review_closes_at
    lines = []
    for ordinal in ordinals:
        entry = _entry(row, ordinal)
        lines.append({
            "line": ordinal, "text": messages.get(ordinal, ""),
            "state": entry["state"] if entry else None,
            "can_recheck": open_ and entry is None,
        })
    return {
        "state": "deleted" if row.deleted_at else ("open" if open_ else "closing" if row.review_opened_at else "waiting"),
        "lines": lines,
        "closes_at": row.review_closes_at,
        "server_now": now,
        "deleted_message": VOICE_DELETED_TEXT if row.deleted_at else None,
    }


async def request_recheck(
    session: AsyncSession, conversation: AssessmentConversation, *, line: int, now: datetime,
) -> None:
    """Mark a spoken line "Heard wrongly": its held audio is changed into text
    once more, after the commit (`RECHECK_TASK`). Once per line, while the
    review is open."""
    from app.workers.dispatch import dispatch_after_commit  # noqa: PLC0415

    row = await _record(session, conversation.id)
    if row is None or row.deleted_at is not None or row.review_closes_at is None or now >= row.review_closes_at:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=REVIEW_CLOSED_DETAIL)
    if all(item["ordinal"] != line for item in row.spoken):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=LINE_NOT_SPOKEN_DETAIL)
    if _entry(row, line) is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=LINE_ONCE_DETAIL)
    row.rechecked = [*row.rechecked, {"ordinal": line, "state": RECHECKING, "at": now.isoformat()}]
    flag_modified(row, "rechecked")
    await session.flush()
    dispatch_after_commit(session, RECHECK_TASK, args=[str(conversation.id), line])


async def finish_review(session: AsyncSession, conversation: AssessmentConversation, *, now: datetime) -> None:
    """The candidate has checked the text: the review closes now and the
    voice is deleted by the sweep, asked for after the commit."""
    from app.services.assessment_conversation import clock  # noqa: PLC0415 -- import cycle
    from app.workers.dispatch import dispatch_after_commit  # noqa: PLC0415

    row = await _record(session, conversation.id)
    if row is None or row.deleted_at is not None or row.review_closes_at is None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=REVIEW_CLOSED_DETAIL)
    row.review_closes_at = min(row.review_closes_at, now)
    await session.flush()
    dispatch_after_commit(session, clock.SWEEP_TASK)


def turn_of(row: VoiceDeletion, line: int) -> int | None:
    return next((int(item["turn_seq"]) for item in row.spoken if item["ordinal"] == line), None)


def _same_words(first: str, again: str) -> float:
    one, two = set(first.casefold().split()), set(again.casefold().split())
    return len(one & two) / len(one | two) if one | two else 1.0


async def apply_recheck(
    session: AsyncSession, conversation_id: uuid.UUID, line: int, *, heard: str | None, screened: str | None,
) -> str:
    """Take the line as heard again, under the row's lock. Returns the state
    written. `heard` is what Sarvam heard; `screened` what the fail-closed
    screen let through (`turns.screen_recheck`), None when it did not."""
    row = (
        await session.execute(
            select(VoiceDeletion).where(VoiceDeletion.conversation_id == conversation_id).with_for_update()
        )
    ).scalar_one_or_none()
    entry = None if row is None else _entry(row, line)
    if row is None or row.deleted_at is not None or entry is None or entry["state"] != RECHECKING:
        return "ignored"
    message = (await session.execute(
        select(AssessmentMessage).where(
            AssessmentMessage.conversation_id == conversation_id, AssessmentMessage.ordinal == line,
        )
    )).scalar_one()
    if heard is None:
        state = NOT_HEARD
    elif screened is None:
        state = KEPT
    elif _same_words(message.content, heard) < SAME_WORDS_FLOOR:
        state = REVIEW
    else:
        state = RECHECKED
        message.content = conversation_guardrails.inspect_answer(heard).transcript_text
        answer = (await session.execute(
            select(AssessmentAnswer).where(
                AssessmentAnswer.conversation_id == conversation_id,
                AssessmentAnswer.question_id == uuid.UUID(str(message.question_key)),
            )
        )).scalar_one_or_none()
        if answer is not None:
            body = dict(answer.answer_json or {})
            if answer.message_id == message.id:
                body["main"] = screened
            else:
                body["heard_again"] = [*body.get("heard_again", []), screened]
            answer.answer_json = body
    row.rechecked = [{**item, "state": state} if item["ordinal"] == line else item for item in row.rechecked]
    flag_modified(row, "rechecked")
    await session.flush()
    logger.info("voice.rechecked conversation_id=%s line=%d state=%s", conversation_id, line, state)
    return state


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


async def due_reviews(session: AsyncSession, *, now: datetime, limit: int) -> list[uuid.UUID]:
    """Conversations whose review has closed and whose voice is not deleted.
    One with a line still being heard again waits, up to `RECHECK_WAIT`."""
    rows = (await session.execute(
        select(VoiceDeletion)
        .where(VoiceDeletion.deleted_at.is_(None), VoiceDeletion.review_closes_at <= now)
        .order_by(VoiceDeletion.review_closes_at)
        .limit(limit)
    )).scalars()
    return [
        row.conversation_id for row in rows
        if not any(item.get("state") == RECHECKING for item in row.rechecked)
        or now - (row.review_closes_at or now) >= RECHECK_WAIT
    ]


async def purge_held(conversation_ids: Iterable[uuid.UUID]) -> None:
    """Delete the held voice of these conversations: asked by erasure and
    the job and company purges before they delete the rows."""
    from app.services import voice_relay  # noqa: PLC0415 -- import cycle

    for conversation_id in conversation_ids:
        await voice_relay.delete_held(str(conversation_id), [])


async def close_review(
    session: AsyncSession, conversation: AssessmentConversation, *, now: datetime, abandoned: bool = False,
) -> VoiceDeletion | None:
    """Delete every voice copy of this conversation and keep the record.
    Safe to repeat: a deleted record is returned as it is. Raises when a
    copy could not be deleted, so the sweep tries again; nothing is stamped."""
    from app.services import assessment_media_retention, voice_relay  # noqa: PLC0415 -- import cycle

    row = (await session.execute(
        select(VoiceDeletion).where(VoiceDeletion.conversation_id == conversation.id).with_for_update()
    )).scalar_one_or_none()
    if row is not None and row.deleted_at is not None:
        return row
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
    if row is None:
        if not stored and not held:
            return None
        row = VoiceDeletion(id=uuid.uuid4(), tenant_id=conversation.tenant_id, conversation_id=conversation.id,
                            spoken=[], rechecked=[])
        session.add(row)
    row.deleted_at = now
    row.files = {
        "held_chunks_by_turn": held,
        "stored_objects": stored,
        "relay_working_copies": "removed when each stream closed; they expire within 120 seconds",
        "browser": "audio is streamed and not kept in the browser",
    }
    row.provider_retention = provider_retention()
    row.result = VOICE_DELETED_AFTER_ABANDON if abandoned else (
        VOICE_DELETED if (any(held.values()) or stored) else VOICE_NOTHING_TO_DELETE
    )
    await session.flush()
    await audit(
        session, tenant_id=conversation.tenant_id, actor_user_id=None, action="voice_deleted",
        target_type="assessment_conversation", target_id=conversation.id,
        metadata={"result": row.result, "turns": len(turns), "stored_objects": len(stored)},
    )
    logger.info("voice.deleted conversation_id=%s result=%s", conversation.id, row.result)
    return row



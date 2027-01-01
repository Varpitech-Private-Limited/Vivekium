"""A lost connection, or a permitted break, and the way back (section 5).

Final Build Document section 5, "Lost internet" (owner, 2026-12-28): the
answer is saved every few seconds; the same link opens again with a new
one-time code; the interrupted question is replaced with a similar one; the
candidate may return twice within 24 hours. After that the conversation ends,
no report is prepared and no credit is used.

AWAY is judged by the server from what the page leaves behind: the
proctoring heartbeat (every few seconds while the page is open), the saved
draft, the Ready moment, the last message and the start. Nothing newer than
`GAP_SECONDS` means the candidate was away. The clock STOPS while they are
away: coming back records a `break` pause from the last sign of the page to
the return (`clock.COUNTED`), the same pause a permitted break is.

COMING BACK (`come_back`, from the candidate's own request) records the
return in `composition_json["returns"]`, opens the resume code
(`resume_code`), and replaces a main question that was on screen with a live
one written for the same sub-parameters; a follow-up on screen is asked
again with a fresh Ready. A third time away, or away longer than 24 hours,
ends the conversation as `abandoned` (`abandon`): status `terminated`, no
`completed_at`, so no charge and no grading.

THE SWEEP (`hold`) never ends an absent candidate's conversation for time:
their clock is stopped. It waits for the 24 hours and then abandons it.
"""
from __future__ import annotations

import logging
import uuid
from datetime import datetime, timedelta
from typing import TYPE_CHECKING, Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import kv
from app.models.assessment import AssessmentConversation, AssessmentMessage, CandidateQuestion
from app.models.proctoring import ProctoringSession
from app.services.assessment_conversation import generation, pauses, resume_code, voice_audio

if TYPE_CHECKING:
    from app.services.assessment_conversation.turns import Interview

logger = logging.getLogger(__name__)

#: Nothing from the page for this long means the candidate was away. The
#: heartbeat comes every 10 seconds, so a page that is open never reaches it.
GAP_SECONDS = 90
MAX_RETURNS = 2
WINDOW = timedelta(hours=24)
#: `submit_reason` of a conversation the candidate did not come back to (0177).
REASON_ABANDONED = "abandoned"
#: Where a replaced question is kept: out of the asked range and the pool.
INTERRUPTED_BASE = 4001
RETURNED_NOTICE = (
    "Welcome back. Your answers so far are saved, and the clock stopped while you were away. "
    "The question you were on is replaced with a similar one."
)
ABANDONED_DETAIL = (
    "This conversation was not finished within the time allowed after the connection was lost, "
    "so no report will be prepared."
)


def returns_of(conversation: AssessmentConversation) -> list[dict[str, Any]]:
    return list((conversation.composition_json or {}).get("returns") or [])


async def last_seen(session: AsyncSession, conversation: AssessmentConversation) -> datetime:
    """The newest sign that the candidate's page was open."""
    heartbeat = (await session.execute(
        select(ProctoringSession.last_heartbeat_at).where(ProctoringSession.conversation_id == conversation.id)
    )).scalar_one_or_none()
    message = (await session.execute(
        select(func.max(AssessmentMessage.created_at)).where(AssessmentMessage.conversation_id == conversation.id)
    )).scalar_one_or_none()
    seen: list[datetime | None] = [conversation.started_at, conversation.prompt_shown_at, conversation.draft_saved_at, heartbeat, message]
    return max(moment for moment in seen if moment is not None)  # started_at is set: the interview runs


def _away_key(conversation_id: uuid.UUID) -> str:
    return f"interview_away:{conversation_id}"


async def mark_if_away(session: AsyncSession, conversation_id: uuid.UUID, *, now: datetime) -> None:
    """Asked by the heartbeat BEFORE it counts: a page back after time away
    leaves a mark, so the newer heartbeats cannot hide the gap. The first
    mark stands until the return is recorded."""
    conversation = await session.get(AssessmentConversation, conversation_id)
    if conversation is None or conversation.started_at is None or conversation.submit_reason is not None:
        return
    seen = await last_seen(session, conversation)
    if (now - seen).total_seconds() > GAP_SECONDS:
        await kv.set_if_absent(_away_key(conversation_id), seen.isoformat(), int(WINDOW.total_seconds()) + 7200)


async def away_since(session: AsyncSession, conversation: AssessmentConversation, *, now: datetime) -> datetime | None:
    """When the candidate left, or None while they are here. A mark the
    heartbeat left wins over whatever came after it."""
    marked = await kv.get(_away_key(conversation.id))
    if marked is not None:
        return datetime.fromisoformat(marked)
    seen = await last_seen(session, conversation)
    return seen if (now - seen).total_seconds() > GAP_SECONDS else None


async def abandon(iv: Interview) -> None:
    """End the conversation: no report, no credit. Any voice an interview
    begun before 2027-01-01 left behind is deleted."""
    conversation = iv.conversation
    conversation.status = "terminated"
    conversation.submit_reason = REASON_ABANDONED
    conversation.pending_question_key = None
    conversation.pending_kind = None
    conversation.pending_prompt = None
    await pauses.close_all_open(iv.session, conversation.id, at=iv.now)
    await iv.session.flush()
    await kv.delete(_away_key(conversation.id))
    await voice_audio.close_review(iv.session, conversation, now=iv.now, abandoned=True)
    logger.warning(
        "interview.abandoned conversation_id=%s returns=%d", conversation.id, len(returns_of(conversation)),
    )


async def come_back(iv: Interview, away: datetime) -> None:
    """The candidate returned: stop the clock for the time away, record the
    return, ask for a new code, and replace the question on screen."""
    from app.services.assessment_conversation import turns  # noqa: PLC0415 -- import cycle

    conversation, session = iv.conversation, iv.session
    await pauses.open_pause(session, conversation.id, pauses.PAUSE_BREAK, at=away)
    await pauses.close_pause(session, conversation.id, pauses.PAUSE_BREAK, at=iv.now)
    record = dict(conversation.composition_json or {})
    record["returns"] = [*returns_of(conversation), {"away_from": away.isoformat(), "back_at": iv.now.isoformat()}]
    conversation.composition_json = record
    await resume_code.require(conversation.id)
    await kv.delete(_away_key(conversation.id))
    await turns._say(iv, turns.KIND_NOTICE, RETURNED_NOTICE, None)
    if conversation.pending_question_key and conversation.pending_kind is None:
        question = await session.get(CandidateQuestion, uuid.UUID(conversation.pending_question_key))
        covers = tuple((question.payload_json or {}).get("covers") or ()) if question is not None else ()
        if question is not None and covers:
            question.ordinal = INTERRUPTED_BASE + iv.position * 10 + len(record["returns"])
            conversation.pending_question_key = None
            generation.request_write(conversation, iv.position, covers)
            await session.flush()
            await turns._refresh_clock(iv)
            await turns.show(iv)
            logger.info("interview.question_replaced conversation_id=%s position=%d", conversation.id, iv.position)
            return
    if conversation.pending_question_key:
        # A follow-up, asked again with a fresh Ready and its full time.
        turns._open_turn(conversation, iv.now)
    await turns._refresh_clock(iv)


async def on_open(iv: Interview, *, candidate: bool) -> bool:
    """Judge the time away before anything else. True when the conversation
    must not be closed for time now (the candidate is away, or just came
    back and the clock was moved)."""
    from app.services.assessment_conversation import clock  # noqa: PLC0415 -- import cycle
    from app.workers.schedule import schedule_once_after_commit  # noqa: PLC0415

    away = await away_since(iv.session, iv.conversation, now=iv.now)
    if away is None:
        return False
    if iv.now - away > WINDOW or (candidate and len(returns_of(iv.conversation)) >= MAX_RETURNS):
        await abandon(iv)
        return True
    if not candidate:
        schedule_once_after_commit(iv.session, clock.SWEEP_TASK, away + WINDOW)
        return True
    await come_back(iv, away)
    return False


"""Reset an unfinished assessment of an older format to the interview (W-106).

Every assessment not yet finished, whether invited or started under the paper
or the old chat, restarts as the interview when its candidate opens it: new
consent, a fresh 90 minutes, new questions. Run lazily from
`turns.open_interview`, under the caller's row lock, so it is safe to run
twice: the second run finds the new format and changes nothing.

- The mode becomes `conversational`; the clock, the turn, the drafts, the
  counters and the plan are cleared.
- Removed, each because a unique constraint forces it, with counts logged:
  the application's `candidate_questions` (unique on link and ordinal; their
  answers and voice rows cascade) and the paper's `assessment_cases`, the
  conversation's `assessment_messages` (the ordinal space restarts) and its
  `proctoring_sessions` row (unique per conversation).
- Consent is not deleted. The bumped consent version makes the old tick
  insufficient, and as a second layer the row is marked as no longer covering
  sharing (`report_download_version` cleared), so `require_consent` refuses it
  before the start until the new tick replaces it.
- Credit fields are untouched; the one charge happens on completion, keyed
  per conversation, so a restart never charges twice.
- A finished assessment (completed, or ended by proctoring) is never touched.
"""
from __future__ import annotations

import logging
from datetime import datetime

from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.assessment import AssessmentConversation, AssessmentMessage, CandidateQuestion
from app.models.assessment_paper import AssessmentCase
from app.models.candidate import JobCandidateLink
from app.models.dual_mode import FORMAT_AI_INTERVIEW, MODE_CONVERSATIONAL, AssessmentConsent
from app.models.proctoring import ProctoringSession
from app.services import assessment_consent
from app.services.assessment_conversation import pauses

logger = logging.getLogger(__name__)

#: `composition_json["format"]` of an interview.
FORMAT = FORMAT_AI_INTERVIEW
_INTERVIEW_TYPE = "interview"


def _unfinished(conversation: AssessmentConversation) -> bool:
    return (
        conversation.status == "active"
        and conversation.completed_at is None
        and conversation.submit_reason is None
    )


async def is_older(session: AsyncSession, conversation: AssessmentConversation) -> bool:
    """Whether this row was written by an earlier assessment. A new invitation
    still being prepared has no plan yet and only interview questions."""
    if conversation.mode != MODE_CONVERSATIONAL:
        return True
    written_format = (conversation.composition_json or {}).get("format")
    if written_format == FORMAT:
        # A plan of the fixed-count engine (no coverage engine) is older too.
        return (conversation.composition_json or {}).get("engine") != "coverage"
    if conversation.started_at is not None or written_format is not None:
        return True
    other = (
        await session.execute(
            select(CandidateQuestion.id)
            .where(
                CandidateQuestion.job_candidate_link_id == conversation.job_candidate_link_id,
                CandidateQuestion.question_type != _INTERVIEW_TYPE,
            )
            .limit(1)
        )
    ).scalar_one_or_none()
    return other is not None


async def _count_delete(session: AsyncSession, statement) -> int:
    return len((await session.execute(statement)).all())


async def reset_if_older(
    session: AsyncSession,
    conversation: AssessmentConversation,
    link: JobCandidateLink,
    *,
    now: datetime,
) -> bool:
    """Reset `conversation` when it is unfinished and of an older format.
    True when it was reset."""
    if not _unfinished(conversation) or not await is_older(session, conversation):
        return False
    was = (conversation.mode, conversation.started_at is not None)
    questions = await _count_delete(
        session,
        delete(CandidateQuestion)
        .where(CandidateQuestion.job_candidate_link_id == link.id)
        .returning(CandidateQuestion.id),
    )
    cases = await _count_delete(
        session,
        delete(AssessmentCase)
        .where(AssessmentCase.job_candidate_link_id == link.id)
        .returning(AssessmentCase.id),
    )
    messages = await _count_delete(
        session,
        delete(AssessmentMessage)
        .where(AssessmentMessage.conversation_id == conversation.id)
        .returning(AssessmentMessage.id),
    )
    proctoring = await _count_delete(
        session,
        delete(ProctoringSession)
        .where(ProctoringSession.conversation_id == conversation.id)
        .returning(ProctoringSession.id),
    )
    await pauses.close_all_open(session, conversation.id, at=now)
    # A standing video consent is kept for its recordings, never invalidated.
    await assessment_consent.keep_video_consent(session, conversation.id)
    consents = (
        await session.execute(
            update(AssessmentConsent)
            .where(AssessmentConsent.conversation_id == conversation.id)
            .values(report_download_version=None)
            .returning(AssessmentConsent.id)
        )
    ).all()
    conversation.mode = MODE_CONVERSATIONAL
    for column in (
        "started_at", "deadline_at", "submit_reason", "prompt_shown_at", "end_reason",
        "pending_prompt", "pending_question_key", "pending_domain", "pending_kind",
        "delivered_prompt", "turn_allocation_seconds", "draft_answer_json",
        "draft_turn_seq", "draft_saved_at", "composition_json",
        "questions_contract_digest", "questions_contract_version",
        "questions_requested_at", "questions_failed_at",
    ):
        setattr(conversation, column, None)
    conversation.turn_seq = 0
    conversation.next_question_index = 0
    conversation.reasks_used = 0
    conversation.follow_ups_used = 0
    await session.flush()
    logger.warning(
        "interview.restarted conversation_id=%s from_mode=%s started=%s questions=%d "
        "cases=%d messages=%d proctoring_sessions=%d consents_invalidated=%d",
        conversation.id, was[0], was[1], questions, cases, messages, proctoring, len(consents),
    )
    return True

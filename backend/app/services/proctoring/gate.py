"""The questions the assessment API asks proctoring (principle P4).

    require_active(session, conversation)       may this conversation proceed?
    load_for_conversation(session, id)          the session row, or None

A CONSENTED SESSION IS REQUIRED. The interview's start and every answer call
`require_active`, so an interview cannot be opened or advanced without the
candidate having read and agreed to the notice of what is noted.

A NOTE NEVER STOPS A CONVERSATION (owner, 2026-12-28). Nothing in this package
ends a session because of what was noted: there is no warning limit, no
monitoring termination and no heartbeat termination. A session is over only
when the candidate finished (`completed`), stopped answering and did not
return (`abandoned`, the reconciler), or ended in a technical failure. The
two outcomes a behavioural note once produced (`terminated_integrity`,
`terminated_warnings`) are no longer written; a session that ended that way
before stays ended, because its credit was settled and its report written.

Deliberately tiny. It reads rows and decides nothing else.
"""
from __future__ import annotations

import uuid

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.assessment import AssessmentConversation
from app.models.proctoring import (
    ENDED_OUTCOMES,
    OUTCOME_ACTIVE,
    ProctoringSession,
)

__all__ = [
    "CONSENT_REQUIRED_DETAIL",
    "SESSION_ENDED_DETAIL",
    "load_for_conversation",
    "require_active",
]

#: Said to the candidate, so it names what to do. The page shows the consent
#: screen before ever calling `start`, so a candidate reads this only when a
#: session row was lost or a stale tab is retried.
CONSENT_REQUIRED_DETAIL = (
    "This conversation cannot begin until you have read and agreed to the "
    "notice of what is noted."
)
SESSION_ENDED_DETAIL = (
    "This conversation has ended. Your answers up to that point were saved."
)


async def load_for_conversation(
    session: AsyncSession, conversation_id: uuid.UUID
) -> ProctoringSession | None:
    return (
        await session.execute(
            select(ProctoringSession).where(
                ProctoringSession.conversation_id == conversation_id
            )
        )
    ).scalars().first()


async def require_active(
    session: AsyncSession, conversation: AssessmentConversation
) -> ProctoringSession:
    """The proctoring session this conversation runs under, or a 409.

    409 rather than 403: the candidate is who they say they are and is allowed
    to be here; what is missing is a step of the flow. The detail names it.
    """
    proctoring = await load_for_conversation(session, conversation.id)
    if proctoring is None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=CONSENT_REQUIRED_DETAIL)
    if proctoring.outcome in ENDED_OUTCOMES:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=SESSION_ENDED_DETAIL)
    if proctoring.outcome != OUTCOME_ACTIVE:  # pragma: no cover - the CHECK forbids it
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=SESSION_ENDED_DETAIL)
    return proctoring

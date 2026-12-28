"""The new one-time code that reopens an interview after a lost connection.

Final Build Document section 5: "The same link opens again with a new
one-time code." When `returns.come_back` sees the candidate return, it marks
the conversation as needing a code (`require`). Until the code the platform
emailed to the candidate's own address is entered (`send`, `verify`), the
interview shows but takes no Ready, answer or draft (`require_cleared`).

The code is a security code (`services/security_codes`, purpose
`interview_resume`, subject the conversation and the candidate), so it has
the same lifetime, attempts, resend wait and fail-closed store. The mark
lives in the short-lived store for the whole return window.
"""
from __future__ import annotations

import uuid

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import kv
from app.services import security_codes, security_email

PURPOSE = "interview_resume"
TEMPLATE = "security_code_resume"
#: As long as a return may take.
MARK_TTL_SECONDS = 26 * 3600
CODE_NEEDED_DETAIL = "Enter the code we sent to your email to carry on with your interview."
CODE_REFUSED_DETAIL = "That code is not right, or it has expired. Ask for a new one."


def _mark(conversation_id: uuid.UUID) -> str:
    return f"interview_resume:{conversation_id}"


def _subject(conversation_id: uuid.UUID, user_id: uuid.UUID) -> str:
    return f"{conversation_id}:{user_id}"


async def require(conversation_id: uuid.UUID) -> None:
    await kv.set(_mark(conversation_id), "1", MARK_TTL_SECONDS)


async def pending(conversation_id: uuid.UUID) -> bool:
    return await kv.get(_mark(conversation_id)) is not None


async def require_cleared(conversation_id: uuid.UUID) -> None:
    if await pending(conversation_id):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=CODE_NEEDED_DETAIL)


async def send(session: AsyncSession, *, conversation_id: uuid.UUID, user_id: uuid.UUID, email: str) -> None:
    """Email a new code to the candidate's own address. Nothing is sent when
    no code is needed."""
    if not await pending(conversation_id):
        return
    code = await security_codes.issue_code(PURPOSE, _subject(conversation_id, user_id))
    security_email.dispatch_security_email(email, TEMPLATE, {"code": code}, session=session)


async def verify(*, conversation_id: uuid.UUID, user_id: uuid.UUID, code: str) -> None:
    """A right code clears the mark; a wrong one is a 400."""
    if not await security_codes.check_code(PURPOSE, _subject(conversation_id, user_id), code):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=CODE_REFUSED_DETAIL)
    await kv.delete(_mark(conversation_id))

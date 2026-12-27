"""Extra time for a candidate who needs it (Final Build Document section 5).

If a candidate needs more time because of a disability, the employer allows it
before the start, even beyond 90 minutes. Only the minutes are kept
(`assessment_conversations.extra_time_minutes`); the reason is never asked for
or stored, and the report says only "Extra time given". The clock reads the
minutes (`assessment_conversation.clock`). Once the conversation has started,
the extra time cannot change.
"""
from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import CurrentUser, get_tenant_db, require_capability
from app.models.assessment import AssessmentConversation
from app.services import capabilities as caps
from app.services import job_access
from app.services.assessment_conversation import clock
from app.services.assessment_conversation.coverage import EXTRA_TIME_SENTENCE
from app.services.audit import audit

router = APIRouter()

NOT_FOUND = "Assessment not found"
STARTED_DETAIL = "The conversation has started, so its time can no longer change."


class ExtraTimeIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    #: 0 takes the extra time away.
    extra_minutes: int = Field(ge=0, le=clock.MAX_EXTRA_MINUTES)


class ExtraTimeOut(BaseModel):
    extra_minutes: int
    extra_time_given: bool
    #: "Extra time given" when any is allowed, as the report says it.
    label: str | None
    #: False once the conversation has started.
    editable: bool


def _out(conversation: AssessmentConversation) -> ExtraTimeOut:
    minutes = int(conversation.extra_time_minutes or 0)
    return ExtraTimeOut(
        extra_minutes=minutes, extra_time_given=minutes > 0, label=EXTRA_TIME_SENTENCE if minutes else None,
        editable=conversation.started_at is None,
    )


async def _conversation(session: AsyncSession, user: CurrentUser, link_id: uuid.UUID) -> AssessmentConversation:
    await job_access.require_link(session, user, link_id, detail=NOT_FOUND)
    found = (await session.execute(
        select(AssessmentConversation).where(AssessmentConversation.job_candidate_link_id == link_id)
    )).scalar_one_or_none()
    if found is None:
        raise HTTPException(status_code=404, detail=NOT_FOUND)
    return found


@router.get("/applications/{link_id}/assessment/extra-time", response_model=ExtraTimeOut)
async def read_extra_time(
    link_id: uuid.UUID,
    user: CurrentUser = Depends(require_capability(caps.SEND_OUTREACH)),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> ExtraTimeOut:
    return _out(await _conversation(session, user, link_id))


@router.put("/applications/{link_id}/assessment/extra-time", response_model=ExtraTimeOut)
async def set_extra_time(
    link_id: uuid.UUID,
    body: ExtraTimeIn,
    user: CurrentUser = Depends(require_capability(caps.SEND_OUTREACH)),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> ExtraTimeOut:
    """Allow extra time before the start. Refused once it has started."""
    conversation = await _conversation(session, user, link_id)
    if conversation.started_at is not None:
        raise HTTPException(status_code=409, detail=STARTED_DETAIL)
    conversation.extra_time_minutes = body.extra_minutes or None
    await audit(
        session, tenant_id=user.tenant_id, actor_user_id=user.user_id, action="assessment.extra_time_set",
        target_type="job_candidate_link", target_id=link_id, metadata={"extra_time_given": body.extra_minutes > 0},
    )
    await session.flush()
    return _out(conversation)

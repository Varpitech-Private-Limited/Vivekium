"""The candidate's side of an assessment paper: 30 questions on one clock (W-89).

Every route proves the application is the caller's own (404 otherwise) with the
one check the assessment routes share, takes the row lock on the conversation,
and answers with the same `PaperView`. The rules are in
`services/assessment_paper/delivery.py`; these handlers only say who is asking.

An assessment STARTED before the paper existed finishes on the earlier routes
(`api/assessment_conversation.py`), so here it is a 409 the page can recognise.
"""
from __future__ import annotations

import uuid
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.assessment_conversation import _candidate_link, _invited_conversation
from app.api.deps import CurrentUser, get_candidate_db, get_current_candidate
from app.models.dual_mode import MODE_PAPER
from app.schemas.assessment_paper import PaperAnswerIn, PaperSubmitIn, PaperView
from app.services.assessment_paper import delivery
from app.services.rate_limit import rate_limit

router = APIRouter()

EARLIER_ASSESSMENT = {
    "code": "earlier_assessment",
    "message": "You started this assessment in its earlier form. Continue it from there.",
}

_read_limit = Depends(rate_limit("paper_read", limit=120, window=60))
#: Drafts are saved while the candidate types code, so this is well above a
#: person's pace and well below a flood.
_write_limit = Depends(rate_limit("paper_answer", limit=90, window=60))


async def _paper(
    link_id: uuid.UUID,
    user: CurrentUser = Depends(get_current_candidate),
    session: AsyncSession = Depends(get_candidate_db, scope="function"),
) -> delivery.Paper:
    link, job = await _candidate_link(session, user, link_id)
    conversation = await _invited_conversation(session, link, lock=True)
    if conversation.started_at is not None and conversation.mode != MODE_PAPER:
        raise HTTPException(status_code=409, detail=EARLIER_ASSESSMENT)
    return await delivery.open_paper(session, job=job, link=link, conversation=conversation)


@router.get("/papers/{link_id}", response_model=PaperView, dependencies=[_read_limit])
async def read_paper(paper: delivery.Paper = Depends(_paper)) -> dict[str, Any]:
    """The paper now. Asks for the questions when nobody has."""
    return await delivery.view(paper)


@router.post(
    "/papers/{link_id}/start",
    response_model=PaperView,
    dependencies=[Depends(rate_limit("assessment_start", limit=10, window=60))],
)
async def start_paper(paper: delivery.Paper = Depends(_paper)) -> dict[str, Any]:
    """Start the clock, once. A second call returns the running paper."""
    return await delivery.view(paper, *await delivery.start(paper))


@router.get(
    "/papers/{link_id}/questions/{question_id}",
    response_model=PaperView,
    dependencies=[_read_limit],
)
async def open_question(
    question_id: uuid.UUID, paper: delivery.Paper = Depends(_paper)
) -> dict[str, Any]:
    """Reopen a marked question, or return to the one reached."""
    await delivery.open_question(paper, question_id)
    return await delivery.view(paper)


@router.put(
    "/papers/{link_id}/questions/{question_id}",
    response_model=PaperView,
    dependencies=[_write_limit],
)
async def answer_question(
    question_id: uuid.UUID, body: PaperAnswerIn, paper: delivery.Paper = Depends(_paper)
) -> dict[str, Any]:
    """Submit, mark or save the answer to one open question."""
    await delivery.answer_question(
        paper, question_id, body.answer, body.action, behaviour=body.behaviour
    )
    return await delivery.view(paper)


@router.post(
    "/papers/{link_id}/submit", response_model=PaperView, dependencies=[_write_limit]
)
async def submit_paper(
    body: PaperSubmitIn, paper: delivery.Paper = Depends(_paper)
) -> dict[str, Any]:
    """End the paper. Marked questions with a saved choice are counted."""
    await delivery.submit(paper)
    return await delivery.view(paper)

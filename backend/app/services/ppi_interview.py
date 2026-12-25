"""An application's question rows, and the general standard an answer is
graded against when its question carries no rubric of its own.

The writer that once wrote a PPI question at the moment it was asked
(`write_question`) was removed on 2026-12-25 with its prompt: the AI interview
(`assessment_conversation`, W-106) writes every question and its rubric, and
nothing called it. `tests/test_ppi_writer_removed.py` keeps it gone.
"""
from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.assessment import CandidateQuestion

__all__ = ["DEFAULT_RUBRIC", "load_for_link"]

DEFAULT_RUBRIC: dict[str, str] = {
    "0_39": "No relevant example or materially incorrect approach.",
    "40_59": "Partial knowledge with limited practical evidence.",
    "60_74": "Sound practical approach with a credible example.",
    "75_89": "Strong depth, trade-offs, and measurable outcomes.",
    "90_100": "Exceptional depth, judgement, outcomes, and transferable insight.",
}


async def load_for_link(
    session: AsyncSession, link_id: Any
) -> list[CandidateQuestion]:
    """This candidate's questions in ask order. The scorer's input."""
    rows = (
        await session.execute(
            select(CandidateQuestion)
            .where(CandidateQuestion.job_candidate_link_id == link_id)
            .order_by(CandidateQuestion.ordinal)
        )
    ).scalars().all()
    return list(rows)

"""Seeding an executed (v2) coding question with its answer key.

The product writes no new one since the assessment paper (W-89), and still
delivers, runs and grades the ones an assessment already in progress holds.
A world that needs one builds it here through the product's own payload model
and `keys.stage_key`, because the key is sealed by a digest the read path
recomputes, and a key written any other way is one the product refuses.
"""
from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.assessment import CandidateQuestion
from app.services.assessment_formats import types
from app.services.coding_assessment import keys as coding_keys
from app.services.coding_assessment.payload import CodingPayloadV2


@dataclass(frozen=True)
class CodingQuestionDraft:
    """A validated coding question, ready for `persist_coding_question`.

    `statement` becomes `candidate_questions.prompt`; `payload` is the v2
    payload, candidate-safe by construction. The answer-key fields never
    appear in a repr.
    """

    title: str
    statement: str
    payload: dict[str, Any]
    rubric: dict[str, Any]
    reference_language: str
    validation: dict[str, Any]
    generated_at: datetime
    hidden_tests: tuple[coding_keys.HiddenTest, ...] = field(repr=False)
    reference_source: str = field(repr=False)
    expected_approach: str = field(repr=False)


async def persist_coding_question(
    session: AsyncSession, question: CandidateQuestion, draft: CodingQuestionDraft
) -> None:
    """Write a validated draft onto its question row and stage its answer key.

    Runs in the CALLER's transaction, so the question and its key commit or
    roll back together: a coding question with no key could not be graded,
    and a key with no question is a secret nobody can reach. The question row
    must carry its tenant; its id is assigned here when the caller has not.
    The payload is validated again, because a draft can be built by hand and
    the model forbidding extra keys is what keeps the key out of it.
    """
    if question.tenant_id is None:
        raise ValueError("a coding question must carry its tenant before it is persisted")
    payload = CodingPayloadV2.model_validate(draft.payload).model_dump()
    if question.id is None:
        question.id = uuid.uuid4()
    question.question_type = types.CODING
    question.prompt = draft.statement
    question.payload_json = payload
    question.rubric_json = dict(draft.rubric)
    question.generated_at = draft.generated_at
    session.add(question)
    await session.flush()
    coding_keys.stage_key(
        session,
        question_id=question.id,
        tenant_id=question.tenant_id,
        tests=draft.hidden_tests,
        reference_language=draft.reference_language,
        reference_source=draft.reference_source,
        expected_approach=draft.expected_approach,
        validation=draft.validation,
    )
    await session.flush()

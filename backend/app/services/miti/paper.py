"""Miti grades a submitted assessment PAPER. Deterministic: no model decides a point.

A paper (W-89, `assessment_conversations.mode = 'paper'`) is choices and at most
two coding answers. Every question is worth 0 to 1 point, and a skill's internal
score is the weighted mean of the points of the questions written for it:

    single answer         1 or 0                       `assessment_answers.auto_score`
    several answers       the fraction earned          `assessment_answers.auto_score`
    case study            strongest 1, acceptable 0.7,
                          weak 0.3, harmful 0          `assessment_answers.auto_score`
    coding                the reviewer's band: strong 1,
                          workable 0.7, weak 0.3       `assessment_answers.ai_evaluation_json`
    no response           0, for every kind

A coding question weighs 5 and every other question 1. There are no minus marks.

WHAT THIS REPLACES FOR A PAPER, AND WHY
---------------------------------------
The transcript methods of `items.py` read prose: a rubric per spoken answer, one
judgement across a behavioural skill, related passages. A chosen option is not
prose, so none of them runs. The same is true of the five dimension evaluators
(`pipeline`): they band a candidate's own words for depth, consistency and
authenticity, and a list of choices has none of those to read. Asking them would
pay for five answers of "insufficient evidence" and send every paper to a person
for low confidence. `live.evaluate_paper` therefore runs none of them, and the
run records `EVALUATORS_NOT_RUN` in its provenance.

Everything after the skill grades is unchanged: the priority-weighted bucket
scores, the Must-have rules, the caps and the cut-points are `aggregation`,
`caps` and `rating`, the same code every other assessment is graded by.

NOT ASSESSED IS NOT A LOW GRADE
-------------------------------
A skill no question was written for is not assessed: nobody asked, so nothing was
learned. A coding answer whose review never succeeded is not assessed either. A
question the candidate was asked and left blank is worth 0, and that is a fact
about the candidate.
"""
from __future__ import annotations

import logging
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Mapping, Sequence

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.assessment import AssessmentAnswer, CandidateQuestion
from app.services import rating
from app.services.assessment_contract import BUCKET_MUST_HAVE, ContractSkill
from app.services.assessment_formats import types as question_types
from app.services.evidence import tiers
from app.services.miti import aggregation, items
from app.services.miti.grades import (
    ANSWER_GRADED,
    ANSWER_NOT_ASSESSED,
    ANSWER_UNANSWERED,
    METHOD_CODING,
    METHOD_OBJECTIVE,
    METHOD_UNANSWERED,
    ItemEvaluation,
    SkillGrade,
)

logger = logging.getLogger(__name__)

#: How long scoring waits for a coding answer's review before it goes on without
#: it. Two nights: a review lost shortly before one sweep is resent by the next.
REVIEW_MAX_WAIT = timedelta(hours=48)

__all__ = [
    "CODING_BANDS",
    "CODING_BAND_POINTS",
    "CODING_WEIGHT",
    "EVALUATORS_NOT_RUN",
    "MODE_PAPER",
    "coding_band",
    "evaluate_question",
    "grade_skills",
    "is_paper",
    "must_have_evidence",
    "needs_a_person",
    "review_flags",
    "review_owed",
    "scoring_waits",
    "weight_of",
]

MODE_PAPER = "paper"

BAND_STRONG = "strong"
BAND_WORKABLE = "workable"
BAND_WEAK = "weak"
CODING_BANDS: tuple[str, ...] = (BAND_STRONG, BAND_WORKABLE, BAND_WEAK)
#: The reviewer chooses a band in words; the points are code.
CODING_BAND_POINTS: dict[str, float] = {BAND_STRONG: 1.0, BAND_WORKABLE: 0.7, BAND_WEAK: 0.3}
CODING_WEIGHT = 5.0

#: Written to the report's internal provenance for every paper.
EVALUATORS_NOT_RUN = (
    "miti.dimensions: not run, a paper holds choices and reviewed code, not prose"
)

FAILURE_CODING_REVIEW_FAILED = "coding_review_failed"
FAILURE_CODING_REVIEW_PENDING = "coding_review_pending"


def is_paper(conversation: Any) -> bool:
    return getattr(conversation, "mode", None) == MODE_PAPER


def weight_of(question: Any) -> float:
    """5 for a coding question, 1 for any other. From the question's TYPE, so a
    row written without a weight cannot move a grade."""
    return CODING_WEIGHT if question.question_type == question_types.CODING else 1.0


def _review(record: Any) -> Mapping[str, Any]:
    review = getattr(record, "ai_evaluation_json", None)
    return review if isinstance(review, Mapping) else {}


def _code(record: Any) -> str:
    return str((getattr(record, "answer_json", None) or {}).get("code") or "").strip()


def coding_band(record: Any) -> str | None:
    """The reviewer's band for a coding answer, or None when there is none."""
    band = _review(record).get("band")
    return band if band in CODING_BANDS else None


def review_owed(question: Any, record: Any) -> bool:
    """A coding answer whose review has neither finished nor given up."""
    return (
        question.question_type == question_types.CODING
        and record is not None
        and bool(_code(record))
        and coding_band(record) is None
        and not _review(record).get("not_assessed")
    )


async def scoring_waits(session: AsyncSession, conversation_id: uuid.UUID) -> int:
    """How many coding answers scoring must still wait for.

    The review's own completion dispatches scoring again. An answer older than
    `REVIEW_MAX_WAIT` stops being waited for and reads "Not assessed".
    """
    cutoff = datetime.now(timezone.utc) - REVIEW_MAX_WAIT
    rows = (
        await session.execute(
            select(CandidateQuestion, AssessmentAnswer)
            .join(AssessmentAnswer, AssessmentAnswer.question_id == CandidateQuestion.id)
            .where(
                AssessmentAnswer.conversation_id == conversation_id,
                AssessmentAnswer.submitted_at > cutoff,
                CandidateQuestion.question_type == question_types.CODING,
            )
        )
    ).all()
    return sum(review_owed(question, answer) for question, answer in rows)


def evaluate_question(question: Any, record: Any) -> ItemEvaluation:
    """One question's points as an internal 0 to 100 score. Pure.

    THE one reading of a paper answer: the skill grades, the question bank's
    outcome and the V-HINT Analysis all come through here.
    """
    weight = weight_of(question)
    if question.question_type == question_types.CODING:
        if record is None or not _code(record):
            return ItemEvaluation(question.id, ANSWER_UNANSWERED, 0, weight, METHOD_UNANSWERED)
        band = coding_band(record)
        if band is None:
            failure = (
                FAILURE_CODING_REVIEW_PENDING
                if review_owed(question, record)
                else FAILURE_CODING_REVIEW_FAILED
            )
            return ItemEvaluation(
                question.id, ANSWER_NOT_ASSESSED, None, weight, METHOD_CODING, failure
            )
        points = CODING_BAND_POINTS[band]
        return ItemEvaluation(
            question.id, ANSWER_GRADED, round(points * 100), weight, METHOD_CODING
        )
    if record is None or record.auto_score is None:
        return ItemEvaluation(question.id, ANSWER_UNANSWERED, 0, weight, METHOD_UNANSWERED)
    points = float(record.auto_score)
    if not 0.0 <= points <= 1.0:
        raise ValueError(f"question {question.id} carries points outside 0 to 1: {points!r}")
    return ItemEvaluation(question.id, ANSWER_GRADED, round(points * 100), weight, METHOD_OBJECTIVE)


def _grade_skill(skill: ContractSkill, evaluated: Sequence[ItemEvaluation]) -> SkillGrade:
    scored = [item for item in evaluated if item.score is not None]
    if not scored:
        return SkillGrade(
            skill_id=skill.id,
            name=skill.name,
            bucket=skill.bucket,
            priority=skill.priority,
            status=ANSWER_NOT_ASSESSED,
            score=None,
            grade=None,
            items=tuple(evaluated)
            or (
                ItemEvaluation(
                    None, ANSWER_NOT_ASSESSED, None, 1.0, METHOD_UNANSWERED, items.FAILURE_NO_QUESTION
                ),
            ),
        )
    score = items.weighted_mean(scored)
    blank = all(item.status == ANSWER_UNANSWERED for item in scored)
    return SkillGrade(
        skill_id=skill.id,
        name=skill.name,
        bucket=skill.bucket,
        priority=skill.priority,
        status=ANSWER_UNANSWERED if blank else ANSWER_GRADED,
        score=score,
        grade=rating.grade_for_percent(score),
        partially_assessed=len(scored) < len(evaluated),
        items=tuple(evaluated),
    )


def grade_skills(
    skills: Sequence[ContractSkill],
    questions: Sequence[Any],
    structured: Mapping[str, Any],
) -> tuple[SkillGrade, ...]:
    """Every skill of the locked contract, in contract order. None is dropped."""
    by_skill: dict[uuid.UUID, list[ItemEvaluation]] = {}
    for question in questions:
        if question.competency_id is None:
            continue
        by_skill.setdefault(question.competency_id, []).append(
            evaluate_question(question, structured.get(str(question.id)))
        )
    graded = tuple(_grade_skill(skill, by_skill.get(skill.id, ())) for skill in skills)
    for grade in graded:
        if not grade.assessed:
            logger.warning(
                "miti.paper_skill_not_assessed skill_id=%s reason=%s",
                grade.skill_id, grade.items[0].failure,
            )
    return graded


def needs_a_person(grade: SkillGrade) -> bool:
    """A skill whose missing grade a person must look at: a Must-have nobody
    could grade, or a coding review that never succeeded. A Nice-to-have or a
    Capability the paper had no room for is stated "Not assessed" and holds
    nothing: that is the paper's design, not a failure of it."""
    if grade.assessed:
        return grade.partially_assessed
    return (
        grade.bucket == BUCKET_MUST_HAVE
        or grade.items[0].failure != items.FAILURE_NO_QUESTION
    )


def must_be_read(record: Any) -> bool:
    """The automatic review could not rely on all of this code
    (`assessment_paper.coding_review` says when)."""
    return _review(record).get("needs_human_review") is True


def review_flags(
    skills: Sequence[ContractSkill], questions: Sequence[Any], structured: Mapping[str, Any]
) -> list[str]:
    """Why a person must read a coding answer themselves. An honest answer may be
    flagged, so the reason accuses nobody. It moves no grade."""
    asked = {
        question.competency_id for question in questions
        if question.question_type == question_types.CODING
        and must_be_read(structured.get(str(question.id)))
    }
    return [
        f"the code written for {skill.name} could not be relied on in full by the automatic review; read it yourself"
        for skill in skills if skill.id in asked
    ]


def must_have_evidence(
    graded: Sequence[SkillGrade],
) -> dict[str, aggregation.MustHaveEvidence]:
    """What the paper itself holds for each Must-have.

    E3, the Runbook's tier for an assessment (section 6.1): above E1, so a
    Must-have the candidate was tested on is never reported as resting on a
    self-report. A Must-have nobody asked about has none. Whether the session
    was monitored is NOT read: the tier feeds the confidence score, and
    proctoring touches nothing that scores (P3).
    """
    return {
        grade.name: aggregation.MustHaveEvidence(
            tiers=tuple(tiers.E3 for item in grade.items if item.score is not None),
            independence_groups=1 if grade.assessed else 0,
        )
        for grade in graded
        if grade.bucket == BUCKET_MUST_HAVE
    }

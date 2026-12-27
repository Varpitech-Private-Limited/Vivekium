"""The recorded questions and answers of one application, paired for a reader.

`assessment_messages` stores speakers in sequence, which is the right shape to
write and the wrong shape to read. The pairing, the answer key shown beside an
answer and the correctness word are decided once, here, for the recruiter's
transcript route and for the last section of an earlier V-HINT Analysis report.

Join and Stay turns are never shown verbatim: their answers come last, from
`join_stay_answers`, as every employer account reads them (a private answer
shows only its topic, build document section 6).
"""
from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.assessment import (
    AssessmentAnswer,
    AssessmentConversation,
    AssessmentMessage,
    CandidateQuestion,
    JobCompetency,
)
from app.models.candidate import JobCandidateLink
from app.models.vhint import JobVHintSettings, JoinStayAnswers
from app.schemas.assessments import TranscriptAnswerDetailOut, TranscriptExchangeOut
from app.services import ppi_interview
from app.services.assessment_formats import rendering as format_rendering
from app.services.assessment_formats import scoring as format_scoring
from app.services.assessment_formats import types as question_types
from app.services.miti import interview
from app.services.vhint import join_stay


async def conversation_for(
    session: AsyncSession, link_id: Any
) -> AssessmentConversation | None:
    return (
        await session.execute(
            select(AssessmentConversation).where(
                AssessmentConversation.job_candidate_link_id == link_id
            )
        )
    ).scalars().first()


async def _criterion_labels(
    session: AsyncSession, link: JobCandidateLink, questions: list[CandidateQuestion]
) -> dict[str, str]:
    """{question_key: human label} for every key this candidate could produce.

    The scorer keys on a row id, so the raw transcript is a wall of UUIDs. This
    resolves them in a fixed number of queries rather than one per exchange --
    the N+1 here would be 60 round trips on an ordinary interview.

    TWO key shapes, because a transcript outlives the design that wrote it:

      CandidateQuestion.id  what the unified conversation stamps today
      JobCompetency.id      what PPI questions were keyed on before Draft v4

    Both are resolved rather than only the current one. A recruiter opening a
    report written last month is the exact case this screen exists for, and an
    unresolved key renders as a UUID beside the answer it labels. A third shape,
    the retired per-candidate technical track's row id, is gone with its table
    (migration 0128): it held no row anywhere it was dropped, so no stored
    transcript carries one.
    """
    labels: dict[str, str] = {}
    competencies = (
        await session.execute(
            select(JobCompetency.id, JobCompetency.name).where(
                JobCompetency.job_id == link.job_id
            )
        )
    ).all()
    by_competency = {competency_id: name for competency_id, name in competencies}
    for competency_id, name in by_competency.items():
        labels[str(competency_id)] = name

    for question in questions:
        name = by_competency.get(question.competency_id)
        if name:
            labels[str(question.id)] = name

    return labels


def _answer_key(row: CandidateQuestion) -> dict[str, Any]:
    """What the recruiter sees BESIDE the candidate's choice: the correct
    option ids, the accepted answers per blank, the approach a coding
    answer is read against. Prose and identifiers; never a score.
    """
    payload = dict(row.payload_json or {})
    if row.question_type == question_types.MCQ_SINGLE:
        return {"correct_option_id": payload.get("correct_option_id")}
    if row.question_type == question_types.MCQ_MULTI:
        return {"correct_option_ids": list(payload.get("correct_option_ids") or [])}
    if row.question_type == question_types.FILL_BLANK:
        return {
            "accepted": [
                list(blank.get("accepted") or [])
                for blank in sorted(payload.get("blanks") or [], key=lambda item: item.get("index", 0))
            ]
        }
    if row.question_type == question_types.CODING:
        return {"expected_approach": payload.get("expected_approach")}
    return {}


def _answer_detail(
    row: CandidateQuestion,
    record: AssessmentAnswer | None,
) -> TranscriptAnswerDetailOut | None:
    """The per-format view of one answer (assessment-spec-doc 7).

    Correctness is a WORD, time spent is a PHRASE, and the AI evaluation is
    its reasoning and citations. `auto_score`, the per-criterion numbers and
    the seconds all stay on the row. None for a pre-format short-answer row
    with no structured record, which is every exchange written before 0076.
    """
    if record is None and row.question_type == question_types.SHORT_ANSWER:
        return None
    evaluation = dict(getattr(record, "ai_evaluation_json", None) or {})
    detail = TranscriptAnswerDetailOut(
        time_spent=format_rendering.time_spent_phrase(
            record.time_spent_seconds if record is not None else None
        ),
    )
    if question_types.is_structured(row.question_type):
        detail.payload = question_types.candidate_view(row.id, row.question_type, row.payload_json)
        detail.answer = dict(record.answer_json or {}) if record is not None else {}
        detail.answer_key = _answer_key(row)
    if row.question_type in question_types.OBJECTIVE_TYPES:
        detail.blank_results = [str(item) for item in evaluation.get("blank_results") or []]
        detail.correctness = (
            format_scoring.NOT_ASSESSED
            if format_scoring.RESULT_NOT_ASSESSED in detail.blank_results
            else format_scoring.correctness_word(
                record.auto_score if record is not None else None
            )
        )
    if row.question_type == interview.QUESTION_TYPE:
        detail.grade_word, detail.reason = interview.report_word(record)
    if row.question_type in (question_types.EVIDENCE_BASED, question_types.CODING):
        detail.evaluation_reasoning = evaluation.get("reasoning") or None
        detail.evaluation_citations = [str(item) for item in evaluation.get("citations") or []]
        detail.not_executed_note = evaluation.get("not_executed_note") or None
    return detail


async def load(
    session: AsyncSession, link: JobCandidateLink, conversation: AssessmentConversation
) -> list[TranscriptExchangeOut]:
    """Every question asked and the answer it received, in order."""
    messages = (
        await session.execute(
            select(AssessmentMessage)
            .where(AssessmentMessage.conversation_id == conversation.id)
            .order_by(AssessmentMessage.ordinal)
        )
    ).scalars().all()
    questions = await ppi_interview.load_for_link(session, link.id)
    labels = await _criterion_labels(session, link, questions)
    rows_by_key = {str(question.id): question for question in questions}
    records = {
        str(record.question_id): record
        for record in (
            await session.execute(
                select(AssessmentAnswer).where(
                    AssessmentAnswer.conversation_id == conversation.id
                )
            )
        ).scalars().all()
    }

    # Pair each agent line with the candidate line that answered it. Walking the
    # ordinals rather than zipping alternate rows: the last question of an
    # abandoned assessment has no answer, and zipping would silently pair it
    # with someone else's.
    exchanges: list[TranscriptExchangeOut] = []
    seen_keys: set[str] = set()
    pending: AssessmentMessage | None = None
    for message in messages:
        if join_stay.is_join_stay_message(message.question_key):
            continue
        if message.speaker == "agent":
            pending = message
            continue
        if pending is None:
            continue
        key = pending.question_key or ""
        # A follow-up or re-ask reuses its parent's key by design, which is
        # exactly how the scorers file it as more evidence for one question. It
        # is therefore also how we recognise one here, with no extra column.
        follow_up = key in seen_keys
        if key:
            seen_keys.add(key)
        row = rows_by_key.get(key)
        exchanges.append(
            TranscriptExchangeOut(
                ordinal=len(exchanges) + 1,
                domain=pending.domain,
                question=pending.content,
                answer=message.content,
                criterion=labels.get(key),
                follow_up=follow_up,
                asked_at=pending.created_at,
                question_type=row.question_type if row is not None else None,
                resume_anchor=row.resume_anchor if row is not None else None,
                # The structured record belongs to the BASE exchange; a
                # follow-up is more evidence for the same question and shows
                # the anchor, never a second copy of the detail.
                detail=(
                    _answer_detail(row, records.get(key))
                    if row is not None and not follow_up
                    else None
                ),
            )
        )
        pending = None
    return exchanges + await _join_stay_exchanges(session, link, len(exchanges))


async def _join_stay_exchanges(
    session: AsyncSession, link: JobCandidateLink, before: int
) -> list[TranscriptExchangeOut]:
    answers = (
        await session.execute(
            select(JoinStayAnswers.answers_json).where(
                JoinStayAnswers.job_candidate_link_id == link.id
            )
        )
    ).scalar()
    if not answers:
        return []
    inputs = (
        await session.execute(
            select(JobVHintSettings.join_stay_json).where(JobVHintSettings.job_id == link.job_id)
        )
    ).scalar()
    return [
        TranscriptExchangeOut(
            ordinal=before + item["number"],
            domain=join_stay.TRANSCRIPT_KEY,
            question=item["question"],
            answer=item["answer"],
            criterion=join_stay.TRANSCRIPT_LABEL,
        )
        for item in join_stay.employer_items(answers, (inputs or {}).get("stay_horizon_years"))
    ]

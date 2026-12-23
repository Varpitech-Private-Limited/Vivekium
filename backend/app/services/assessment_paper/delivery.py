"""Sitting a paper: prepare, start, answer, mark, submit, and close at time out.

WHERE THE CANDIDATE IS, in two columns of the conversation row:

`next_question_index`   the furthest question reached, in paper order. Every
                        question before it was submitted or marked.
`pending_question_key`  a marked question reopened, or NULL when the question
                        reached is the one on screen.

An `assessment_answers` row exists only when there is an answer. `marked` is a
choice still open (kept for later, or the draft of the question on screen) and
`final` is submitted. No row means no response. Every status a screen shows is
derived from those, so there is no second record to disagree with them.

Callers hold the row lock on the conversation, so two tabs, a double click and
a retry run one after the other, and each of them is safe to repeat.

A paper ends once: the candidate submits, the clock runs out, or proctoring
ends the session. `submit_reason` is what says so; `finish` writes it.
"""
from __future__ import annotations

import logging
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from fastapi import HTTPException
from sqlalchemy import delete, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.models.assessment import AssessmentAnswer, AssessmentConversation, CandidateQuestion
from app.models.assessment_paper import AssessmentCase
from app.models.candidate import JobCandidateLink
from app.models.dual_mode import MODE_PAPER
from app.models.job import Job
from app.models.proctoring import ProctoringSession
from app.schemas.assessments import AnswerBehaviourIn
from app.schemas.proctoring import WarningOut
from app.services import (
    assessment_consent,
    assessment_contract,
    credit_reconciliation,
    entitlements,
    hiring_pipeline,
    locks,
    telemetry_events,
)
from app.services.assessment_conversation import pauses
from app.services.assessment_formats import types as question_types
from app.services.assessment_paper import clock as paper_clock
from app.services.assessment_paper import scoring
from app.services.leadership import context as leadership_context
from app.services.proctoring import behaviour as proctoring_behaviour
from app.services.proctoring import gate as proctoring_gate
from app.services.projects import gate as project_gate
from app.workers.dispatch import dispatch_after_commit

logger = logging.getLogger(__name__)

# States of the whole paper.
WAITING_PROJECTS = "waiting_projects"
PREPARING = "preparing"
FAILED = "failed"
READY = "ready"
IN_PROGRESS = "in_progress"
FINISHED = "finished"

# States of one question.
CURRENT = "current"
UNSEEN = "unseen"
MARKED = "marked"
SUBMITTED = "submitted"
LOCKED = "locked"

ANSWER_MARKED = "marked"
ANSWER_FINAL = "final"

ACTION_SUBMIT = "submit"
ACTION_MARK = "mark"
ACTION_SAVE = "save"

REASON_CANDIDATE = "candidate"
REASON_TIME_UP = "time_up"
REASON_SESSION_ENDED = "session_ended"

SECTION_LABELS: dict[str, str] = {
    "conceptual": "Conceptual questions",
    "case_study": "Case study",
    "coding": "Coding",
}

GENERATE_TASK = "pickready.generate_candidate_questions"
REVIEW_TASK = "pickready.review_paper_coding"
SCORE_TASK = "pickready.run_functional_assessment"
PROCTORING_REPORT_TASK = "pickready.generate_proctoring_report"
#: The least time between a failed preparation and the next request.
RETRY_GAP_SECONDS = 60

PREPARING_DETAIL = "Preparing your assessment"
PREPARATION_FAILED_DETAIL = (
    "We could not prepare your assessment. Please try again in a few minutes."
)
#: No matching run has taken the application in, so nothing fixed exists to
#: write the questions from. Only the company can change that.
WAITING_FOR_COMPANY_DETAIL = (
    "The company has one more step to complete before your questions can be written. "
    "There is nothing you need to do. Your invitation stays open and the clock has not started."
)
NOT_STARTED_DETAIL = "This assessment has not started yet."
JOB_CLOSED_DETAIL = "This job has closed, so this assessment can no longer be started."
NOT_FOUND_DETAIL = "That question was not found in this assessment."
NOT_OPEN_DETAIL = "That question is not open. Your assessment shows the questions you can answer."
ALREADY_SUBMITTED_DETAIL = "You have already submitted that question, so its answer cannot change."
ANSWER_NEEDED_DETAIL = "Choose or write an answer before you submit this question."
ANSWER_SHAPE_DETAIL = "That answer does not fit this question. Please answer it again."
FINISHED_DETAILS: dict[str, str] = {
    REASON_CANDIDATE: "Your assessment is submitted. There is nothing more to answer.",
    REASON_TIME_UP: (
        "Your time is over, so your assessment was submitted. The answers you "
        "submitted and the choices you saved are counted."
    ),
    REASON_SESSION_ENDED: proctoring_gate.SESSION_ENDED_DETAIL,
}


@dataclass
class Paper:
    session: AsyncSession
    job: Job
    link: JobCandidateLink
    conversation: AssessmentConversation
    questions: list[CandidateQuestion]
    answers: dict[uuid.UUID, AssessmentAnswer]
    now: datetime
    clock: paper_clock.PaperClock | None = None
    warning: WarningOut | None = None

    @property
    def finished(self) -> bool:
        return self.conversation.submit_reason is not None or self.conversation.status != "active"

    def index(self, question: CandidateQuestion) -> int:
        return self.questions.index(question)

    def find(self, question_id: uuid.UUID) -> CandidateQuestion:
        for question in self.questions:
            if question.id == question_id:
                return question
        raise HTTPException(status_code=404, detail=NOT_FOUND_DETAIL)

    def statuses(self) -> dict[uuid.UUID, str]:
        """Every question's state, derived. In a linked case only the first
        part that is not submitted can be open; the later ones are locked."""
        reached = self.conversation.next_question_index
        waiting_cases: set[uuid.UUID] = set()
        states: dict[uuid.UUID, str] = {}
        for index, question in enumerate(self.questions):
            answer = self.answers.get(question.id)
            if answer is not None and answer.state == ANSWER_FINAL:
                states[question.id] = SUBMITTED
                continue
            if question.case_id is not None and question.case_id in waiting_cases:
                states[question.id] = LOCKED
            elif index == reached:
                states[question.id] = CURRENT
            else:
                states[question.id] = MARKED if index < reached else UNSEEN
            if question.case_id is not None and index <= reached:
                waiting_cases.add(question.case_id)
        return states

    def on_screen(self) -> CandidateQuestion | None:
        """The one question the candidate is looking at, or None when every
        question was seen and none is reopened."""
        key = self.conversation.pending_question_key
        if key is not None:
            states = self.statuses()
            for question in self.questions:
                if str(question.id) == key and states[question.id] == MARKED:
                    return question
        reached = self.conversation.next_question_index
        return self.questions[reached] if reached < len(self.questions) else None


# ── Opening ──────────────────────────────────────────────────────────────────


async def _questions(session: AsyncSession, link_id: uuid.UUID) -> list[CandidateQuestion]:
    return list(
        (
            await session.execute(
                select(CandidateQuestion)
                .where(CandidateQuestion.job_candidate_link_id == link_id)
                .order_by(CandidateQuestion.ordinal)
            )
        ).scalars()
    )


async def open_paper(
    session: AsyncSession,
    *,
    job: Job,
    link: JobCandidateLink,
    conversation: AssessmentConversation,
    now: datetime | None = None,
) -> Paper:
    """The paper as it stands NOW. `conversation` is row-locked by the caller.

    A paper whose time is over, or whose session proctoring ended, is closed
    here first, so no caller can act on one that should already be shut.
    """
    now = now or datetime.now(timezone.utc)
    questions = await _questions(session, link.id)
    if conversation.started_at is None and conversation.status == "active":
        adopting = conversation.mode != MODE_PAPER
        if adopting or any(question.section is None for question in questions):
            # Invited before the paper existed (W-89): the paper it is now.
            # Questions of the earlier kind on a paper are a failed run, held
            # like any other, so they can never ask for paid runs in a loop.
            conversation.mode = MODE_PAPER
            await _discard_questions(session, conversation, link)
            conversation.questions_requested_at = None
            conversation.questions_failed_at = None if adopting else now
            if not adopting:
                logger.warning("paper.questions_without_sections conversation_id=%s", conversation.id)
            await session.flush()
            questions = []
    answers = {
        answer.question_id: answer
        for answer in (
            await session.execute(
                select(AssessmentAnswer).where(AssessmentAnswer.conversation_id == conversation.id)
            )
        ).scalars()
    }
    paper = Paper(
        session=session, job=job, link=link, conversation=conversation,
        questions=questions, answers=answers, now=now,
    )
    if conversation.started_at is None or conversation.submit_reason is not None:
        return paper
    await proctoring_gate.enforce(session, conversation, now=now)
    paper.clock = await paper_clock.for_conversation(session, conversation, now=now)
    if conversation.status == "terminated":
        await finish(paper, REASON_SESSION_ENDED)
    elif paper.clock.expired:
        await finish(paper, REASON_TIME_UP)
    else:
        paper_clock.store_deadline(session, conversation, paper.clock)
        await session.flush()
    return paper


# ── Preparing ────────────────────────────────────────────────────────────────


async def _discard_questions(
    session: AsyncSession, conversation: AssessmentConversation, link: JobCandidateLink
) -> None:
    """Throw away a paper nobody has started, with its case situations: those
    can hold text drawn from the candidate's resume."""
    if conversation.started_at is not None:
        raise RuntimeError(f"paper {conversation.id} has started; its questions are its record")
    await session.execute(
        delete(CandidateQuestion).where(CandidateQuestion.job_candidate_link_id == link.id)
    )
    await session.execute(
        delete(AssessmentCase).where(AssessmentCase.job_candidate_link_id == link.id)
    )
    conversation.next_question_index = 0
    conversation.pending_question_key = None
    conversation.questions_contract_digest = None
    conversation.questions_contract_version = None
    conversation.composition_json = None


def _asked_recently(paper: Paper) -> bool:
    """Whether a paid run was asked for inside the redispatch window."""
    asked = paper.conversation.questions_requested_at
    window = get_settings().assessment_question_redispatch_seconds
    return asked is not None and (paper.now - asked).total_seconds() < window


def _preparation_failed(paper: Paper) -> bool:
    """The run recorded a failure, or nothing came back inside the window: a
    lost dispatch or a killed worker writes no failure."""
    conversation = paper.conversation
    if conversation.questions_failed_at is not None:
        return True
    return conversation.questions_requested_at is not None and not _asked_recently(paper)


def _request_questions(paper: Paper) -> None:
    paper.conversation.questions_requested_at = paper.now
    paper.conversation.questions_failed_at = None
    dispatch_after_commit(paper.session, GENERATE_TASK, args=[str(paper.link.id)])


def require_open_job(job: Job, conversation: AssessmentConversation) -> None:
    """Nothing begins on a closed or archived job. An assessment already
    started may still be finished (OPEN.md, O-C1)."""
    if conversation.started_at is None and (job.closed_at or job.archived_at):
        raise HTTPException(status_code=409, detail=JOB_CLOSED_DETAIL)


async def prepare(paper: Paper, *, retry: bool = False) -> tuple[str, str | None]:
    """How far a paper that has not started has got, and what to say.

    Reading asks for the questions once. A failed run stays failed until the
    candidate tries again (`retry`), and that is held for `RETRY_GAP_SECONDS`
    after the failure, because every request is a paid run.
    """
    require_open_job(paper.job, paper.conversation)
    conversation = paper.conversation
    read_at = (conversation.composition_json or {}).get("projects_read_at") if paper.questions else None
    projects = await project_gate.paper_readiness(
        paper.session, paper.job, paper.link.candidate_id,
        projects_read_at=datetime.fromisoformat(read_at) if read_at else None,
    )
    if not projects.may_write:
        if not paper.questions:
            # The generator writes nothing while projects are being read, so an
            # earlier request is spent. The next look after that asks again.
            conversation.questions_requested_at = None
            conversation.questions_failed_at = None
        return WAITING_PROJECTS, projects.detail
    if paper.questions:
        if projects.knows_latest:
            return READY, None
        # Paced: a candidate can cause a parse at will, so it never skips the
        # window between two paid runs.
        if not _asked_recently(paper):
            await _discard_questions(paper.session, conversation, paper.link)
            paper.questions = []
            _request_questions(paper)
        return PREPARING, PREPARING_DETAIL
    if paper.link.evaluation_cycle_id is None:
        return FAILED, WAITING_FOR_COMPANY_DETAIL
    if _preparation_failed(paper):
        failed_at = conversation.questions_failed_at
        held = (
            failed_at is not None
            and (paper.now - failed_at).total_seconds() < RETRY_GAP_SECONDS
        )
        if not retry or held:
            return FAILED, PREPARATION_FAILED_DETAIL
        _request_questions(paper)
    elif conversation.questions_requested_at is None:
        _request_questions(paper)
    return PREPARING, PREPARING_DETAIL


# ── Starting ─────────────────────────────────────────────────────────────────


async def start(paper: Paper) -> tuple[str, str | None]:
    """Start the clock, once. Returns the state the paper is in afterwards.

    In order: the job is open, the employer can pay, the paper is written for the job as it is,
    proctoring runs, the consent is recorded, the contract is locked. Nothing
    is stamped until all of them hold.
    """
    conversation = paper.conversation
    if paper.finished:
        return FINISHED, None
    if conversation.started_at is not None:
        return IN_PROGRESS, None
    require_open_job(paper.job, conversation)
    refused = await entitlements.restriction_reason(
        paper.session,
        paper.job.tenant_id,
        entitlements.ACTION_START_ASSESSMENT,
        role_classification=paper.job.role_classification,
        starting_conversation_id=conversation.id,
    )
    if refused is not None:
        logger.warning(
            "paper_start.refused_credit tenant_id=%s job_id=%s link_id=%s",
            paper.job.tenant_id, paper.job.id, paper.link.id,
        )
        raise HTTPException(status_code=402, detail=refused)
    state, message = await prepare(paper, retry=True)
    if state != READY:
        return state, message
    await proctoring_gate.require_active(paper.session, conversation)
    await assessment_consent.require_consent(paper.session, conversation)
    if not await _lock_contract(paper):
        return PREPARING, PREPARING_DETAIL
    conversation.started_at = paper.now
    conversation.prompt_shown_at = paper.now
    await paper.session.flush()
    paper.clock = await paper_clock.for_conversation(paper.session, conversation, now=paper.now)
    paper_clock.store_deadline(paper.session, conversation, paper.clock)
    if hiring_pipeline.can_transition(paper.link.status, hiring_pipeline.ASSESSMENT_IN_PROGRESS):
        await hiring_pipeline.apply_transition(
            paper.session,
            link_id=paper.link.id,
            tenant_id=paper.link.tenant_id,
            target=hiring_pipeline.ASSESSMENT_IN_PROGRESS,
        )
    await paper.session.flush()
    return IN_PROGRESS, None


async def _lock_contract(paper: Paper) -> bool:
    """Bind the paper to its application's contract, or ask for a new paper when this
    one was written for another contract. Under the lock a skills edit takes,
    so an edit cannot come between the comparison and the binding."""
    session, conversation = paper.session, paper.conversation
    await locks.advisory_xact_lock(session, locks.SKILLS, paper.job.id)
    await leadership_context.refresh(session, paper.job)
    current = await assessment_contract.load_contract_for_conversation(session, conversation.id)
    if conversation.questions_contract_digest != current.digest:
        logger.info("paper_start.rewritten conversation_id=%s", conversation.id)
        # A writer that stopped stamping its digest would mismatch every time,
        # so an unstamped set waits out the window; a stamped one is a real edit.
        held = conversation.questions_contract_digest is None and _asked_recently(paper)
        await _discard_questions(session, conversation, paper.link)
        paper.questions = []
        if not held:
            _request_questions(paper)
        await session.flush()
        return False
    try:
        contract = await assessment_contract.lock_contract(session, paper.job.id, conversation.id)
    except assessment_contract.ContractNotReady as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    assessment_contract.log_digest(assessment_contract.STAGE_VAADA, conversation.id, contract)
    return True


# ── Answering ────────────────────────────────────────────────────────────────


async def _require_open(paper: Paper) -> ProctoringSession:
    if paper.conversation.started_at is None:
        raise HTTPException(status_code=409, detail=NOT_STARTED_DETAIL)
    return await proctoring_gate.require_answerable(paper.session, paper.conversation)


def _parse(question: CandidateQuestion, answer: dict[str, Any] | None) -> dict[str, Any] | None:
    """The answer as it is stored, or None for no response."""
    if answer is None:
        return None
    if question.question_type == question_types.CODING and not str(answer.get("code") or "").strip():
        return None
    try:
        parsed = question_types.parse_answer(
            question.question_type, question.payload_json, answer
        ).model_dump(mode="json")
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=ANSWER_SHAPE_DETAIL) from exc
    if question.question_type == question_types.MCQ_MULTI:
        # One selection has one stored form, so a retry compares equal.
        parsed["selected_option_ids"] = sorted(parsed["selected_option_ids"])
        return parsed if parsed["selected_option_ids"] else None
    return parsed


async def _spent_on_screen(paper: Paper) -> float:
    shown = paper.conversation.prompt_shown_at
    if shown is None:
        return 0.0
    stopped = pauses.paused_seconds(
        await pauses.pauses_for_turn(paper.session, paper.conversation.id, since=shown),
        start=shown, end=paper.now,
    )
    return max(0.0, (paper.now - shown).total_seconds() - stopped)


async def _store(
    paper: Paper, question: CandidateQuestion, answer: dict[str, Any] | None, *,
    submitted: bool, spent: float,
) -> None:
    row = paper.answers.get(question.id)
    if answer is None:
        if row is not None:
            await paper.session.delete(row)
            del paper.answers[question.id]
        return
    if row is None:
        row = AssessmentAnswer(
            tenant_id=paper.conversation.tenant_id,
            conversation_id=paper.conversation.id,
            question_id=question.id,
            question_type=question.question_type,
            answer_json=answer,
            started_at=paper.conversation.prompt_shown_at,
            submitted_at=paper.now,
            state=ANSWER_MARKED,
            time_spent_seconds=0,
            revision_count=0,
        )
        paper.session.add(row)
        paper.answers[question.id] = row
    elif row.answer_json != answer:
        row.answer_json = answer
        row.revision_count += 1
    row.submitted_at = paper.now
    row.time_spent_seconds = (row.time_spent_seconds or 0) + round(spent)
    if submitted:
        row.state = ANSWER_FINAL
        row.finalised_by = REASON_CANDIDATE


def _move_on(paper: Paper, question: CandidateQuestion, *, was: str, submitted: bool) -> None:
    """Choose what comes on screen after `question` was submitted or marked."""
    conversation = paper.conversation
    on_screen = conversation.pending_question_key
    if was == CURRENT:
        after = paper.index(question) + 1
        if not submitted and question.case_id is not None:
            # Only a whole case can be marked.
            while after < len(paper.questions) and paper.questions[after].case_id == question.case_id:
                after += 1
        conversation.next_question_index = after
        return
    if on_screen != str(question.id):
        return
    states = paper.statuses()
    later = [
        item for item in paper.questions[paper.index(question) + 1:] if states[item.id] == MARKED
    ]
    next_part = submitted and later and question.case_id is not None and later[0].case_id == question.case_id
    if next_part or (later and conversation.next_question_index >= len(paper.questions)):
        conversation.pending_question_key = str(later[0].id)
    else:
        conversation.pending_question_key = None


async def answer_question(
    paper: Paper,
    question_id: uuid.UUID,
    answer: dict[str, Any] | None,
    action: str,
    *,
    behaviour: AnswerBehaviourIn | None = None,
) -> None:
    """Save, mark or submit one open question. Safe to repeat."""
    if paper.finished:
        return
    proctoring = await _require_open(paper)
    question = paper.find(question_id)
    status = paper.statuses()[question.id]
    parsed = _parse(question, answer)
    if status == SUBMITTED:
        if paper.answers[question.id].answer_json == parsed:
            return
        raise HTTPException(status_code=409, detail=ALREADY_SUBMITTED_DETAIL)
    if status not in (CURRENT, MARKED):
        raise HTTPException(status_code=409, detail=NOT_OPEN_DETAIL)
    if action == ACTION_SUBMIT and parsed is None:
        raise HTTPException(status_code=422, detail=ANSWER_NEEDED_DETAIL)
    before = paper.on_screen()
    spent = await _spent_on_screen(paper) if before is question else 0.0
    coding = question.question_type == question_types.CODING
    if coding:
        held = paper.answers.get(question.id)
        proctoring_behaviour.count_new_text(
            proctoring, question.id,
            str((held.answer_json if held else question.payload_json or {}).get(
                "code" if held else "starter_code") or ""),
            str((parsed or {}).get("code") or ""),
        )
    await _store(paper, question, parsed, submitted=action == ACTION_SUBMIT, spent=spent)
    if action != ACTION_SAVE:
        _move_on(paper, question, was=status, submitted=action == ACTION_SUBMIT)
    if before is question or paper.on_screen() is not before:
        paper.conversation.prompt_shown_at = paper.now
    await paper.session.flush()
    if coding and action != ACTION_SAVE:
        await _record_typing(
            paper, proctoring, question, behaviour, final=action == ACTION_SUBMIT
        )


async def _record_typing(
    paper: Paper, proctoring: ProctoringSession, question: CandidateQuestion,
    behaviour: AnswerBehaviourIn | None, *, final: bool,
) -> None:
    """Hand the typing's timings to the proctoring rules. Nothing that scores
    reads them, and a refusal is logged and never loses the answer."""
    try:
        paper.warning = await proctoring_behaviour.record_code_typing(
            paper.session, proctoring, paper.conversation, question.id, behaviour, final=final
        )
    except (HTTPException, ValueError) as exc:
        logger.warning(
            "paper.typing_not_recorded conversation_id=%s question_id=%s error=%s",
            paper.conversation.id, question.id, type(exc).__name__,
        )
    # An attempt holds the clock while its warning is on screen.
    paper.clock = await paper_clock.for_conversation(
        paper.session, paper.conversation, now=datetime.now(timezone.utc)
    )
    paper_clock.store_deadline(paper.session, paper.conversation, paper.clock)
    await paper.session.flush()


async def open_question(paper: Paper, question_id: uuid.UUID) -> None:
    """Put a marked question back on screen, or return to the one reached."""
    if paper.finished:
        return
    await _require_open(paper)
    question = paper.find(question_id)
    status = paper.statuses()[question.id]
    if status not in (CURRENT, MARKED):
        raise HTTPException(
            status_code=409,
            detail=ALREADY_SUBMITTED_DETAIL if status == SUBMITTED else NOT_OPEN_DETAIL,
        )
    before = paper.on_screen()
    if before is question:
        return
    leaving = paper.answers.get(before.id) if before is not None else None
    if leaving is not None:
        leaving.time_spent_seconds = (leaving.time_spent_seconds or 0) + round(
            await _spent_on_screen(paper)
        )
    paper.conversation.pending_question_key = str(question.id) if status == MARKED else None
    paper.conversation.prompt_shown_at = paper.now
    await paper.session.flush()


async def submit(paper: Paper) -> None:
    """The candidate ends the paper. A second submit finds it ended."""
    if paper.finished:
        return
    await _require_open(paper)
    if paper.clock is None:
        raise RuntimeError(f"paper {paper.conversation.id} is running without a clock")
    await finish(paper, REASON_TIME_UP if paper.clock.time_is_up else REASON_CANDIDATE)


# ── Finishing ────────────────────────────────────────────────────────────────


async def finish(paper: Paper, reason: str) -> None:
    """End a started paper: every choice held counts, choices are scored, and
    the grading and the proctoring report are asked for after the commit.

    A paper proctoring ended keeps the `terminated` status proctoring wrote and
    no `completed_at`, which is what the credit rules read.
    """
    session, conversation = paper.session, paper.conversation
    ended_at = paper.now
    if reason == REASON_TIME_UP and paper.clock is not None:
        ended_at = min(paper.now, paper.clock.deadline_at)
    review_owed = False
    for question in paper.questions:
        answer = paper.answers.get(question.id)
        if answer is None:
            continue
        if answer.state != ANSWER_FINAL:
            answer.state = ANSWER_FINAL
            answer.finalised_by = reason
        answer.auto_score = scoring.points(
            question.question_type, question.payload_json or {}, answer.answer_json
        )
        review_owed = review_owed or question.question_type == question_types.CODING
    if review_owed:
        await _judge_open_code(paper)
    conversation.submit_reason = reason
    conversation.pending_question_key = None
    if reason != REASON_SESSION_ENDED:
        conversation.status = "completed"
        conversation.completed_at = ended_at
    await session.flush()
    if reason != REASON_SESSION_ENDED:
        await telemetry_events.emit(
            session,
            tenant_id=conversation.tenant_id,
            event_code=telemetry_events.EV_INT_COMPLETED,
            job_id=conversation.job_id,
            candidate_id=paper.link.candidate_id,
            job_candidate_link_id=paper.link.id,
            correlation_id=paper.job.correlation_id,
            payload={"conversation_id": str(conversation.id)},
        )
        await credit_reconciliation.charge_completed(
            session,
            conversation_id=conversation.id,
            tenant_id=conversation.tenant_id,
            job_candidate_link_id=paper.link.id,
        )
    # The review asks for the grading itself once the last answer is reviewed.
    dispatch_after_commit(
        session, REVIEW_TASK if review_owed else SCORE_TASK, args=[str(paper.link.id)]
    )
    dispatch_after_commit(session, PROCTORING_REPORT_TASK, args=[str(paper.link.id)])
    logger.info("paper.finished conversation_id=%s reason=%s", conversation.id, reason)


async def _judge_open_code(paper: Paper) -> None:
    """Judge the typing of every coding answer that was still open: marked, or
    a draft whose timings never came."""
    proctoring = await proctoring_gate.load_for_conversation(paper.session, paper.conversation.id)
    if proctoring is None:
        return
    for question in paper.questions:
        if question.question_type == question_types.CODING and question.id in paper.answers:
            await proctoring_behaviour.record_code_typing(
                paper.session, proctoring, paper.conversation, question.id, None, final=True
            )


async def overdue(session: AsyncSession, *, now: datetime, limit: int) -> list[uuid.UUID]:
    """Papers the sweep must look at: the time is over, or proctoring ended the
    session, and nothing has closed the paper."""
    return list(
        (
            await session.execute(
                select(AssessmentConversation.id)
                .where(
                    AssessmentConversation.mode == MODE_PAPER,
                    AssessmentConversation.started_at.is_not(None),
                    AssessmentConversation.submit_reason.is_(None),
                    or_(
                        AssessmentConversation.deadline_at <= now,
                        AssessmentConversation.status == "terminated",
                    ),
                )
                .order_by(AssessmentConversation.deadline_at)
                .limit(limit)
            )
        ).scalars()
    )


async def settle(session: AsyncSession, conversation_id: uuid.UUID, *, now: datetime) -> bool:
    """Close one overdue paper, or move its deadline when a pause moved it.
    True when it is closed."""
    conversation = (
        await session.execute(
            select(AssessmentConversation)
            .where(AssessmentConversation.id == conversation_id)
            .with_for_update()
        )
    ).scalars().one_or_none()
    if conversation is None or conversation.submit_reason is not None:
        return False
    link = await session.get(JobCandidateLink, conversation.job_candidate_link_id)
    job = await session.get(Job, conversation.job_id)
    if link is None or job is None:
        raise LookupError(f"paper {conversation_id} has no application or no job")
    return (await open_paper(session, job=job, link=link, conversation=conversation, now=now)).finished


# ── The view ─────────────────────────────────────────────────────────────────


async def view(paper: Paper, state: str | None = None, message: str | None = None) -> dict[str, Any]:
    """`PaperView` of the design, section 2. An allowlist: no answer key, no
    option level, nothing about a question that is not on screen."""
    conversation = paper.conversation
    if state is None:
        if paper.finished:
            state = FINISHED
        elif conversation.started_at is not None:
            state = IN_PROGRESS
        else:
            state, message = await prepare(paper)
            await paper.session.flush()
    reason = conversation.submit_reason
    if state == FINISHED:
        reason = reason or REASON_SESSION_ENDED
        message = FINISHED_DETAILS[reason]
    running = state == IN_PROGRESS
    states = paper.statuses() if running else {}
    clock = paper.clock if running else None
    # The clock stands still for as long as a device is lost, so nothing is
    # left on screen to think about. A warning lasts seconds and keeps it.
    device_lost = bool(clock and clock.paused) and await pauses.unclosed_pause(
        paper.session, conversation.id, pauses.PAUSE_DEVICE_LOSS
    ) is not None
    counts = {
        key: sum(1 for question in paper.questions if question.section == key)
        for key in SECTION_LABELS
    }
    return {
        "state": state,
        "message": message,
        "job_title": paper.job.title,
        # The level the paper was written at; the job's own may have moved since.
        "level": (conversation.composition_json or {}).get("level") or paper.job.job_level or "",
        "minutes": paper_clock.PAPER_MINUTES,
        "server_now": paper.now,
        "deadline_at": clock.deadline_at if clock else None,
        "remaining_seconds": clock.remaining_seconds if clock else None,
        "paused": bool(clock and clock.paused),
        "warning": paper.warning,
        "sections": [
            {"key": key, "label": label, "count": counts[key]}
            for key, label in SECTION_LABELS.items() if counts[key]
        ],
        "items": [
            {
                "id": question.id, "number": number, "section": question.section,
                "case_id": question.case_id, "case_part": question.case_part,
                "status": states[question.id],
            }
            for number, question in enumerate(paper.questions, 1)
        ] if running else [],
        "question": await _question_view(paper, states) if running and not device_lost else None,
        "marked_count": sum(1 for status in states.values() if status == MARKED),
        "submitted_count": sum(
            1 for answer in paper.answers.values() if answer.state == ANSWER_FINAL
        ),
        "submit_reason": reason,
    }


async def _question_view(paper: Paper, states: dict[uuid.UUID, str]) -> dict[str, Any] | None:
    question = paper.on_screen()
    if question is None:
        return None
    case = None
    if question.case_id is not None:
        row = await paper.session.get(AssessmentCase, question.case_id)
        if row is None:
            raise LookupError(f"question {question.id} names a case that is not there")
        case = {
            "id": row.id, "title": row.title, "situation": row.situation,
            "part": question.case_part,
            "parts": sum(1 for item in paper.questions if item.case_id == question.case_id),
        }
    saved = paper.answers.get(question.id)
    return {
        "id": question.id,
        "number": paper.index(question) + 1,
        "section": question.section,
        "type": question.question_type,
        "prompt": question.prompt,
        "payload": question_types.candidate_view(
            question.id, question.question_type, question.payload_json
        ),
        "case": case,
        "saved_answer": saved.answer_json if saved is not None else None,
        "status": states[question.id],
    }

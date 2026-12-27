"""The conversation engine: readiness, start, the turn loop and the finish
(W-106; Final Build Document section 4).

ONE ENGINE. A candidate sits one conversation with Vivekium AI on one 90
minute server clock (`clock`), plus any extra time the employer allowed. There
is no fixed number of questions: the coverage ledger (`coverage`, stored in
`coverage_json`) decides the follow-up on the one missing point, the next
question, running late and the end, in code. A model words the questions
(`generation`), reads each answer for the sub-parameters it touched
(`agent.assess`) and confirms a guard's flag (`answer_classification`).

The three gates: the start is refused while a sub-parameter has no prepared
question (`generation.gate_before_start`); the conversation closes only when
nothing is Not asked and nothing Partly has a follow-up left
(`coverage.may_close`), or at the limit, where anything still Not asked is a
system problem and alerts (`_record_not_asked`); the report reads the ledger
(`coverage.coverage_complete_for_report`).

WHERE THE CANDIDATE IS, in columns of the conversation row:

`next_question_index`   the main question being answered, 0 based. Its
                        position is this plus one. Positions are filled as
                        the coverage chooses (`generation.place`).
`pending_question_key`  the id of the question on screen, or NULL while the
                        question at the position is not on screen yet (it is
                        still being written, so a `generation` pause runs).
`pending_kind`          NULL for the main question, `follow_up` or `redirect`
                        for an extra turn on it, whose text is in
                        `pending_prompt`; `composition_json["follow_up_for"]`
                        names the sub-parameter it asks about.
`turn_seq`              counts every prompt shown. An answer names it; any
                        other number is a 409 with nothing written.

Every prompt is written to `assessment_messages` WHEN IT IS SHOWN, so a reload
restores the chat. The message `domain` says what it is: `question`,
`follow_up`, `redirect` or `warning` for Vivekium AI, `answer` for the
candidate. The candidate's message keeps the original words for the transcript;
`assessment_answers.answer_json` holds the neutralised text every model reads.

Callers hold the row lock on the conversation, so a double click, a retry and
the sweep run one after the other. An interview ends once: the coverage is
complete, the clock, a session proctoring ended, or no question could be
written. `submit_reason` says which.
"""
from __future__ import annotations

import json
import logging
import uuid
from collections.abc import AsyncIterator
from dataclasses import dataclass, replace
from datetime import datetime, timezone
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy import delete, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import kv
from app.core.config import get_settings
from app.models.assessment import (
    AssessmentAnswer,
    AssessmentConversation,
    AssessmentMessage,
    CandidateQuestion,
)
from app.models.candidate import JobCandidateLink
from app.models.dual_mode import MODE_CONVERSATIONAL
from app.models.job import Job
from app.models.proctoring import ProctoringSession
from app.services import (
    answer_classification,
    assessment_consent,
    assessment_contract,
    conversation_guardrails,
    credit_reconciliation,
    entitlements,
    hiring_pipeline,
    job_posting,
    locks,
    telemetry_events,
)
from app.services.assessment_conversation import agent, coverage, followup, generation, pauses, restart
from app.services.assessment_conversation import clock as interview_clock
from app.services.assessment_conversation import answer_window, resume_code, returns, voice_audio
from app.services.leadership import context as leadership_context
from app.services.miti import interview as miti_interview
from app.services.proctoring import gate as proctoring_gate
from app.services.projects import gate as project_gate
from app.workers.dispatch import dispatch_after_commit

logger = logging.getLogger(__name__)

FORMAT = restart.FORMAT
#: `candidate_questions.question_type` of a main question.
INTERVIEW_TYPE = "interview"

# States of an interview, for the readiness route.
PREPARING = "preparing"
WAITING_PROJECTS = "waiting_projects"
WAITING_COMPANY = "waiting_company"
READY = "ready"
IN_PROGRESS = "in_progress"
FINISHED = "finished"
FAILED = "failed"

# `submit_reason`: why it ended.
#: The coverage is complete (gate 2 holds).
REASON_CANDIDATE = "candidate"
REASON_TIME_UP = "time_up"
REASON_SESSION_ENDED = "session_ended"

# `end_reason`, one of `END_REASON_VALUES`.
END_PROMPTS_EXHAUSTED = "prompts_exhausted"
END_GENERATION_FAILED = "generation_failed"

# `assessment_messages.domain` of an interview message.
KIND_QUESTION = "question"
KIND_FOLLOW_UP = followup.ASK_FOLLOW_UP
KIND_REDIRECT = followup.ASK_REDIRECT
KIND_WARNING = "warning"
KIND_ANSWER = "answer"
KIND_NOTICE = "notice"
AGENT_KINDS = (KIND_QUESTION, KIND_FOLLOW_UP, KIND_REDIRECT, KIND_WARNING, KIND_NOTICE)

# `assessment_messages.answer_label` of a candidate's answer.
LABEL_SUBSTANTIVE = "substantive"
LABEL_SHORT = "short"
LABEL_OFF_TOPIC = "off_topic"

INPUTS = ("typed", "voice", "mixed")
#: Proctoring events of a confirmed violation, server only. Recorded, never
#: the end of the interview.
VIOLATION_EVENTS: dict[str, str] = {
    followup.LABEL_ABUSIVE: "ABUSIVE_INPUT",
    followup.LABEL_INJECTION: "PROMPT_INJECTION_ATTEMPT",
}

GENERATE_TASK = "pickready.generate_candidate_questions"
WRITE_TASK = "pickready.write_interview_question"
SCORE_TASK = "pickready.run_functional_assessment"
PROCTORING_REPORT_TASK = "pickready.generate_proctoring_report"
#: The transcript's evidence index; it reads only the neutralised answers.
#: The least time between a failed preparation and the next request.
RETRY_GAP_SECONDS = 60

PREPARING_DETAIL = "Preparing your interview"
PREPARATION_FAILED_DETAIL = (
    "We could not prepare your interview. Please try again in a few minutes."
)
#: No matching run has taken the application in, so nothing fixed exists to
#: write the questions from. Only the company can change that.
WAITING_FOR_COMPANY_DETAIL = (
    "The company has one more step to complete before your questions can be written. "
    "There is nothing you need to do. Your invitation stays open and the clock has not started."
)
NOT_STARTED_DETAIL = "This interview has not started yet."
#: Gate 1 refused the start.
GATE_START_DETAIL = coverage.GATE_START_MESSAGE
#: The limit's line for the alarms: a sub-parameter never asked is a system
#: problem (the AI health alarm reads it), never the candidate's weakness.
NOT_ASKED_ALERT = "ai.health metric=interview_coverage_not_asked value=%d threshold=0 conversation_id=%s"
JOB_CLOSED_DETAIL = "This job has closed, so this interview can no longer be started."
COMPLETE_DETAIL = "This interview has ended. There is nothing more to answer."
STALE_TURN_DETAIL = (
    "This question was already answered. The interview has moved on; please "
    "reload to see the question in front of you now."
)
WAITING_DETAIL = "The next question is being prepared. Please wait a moment."
BUSY_DETAIL = "This answer is already being recorded. Please wait a moment."
CLAIM_UNAVAILABLE_DETAIL = "Your answer could not be taken just now. Please send it again."
#: How long one request holds the claim on a turn: above the classifier's
#: own deadline, so a claim outlives the judging it guards.
CLAIM_SECONDS = 90
ANSWER_NEEDED_DETAIL = "Type or speak an answer before you send it."
GENERATION_FAILED_DETAIL = (
    "We could not prepare your next question, so this interview has ended. The "
    "hiring team has been told and will contact you about what happens next."
)
FINISHED_DETAILS: dict[str, str] = {
    REASON_CANDIDATE: "Your interview is complete. There is nothing more to answer.",
    REASON_TIME_UP: followup.NOTICE_TIME_UP,
    REASON_SESSION_ENDED: proctoring_gate.SESSION_ENDED_DETAIL,
}


@dataclass
class Interview:
    session: AsyncSession
    job: Job
    link: JobCandidateLink
    conversation: AssessmentConversation
    now: datetime
    clock: interview_clock.Clock | None = None

    @property
    def finished(self) -> bool:
        return self.conversation.submit_reason is not None or self.conversation.status != "active"

    @property
    def total(self) -> int:
        """How many questions have been asked (placed at a position) so far."""
        composition = self.conversation.composition_json or {}
        return int(composition.get("total") or 0) if composition.get("format") == FORMAT else 0

    @property
    def position(self) -> int:
        return self.conversation.next_question_index + 1

    @property
    def waiting(self) -> bool:
        """Started, running, and the question at the position is not shown yet."""
        return (
            not self.finished
            and self.conversation.started_at is not None
            and self.conversation.pending_question_key is None
        )


def require_open_job(job: Job, conversation: AssessmentConversation) -> None:
    """Nothing begins on a closed, archived or held job, or one whose 30 days
    are over (build document section 9). An interview already started may
    still be finished (OPEN.md, O-C1)."""
    if conversation.started_at is not None:
        return
    if job.closed_at or job.archived_at:
        raise HTTPException(status_code=409, detail=JOB_CLOSED_DETAIL)
    refused = job_posting.start_refusal(job)
    if refused is not None:
        raise HTTPException(status_code=409, detail=refused)


# ── Opening ──────────────────────────────────────────────────────────────────


async def open_interview(
    session: AsyncSession,
    *,
    job: Job,
    link: JobCandidateLink,
    conversation: AssessmentConversation,
    now: datetime | None = None,
    candidate: bool = True,
) -> Interview:
    """The interview as it stands NOW. `conversation` is row-locked by the caller.

    An unfinished assessment of an older format is reset first (`restart`).
    One whose time is over, whose session proctoring ended, or whose next
    question could not be written in time is closed here, so no caller can
    act on one that should already be shut.
    """
    now = now or datetime.now(timezone.utc)
    await restart.reset_if_older(session, conversation, link, now=now)
    iv = Interview(session=session, job=job, link=link, conversation=conversation, now=now)
    if conversation.started_at is None or conversation.submit_reason is not None:
        return iv
    iv.clock = await interview_clock.for_conversation(session, conversation, now=now)
    # Time away first (section 5, "Lost internet"): the clock stopped while
    # the candidate was away; the sweep never closes their conversation for time.
    if conversation.status != "terminated" and await returns.on_open(iv, candidate=candidate):
        return iv
    if conversation.status == "terminated":
        await finish(iv, REASON_SESSION_ENDED)
    elif await _generation_gave_up(iv):
        await end_for_generation_failure(session, conversation, now=now)
    elif iv.clock.expired:
        await finish(iv, REASON_TIME_UP)
    else:
        interview_clock.store_deadline(session, conversation, iv.clock)
        await session.flush()
    return iv


async def _generation_gave_up(iv: Interview) -> bool:
    """A generation pause nobody closed ran to its cap: the question never came."""
    row = await pauses.unclosed_pause(iv.session, iv.conversation.id, pauses.PAUSE_GENERATION)
    return row is not None and row.expires_at is not None and row.expires_at <= iv.now


# ── Preparing ────────────────────────────────────────────────────────────────


async def discard_questions(
    session: AsyncSession, conversation: AssessmentConversation, link: JobCandidateLink
) -> int:
    """Throw away questions nobody has started answering. Returns how many."""
    if conversation.started_at is not None:
        raise RuntimeError(f"interview {conversation.id} has started; its questions are its record")
    removed = (
        await session.execute(
            delete(CandidateQuestion)
            .where(CandidateQuestion.job_candidate_link_id == link.id)
            .returning(CandidateQuestion.id)
        )
    ).scalars().all()
    conversation.next_question_index = 0
    conversation.pending_question_key = None
    conversation.questions_contract_digest = None
    conversation.questions_contract_version = None
    conversation.composition_json = None
    return len(removed)


def _asked_recently(iv: Interview) -> bool:
    """Whether a paid run was asked for inside the redispatch window."""
    asked = iv.conversation.questions_requested_at
    window = get_settings().assessment_question_redispatch_seconds
    return asked is not None and (iv.now - asked).total_seconds() < window


def _preparation_failed(iv: Interview) -> bool:
    """The run recorded a failure, or nothing came back inside the window: a
    lost dispatch or a killed worker writes no failure."""
    conversation = iv.conversation
    if conversation.questions_failed_at is not None:
        return True
    return conversation.questions_requested_at is not None and not _asked_recently(iv)


def _request_questions(iv: Interview) -> None:
    iv.conversation.questions_requested_at = iv.now
    iv.conversation.questions_failed_at = None
    dispatch_after_commit(iv.session, GENERATE_TASK, args=[str(iv.link.id)])


async def _prepared(iv: Interview) -> bool:
    """The plan exists and its questions are written."""
    record = iv.conversation.composition_json or {}
    return record.get("format") == FORMAT and record.get("engine") == generation.ENGINE and bool(record.get("pool"))


async def readiness(iv: Interview, *, retry: bool = False) -> tuple[str, str | None]:
    """How far an interview has got, and what to say.

    Nothing starts until the inputs the questions are written from are
    complete: the projects are read (S-30), and a matching run has taken the
    application into its evaluation cycle, which freezes the leadership and
    hiring inputs, the JD, the Skills and the company inputs (W-92). Reading
    asks for the questions once. A failed run stays failed until the
    candidate tries again (`retry`), held for `RETRY_GAP_SECONDS` after the
    failure, because every request is a paid run.
    """
    conversation = iv.conversation
    if iv.finished:
        return FINISHED, FINISHED_DETAILS.get(conversation.submit_reason or "", COMPLETE_DETAIL)
    if conversation.started_at is not None:
        return IN_PROGRESS, None
    require_open_job(iv.job, conversation)
    prepared = await _prepared(iv)
    read_at = (conversation.composition_json or {}).get("projects_read_at") if prepared else None
    projects = await project_gate.paper_readiness(
        iv.session, iv.job, iv.link.candidate_id,
        projects_read_at=datetime.fromisoformat(read_at) if read_at else None,
    )
    if not projects.may_write:
        if not prepared:
            # The writer writes nothing while projects are being read, so an
            # earlier request is spent. The next look after that asks again.
            conversation.questions_requested_at = None
            conversation.questions_failed_at = None
        return WAITING_PROJECTS, projects.detail
    if iv.link.evaluation_cycle_id is None:
        return WAITING_COMPANY, WAITING_FOR_COMPANY_DETAIL
    if prepared:
        if projects.knows_latest:
            return READY, None
        # Paced: a candidate can cause a parse at will, so it never skips the
        # window between two paid runs.
        if not _asked_recently(iv):
            await discard_questions(iv.session, conversation, iv.link)
            _request_questions(iv)
        return PREPARING, PREPARING_DETAIL
    if _preparation_failed(iv):
        failed_at = conversation.questions_failed_at
        held = failed_at is not None and (iv.now - failed_at).total_seconds() < RETRY_GAP_SECONDS
        if not retry or held:
            return FAILED, PREPARATION_FAILED_DETAIL
        _request_questions(iv)
    elif conversation.questions_requested_at is None:
        _request_questions(iv)
    return PREPARING, PREPARING_DETAIL


# ── Starting ─────────────────────────────────────────────────────────────────


async def start(iv: Interview) -> tuple[str, str | None]:
    """Start the clock, once, and put the first question on screen. Returns
    the state the interview is in afterwards. A started one is resumed.

    In order: the job is open, the employer can pay, the questions are ready
    and written for the job as it is, proctoring runs, the consent is
    recorded, the contract is locked. Nothing is stamped until all of them
    hold.
    """
    conversation = iv.conversation
    if iv.finished:
        return FINISHED, None
    if conversation.started_at is not None:
        await show(iv)
        return IN_PROGRESS, None
    require_open_job(iv.job, conversation)
    refused = await entitlements.restriction_reason(
        iv.session,
        iv.job.tenant_id,
        entitlements.ACTION_START_ASSESSMENT,
        role_classification=iv.job.role_classification,
        starting_conversation_id=conversation.id,
    )
    if refused is not None:
        logger.warning(
            "interview_start.refused_credit tenant_id=%s job_id=%s link_id=%s",
            iv.job.tenant_id, iv.job.id, iv.link.id,
        )
        raise HTTPException(status_code=402, detail=refused)
    state, message = await readiness(iv, retry=True)
    if state != READY:
        return state, message
    if missing := generation.gate_before_start(conversation):
        logger.error(generation.GATE_ALERT, len(missing), iv.link.id)
        raise HTTPException(status_code=409, detail=GATE_START_DETAIL)
    await proctoring_gate.require_active(iv.session, conversation)
    await assessment_consent.require_consent(iv.session, conversation)
    if not await _lock_contract(iv):
        return PREPARING, PREPARING_DETAIL
    await _mark_join_stay(iv)
    conversation.mode = MODE_CONVERSATIONAL
    conversation.started_at = iv.now
    conversation.next_question_index = 0
    conversation.pending_question_key = None
    await iv.session.flush()
    iv.clock = await interview_clock.for_conversation(iv.session, conversation, now=iv.now)
    interview_clock.store_deadline(iv.session, conversation, iv.clock)
    if hiring_pipeline.can_transition(iv.link.status, hiring_pipeline.ASSESSMENT_IN_PROGRESS):
        await hiring_pipeline.apply_transition(
            iv.session,
            link_id=iv.link.id,
            tenant_id=iv.link.tenant_id,
            target=hiring_pipeline.ASSESSMENT_IN_PROGRESS,
        )
    await show(iv)
    return IN_PROGRESS, None


async def _mark_join_stay(iv: Interview) -> None:
    """Join and Stay comes first, in its own step: its checks are marked from
    what the candidate answered there (marks only, never the words)."""
    from app.models.vhint import JoinStayAnswers  # noqa: PLC0415
    from app.services.vhint import join_stay  # noqa: PLC0415

    row = (await iv.session.execute(
        select(JoinStayAnswers).where(JoinStayAnswers.job_candidate_link_id == iv.link.id)
    )).scalar_one_or_none()
    if row is None:
        return
    answers = row.answers_json or {}
    shown = {key: join_stay.answered(answers, key) is not None for key in generation.join_stay_keys() if key in answers}
    generation.save_ledger(iv.conversation, coverage.mark_join_stay(generation.ledger_of(iv.conversation), shown))


async def _lock_contract(iv: Interview) -> bool:
    """Bind the interview to its application's contract, or ask for new
    questions when these were written for another contract. Under the lock a
    skills edit takes, so an edit cannot come between the comparison and the
    binding."""
    session, conversation = iv.session, iv.conversation
    await locks.advisory_xact_lock(session, locks.SKILLS, iv.job.id)
    await leadership_context.refresh(session, iv.job)
    current = await assessment_contract.load_contract_for_conversation(session, conversation.id)
    if conversation.questions_contract_digest != current.digest:
        logger.info("interview_start.rewritten conversation_id=%s", conversation.id)
        # A writer that stopped stamping its digest would mismatch every time,
        # so an unstamped set waits out the window; a stamped one is a real edit.
        held = conversation.questions_contract_digest is None and _asked_recently(iv)
        await discard_questions(session, conversation, iv.link)
        if not held:
            _request_questions(iv)
        await session.flush()
        return False
    try:
        contract = await assessment_contract.lock_contract(session, iv.job.id, conversation.id)
    except assessment_contract.ContractNotReady as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    assessment_contract.log_digest(assessment_contract.STAGE_VAADA, conversation.id, contract)
    return True


# ── Showing a question ───────────────────────────────────────────────────────


async def _next_ordinal(session: AsyncSession, conversation_id: uuid.UUID) -> int:
    return (
        await session.execute(
            select(func.coalesce(func.max(AssessmentMessage.ordinal), 0)).where(
                AssessmentMessage.conversation_id == conversation_id
            )
        )
    ).scalar_one() + 1


async def _say(iv: Interview, kind: str, text: str, key: str | None, *, label: str | None = None) -> AssessmentMessage:
    message = AssessmentMessage(
        tenant_id=iv.conversation.tenant_id,
        conversation_id=iv.conversation.id,
        ordinal=await _next_ordinal(iv.session, iv.conversation.id),
        speaker="candidate" if kind == KIND_ANSWER else "agent",
        domain=kind,
        question_key=key,
        content=text,
        answer_label=label,
    )
    iv.session.add(message)
    await iv.session.flush()
    return message


def _open_turn(conversation: AssessmentConversation, now: datetime) -> None:
    """A new prompt is on screen: its turn number, its moment, no draft."""
    conversation.turn_seq = int(conversation.turn_seq or 0) + 1
    conversation.prompt_shown_at = now
    conversation.turn_allocation_seconds = None
    conversation.draft_answer_json = None
    conversation.draft_turn_seq = None
    conversation.draft_saved_at = None


async def show(iv: Interview) -> None:
    """Put the question at the position on screen, or wait for it.

    No question there yet: the coverage chooses (`coverage.choose_next`). A
    prepared question takes the position; or ONE question is written live for
    two or three open sub-parameters, with a `generation` pause stopping the
    clock (capped at `assessment_generation_wait_seconds`; past the cap the
    interview ends, `_generation_gave_up`); or nothing is open and the
    conversation closes (gate 2 holds)."""
    conversation = iv.conversation
    if iv.finished or conversation.started_at is None or conversation.pending_question_key is not None:
        return
    position = iv.position
    question = await generation.question_at(iv.session, conversation, position)
    if question is None and generation.pending_write(conversation, position) is None:
        decision = coverage.choose_next(generation.ledger_of(conversation), generation.unplaced(conversation),
                                        _timing(iv))
        if decision.action == coverage.CLOSE:
            await finish(iv, REASON_CANDIDATE)
            return
        if decision.action == coverage.ASK and decision.ordinal is not None:
            question = await generation.place(iv.session, conversation, decision.ordinal, position)
        else:
            generation.request_write(conversation, position, decision.items)
    if question is None:
        waiting = await pauses.current_pause(
            iv.session, conversation.id, pauses.PAUSE_GENERATION, at=iv.now
        )
        if waiting is None:
            await pauses.open_pause(
                iv.session, conversation.id, pauses.PAUSE_GENERATION, at=iv.now,
                max_seconds=get_settings().assessment_generation_wait_seconds,
            )
            dispatch_after_commit(iv.session, WRITE_TASK, args=[str(conversation.id), position])
            logger.info(
                "interview.waiting_for_question conversation_id=%s position=%d",
                conversation.id, position,
            )
        await _refresh_clock(iv)
        return
    await pauses.close_pause(iv.session, conversation.id, pauses.PAUSE_GENERATION, at=iv.now)
    await _say(iv, KIND_QUESTION, question.prompt, str(question.id))
    conversation.pending_question_key = str(question.id)
    conversation.pending_kind = None
    conversation.pending_prompt = None
    _set_follow_up_for(conversation, None)
    _open_turn(conversation, iv.now)
    await _refresh_clock(iv)


def _timing(iv: Interview) -> coverage.Timing:
    clock = iv.clock
    if clock is None:
        return coverage.Timing(elapsed=0, total=interview_clock.INTERVIEW_MINUTES * 60)
    return coverage.Timing(elapsed=clock.elapsed_seconds, total=clock.total_seconds)


def _set_follow_up_for(conversation: AssessmentConversation, item_id: str | None) -> None:
    record = dict(conversation.composition_json or {})
    if item_id is None:
        record.pop("follow_up_for", None)
    else:
        record["follow_up_for"] = item_id
    conversation.composition_json = record


async def _refresh_clock(iv: Interview) -> None:
    await iv.session.flush()
    iv.clock = await interview_clock.for_conversation(iv.session, iv.conversation, now=iv.now)
    interview_clock.store_deadline(iv.session, iv.conversation, iv.clock)
    await iv.session.flush()


# ── Taking one answer ────────────────────────────────────────────────────────


def require_turn(conversation: AssessmentConversation, turn_seq: int) -> None:
    """The request must name the turn on screen, or nothing is written."""
    if int(turn_seq) != int(conversation.turn_seq):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=STALE_TURN_DETAIL)


def _require_open_prompt(iv: Interview, turn_seq: int) -> None:
    if iv.finished:
        raise HTTPException(status_code=409, detail=COMPLETE_DETAIL)
    if iv.conversation.started_at is None:
        raise HTTPException(status_code=409, detail=NOT_STARTED_DETAIL)
    require_turn(iv.conversation, turn_seq)
    if iv.waiting:
        raise HTTPException(status_code=409, detail=WAITING_DETAIL)


async def _on_screen(iv: Interview) -> CandidateQuestion:
    question = await iv.session.get(
        CandidateQuestion, uuid.UUID(iv.conversation.pending_question_key or "")
    )
    if question is None:
        raise LookupError(f"interview {iv.conversation.id} shows a question that is not there")
    return question


async def _spent_on_screen(iv: Interview) -> int:
    shown = iv.conversation.prompt_shown_at
    if shown is None:
        return 0
    stopped = pauses.paused_seconds(
        [item for item in await pauses.pauses_for_turn(iv.session, iv.conversation.id, since=shown)
         if item.reason in interview_clock.COUNTED],
        start=shown, end=iv.now,
    )
    return round(max(0.0, (iv.now - shown).total_seconds() - stopped))


def _turn_timing(conversation: AssessmentConversation, question: CandidateQuestion) -> dict[str, int] | None:
    """Seconds to think, speak and type for the turn on screen."""
    return answer_window.timing(
        (question.payload_json or {}).get("kind"), follow_up=conversation.pending_kind is not None,
    )


async def mark_ready(iv: Interview, *, turn_seq: int) -> None:
    """The candidate pressed Ready: the question opens and its time starts
    (`answer_window`). Pressing it again changes nothing."""
    _require_open_prompt(iv, turn_seq)
    await resume_code.require_cleared(iv.conversation.id)
    conversation = iv.conversation
    if answer_window.is_ready(conversation):
        return
    row = _turn_timing(conversation, await _on_screen(iv))
    conversation.prompt_shown_at = iv.now
    conversation.turn_allocation_seconds = answer_window.whole_window(row) if row is not None else 0
    await iv.session.flush()


async def _within_window(
    iv: Interview, question: CandidateQuestion, turn_seq: int, text: str, input_kind: str,
) -> str:
    """The answer as the time allows it: refused before Ready; past its
    window the words saved in time stand instead; an empty answer at the end
    of the window is recorded as no answer."""
    row = _turn_timing(iv.conversation, question)
    if row is None:
        return text
    answer_window.require_ready(iv.conversation)
    spent = await _spent_on_screen(iv)
    if answer_window.over(spent, row, input_kind):
        logger.info("interview.answer_after_window conversation_id=%s turn=%d", iv.conversation.id, turn_seq)
        return answer_window.late_text(iv.conversation, turn_seq)
    if not text and spent >= answer_window.window_seconds(row, input_kind):
        return answer_window.NO_ANSWER_TEXT
    return text


def _record_degradation(iv: Interview, reason: str) -> None:
    composition = dict(iv.conversation.composition_json or {})
    composition["degradations"] = [
        *composition.get("degradations", []),
        {"kind": "classification", "position": iv.position, "reason": reason},
    ]
    iv.conversation.composition_json = composition
    logger.warning(
        "interview.classification_degraded conversation_id=%s position=%d reason=%s",
        iv.conversation.id, iv.position, reason,
    )


@dataclass(frozen=True)
class Judged:
    """What the classifier made of one answer."""

    #: A confirmed violation (the guard flagged it and the model agreed), or None.
    violation: str | None = None
    off_topic: bool = False
    #: `miti.interview.NEEDS_REVIEW`: the model alone read an injection attempt.
    review: str | None = None
    #: The text every later model reads and the answer row stores.
    model_text: str = ""
    #: The conversation agent's reading of the answer, or None when it was not
    #: asked (a held answer, a violation, nothing to read) or could not answer.
    reading: agent.Reading | None = None
    #: Whether the agent was asked and failed (recorded as a degradation).
    reading_failed: bool = False
    #: Spans of a spoken answer the recogniser was unsure of
    #: (VOICE_UNCERTAIN_SPANS), each one found in `model_text`.
    uncertain: tuple[str, ...] = ()


def _log_injection_attempt(iv: Any, *, confirmed: bool) -> None:
    """One line per detected attempt to direct the AI, confirmed or not, for
    the alarm's metric filter (prefix `interview.injection_attempt`). Never
    any text of the answer."""
    logger.warning(
        "interview.injection_attempt conversation_id=%s position=%d confirmed=%s",
        iv.conversation.id, iv.position, confirmed,
    )


#: The labels only code gives: text settled without the model.
_SETTLED = ("empty", "gibberish")


def _held(violation: str | None = None) -> Judged:
    """The answer is held for a person: only the marker is kept, so no later
    model reads it, and grading gives the question the lowest grade."""
    return Judged(
        violation=violation, review=miti_interview.REVIEW_NOT_ASSESSED,
        model_text=conversation_guardrails.NEUTRALISED,
    )


async def _screen(
    iv: Interview, question: CandidateQuestion, text: str, flag: str | None
) -> answer_classification.Classification | None:
    """The classifier's verdict, or None when it could not read the text whole
    (recorded). The caller then holds the answer: the screen fails closed."""
    verdict = await answer_classification.classify(
        session=iv.session, question=question.prompt, answer=text, transcript=None, flag=flag,
    )
    if verdict.degraded:
        _record_degradation(iv, verdict.reason)
        return None
    return verdict


async def _judge(
    iv: Interview, question: CandidateQuestion, guard: conversation_guardrails.GuardResult,
    *, extra: bool, words: int,
) -> Judged:
    """Every answer is read by the classifier: the neutralised text, bounded,
    and no transcript (the transcript keeps the original words). What it read
    is exactly what is stored and graded. Off topic counts only for a long main
    answer.

    The screen fails CLOSED. An attempt to direct the AI is acted on whatever
    the label (an abusive reply can carry one): the model's offsets are
    removed, and after any removal, the guard's or the model's, what is left is
    read once more with no flag and graded only when that read is clean. An
    answer the screen could not read whole (too long, a failed or unusable
    verdict), an attempt with no offsets, or a rest that still reads as one is
    held (`_held`). Text settled as empty or gibberish in code is stored as
    nothing. A held answer is not a confirmed violation: no warning and no
    conduct penalty beyond a violation the guard flagged and the model
    confirmed."""
    flag = guard.flag
    logged = False

    def note(confirmed: bool) -> None:
        # One line per answer, however many reads saw the attempt.
        nonlocal logged
        if not logged:
            _log_injection_attempt(iv, confirmed=confirmed)
            logged = True

    text = answer_classification.screened(question.prompt, guard.model_text)
    if text is None:
        _record_degradation(iv, "over_length")
        if guard.injection_fired:
            note(False)
        return _held()
    verdict = await _screen(iv, question, text, flag)
    if verdict is None:
        if guard.injection_fired:
            note(False)
        return _held()
    violation = flag if flag is not None and verdict.label == flag else None
    # Decided before pay redaction can merge the marker away: the guard's own
    # injection flag, or its marker in the text it neutralised.
    removed = flag == followup.LABEL_INJECTION or conversation_guardrails.NEUTRALISED in guard.model_text
    # An injection label that confirms no flag is an attempt too.
    attempt = verdict.injection or (verdict.label == followup.LABEL_INJECTION and violation is None)
    if attempt or guard.injection_fired:
        note(violation == followup.LABEL_INJECTION)
    if verdict.label in _SETTLED:
        return Judged()
    if attempt:
        if not verdict.spans:
            return _held(violation)
        for start, end in reversed(verdict.spans):
            text = text[:start] + conversation_guardrails.NEUTRALISED + text[end:]
        removed = True
    if removed:
        rest = answer_classification.screened(question.prompt, text)
        again = None if rest is None else await _screen(iv, question, rest, None)
        if again is not None and (again.injection or again.label == followup.LABEL_INJECTION):
            note(False)
        if rest is None or again is None or again.injection or again.label == followup.LABEL_INJECTION:
            return _held(violation)
        text = "" if again.label in _SETTLED else rest
    relevance = not extra and words >= followup.FOLLOW_UP_WORDS
    return Judged(
        violation=violation, off_topic=relevance and verdict.label == "off_topic",
        review=miti_interview.REVIEW_SPAN_REMOVED if attempt else None, model_text=text,
    )


async def _screen_unit(iv: Interview, question: CandidateQuestion, judged: Judged) -> Judged:
    """Every turn on one question is graded together, so the whole of it is
    screened together too: the main answer, every follow-up answer already
    stored and this one. An attempt split across any of them is held, and one
    the whole cannot be screened as is held too."""
    if judged.review == miti_interview.REVIEW_NOT_ASSESSED:
        return judged
    stored = (await _answer_row(iv, question))
    held = dict(stored.answer_json or {}) if stored is not None else {}
    parts = [text for text in (held.get("main"), held.get("extra"), judged.model_text)
             if isinstance(text, str) and text.strip() and text.strip() != conversation_guardrails.NEUTRALISED]
    if not judged.model_text or len(parts) < 2:
        return judged
    unit = answer_classification.screened(question.prompt, "\n\n".join(parts))
    verdict = None if unit is None else await _screen(iv, question, unit, None)
    if verdict is not None and (verdict.injection or verdict.label == followup.LABEL_INJECTION):
        _log_injection_attempt(iv, confirmed=False)
    if unit is None or verdict is None or verdict.injection or verdict.label == followup.LABEL_INJECTION:
        return _held(judged.violation)
    return judged


def answer_label(violation: str | None, *, words: int, off_topic: bool) -> str:
    """`assessment_messages.answer_label` of a candidate's answer."""
    if violation is not None:
        return violation
    if words < followup.FOLLOW_UP_WORDS:
        return LABEL_SHORT
    return LABEL_OFF_TOPIC if off_topic else LABEL_SUBSTANTIVE


async def _record_violation(
    iv: Interview, proctoring: ProctoringSession, question: CandidateQuestion, violation: str
) -> None:
    """Warn, and record the confirmed violation for the proctoring report. The
    interview goes on: a violation never ends it."""
    from app.services.proctoring import ingestion  # noqa: PLC0415 -- a write, nothing read back

    await _say(iv, KIND_WARNING, followup.WARNINGS[violation], str(question.id))
    await ingestion.apply_server_event(
        iv.session, proctoring, VIOLATION_EVENTS[violation], now=iv.now,
        question_id=question.id, metadata={"position": iv.position},
    )
    logger.info(
        "interview.violation conversation_id=%s position=%d label=%s",
        iv.conversation.id, iv.position, violation,
    )


async def _record_behaviour(
    iv: Interview, proctoring: ProctoringSession, question: CandidateQuestion,
    behaviour: Any, *, final_length: int,
) -> None:
    """Hand a typed answer's timings to proctoring. Read by nothing that
    scores; a refusal is logged and the turn continues."""
    if behaviour is None:
        return
    from app.services.proctoring import behaviour as proctoring_behaviour  # noqa: PLC0415

    try:
        await proctoring_behaviour.record_answer_behaviour(
            iv.session, proctoring, iv.conversation, question.id, behaviour,
            final_length=final_length,
        )
    except (HTTPException, ValueError) as exc:
        logger.warning(
            "interview.behaviour_not_recorded conversation_id=%s question_id=%s error=%s",
            iv.conversation.id, question.id, type(exc).__name__,
        )


#: A later turn never lowers the review an earlier one asked for.
_REVIEW_RANK = {None: 0, miti_interview.REVIEW_SPAN_REMOVED: 1, miti_interview.REVIEW_NOT_ASSESSED: 2}


#: `answer_json` keys of the uncertain spoken spans of each turn.
UNCERTAIN_KEYS = {"main": "uncertain_spans", "extra": "extra_uncertain_spans"}


def revised_answer(
    held: dict[str, Any] | None, text: str, *, extra_kind: str | None, input_kind: str,
    review: str | None, uncertain: tuple[str, ...] = (),
) -> dict[str, Any]:
    """`assessment_answers.answer_json` after one answer: the main answer, or
    the extra turn on `held`. Once the question is held for review, both turns
    keep only the marker, so no later reader (the semantic index, the agents'
    tool, the live writer, Miti) ever sees the words."""
    if held is None:
        out: dict[str, Any] = {"main": text, "input": input_kind}
    else:
        merged = held.get("input") if held.get("input") == input_kind else "mixed"
        # Every extra turn on one question is kept, in order: up to two
        # follow-ups per sub-parameter it covers, and a redirect.
        before = held.get("extra")
        joined = text if not before else (f"{before}\n\n{text}" if text else before)
        out = {**held, "extra": joined, "extra_kind": extra_kind, "input": merged,
               "extra_turns": int(held.get("extra_turns") or (1 if before is not None else 0)) + 1}
    if uncertain:
        key = UNCERTAIN_KEYS["main" if held is None else "extra"]
        out[key] = [*(out.get(key) or []), *uncertain] if held is not None else list(uncertain)
    review = max(review, (held or {}).get(miti_interview.NEEDS_REVIEW), key=_REVIEW_RANK.__getitem__)
    if review is not None:
        out[miti_interview.NEEDS_REVIEW] = review
    if review == miti_interview.REVIEW_NOT_ASSESSED:
        out["main"] = conversation_guardrails.NEUTRALISED
        if "extra" in out:
            out["extra"] = conversation_guardrails.NEUTRALISED
        for key in UNCERTAIN_KEYS.values():
            out.pop(key, None)
    return out


async def _answer_row(iv: Interview, question: CandidateQuestion) -> AssessmentAnswer | None:
    if isinstance(iv, _Unlocked):
        # Judged with no transaction: the row was read under the lock.
        return iv.answer_row
    return (
        await iv.session.execute(
            select(AssessmentAnswer).where(
                AssessmentAnswer.conversation_id == iv.conversation.id,
                AssessmentAnswer.question_id == question.id,
            )
        )
    ).scalars().first()


async def _store_answer(
    iv: Interview, question: CandidateQuestion, message: AssessmentMessage,
    model_text: str, *, extra_kind: str | None, input_kind: str, review: str | None = None,
    uncertain: tuple[str, ...] = (),
) -> None:
    """One `assessment_answers` row per main question; the extra turn revises it."""
    spent = await _spent_on_screen(iv)
    row = await _answer_row(iv, question)
    if row is None:
        iv.session.add(AssessmentAnswer(
            tenant_id=iv.conversation.tenant_id,
            conversation_id=iv.conversation.id,
            question_id=question.id,
            message_id=message.id,
            question_type=question.question_type,
            answer_json=revised_answer(
                None, model_text, extra_kind=None, input_kind=input_kind, review=review, uncertain=uncertain,
            ),
            started_at=iv.conversation.prompt_shown_at,
            submitted_at=iv.now,
            time_spent_seconds=spent,
            revision_count=0,
        ))
    else:
        row.answer_json = revised_answer(
            dict(row.answer_json or {}), model_text, extra_kind=extra_kind, input_kind=input_kind,
            review=review, uncertain=uncertain,
        )
        row.revision_count += 1
        row.submitted_at = iv.now
        row.time_spent_seconds = (row.time_spent_seconds or 0) + spent
    await iv.session.flush()


async def effective_input(
    conversation: AssessmentConversation, turn_seq: int, claimed: str
) -> str:
    """How the answer was made, as far as the server can tell. The client's
    `voice` or `mixed` is believed only when a voice stream was issued for this
    very turn (`voice_stream`); otherwise the answer is `typed`. A `voice`
    answer whose stream was never used is `mixed`, so its typing is checked."""
    from app.services import voice_stream  # noqa: PLC0415 -- the voice module reads the engine

    if claimed not in INPUTS:
        raise ValueError(f"{claimed!r} is not an answer input")
    if claimed == "typed":
        return claimed
    if not await voice_stream.was_issued_for_turn(conversation.id, turn_seq):
        return "typed"
    if claimed == "voice" and not await voice_stream.was_spoken_for_turn(conversation.id, turn_seq):
        return "mixed"
    return claimed


@dataclass(frozen=True)
class Taken:
    """One answer, validated under the conversation's lock (phase one), with
    everything the classifier needs, so no row lock, transaction or connection
    is held while it reads (REL-D12)."""

    conversation_id: uuid.UUID
    turn_seq: int
    question_id: uuid.UUID
    prompt: str
    extra_kind: str | None
    input_kind: str
    text: str
    words: int
    guard: conversation_guardrails.GuardResult
    #: When the answer arrived: the deadline is judged at this moment.
    now: datetime
    position: int
    #: The main answer an extra turn is screened with, read under the lock.
    answer_row: Any = None
    #: This request's claim on the turn (`claim_turn`).
    claim: str = ""
    #: What the conversation agent reads, read under the lock: the level, the
    #: sub-parameters this question covers (`{"id", "about", "missing"}`),
    #: the answers on it so far and the minutes left.
    level: str = ""
    covers: tuple[dict[str, Any], ...] = ()
    earlier: tuple[str, ...] = ()
    minutes_left: int = 0


@dataclass
class _Unlocked:
    """What `_judge` and `_screen_unit` read while no transaction is open: no
    session, and the degradations they record kept here, not on the row."""

    position: int
    conversation: Any
    answer_row: Any = None
    session: None = None


async def take_answer(
    iv: Interview, *, turn_seq: int, answer: str, input_kind: str,
) -> Taken:
    """Phase one of an answer, under the conversation's lock: refuse it now,
    or stash what the classifier reads. Nothing is written.

    An answer that arrives after the deadline plus the grace is not recorded:
    `open_interview` has already closed the interview, so this is a 409.
    """
    _require_open_prompt(iv, turn_seq)
    await resume_code.require_cleared(iv.conversation.id)
    input_kind = await effective_input(iv.conversation, turn_seq, input_kind)
    question = await _on_screen(iv)
    text = await _within_window(iv, question, turn_seq, answer.strip(), input_kind)
    if not text:
        raise HTTPException(status_code=422, detail=ANSWER_NEEDED_DETAIL)
    await proctoring_gate.require_active(iv.session, iv.conversation)
    extra_kind = iv.conversation.pending_kind
    held = await _answer_row(iv, question) if extra_kind is not None else None
    held_json = dict(held.answer_json or {}) if held is not None else {}
    taken = Taken(
        conversation_id=iv.conversation.id, turn_seq=int(turn_seq), question_id=question.id,
        prompt=question.prompt if extra_kind is None else (iv.conversation.pending_prompt or question.prompt),
        extra_kind=extra_kind, input_kind=input_kind, text=text,
        words=followup.word_count(text), guard=conversation_guardrails.inspect_answer(text),
        now=iv.now, position=iv.position,
        # A copy of what `_screen_unit` reads, not the row: rows are re-read in
        # phase two.
        answer_row=None if held is None else _HeldAnswer(held_json),
        level=str((iv.conversation.composition_json or {}).get("level") or ""),
        covers=tuple(_covers_view(iv.conversation, question)),
        earlier=tuple(t for t in (held_json.get("main"), held_json.get("extra")) if isinstance(t, str) and t),
        minutes_left=(iv.clock.remaining_seconds // 60) if iv.clock is not None else 0,
    )
    return replace(taken, claim=await claim_turn(taken))


def _covers_view(conversation: AssessmentConversation, question: CandidateQuestion) -> list[dict[str, Any]]:
    """The sub-parameters a question covers, as the agent reads them: what
    each is about and what is still missing. Never a candidate's words."""
    from app.services.assessment_conversation import writer  # noqa: PLC0415

    table = coverage.by_id(generation.ledger_of(conversation))
    return [
        {"id": item_id, "about": writer.about(table[item_id]), "missing": list(table[item_id].get("missing") or [])}
        for item_id in generation.covers_of(question) if item_id in table and table[item_id]["mark"] != coverage.ENOUGH
    ]


def _claim_key(taken: Taken) -> tuple[str, str]:
    return f"interview_answer:{taken.conversation_id}", str(taken.turn_seq)


async def claim_turn(taken: Taken) -> str:
    """Claim the turn for this request, under the lock, before any model is
    paid for: of several requests for one turn only the first is judged, and
    the others are a 409 with no model call. Fails closed: with no store to
    hold the claim the answer is refused (503), never judged unguarded."""
    pk, sk = _claim_key(taken)
    token = uuid.uuid4().hex
    try:
        won = await kv.set_if_absent(pk, token, CLAIM_SECONDS, sk=sk)
    except kv.KvUnavailable as exc:
        logger.error(
            "interview.claim_unavailable conversation_id=%s error=%s",
            taken.conversation_id, type(exc).__name__,
        )
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=CLAIM_UNAVAILABLE_DETAIL
        ) from exc
    if not won:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=BUSY_DETAIL)
    return token


async def release_turn(taken: Taken) -> None:
    """Give the claim back once phase two is over, however it ended. A
    release the store refuses is logged; the claim then expires on its own."""
    pk, sk = _claim_key(taken)
    try:
        await kv.delete_if(pk, taken.claim, sk=sk)
    except kv.KvUnavailable as exc:
        logger.warning(
            "interview.claim_not_released conversation_id=%s error=%s",
            taken.conversation_id, type(exc).__name__,
        )


async def judge_answer(taken: Taken) -> tuple[Judged, list[dict[str, Any]]]:
    """The classifier's reading of a taken answer, with NO transaction open:
    `_judge`, then `_screen_unit` for an extra turn, exactly as before. Returns
    the judgement and the degradations it recorded, for phase two to store."""
    view = _Unlocked(
        position=taken.position,
        conversation=_JudgedConversation(id=taken.conversation_id, composition_json={}),
        answer_row=taken.answer_row,
    )
    question = _JudgedQuestion(id=taken.question_id, prompt=taken.prompt)
    judged = await _judge(view, question, taken.guard, extra=taken.extra_kind is not None, words=taken.words)
    if taken.extra_kind is not None:
        judged = await _screen_unit(view, question, judged)
    if judged.violation is None and judged.review is None and not judged.off_topic and judged.model_text and taken.covers:
        # The answer is data: the agent reads only the screened text.
        reading = await agent.assess(
            level=taken.level, question=taken.prompt, answers=[*taken.earlier, judged.model_text],
            covers=taken.covers, minutes_left=taken.minutes_left,
        )
        judged = replace(judged, reading=reading, reading_failed=reading is None)
    if get_settings().voice_uncertain_spans and taken.input_kind != "typed" and judged.model_text:
        judged = replace(judged, uncertain=await uncertain_spans(taken, judged.model_text))
    return judged, list(view.conversation.composition_json.get("degradations", []))


async def screen_recheck(
    *, conversation_id: uuid.UUID, question_id: uuid.UUID, prompt: str, text: str, position: int,
) -> str | None:
    """A spoken line heard again, through the same fail-closed screen as an
    answer (`_judge`), with NO transaction open. The screened text when it
    is clean; None on any violation, held or degraded verdict, so the
    original stands."""
    view = _Unlocked(position=position, conversation=_JudgedConversation(id=conversation_id, composition_json={}))
    guard = conversation_guardrails.inspect_answer(text)
    judged = await _judge(
        view, _JudgedQuestion(id=question_id, prompt=prompt), guard, extra=False, words=followup.word_count(text),
    )
    degraded = bool(view.conversation.composition_json.get("degradations"))
    if judged.violation is not None or judged.review is not None or degraded or not judged.model_text.strip():
        return None
    return judged.model_text


async def uncertain_spans(taken: Taken, model_text: str) -> tuple[str, ...]:
    """The relay's uncertain segments for this turn that are still in the
    answer as sent (the candidate may have edited them). Never rewritten."""
    from app.services import voice_relay  # noqa: PLC0415 -- the voice module reads the engine

    said = " ".join(model_text.split())
    found = await voice_relay.take_uncertain(taken.conversation_id, taken.turn_seq)
    return tuple(dict.fromkeys(span for span in found if span and span in said))


@dataclass(frozen=True)
class _HeldAnswer:
    answer_json: dict[str, Any]


@dataclass
class _JudgedConversation:
    id: uuid.UUID
    composition_json: dict[str, Any]


@dataclass(frozen=True)
class _JudgedQuestion:
    id: uuid.UUID
    prompt: str


def require_same_turn(iv: Interview, taken: Taken) -> None:
    """Phase two re-checks, under the lock again, that the prompt the answer
    was taken for is still the one on screen. Another request that moved the
    turn on (a double click, a retry) wins, and this one writes nothing."""
    _require_open_prompt(iv, taken.turn_seq)
    if (
        iv.conversation.pending_question_key != str(taken.question_id)
        or iv.conversation.pending_kind != taken.extra_kind
    ):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=STALE_TURN_DETAIL)


async def apply_answer(
    iv: Interview, taken: Taken, judged: Judged, degradations: list[dict[str, Any]],
    *, behaviour: Any = None,
) -> None:
    """Phase two of an answer, under the conversation's lock again: record it
    and move on (`followup`). `iv` is opened at `taken.now`, the moment the
    answer arrived."""
    require_same_turn(iv, taken)
    proctoring = await proctoring_gate.require_active(iv.session, iv.conversation)
    conversation = iv.conversation
    question = await _on_screen(iv)
    if degradations:
        composition = dict(conversation.composition_json or {})
        composition["degradations"] = [*composition.get("degradations", []), *degradations]
        conversation.composition_json = composition
    extra_kind, words, guard, text = taken.extra_kind, taken.words, taken.guard, taken.text
    violation, off_topic = judged.violation, judged.off_topic
    label = answer_label(violation, words=words, off_topic=off_topic)
    # The transcript keeps the words, abuse and injection included, with any
    # credential redacted; every model reads `guard.model_text` instead.
    spent = await _spent_on_screen(iv)
    message = await _say(iv, KIND_ANSWER, guard.transcript_text, str(question.id), label=label)
    await _store_answer(
        iv, question, message, judged.model_text, extra_kind=extra_kind, input_kind=taken.input_kind,
        review=judged.review, uncertain=judged.uncertain,
    )
    if taken.input_kind != "typed":
        # Spoken text is shown for review at the end; its voice is then deleted.
        await voice_audio.note_spoken(iv.session, conversation, ordinal=message.ordinal, turn_seq=taken.turn_seq)
    from app.services import voice_relay  # noqa: PLC0415 -- the voice module reads the engine

    # The turn is answered: its relay stops forwarding and holding audio.
    await voice_relay.close_turn(str(conversation.id), taken.turn_seq)
    if taken.input_kind != "voice":
        # Spoken words never feed the fast typing or quick answer rules. A
        # mixed answer's behaviour covers only its typed characters, so those
        # are still checked.
        await _record_behaviour(iv, proctoring, question, behaviour, final_length=len(text))
    if get_settings().assist_signals and extra_kind is None:
        from app.services import interview_telemetry  # noqa: PLC0415

        # Internal telemetry: never stored where a grade, a report or a
        # response reads, never a verdict.
        await interview_telemetry.record_assist(
            conversation_id=conversation.id, position=iv.position,
            behaviour=behaviour if taken.input_kind != "voice" else None,
            answer=judged.model_text, rubric=question.rubric_json,
        )
    action = followup.decide(
        extra_turn=extra_kind is not None, violation=violation, words=words, off_topic=off_topic,
    )
    if violation is not None:
        await _record_violation(iv, proctoring, question, violation)
    logger.info(
        "interview.turn conversation_id=%s position=%d extra=%s label=%s action=%s",
        conversation.id, iv.position, extra_kind, label, action,
    )
    covers = generation.covers_of(question)
    _cover(iv, question, judged, covers, words=words, spent=spent)
    if judged.reading is not None and judged.reading.signal != agent.SIGNAL_NONE:
        await _say(iv, KIND_NOTICE, agent.GRADES_REPLY if judged.reading.signal == agent.SIGNAL_GRADES
                   else agent.UNWELL_REPLY, str(question.id))
    if iv.clock is not None and iv.clock.time_is_up:
        # Sent in time, arrived in the grace: recorded, and the time is over.
        await finish(iv, REASON_TIME_UP)
        return
    ledger = generation.ledger_of(conversation)
    if action == followup.ASK_REDIRECT:
        first_open = next((c for c in covers if coverage.by_id(ledger).get(c, {}).get("mark") != coverage.ENOUGH), None)
        await _ask_extra(iv, question, followup.ASK_REDIRECT, followup.REDIRECT, first_open)
        return
    target = coverage.follow_up_target(ledger, covers)
    if target is not None:
        asked = [m for m in await _extra_prompts(iv, question)]
        text, written = agent.follow_up_text(
            judged.reading, target, avoid=asked, hidden=agent.hidden_from_ledger(ledger),
        )
        if not written:
            _record_degradation(iv, f"follow_up_fixed_text:{target[1]}")
        await _ask_extra(iv, question, followup.ASK_FOLLOW_UP, text, target[0])
        return
    conversation.next_question_index += 1
    conversation.pending_question_key = None
    conversation.pending_kind = None
    conversation.pending_prompt = None
    _set_follow_up_for(conversation, None)
    await show(iv)


def _cover(
    iv: Interview, question: CandidateQuestion, judged: Judged, covers: list[str], *, words: int, spent: int,
) -> None:
    """Record what this answer gave each sub-parameter its question covers
    (`coverage.apply_answer`), in code. A held answer or a violation counts as
    asked with nothing usable; a failed reading is recorded and code goes on
    without it."""
    conversation = iv.conversation
    if judged.reading_failed:
        _record_degradation(iv, "coverage_agent")
    follow_up_for = (conversation.composition_json or {}).get("follow_up_for") if conversation.pending_kind else None
    usable = judged.violation is None and judged.review != miti_interview.REVIEW_NOT_ASSESSED
    ledger = coverage.apply_answer(
        generation.ledger_of(conversation), covers, judged.reading.verdicts if judged.reading else (),
        words=words if usable else 0, seconds=spent, question_id=str(question.id), follow_up_for=follow_up_for,
    )
    if usable and generation.kind_of(question) == "code_reading" and judged.model_text:
        ledger["code_reading_checked"] = True
    if judged.reading is not None and judged.reading.signal != agent.SIGNAL_NONE:
        ledger["signals"] = [*(ledger.get("signals") or []), {"position": iv.position, "signal": judged.reading.signal}]
    generation.save_ledger(conversation, ledger)


async def _ask_extra(iv: Interview, question: CandidateQuestion, kind: str, text: str, item_id: str | None) -> None:
    conversation = iv.conversation
    await _say(iv, kind, text, str(question.id))
    conversation.pending_kind = kind
    conversation.pending_prompt = text
    _set_follow_up_for(conversation, item_id)
    _open_turn(conversation, iv.now)
    await iv.session.flush()


async def _extra_prompts(iv: Interview, question: CandidateQuestion) -> list[str]:
    """The follow-ups already asked on this question, so a new one never repeats them."""
    return list((await iv.session.execute(
        select(AssessmentMessage.content).where(
            AssessmentMessage.conversation_id == iv.conversation.id,
            AssessmentMessage.question_key == str(question.id),
            AssessmentMessage.domain == KIND_FOLLOW_UP,
        )
    )).scalars())


async def save_draft(iv: Interview, *, turn_seq: int, answer: str) -> None:
    """Keep the unsent answer for the prompt on screen, so a reload restores
    it. A draft is never submitted for the candidate."""
    _require_open_prompt(iv, turn_seq)
    await resume_code.require_cleared(iv.conversation.id)
    row = _turn_timing(iv.conversation, await _on_screen(iv))
    if row is not None:
        answer_window.require_ready(iv.conversation)
        if await _spent_on_screen(iv) > answer_window.whole_window(row) + get_settings().assessment_submit_grace_seconds:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=answer_window.TIME_OVER_DETAIL)
    iv.conversation.draft_answer_json = {"answer": answer}
    iv.conversation.draft_turn_seq = turn_seq
    iv.conversation.draft_saved_at = iv.now
    await iv.session.flush()


# ── Finishing ────────────────────────────────────────────────────────────────


async def finish(iv: Interview, reason: str) -> None:
    """End a started interview, once: the grading and the proctoring report
    are asked for after the commit. Unanswered positions stay unanswered.

    One that proctoring ended keeps the `terminated` status proctoring wrote
    and no `completed_at`, which is what the credit rules read. Every other
    end completes it and charges the one credit (idempotent on its key).
    """
    session, conversation = iv.session, iv.conversation
    if conversation.submit_reason is not None:
        return
    if reason == REASON_CANDIDATE and not coverage.may_close(generation.ledger_of(conversation)):
        # Gate 2, in code: nothing closes while a sub-parameter is Not asked or
        # Partly with a follow-up left. Only the clock may end it then.
        raise RuntimeError(f"interview {conversation.id} cannot close: its coverage is not complete")
    if reason != REASON_CANDIDATE:
        _record_not_asked(iv)
    ended_at = iv.now
    if reason == REASON_TIME_UP and iv.clock is not None:
        ended_at = min(iv.now, iv.clock.deadline_at)
    conversation.submit_reason = reason
    conversation.pending_question_key = None
    conversation.pending_kind = None
    conversation.pending_prompt = None
    await pauses.close_all_open(session, conversation.id, at=iv.now)
    if reason != REASON_SESSION_ENDED:
        conversation.status = "completed"
        conversation.completed_at = ended_at
        conversation.end_reason = END_PROMPTS_EXHAUSTED if reason == REASON_CANDIDATE else None
    await session.flush()
    if reason != REASON_SESSION_ENDED:
        await telemetry_events.emit(
            session,
            tenant_id=conversation.tenant_id,
            event_code=telemetry_events.EV_INT_COMPLETED,
            job_id=conversation.job_id,
            candidate_id=iv.link.candidate_id,
            job_candidate_link_id=iv.link.id,
            correlation_id=iv.job.correlation_id,
            payload={"conversation_id": str(conversation.id)},
        )
        await credit_reconciliation.charge_completed(
            session,
            conversation_id=conversation.id,
            tenant_id=conversation.tenant_id,
            job_candidate_link_id=iv.link.id,
        )
    # Spoken answers are graded once their review closes (`voice_audio`).
    if not await voice_audio.open_review(session, conversation, now=iv.now):
        dispatch_after_commit(session, SCORE_TASK, args=[str(iv.link.id)])
    dispatch_after_commit(session, PROCTORING_REPORT_TASK, args=[str(iv.link.id)])
    logger.info("interview.finished conversation_id=%s reason=%s", conversation.id, reason)


def _record_not_asked(iv: Interview) -> None:
    """At the limit (or any other end before the coverage was complete), what
    is still Not asked is a system problem: kept on the ledger for the report
    ("Not enough information", never a weakness) and alerted."""
    ledger = generation.ledger_of(iv.conversation)
    if not ledger:
        return
    missed = coverage.record_system_problem(ledger)
    generation.save_ledger(iv.conversation, ledger)
    if missed:
        logger.error(NOT_ASKED_ALERT, len(missed), iv.conversation.id)


async def end_for_generation_failure(
    session: AsyncSession, conversation: AssessmentConversation, *, now: datetime | None = None
) -> None:
    """End an interview whose next question could not be written. No charge:
    it never completes. The hiring team reads `end_reason`. Safe to repeat;
    the caller holds the row lock."""
    if conversation.submit_reason is not None:
        return
    now = now or datetime.now(timezone.utc)
    conversation.status = "terminated"
    conversation.submit_reason = REASON_SESSION_ENDED
    conversation.end_reason = END_GENERATION_FAILED
    conversation.pending_question_key = None
    conversation.pending_kind = None
    conversation.pending_prompt = None
    await pauses.close_all_open(session, conversation.id, at=now)
    if ledger := generation.ledger_of(conversation):
        if missed := coverage.record_system_problem(ledger):
            logger.error(NOT_ASKED_ALERT, len(missed), conversation.id)
        generation.save_ledger(conversation, ledger)
    await session.flush()
    logger.error(
        "interview.generation_failed conversation_id=%s position=%d",
        conversation.id, conversation.next_question_index + 1,
    )


# ── The sweep ────────────────────────────────────────────────────────────────


async def overdue(session: AsyncSession, *, now: datetime, limit: int) -> list[uuid.UUID]:
    """Interviews the sweep must look at: the time (or a generation wait) is
    over, or proctoring ended the session, and nothing has closed them."""
    return list(
        (
            await session.execute(
                select(AssessmentConversation.id)
                .where(
                    AssessmentConversation.mode == MODE_CONVERSATIONAL,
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
    """Close one overdue interview, or move its deadline when a pause moved
    it. True when it is closed."""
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
        raise LookupError(f"interview {conversation_id} has no application or no job")
    return (await open_interview(
        session, job=job, link=link, conversation=conversation, now=now, candidate=False,
    )).finished


# ── The view ─────────────────────────────────────────────────────────────────


async def view(iv: Interview) -> dict[str, Any]:
    """`InterviewOut` of the design, section 5. An allowlist: the chat, the
    progress counts (no topic named), the clock and the time for the turn. No
    label, rubric, mark or grade."""
    conversation = iv.conversation
    rows = (
        await iv.session.execute(
            select(AssessmentMessage.speaker, AssessmentMessage.domain, AssessmentMessage.content,
                   AssessmentMessage.question_key)
            .where(AssessmentMessage.conversation_id == conversation.id)
            .order_by(AssessmentMessage.ordinal)
        )
    ).all()
    shown = await _shown_questions(iv)
    messages = []
    for speaker, domain, content, key in rows:
        kind = KIND_ANSWER if speaker == "candidate" else (domain if domain in AGENT_KINDS else KIND_QUESTION)
        message: dict[str, Any] = {"speaker": "candidate" if speaker == "candidate" else "ai", "kind": kind,
                                   "text": content}
        code = (shown.get(key or "") or {}).get("code")
        if kind == KIND_QUESTION and code:
            # Invented code to read, never to write; the screen shows it so it
            # cannot be copied.
            message["code"] = code
        messages.append(message)
    if conversation.status == "completed":
        notice = (
            followup.NOTICE_TIME_UP if conversation.submit_reason == REASON_TIME_UP
            else followup.NOTICE_FINISHED
        )
        messages.append({"speaker": "ai", "kind": KIND_NOTICE, "text": notice})
    total = iv.total
    running = not iv.finished and iv.clock is not None
    # The question being worked on (or waited for) while it runs; then how many were asked.
    number = conversation.next_question_index + 1 if running else total
    ledger = generation.ledger_of(conversation)
    on_screen = shown.get(conversation.pending_question_key or "") or {}
    timing = answer_window.timing(on_screen.get("kind"), follow_up=conversation.pending_kind is not None)
    # Until Ready the question on screen is hidden: it opens with its time.
    awaiting_ready = bool(
        running and conversation.pending_question_key and timing is not None
        and not answer_window.is_ready(conversation)
    )
    if awaiting_ready:
        for message in reversed(messages):
            if message["speaker"] == "ai" and message["kind"] in AGENT_KINDS:
                message["text"] = answer_window.HIDDEN
                message.pop("code", None)
                break
    clock = iv.clock
    pause_reason = clock.pause_reason if running and clock is not None else None
    draft = conversation.draft_answer_json or {}
    termination = None
    if conversation.status == "terminated":
        termination = (
            GENERATION_FAILED_DETAIL if conversation.end_reason == END_GENERATION_FAILED
            else returns.ABANDONED_DETAIL if conversation.submit_reason == returns.REASON_ABANDONED
            else proctoring_gate.SESSION_ENDED_DETAIL
        )
    return {
        "conversation_id": conversation.id,
        "status": conversation.status if conversation.status in ("completed", "terminated") else "active",
        "question_number": number,
        "progress_label": coverage.progress_line(ledger) if running and ledger else "Conversation ended",
        "coverage_progress": coverage.progress(ledger) if ledger else [],
        "turn_timing": timing if running and conversation.pending_question_key else None,
        "awaiting_ready": awaiting_ready,
        "resume_code_required": bool(running and await resume_code.pending(conversation.id)),
        "turn_elapsed_seconds": (
            await _spent_on_screen(iv)
            if running and conversation.pending_question_key and not awaiting_ready else 0
        ),
        "turn_seq": conversation.turn_seq,
        "turn_kind": conversation.pending_kind or "main",
        "waiting": running and iv.waiting,
        "messages": messages,
        "draft": (
            draft.get("answer") if running and conversation.draft_turn_seq == conversation.turn_seq
            else None
        ),
        "clock": {
            "deadline_at": clock.deadline_at if clock is not None else conversation.deadline_at,
            "server_now": iv.now,
            "remaining_seconds": clock.remaining_seconds if running and clock is not None else 0,
            "paused": bool(running and clock is not None and clock.paused),
            "pause_reason": pause_reason if pause_reason in (
                pauses.PAUSE_GENERATION, pauses.PAUSE_WARNING
            ) else None,
        },
        # Either speech provider on (voice_stream.is_available, not imported here).
        "voice_input_available": bool(
            running
            and not iv.waiting
            and (get_settings().transcribe_streaming_enabled or get_settings().sarvam_enabled)
        ),
        "termination_message": termination,
    }


async def _shown_questions(iv: Interview) -> dict[str, dict[str, Any]]:
    """Question id to its kind and code, for the questions asked so far."""
    rows = (await iv.session.execute(
        select(CandidateQuestion.id, CandidateQuestion.payload_json).where(
            CandidateQuestion.job_candidate_link_id == iv.conversation.job_candidate_link_id,
            CandidateQuestion.ordinal < generation.POOL_BASE,
        )
    )).all()
    return {str(qid): {"kind": (payload or {}).get("kind"), "code": (payload or {}).get("code")}
            for qid, payload in rows}


# ── Streaming the interviewer's question (setting INTERVIEW_STREAM_QUESTION) ─

#: Words per chunk of a streamed question.
STREAM_WORDS = 4
STREAM_MEDIA_TYPE = "application/x-ndjson"


def wants_stream(accept: str | None) -> bool:
    """Whether this request asked for the streamed view and the setting allows it."""
    return get_settings().interview_stream_question and STREAM_MEDIA_TYPE in (accept or "")


async def stream_view(view: dict[str, Any]) -> AsyncIterator[bytes]:
    """The view (as the response model serialises it) as NDJSON lines: the interviewer's newest message in chunks of
    `STREAM_WORDS` words, then the whole view. Only text already in the view
    is streamed, which is text that was stored after its checks (`style`, the
    outbound guard), never a model's output on its way out. The final line is
    exactly the JSON response, so the screen is the same."""
    messages = view.get("messages") or []
    last = messages[-1] if messages and messages[-1].get("speaker") == "ai" else None
    if last is not None:
        words = str(last.get("text") or "").split(" ")
        for at in range(0, len(words), STREAM_WORDS):
            piece = " ".join(words[at:at + STREAM_WORDS]) + (" " if at + STREAM_WORDS < len(words) else "")
            yield (json.dumps({"type": "question_chunk", "text": piece}, ensure_ascii=False) + "\n").encode()
    yield (json.dumps({"type": "view", "view": view}, ensure_ascii=False) + "\n").encode()

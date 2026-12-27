"""Writing one candidate's questions (Final Build Document sections 4 and 13B).

    prepare (at invite)    the coverage ledger, the resume study (once), the
                           question set that covers every sub-parameter, and
                           each question's hidden rubric. Gate 1: a set that
                           leaves a sub-parameter without a question is never
                           stored, and the conversation cannot start.
    place (in the turn)    the next prepared question code chose
                           (`coverage.choose_next`) moves to the next position.
    write_live             when no prepared question fits (running late, or a
                           sub-parameter none covers), ONE question is written
                           for two or three open sub-parameters, from the
                           earlier answers, with the clock paused.

There is no fixed number of questions. Prepared questions wait at ordinals
`POOL_BASE` and up, and a question takes the position it is asked at (1, 2,
3...) when it is placed, so `composition_json["total"]` always counts the
questions asked. The plan lives in `composition_json` (format
`ai_interview_v1`, engine `coverage`); the ledger in `coverage_json`. No
question is ever filled from a template: a position nobody could write stays
empty, and the engine waits on it with the clock paused (`generation` pause).
"""
from __future__ import annotations

import copy
import hashlib
import logging
import time
import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm.attributes import flag_modified

from app.core.config import get_settings
from app.models.assessment import AssessmentAnswer, AssessmentConversation, CandidateQuestion
from app.models.assessment_paper import AssessmentCase
from app.models.candidate import JobCandidateLink
from app.models.dual_mode import FORMAT_AI_INTERVIEW, MODE_CONVERSATIONAL
from app.models.job import Job
from app.prompts import registry
from app.services import agent_loop, cost_telemetry, evaluation_cycles
from app.services.assessment_conversation import agent, coverage, writer
from app.services.assessment_conversation import inputs as interview_inputs
from app.services.projects import gate as project_gate
from app.services.vhint import join_stay

logger = logging.getLogger(__name__)

FORMAT = FORMAT_AI_INTERVIEW
#: `composition_json["engine"]`: the plan follows the coverage ledger.
ENGINE = "coverage"
QUESTION_TYPE = "interview"
WRITTEN_PREPARED, WRITTEN_LIVE = "prepared", "live"
#: Where prepared questions wait until one is asked.
POOL_BASE = 2001

#: A question is not started with less of the run left than this, and time is
#: kept back from the platform's own limit to record a failure.
MIN_WRITE_SECONDS, RESERVED_SECONDS = 60.0, 45.0
#: Attempts for one rubric written before the conversation: nobody is waiting.
PREPARE_ATTEMPTS = 3
#: A live question is written with the candidate's clock paused: one retry,
#: inside a waiting-person worker (120 s, with the wait before a retry).
LIVE_ATTEMPTS, LIVE_DEADLINE = 2, 75.0
#: The start gate's line for the alarms (the AI health alarm reads it).
GATE_ALERT = "ai.health metric=interview_coverage_gate_failed value=%d threshold=0 link_id=%s"


class GenerationExhausted(RuntimeError):
    """A live position could not be written and no prepared question fits."""


class QuestionsIncomplete(RuntimeError):
    """Preparation ended with a sub-parameter no question covers, or a rubric unwritten."""


# ── What the engine reads ────────────────────────────────────────────────────


def _record(conversation: AssessmentConversation) -> dict[str, Any] | None:
    record = conversation.composition_json
    ok = isinstance(record, dict) and record.get("format") == FORMAT and record.get("engine") == ENGINE
    return record if ok else None


def ledger_of(conversation: AssessmentConversation) -> dict[str, Any]:
    """A deep copy of the ledger: the stored value is never changed in place,
    so every change reaches the row only through `save_ledger`."""
    return copy.deepcopy(dict(conversation.coverage_json or {}))


def save_ledger(conversation: AssessmentConversation, ledger: dict[str, Any]) -> None:
    """Write the ledger back. Marked modified, so a nested change is never
    lost however the value compares."""
    conversation.coverage_json = ledger
    flag_modified(conversation, "coverage_json")


def unplaced(conversation: AssessmentConversation) -> list[dict[str, Any]]:
    """The prepared questions not asked yet, as `coverage.choose_next` reads them."""
    record = _record(conversation) or {}
    return [row for row in record.get("pool", []) if row.get("placed_at") is None]


def pending_write(conversation: AssessmentConversation, position: int) -> list[str] | None:
    """The sub-parameters a live question at this position must cover, or None."""
    wanted = (_record(conversation) or {}).get("pending_write") or {}
    return list(wanted.get("items") or []) if wanted.get("position") == position else None


async def question_at(
    session: AsyncSession, conversation: AssessmentConversation, position: int
) -> CandidateQuestion | None:
    """The question at this position, or None while none is there."""
    return (
        await session.execute(
            select(CandidateQuestion).where(
                CandidateQuestion.job_candidate_link_id == conversation.job_candidate_link_id,
                CandidateQuestion.ordinal == position,
            )
        )
    ).scalar_one_or_none()


def covers_of(question: CandidateQuestion) -> list[str]:
    return [str(c) for c in (question.payload_json or {}).get("covers") or []]


def kind_of(question: CandidateQuestion) -> str:
    return str((question.payload_json or {}).get("kind") or "")


def join_stay_keys() -> tuple[str, ...]:
    """The Join and Stay step's questions: the narrow interface the start gate
    and the ledger read (`coverage.JOIN_STAY_QUESTIONS`)."""
    return tuple(join_stay.QUESTION_KEYS)


def gate_before_start(conversation: AssessmentConversation) -> list[str]:
    """Gate 1, on what is stored: the sub-parameters no prepared question (or
    Join and Stay question) is linked to. Empty: the conversation may start."""
    record = _record(conversation)
    ledger = conversation.coverage_json
    if record is None or not ledger:
        return ["no plan"]
    covers = [row.get("covers") or [] for row in record.get("pool", [])]
    return coverage.uncovered(ledger, covers, join_stay_keys())


# ── Preparation ──────────────────────────────────────────────────────────────


def _digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


async def prepare(session: AsyncSession, conversation: AssessmentConversation) -> None:
    """Build the ledger, study the resume once, and write and store a question
    set that covers every sub-parameter, each question with its rubric.
    Idempotent: a stored set that passes the start gate is kept.

    Runs inside `commit_before_model_calls`, under the caller's lease. Never
    touches an interview that has started. Raises `ContractNotReady` without
    saved skills, `NotMatched` before a matching run has taken the application
    in, and `QuestionsIncomplete` when the set or a rubric could not be written
    (gate 1: nothing is stored and the conversation cannot start).
    """
    if conversation.started_at is not None:
        return
    link = await session.get(JobCandidateLink, conversation.job_candidate_link_id)
    job = await session.get(Job, conversation.job_id)
    if link is None or job is None:
        raise LookupError(f"assessment {conversation.id} has no application or job")
    inputs = await interview_inputs.read_inputs(session, job, conversation)
    if inputs.cycle_id is None:
        raise evaluation_cycles.NotMatched()
    record = _record(conversation)
    if record is not None and (
        record.get("contract_digest") != inputs.contract.digest
        or await project_gate.parsed_after(
            session, link.candidate_id, datetime.fromisoformat(record["projects_read_at"])
        )
    ):
        record = None
    projects_read_at = datetime.now(timezone.utc)
    skills = [s for s in inputs.contract.skills if s.bucket != "behavioural"]
    personal = await interview_inputs.read_personal(session, job, link, skills)
    resume_digest = _digest(agent.source_text(personal))
    if record is None:
        ledger = coverage.new_ledger(inputs.contract.skills, inputs.outcomes, writes_code=inputs.writes_code)
        earlier = conversation.coverage_json or {}
        studied = {item["id"] for item in coverage.studied(ledger)}
        if earlier.get("resume_digest") == resume_digest and set(earlier.get("resume_study") or {}) == studied:
            # The resume is unchanged: the study stands (once per candidate).
            ledger["resume_study"], ledger["resume_digest"] = earlier["resume_study"], resume_digest
        record = {
            "format": FORMAT, "engine": ENGINE, "total": 0, "level": inputs.level,
            "contract_digest": inputs.contract.digest, "cycle_id": str(inputs.cycle_id),
            "projects_read_at": projects_read_at.isoformat(), "prompt_version": registry.version(writer.PROMPT),
            "writes_code": inputs.writes_code, "pool": [],
            "degradations": [*(["job_level_missing"] if inputs.level_inferred else []), *personal.degraded],
        }
        await discard_questions(session, link.id)
        conversation.mode = MODE_CONVERSATIONAL
        conversation.questions_contract_digest = inputs.contract.digest
        conversation.questions_contract_version = inputs.contract.version
        conversation.composition_json = record
        save_ledger(conversation, ledger)
        await session.flush()
    conversation.questions_failed_at = None
    if record.get("pool") and not gate_before_start(conversation):
        return
    ledger = ledger_of(conversation)
    elsewhere = await interview_inputs.seen_by(session, job, link)
    ends = time.monotonic() + _seconds_allowed()
    async with cost_telemetry.record_for(session, tenant_id=job.tenant_id, job_id=job.id, link_id=link.id):
        if not ledger.get("resume_study"):
            study, degraded = await agent.study(session, inputs, personal, ledger)
            ledger = {**ledger_of(conversation), "resume_study": study, "resume_digest": resume_digest}
            save_ledger(conversation, ledger)
            if degraded:
                record = {**record, "degradations": [*record["degradations"], degraded]}
                conversation.composition_json = record
            await session.flush()
        written = await writer.write_set(
            session, inputs, personal, ledger, avoid=elsewhere,
            deadline=max(1.0, min(ends - time.monotonic(), agent_loop.BACKGROUND_DEADLINE)),
        )
        failure: list[str] = list(written.missing)
        rubrics: list[dict[str, Any]] = []
        for n, question in enumerate(written.questions if not failure else ()):
            left = ends - time.monotonic()
            if left < MIN_WRITE_SECONDS:
                failure = ["the run ran out of time before every rubric was written"]
                break
            slot = writer.rubric_slot(inputs, question, POOL_BASE + n)
            graded = await writer.rubric_for(
                session, inputs, slot, attempts=PREPARE_ATTEMPTS, deadline=min(left, agent_loop.BACKGROUND_DEADLINE),
            )
            if graded.degraded or graded.value is None:
                failure = [f"rubric {n + 1}: {'; '.join(graded.reasons)[:200]}"]
                break
            rubrics.append(graded.value)
    covers = [list(q.covers) for q in written.questions]
    failure = failure or coverage.uncovered(ledger, covers, join_stay_keys())
    if failure:
        await _gate_failed(session, link.id, failure)
    await discard_questions(session, link.id)
    pool = []
    for n, (question, rubric) in enumerate(zip(written.questions, rubrics)):
        slot = writer.rubric_slot(inputs, question, POOL_BASE + n)
        _store(session, job, link, slot, question, rubric, WRITTEN_PREPARED)
        pool.append({"ordinal": slot.position, "covers": list(question.covers), "kind": question.kind})
    conversation.composition_json = {**record, "pool": pool, "total": 0}
    await session.flush()
    logger.info("interview.prepared link_id=%s level=%s questions=%d", link.id, record["level"], len(pool))


async def _gate_failed(session: AsyncSession, link_id: uuid.UUID, missing: list[str]) -> None:
    """Gate 1 failed: nothing is stored, the hiring team's alarm fires, and the
    conversation cannot start. What the model calls spent stays recorded."""
    await session.commit()
    logger.error(GATE_ALERT, len(missing), link_id)
    raise QuestionsIncomplete(f"the questions do not cover every sub-parameter: {missing[:6]}")


def _seconds_allowed() -> float:
    allowed = float(get_settings().assessment_paper_deadline_seconds)
    remaining = agent_loop.platform_remaining.get()
    return allowed if remaining is None else min(allowed, remaining() - RESERVED_SECONDS)


# ── Placing the next prepared question ───────────────────────────────────────


async def place(
    session: AsyncSession, conversation: AssessmentConversation, ordinal: int, position: int,
) -> CandidateQuestion:
    """Move the prepared question at `ordinal` to `position`, where it is asked."""
    row = (await session.execute(
        select(CandidateQuestion).where(
            CandidateQuestion.job_candidate_link_id == conversation.job_candidate_link_id,
            CandidateQuestion.ordinal == ordinal,
        )
    )).scalar_one()
    row.ordinal = position
    record = dict(_record(conversation) or {})
    record["pool"] = [{**r, "placed_at": position} if r["ordinal"] == ordinal else r for r in record.get("pool", [])]
    record["total"] = max(int(record.get("total") or 0), position)
    conversation.composition_json = record
    await session.flush()
    return row


def request_write(conversation: AssessmentConversation, position: int, items: tuple[str, ...]) -> None:
    """Ask for ONE live question at this position, for these sub-parameters."""
    record = dict(_record(conversation) or {})
    record["pending_write"] = {"position": position, "items": list(items)}
    conversation.composition_json = record


# ── Live, for two or three open sub-parameters ───────────────────────────────


async def write_live(
    session: AsyncSession, conversation: AssessmentConversation, position: int
) -> CandidateQuestion:
    """`_write_live` as a candidate's live turn: the daily AI budget never
    refuses it (W-34, review M1)."""
    from app.services import ai_caps  # noqa: PLC0415 -- import cycle

    with ai_caps.live_turn():
        return await _write_live(session, conversation, position)


async def _write_live(
    session: AsyncSession, conversation: AssessmentConversation, position: int
) -> CandidateQuestion:
    """Write ONE question at this position for the sub-parameters code asked
    for, from the earlier answers. One retry; then a prepared question that
    covers any of them takes the position (recorded); none: raises
    `GenerationExhausted`. Idempotent per position.

    Runs inside `commit_before_model_calls`, under the caller's lease."""
    if (row := await question_at(session, conversation, position)) is not None:
        return row
    items = pending_write(conversation, position)
    if not items:
        raise ValueError(f"position {position} of assessment {conversation.id} has no live write asked for")
    link = await session.get(JobCandidateLink, conversation.job_candidate_link_id)
    job = await session.get(Job, conversation.job_id)
    if link is None or job is None:
        raise LookupError(f"assessment {conversation.id} has no application or job")
    inputs = await interview_inputs.read_inputs(session, job, conversation)
    skills = [s for s in inputs.contract.skills if f"skill:{s.id}" in items]
    personal = await interview_inputs.read_personal(
        session, job, link, skills, answers=await _earlier(session, conversation, position)
    )
    elsewhere = await interview_inputs.seen_by(session, job, link)
    asked = [row.prompt for row in await _questions(session, link.id)]
    ledger = ledger_of(conversation)
    began = time.monotonic()
    graded = None
    async with cost_telemetry.record_for(session, tenant_id=job.tenant_id, job_id=job.id, link_id=link.id):
        written = await writer.write_set(
            session, inputs, personal, ledger, avoid=[*elsewhere, *asked], write_for=items,
            attempts=LIVE_ATTEMPTS, deadline=LIVE_DEADLINE,
        )
        if not written.degraded:
            slot = writer.rubric_slot(inputs, written.questions[0], position)
            graded = await writer.rubric_for(
                session, inputs, slot, attempts=1, deadline=max(1.0, LIVE_DEADLINE - (time.monotonic() - began)),
            )
    # The model calls committed; decide under the conversation's row lock.
    conversation = await _locked(session, conversation.id)
    if (row := await question_at(session, conversation, position)) is not None:
        return row
    record = dict(_record(conversation) or {})
    record["degradations"] = [*record.get("degradations", []), *(f"position {position}: {d}" for d in personal.degraded)]
    record.pop("failing_since", None)
    if graded is not None and not graded.degraded and graded.value is not None:
        question = written.questions[0]
        row = _store(session, job, link, writer.rubric_slot(inputs, question, position), question, graded.value,
                     WRITTEN_LIVE)
        record.pop("pending_write", None)
        record["total"] = max(int(record.get("total") or 0), position)
        conversation.composition_json = record
        await session.flush()
        return row
    reasons = (written.reasons or written.missing or ["the rubric could not be written"])[:3]
    spare = next((r for r in unplaced(conversation) if set(r.get("covers") or []) & set(items)), None)
    if spare is None:
        conversation.composition_json = record
        # The caller rolls back; the spend recorded above is kept.
        await session.commit()
        raise GenerationExhausted(f"position {position} of assessment {conversation.id}: {reasons}")
    record["degradations"] = [*record["degradations"], {
        "position": position, "used": WRITTEN_PREPARED, "ordinal": spare["ordinal"], "wanted": items,
        "reason": "; ".join(reasons)[:300], "at": datetime.now(timezone.utc).isoformat(),
    }]
    record.pop("pending_write", None)
    conversation.composition_json = record
    row = await place(session, conversation, int(spare["ordinal"]), position)
    logger.warning("interview.prepared_used conversation_id=%s position=%d", conversation.id, position)
    return row


async def failing_for(session: AsyncSession, conversation_id: uuid.UUID, *, at: datetime) -> float:
    """Seconds this conversation's live writing has been exhausted, counted
    from the first failure. The first call starts the count."""
    conversation = await _locked(session, conversation_id)
    record = dict(_record(conversation) or {})
    since = record.setdefault("failing_since", at.isoformat())
    conversation.composition_json = record
    await session.flush()
    return (at - datetime.fromisoformat(since)).total_seconds()


# ── Shared ───────────────────────────────────────────────────────────────────


async def record_failure(session: AsyncSession, link_id: uuid.UUID, *, at: datetime) -> None:
    """Stamp a failed preparation on the invitation, so the candidate's status
    turns terminal. Nothing once the assessment has started."""
    await session.execute(
        update(AssessmentConversation)
        .where(
            AssessmentConversation.job_candidate_link_id == link_id,
            AssessmentConversation.started_at.is_(None),
        )
        .values(questions_failed_at=at)
        .execution_options(synchronize_session=False)
    )
    logger.error("interview.prepare_failed link_id=%s", link_id)


async def discard_questions(session: AsyncSession, link_id: uuid.UUID) -> None:
    """Remove an application's questions AND any paper situations they were
    about, in the caller's transaction."""
    await session.execute(delete(CandidateQuestion).where(CandidateQuestion.job_candidate_link_id == link_id))
    await session.execute(delete(AssessmentCase).where(AssessmentCase.job_candidate_link_id == link_id))


def _store(
    session: AsyncSession, job: Job, link: JobCandidateLink, slot: Any, written: writer.Written,
    graded: dict[str, Any], kind: str,
) -> CandidateQuestion:
    row = CandidateQuestion(
        id=uuid.uuid4(), tenant_id=job.tenant_id, job_id=job.id, job_candidate_link_id=link.id,
        competency_id=uuid.UUID(slot.competency_id), ordinal=slot.position, prompt=written.question,
        rubric_json=graded["rubric"], question_type=QUESTION_TYPE, section=slot.slot,
        payload_json={
            "slot": slot.slot, "written": kind, "covers": list(written.covers), "kind": written.kind,
            "project": written.project, **({"code": written.code} if written.code else {}),
            writer.PIN: graded.get(writer.PIN), writer.FORMAT: graded.get(writer.FORMAT),
        },
        generated_at=datetime.now(timezone.utc),
    )
    session.add(row)
    return row


async def _questions(session: AsyncSession, link_id: uuid.UUID) -> list[CandidateQuestion]:
    return list((
        await session.execute(
            select(CandidateQuestion)
            .where(CandidateQuestion.job_candidate_link_id == link_id)
            .order_by(CandidateQuestion.ordinal)
            .execution_options(populate_existing=True)
        )
    ).scalars())


async def _locked(session: AsyncSession, conversation_id: uuid.UUID) -> AssessmentConversation:
    return (
        await session.execute(
            select(AssessmentConversation)
            .where(AssessmentConversation.id == conversation_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
    ).scalar_one()


async def _earlier(
    session: AsyncSession, conversation: AssessmentConversation, position: int
) -> list[tuple[str, str]]:
    """Each earlier question and what was answered to it, main answer and
    follow-ups together. Read only."""
    rows = (
        await session.execute(
            select(CandidateQuestion.prompt, AssessmentAnswer.answer_json)
            .join(AssessmentAnswer, AssessmentAnswer.question_id == CandidateQuestion.id)
            .where(
                AssessmentAnswer.conversation_id == conversation.id,
                CandidateQuestion.ordinal < position,
            )
            .order_by(CandidateQuestion.ordinal)
        )
    ).all()
    return [
        (prompt, "\n".join(text for key in ("main", "extra") if isinstance(text := (answer or {}).get(key), str)))
        for prompt, answer in rows
    ]

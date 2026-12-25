"""Writing one candidate's interview questions (design section 3, W-106).

    prepare (at invite)    plan in code -> prepared positions -> 2 reserves
    write_live (one ahead) the next live position, from earlier answers;
                           one retry, then a reserve and a recorded degradation

The plan is stored on the conversation (`composition_json`, format
`ai_interview_v1`) and is the one record of how many questions there are, of
what kind, about which skill, and which are written when. A main question is a
`candidate_questions` row whose `ordinal` is its position; a reserve waits at
ordinal 1001 or 1002 until it takes a position. No question is ever filled
from a template: a position nobody could write stays empty, and the engine
waits on it with the clock paused (`generation` pause).
"""
from __future__ import annotations

import dataclasses
import logging
import time
import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.assessment import AssessmentAnswer, AssessmentConversation, CandidateQuestion
from app.models.assessment_paper import AssessmentCase
from app.models.candidate import JobCandidateLink
from app.models.dual_mode import FORMAT_AI_INTERVIEW, MODE_CONVERSATIONAL
from app.core.config import get_settings
from app.models.job import Job
from app.prompts import registry
from app.services import agent_loop, cost_telemetry, evaluation_cycles
from app.services.assessment_conversation import inputs as interview_inputs
from app.services.assessment_conversation import writer
from app.services.assessment_conversation.slots import (
    LIVE, PREPARED, RESERVE_ORDINALS, Slot, plan_for, reserves_for, retarget, total_for,
)
from app.services.projects import gate as project_gate

logger = logging.getLogger(__name__)

FORMAT = FORMAT_AI_INTERVIEW
QUESTION_TYPE = "interview"
WRITTEN_PREPARED, WRITTEN_LIVE, WRITTEN_RESERVE = "prepared", "live", "reserve"
#: `degradations[].used` of a live question written without the earlier answers.
WITHOUT_ANSWERS = "without_earlier_answers"

#: Attempts for a question written before the interview: nobody is waiting yet.
PREPARE_ATTEMPTS = 3
#: A question is not started with less of the run left than this, and time is
#: kept back from the platform's own limit to record a failure.
MIN_WRITE_SECONDS, RESERVED_SECONDS = 60.0, 45.0
#: A live question is written with the candidate's clock paused: one retry,
#: inside a waiting-person worker (120 s, with the wait before a retry).
LIVE_ATTEMPTS, LIVE_DEADLINE = 2, 75.0


class GenerationExhausted(RuntimeError):
    """A live position could not be written and no reserve is left."""


class QuestionsIncomplete(RuntimeError):
    """Preparation ended with a prepared position or a reserve unwritten."""


# ── What the engine reads ────────────────────────────────────────────────────


def _record(conversation: AssessmentConversation) -> dict[str, Any] | None:
    record = conversation.composition_json
    return record if isinstance(record, dict) and record.get("format") == FORMAT else None


def _slots(conversation: AssessmentConversation) -> list[Slot]:
    record = _record(conversation)
    return [Slot.from_json(row) for row in record["slots"]] if record else []


def needs_live_write(conversation: AssessmentConversation, position: int) -> bool:
    """Whether this position is written during the interview (not prepared)."""
    return any(s.position == position and s.phase == LIVE for s in _slots(conversation))


def next_live_position(conversation: AssessmentConversation, shown_position: int) -> int | None:
    """The first live position after the one being shown, which is written now."""
    return min((s.position for s in _slots(conversation) if s.phase == LIVE and s.position > shown_position),
               default=None)


async def question_at(
    session: AsyncSession, conversation: AssessmentConversation, position: int
) -> CandidateQuestion | None:
    """The question at this position, or None while it is not written."""
    return (
        await session.execute(
            select(CandidateQuestion).where(
                CandidateQuestion.job_candidate_link_id == conversation.job_candidate_link_id,
                CandidateQuestion.ordinal == position,
            )
        )
    ).scalar_one_or_none()


# ── Preparation ──────────────────────────────────────────────────────────────


async def prepare(session: AsyncSession, conversation: AssessmentConversation) -> None:
    """Plan the interview and write its prepared positions and two reserves.
    Idempotent, and continues an earlier run: what is written is kept.

    Runs inside `commit_before_model_calls`, under the caller's lease. Never
    touches an interview that has started. Raises `ContractNotReady` without
    saved skills, `NotMatched` before a matching run has taken the application
    in, and `QuestionsIncomplete` when a prepared position could not be written.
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
    skills = [s for s in inputs.contract.skills if s.bucket != "behavioural"]
    record = _record(conversation)
    if record is not None and (
        record.get("contract_digest") != inputs.contract.digest
        or await project_gate.parsed_after(
            session, link.candidate_id, datetime.fromisoformat(record["projects_read_at"])
        )
    ):
        record = None
    projects_read_at = datetime.now(timezone.utc)
    personal = await interview_inputs.read_personal(session, job, link, skills)
    if record is None:
        claimed = personal.claimed(inputs.contract.skills)
        plan = plan_for(inputs, inputs.level, claimed=claimed)
        record = {
            "format": FORMAT, "total": total_for(inputs.level), "level": inputs.level,
            "contract_digest": inputs.contract.digest,
            "cycle_id": str(inputs.cycle_id),
            "projects_read_at": projects_read_at.isoformat(),
            "prompt_version": registry.version(writer.PROMPT),
            "slots": [s.as_json() for s in plan],
            "reserves": [s.as_json() for s in reserves_for(inputs, inputs.level, claimed=claimed)],
            "reserves_used": 0,
            "degradations": [
                *(["job_level_missing"] if inputs.level_inferred else []), *personal.degraded,
            ],
        }
        await discard_questions(session, link.id)
        conversation.mode = MODE_CONVERSATIONAL
        conversation.questions_contract_digest = inputs.contract.digest
        conversation.questions_contract_version = inputs.contract.version
        conversation.composition_json = record
        await session.flush()
    elif new := [d for d in personal.degraded if d not in record["degradations"]]:
        # A later run read the candidate again: what it dropped is recorded too.
        conversation.composition_json = record = {**record, "degradations": [*record["degradations"], *new]}
    conversation.questions_failed_at = None
    written = {row.ordinal: row for row in await _questions(session, link.id)}
    elsewhere = await interview_inputs.seen_by(session, job, link)
    asked = [_asked(row) for row in written.values()]
    wanted = [s for s in _slots(conversation) if s.phase == PREPARED]
    wanted += [Slot.from_json(row) for row in record["reserves"]]
    missing: list[str] = []
    ends = time.monotonic() + _seconds_allowed()
    # The spend is the application's, written before either commit below.
    async with cost_telemetry.record_for(session, tenant_id=job.tenant_id, job_id=job.id, link_id=link.id):
        for slot in wanted:
            if slot.position in written:
                continue
            left = ends - time.monotonic()
            if left < MIN_WRITE_SECONDS:
                missing.append(f"{slot.position} {slot.slot}: the run ran out of time")
                continue
            result = await writer.write(
                session, slot, inputs, personal, avoid=[*elsewhere, *(text for text, _, _ in asked)],
                related=writer.nearby(slot, asked, elsewhere), attempts=PREPARE_ATTEMPTS,
                deadline=min(left, agent_loop.BACKGROUND_DEADLINE),
            )
            if result.degraded:
                missing.append(f"{slot.position} {slot.slot}: {'; '.join(result.reasons)[:200]}")
                continue
            kind = WRITTEN_RESERVE if slot.position in RESERVE_ORDINALS else WRITTEN_PREPARED
            _store(session, job, link, slot, result.value, kind)
            asked.append((result.value["question"], slot.competency_id, slot.slot))
            await session.flush()
    if missing:
        # What was written stands for the next run, as each model call's own
        # commit would have kept it.
        await session.commit()
        raise QuestionsIncomplete(f"{len(missing)} positions were not written: {missing}")
    logger.info(
        "interview.prepared link_id=%s level=%s total=%d prepared=%d",
        link.id, record["level"], record["total"], len(wanted),
    )


def _seconds_allowed() -> float:
    allowed = float(get_settings().assessment_paper_deadline_seconds)
    remaining = agent_loop.platform_remaining.get()
    return allowed if remaining is None else min(allowed, remaining() - RESERVED_SECONDS)


# ── Live, one ahead ──────────────────────────────────────────────────────────


async def write_live(
    session: AsyncSession, conversation: AssessmentConversation, position: int
) -> CandidateQuestion:
    """`_write_live` as a candidate's live turn: the daily AI budget never
    refuses it, its rubric and sample answers included (W-34, review M1)."""
    from app.services import ai_caps  # noqa: PLC0415 -- import cycle

    with ai_caps.live_turn():
        return await _write_live(session, conversation, position)


async def _write_live(
    session: AsyncSession, conversation: AssessmentConversation, position: int
) -> CandidateQuestion:
    """Write this live position from the candidate's earlier answers. One retry;
    then, when earlier answers were sent, one more write from the resume and
    the job alone (recorded), so no answer can make the live write fail; then a
    reserve takes the position and the degradation is recorded. Raises
    `GenerationExhausted` when no reserve is left. Idempotent per position.

    Runs inside `commit_before_model_calls`, under the caller's lease."""
    if (row := await question_at(session, conversation, position)) is not None:
        return row
    slot = next((s for s in _slots(conversation) if s.position == position), None)
    if slot is None:
        raise ValueError(f"position {position} is not on the plan of assessment {conversation.id}")
    link = await session.get(JobCandidateLink, conversation.job_candidate_link_id)
    job = await session.get(Job, conversation.job_id)
    inputs = await interview_inputs.read_inputs(session, job, conversation)
    if get_settings().live_angle_from_evidence:
        must = [str(s.id) for s in sorted(inputs.contract.skills, key=lambda s: (s.priority, s.name))
                if s.bucket == "must_have"]
        slot = retarget(_slots(conversation), position, await _evidence(session, conversation, position), must)
    personal = await interview_inputs.read_personal(
        session, job, link, [writer.skill_of(inputs, slot)], answers=await _earlier(session, conversation, position)
    )
    elsewhere = await interview_inputs.seen_by(session, job, link)
    asked = [_asked(row) for row in await _questions(session, link.id)]
    avoid = [*elsewhere, *(text for text, _, _ in asked)]
    related = writer.nearby(slot, asked, elsewhere)
    began = time.monotonic()
    async with cost_telemetry.record_for(session, tenant_id=job.tenant_id, job_id=job.id, link_id=link.id):
        result = await writer.write(
            session, slot, inputs, personal, avoid=avoid, related=related,
            attempts=LIVE_ATTEMPTS, deadline=LIVE_DEADLINE,
        )
        without_answers = None
        if result.degraded and personal.earlier:
            without_answers = {
                "position": position, "used": WITHOUT_ANSWERS, "reason": "; ".join(result.reasons)[:300],
                "at": datetime.now(timezone.utc).isoformat(),
            }
            result = await writer.write(
                session, slot, inputs, dataclasses.replace(personal, earlier=()), avoid=avoid, related=related,
                # Inside the same live deadline: the worker's limit holds both.
                attempts=1, deadline=max(0.0, LIVE_DEADLINE - (time.monotonic() - began)),
            )
    # The model call committed; decide under the conversation's row lock.
    conversation = await _locked(session, conversation.id)
    if (row := await question_at(session, conversation, position)) is not None:
        return row
    record = dict(_record(conversation))
    # A quarantined answer or resume text, and a read that failed, are recorded.
    record["degradations"] = [
        *record.get("degradations", []), *(f"position {position}: {d}" for d in personal.degraded),
        *([without_answers] if without_answers else []),
    ]
    if not result.degraded:
        row = _store(session, job, link, slot, result.value, WRITTEN_LIVE)
        # The plan records what was asked (a retarget moves the skill and angle).
        record["slots"] = [slot.as_json() if planned["position"] == position else planned for planned in record["slots"]]
        record.pop("failing_since", None)
        conversation.composition_json = record
        await session.flush()
        return row
    reserves = [r for r in await _questions(session, link.id) if r.ordinal in RESERVE_ORDINALS]
    if not reserves:
        # The caller rolls back; the spend recorded above is kept.
        await session.commit()
        raise GenerationExhausted(f"position {position} of assessment {conversation.id}: {list(result.reasons)[:3]}")
    reserve = next((r for r in reserves if r.section == slot.slot), reserves[0])
    record["degradations"] = [*record["degradations"], {
        "position": position, "planned_slot": slot.slot, "planned_competency_id": slot.competency_id,
        "used": WRITTEN_RESERVE, "reserve_ordinal": reserve.ordinal, "reserve_slot": reserve.section,
        "reason": "; ".join(result.reasons)[:300], "at": datetime.now(timezone.utc).isoformat(),
    }]
    record["reserves_used"] = int(record.get("reserves_used", 0)) + 1
    record.pop("failing_since", None)
    # The plan records what is asked here: the reserve's own skill and kind,
    # so a later retarget's coverage check never counts the planned skill.
    spare = next((Slot.from_json(r) for r in record.get("reserves", []) if int(r["position"]) == reserve.ordinal), None)
    asked = dataclasses.replace(
        spare or slot, position=position, phase=slot.phase,
        competency_id=str(reserve.competency_id), slot=reserve.section,
    )
    record["slots"] = [asked.as_json() if row["position"] == position else row for row in record["slots"]]
    reserve.ordinal = position
    conversation.composition_json = record
    await session.flush()
    logger.warning("interview.reserve_used conversation_id=%s position=%d", conversation.id, position)
    return reserve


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
    session: AsyncSession, job: Job, link: JobCandidateLink, slot: Slot, written: dict[str, Any], kind: str,
) -> CandidateQuestion:
    row = CandidateQuestion(
        id=uuid.uuid4(), tenant_id=job.tenant_id, job_id=job.id, job_candidate_link_id=link.id,
        competency_id=uuid.UUID(slot.competency_id), ordinal=slot.position, prompt=written["question"],
        rubric_json=written["rubric"], question_type=QUESTION_TYPE, section=slot.slot,
        payload_json={"slot": slot.slot, "written": kind, writer.PIN: written.get(writer.PIN),
                      writer.FORMAT: written.get(writer.FORMAT)},
        generated_at=datetime.now(timezone.utc),
    )
    session.add(row)
    return row


def _asked(row: CandidateQuestion) -> tuple[str, str, str]:
    """(question, competency id, slot kind), as `writer.nearby` reads it."""
    return row.prompt, str(row.competency_id), row.section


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


async def _evidence(
    session: AsyncSession, conversation: AssessmentConversation, position: int
) -> dict[str, int]:
    """Words answered so far per competency id, main answer and extra turn
    together, for the positions before this one. Read only."""
    rows = (
        await session.execute(
            select(CandidateQuestion.competency_id, AssessmentAnswer.answer_json)
            .join(AssessmentAnswer, AssessmentAnswer.question_id == CandidateQuestion.id)
            .where(AssessmentAnswer.conversation_id == conversation.id, CandidateQuestion.ordinal < position)
        )
    ).all()
    words: dict[str, int] = {}
    for competency, answer in rows:
        said = sum(len(str((answer or {}).get(key) or "").split()) for key in ("main", "extra"))
        words[str(competency)] = words.get(str(competency), 0) + said
    return words


async def _earlier(
    session: AsyncSession, conversation: AssessmentConversation, position: int
) -> list[tuple[str, str]]:
    """Each earlier main question and what was answered to it, main answer and
    extra turn together. Read only."""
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

"""Writing one candidate's paper, from the bank and the models to the database.

    plan -> claim from the bank -> write -> rules -> blind check -> refill -> save

Questions are written in parallel batches, and every round only asks again for
what is still missing: first a rewrite told what was wrong, then a different
question altogether. What is confirmed after each round is kept on the
conversation, so a run that dies or runs out of time is continued by the next
one, and nothing confirmed is paid for twice.

A paper is saved whole or not at all. When the rounds run out the task fails,
the candidate sees "could not prepare" with Try again, and the record says
which questions were missing and why. No question is ever filled from a
template, and a question whose key was not confirmed is never used.
"""
from __future__ import annotations

import asyncio
import logging
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Awaitable, Callable, Mapping, Sequence

from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import llm_providers
from app.core.config import get_settings
from app.models.assessment import AssessmentConversation, CandidateQuestion
from app.models.assessment_paper import AssessmentCase
from app.models.candidate import JobCandidateLink
from app.models.dual_mode import MODE_PAPER
from app.models.job import Job
from app.prompts import registry
from app.services import agent_loop, evaluation_cycles, locks
from app.services.assessment_contract import ContractSkill
from app.services.assessment_paper import bank, inputs as paper_inputs, verify, writing
from app.services.assessment_paper import blueprint as bp
from app.services.assessment_paper.inputs import PaperInputs, PersonalContext
from app.services.assessment_paper.verify import Unit
from app.services.assessment_paper.writing import Revision
from app.services.projects import gate as project_gate

logger = logging.getLogger(__name__)

RECORD_VERSION = 3

#: A question is written, rewritten once with its faults named, then replaced
#: by a different one until it is confirmed. Five rounds left a junior paper
#: two questions short in one live run of three, with most of its time unused;
#: the deadline, not the count, is meant to be the limit.
MAX_ROUNDS = 8
#: Conceptual questions per call, and single situations per call.
CONCEPTUAL_BATCH = 5
SINGLE_CASE_BATCH = 3
#: A round that cannot finish is not started.
MIN_ROUND_SECONDS = 60.0
#: Time kept back from the platform's own limit to record a failure.
RESERVED_SECONDS = 45.0
#: How many earlier questions a writer is told to avoid, and how much of each.
AVOID_MAX, AVOID_CHARS = 40, 200


class PaperIncomplete(RuntimeError):
    """The rounds ran out before every question was confirmed."""


@dataclass(frozen=True)
class QuestionSet:
    rows: tuple[CandidateQuestion, ...]
    #: False when the candidate already had questions that must be kept.
    created: bool


@dataclass
class Draft:
    """The paper as it fills up."""

    units: tuple[Unit, ...]
    filled: dict[str, dict[str, Any]] = field(default_factory=dict)
    #: unit key: the bank item it was drawn from.
    from_bank: dict[str, uuid.UUID] = field(default_factory=dict)
    revisions: dict[str, Revision] = field(default_factory=dict)
    degraded: list[str] = field(default_factory=list)
    rounds: int = 0
    #: Just before this run read the candidate's projects.
    projects_read_at: datetime | None = None
    #: Questions whose right option is to be the longest. Drawn for this run.
    longest: frozenset[int] = field(init=False)

    def __post_init__(self) -> None:
        self.longest = verify.longest_draw(self.units)

    @property
    def missing(self) -> list[Unit]:
        return [unit for unit in self.units if unit.key not in self.filled]

    def drop(self, key: str, reason: str, *, rewrite: bool) -> None:
        previous = self.filled.pop(key, None)
        if self.from_bank.pop(key, None) is not None:
            previous = None
        self.revisions[key] = Revision(reason, previous if rewrite else None)

    def record(self, plan: Mapping[str, Any]) -> dict[str, Any]:
        return {
            "version": RECORD_VERSION, "state": "incomplete", **plan,
            "filled": self.filled,
            "from_bank": {key: str(item) for key, item in self.from_bank.items()},
            "missing": {unit.key: self.revisions[unit.key].reason if unit.key in self.revisions else "not written yet"
                        for unit in self.missing},
            "degraded": self.degraded, "rounds": self.rounds,
            "projects_read_at": self.projects_read_at.isoformat() if self.projects_read_at else None,
        }


# ── The entry points the task and the candidate's start use ──────────────────


async def generate_candidate_questions(
    session: AsyncSession, job: Job, link: JobCandidateLink
) -> QuestionSet:
    """This candidate's paper, written against the job's contract. Idempotent.

    Questions already being answered are never touched, and a paper already
    written against the current contract is kept. Anything else not yet
    started, an older format included, is replaced by a paper.

    Runs inside `commit_before_model_calls`, under the caller's lease. Raises
    `LookupError` without an invitation, `ContractNotReady` without saved
    skills, `NotMatched` before a matching run has taken the application in, and `PaperIncomplete` when it could not be finished.
    """
    conversation = await _conversation(session, link.id)
    existing = await _questions(session, link.id)
    inputs = await paper_inputs.read_inputs(session, job, conversation)
    if conversation.started_at is not None:
        return QuestionSet(tuple(existing), created=False)
    if inputs.cycle_id is None:
        raise evaluation_cycles.NotMatched()
    if (
        existing
        and conversation.mode == MODE_PAPER
        and conversation.questions_contract_digest == inputs.contract.digest
    ):
        return QuestionSet(tuple(existing), created=False)

    blueprint = bp.blueprint_for(inputs.level, is_it=inputs.is_it)
    slots = bp.plan(blueprint, inputs.contract.skills)
    projects_read_at = datetime.now(timezone.utc)
    personal = await paper_inputs.read_personal(session, job, link, slots)
    seen, _ = await paper_inputs.seen_by(session, job, link)
    plan = {
        "contract_digest": inputs.contract.digest, "level": inputs.level,
        "cycle_id": str(inputs.cycle_id) if inputs.cycle_id else None,
        "blueprint": {"conceptual": blueprint.conceptual, "case_study": blueprint.case_study,
                      "coding": blueprint.coding},
    }
    draft = _resume(verify.units_of(slots), conversation.composition_json, plan)
    if draft.filled and await project_gate.parsed_after(
        session, link.candidate_id, datetime.fromisoformat(conversation.composition_json["projects_read_at"])
    ):
        # Kept from a run that did not know a project read since.
        for unit in draft.units:
            if unit.personal:
                draft.filled.pop(unit.key, None)
    draft.projects_read_at = projects_read_at
    if inputs.level_inferred:
        draft.degraded.append("job_level_missing")
    draft.degraded += personal.degraded
    await _claim(session, job, link, draft, inputs, personal, plan)

    async def _keep() -> None:
        await _save_progress(session, link.id, draft.record(plan))

    await fill(session, draft, inputs, personal, seen, after_round=_keep)
    if draft.missing:
        raise PaperIncomplete(
            f"{len(draft.missing)} parts of the paper were not confirmed after {draft.rounds} rounds"
        )
    paper = writing.sealed(draft.units, draft.filled)
    results = verify.checks(
        blueprint, slots, paper, project_names=personal.project_names, seen=seen
    )
    if not all(results.values()):
        # The parts are sound and the whole is not. Try again starts clean.
        await _save_progress(session, link.id, None)
        raise PaperIncomplete(
            "the finished paper failed: " + ", ".join(name for name, passed in results.items() if not passed)
        )
    return await _save(session, job, link, draft, paper, inputs, blueprint, results)


async def fill(
    session: AsyncSession | None, draft: Draft, inputs: PaperInputs, personal: PersonalContext,
    seen: list[str], *, after_round: Callable[[], Awaitable[None]],
) -> None:
    """Write and check in rounds until nothing is missing or the run is out of
    rounds or time. `after_round` keeps what each round confirmed."""
    deadline = time.monotonic() + _seconds_allowed()
    while draft.missing and draft.rounds < MAX_ROUNDS and deadline - time.monotonic() > MIN_ROUND_SECONDS:
        await _round(session, draft, inputs, personal, seen, seconds=deadline - time.monotonic())
        await after_round()


async def record_failure(session: AsyncSession, link_id: uuid.UUID, *, at: datetime) -> None:
    """Stamp a failed run on the invitation, so the candidate's status turns
    terminal. Nothing once the assessment has started or a paper stands."""
    paper_stands = (
        select(CandidateQuestion.id)
        .where(CandidateQuestion.job_candidate_link_id == link_id)
        .exists()
    )
    await session.execute(
        update(AssessmentConversation)
        .where(
            AssessmentConversation.job_candidate_link_id == link_id,
            AssessmentConversation.started_at.is_(None),
            ~((AssessmentConversation.mode == MODE_PAPER) & paper_stands),
        )
        .values(questions_failed_at=at)
        .execution_options(synchronize_session=False)
    )
    logger.error("assessment_paper.failed link_id=%s", link_id)


async def discard_questions(session: AsyncSession, link_id: uuid.UUID) -> None:
    """Remove an application's questions AND the situations they were about, in
    the caller's transaction. A situation can be drawn from a resume, so no
    path may delete the questions and leave it behind."""
    await session.execute(delete(CandidateQuestion).where(CandidateQuestion.job_candidate_link_id == link_id))
    await session.execute(delete(AssessmentCase).where(AssessmentCase.job_candidate_link_id == link_id))


# ── Reading what is there ────────────────────────────────────────────────────


async def _conversation(
    session: AsyncSession, link_id: uuid.UUID, *, lock: bool = False
) -> AssessmentConversation:
    """The invitation. An application nobody invited is never given questions."""
    query = select(AssessmentConversation).where(AssessmentConversation.job_candidate_link_id == link_id)
    if lock:
        query = query.with_for_update().execution_options(populate_existing=True)
    conversation = (await session.execute(query)).scalar_one_or_none()
    if conversation is None:
        raise LookupError(f"application {link_id} has no assessment invitation, so it has no questions to write")
    return conversation


async def _questions(session: AsyncSession, link_id: uuid.UUID) -> list[CandidateQuestion]:
    return list((
        await session.execute(
            select(CandidateQuestion)
            .where(CandidateQuestion.job_candidate_link_id == link_id)
            .order_by(CandidateQuestion.ordinal)
        )
    ).scalars())


def _resume(units: tuple[Unit, ...], record: Mapping[str, Any] | None, plan: Mapping[str, Any]) -> Draft:
    """Continue an earlier run that was planned from the same inputs."""
    draft = Draft(units=units)
    if (
        record is None or record.get("state") != "incomplete" or record.get("version") != RECORD_VERSION
        or any(record.get(key) != value for key, value in plan.items())
    ):
        return draft
    keys = {unit.key for unit in units}
    draft.filled = {key: content for key, content in record["filled"].items() if key in keys}
    draft.from_bank = {key: uuid.UUID(item) for key, item in record["from_bank"].items() if key in draft.filled}
    logger.info("assessment_paper.resumed confirmed=%d missing=%d", len(draft.filled), len(draft.missing))
    return draft


def _seconds_allowed() -> float:
    allowed = float(get_settings().assessment_paper_deadline_seconds)
    remaining = agent_loop.platform_remaining.get()
    return allowed if remaining is None else min(allowed, remaining() - RESERVED_SECONDS)


# ── The bank ─────────────────────────────────────────────────────────────────


async def _claim(
    session: AsyncSession, job: Job, link: JobCandidateLink, draft: Draft, inputs: PaperInputs,
    personal: PersonalContext, plan: Mapping[str, Any],
) -> None:
    """Take what the bank has, and record it in the same transaction, so a use
    that was counted is a question this candidate keeps."""
    wanted = [unit for unit in draft.missing if unit.slots[0].try_bank]
    if not wanted:
        return
    # One claim at a time for a person: two of their applications prepared
    # together must not take the same item.
    await locks.advisory_xact_lock(session, locks.QUESTION_BANK, link.candidate_id)
    seen, seen_items = await paper_inputs.seen_by(session, job, link)
    held = await _held_elsewhere(session, link)
    claimed = await bank.claim(
        session, wanted, inputs, tenant_id=job.tenant_id,
        seen_items=seen_items | held | set(draft.from_bank.values()),
        seen_texts=[*seen, *(verify.visible_text(q) for c in draft.filled.values() for q in c["questions"])],
        project_names=personal.project_names,
    )
    for key, (item, content) in claimed.items():
        draft.filled[key] = content
        draft.from_bank[key] = item
    await _save_progress(session, link.id, draft.record(plan))


async def _held_elsewhere(session: AsyncSession, link: JobCandidateLink) -> set[uuid.UUID]:
    """Bank items on this person's papers that are still being written."""
    records = (
        await session.execute(
            select(AssessmentConversation.composition_json)
            .join(JobCandidateLink, JobCandidateLink.id == AssessmentConversation.job_candidate_link_id)
            .where(
                JobCandidateLink.candidate_id == link.candidate_id,
                JobCandidateLink.id != link.id,
                AssessmentConversation.composition_json["state"].astext == "incomplete",
            )
        )
    ).scalars()
    return {uuid.UUID(item) for record in records for item in record.get("from_bank", {}).values()}


# ── One round ────────────────────────────────────────────────────────────────


def _batches(units: Sequence[Unit]) -> list[list[Unit]]:
    """What goes in one call. A linked situation and a coding question get a
    call each; personal and bankable units never share one."""
    batches: list[list[Unit]] = []
    grouped: dict[tuple[str, bool], list[Unit]] = {}
    for unit in units:
        if unit.section == bp.SECTION_CODING or len(unit.slots) > 1:
            batches.append([unit])
        else:
            grouped.setdefault((unit.section, unit.personal), []).append(unit)
    for (section, _), members in grouped.items():
        size = CONCEPTUAL_BATCH if section == bp.SECTION_CONCEPTUAL else SINGLE_CASE_BATCH
        batches += [members[i:i + size] for i in range(0, len(members), size)]
    return batches


async def _round(
    session: AsyncSession | None, draft: Draft, inputs: PaperInputs, personal: PersonalContext,
    seen: list[str], *, seconds: float,
) -> None:
    draft.rounds += 1
    # A candidate's earlier questions can be personal, and so can the ones on
    # this paper, so only a personal writer is told about them.
    shared, all_texts = [], list(seen)
    for unit in draft.units:
        for question in draft.filled.get(unit.key, {"questions": []})["questions"]:
            text = verify.visible_text(question)[:AVOID_CHARS]
            all_texts.append(text)
            if not unit.personal:
                shared.append(text)
    outcomes = await asyncio.gather(*(
        _write_and_check(
            session, batch, draft, inputs, personal,
            avoid=[text[:AVOID_CHARS] for text in (all_texts if batch[0].personal else shared)[-AVOID_MAX:]],
            seconds=seconds / 2,
        )
        for batch in _batches(draft.missing)
    ))
    # A named fault gets one rewrite; after that the slot asks for something new.
    rewrite = draft.rounds == 1
    written: list[str] = []
    for accepted, refused in outcomes:
        draft.filled.update(accepted)
        written += accepted
        for key, (reason, content) in refused.items():
            draft.revisions[key] = Revision(reason, content if rewrite else None)
            draft.degraded.append(f"round {draft.rounds} {key}: {reason}"[:300])
    replaceable = [key for key in draft.filled if key not in draft.from_bank]
    while bad := verify.paper_defects(draft.filled, replaceable=replaceable, seen=seen):
        for key, reason in bad.items():
            draft.drop(key, reason, rewrite="repeat" not in reason and "already met" not in reason)
            draft.degraded.append(f"round {draft.rounds} {key}: {reason}"[:300])
    while (key := verify.too_often_longest(draft.units, draft.filled)) is not None:
        draft.drop(key, "the right option is the longest too often on this paper", rewrite=False)
        draft.degraded.append(f"round {draft.rounds} {key}: right option longest too often")
    logger.info(
        "assessment_paper.round n=%d accepted=%d confirmed=%d missing=%d",
        draft.rounds, len(written), len(draft.filled), len(draft.missing),
    )


async def _write_and_check(
    session: AsyncSession | None, batch: list[Unit], draft: Draft, inputs: PaperInputs,
    personal: PersonalContext, *, avoid: Sequence[str], seconds: float,
) -> tuple[dict[str, dict[str, Any]], dict[str, tuple[str, dict[str, Any] | None]]]:
    """(confirmed, {unit key: (why not, what was written)}) for one batch."""
    try:
        written = await writing.write(
            session, batch, inputs, personal if batch[0].personal else None,
            revisions={k: r for k, r in draft.revisions.items() if k in {u.key for u in batch}},
            avoid=avoid, longest=draft.longest, seconds=seconds,
        )
    except writing.CallFailed as exc:
        return {}, {unit.key: (f"no question came back ({exc})", None) for unit in batch}
    refused: dict[str, tuple[str, dict[str, Any] | None]] = {}
    sound: list[Unit] = []
    for unit in batch:
        content = written.get(unit.key)
        if content is None:
            refused[unit.key] = ("return it complete, in exactly the shape asked for", None)
        elif defects := (
            verify.unit_defects(unit, content, personal.project_names)
            + verify.longest_defects(unit, content, draft.longest)
        ):
            refused[unit.key] = ("; ".join(defects[:6]), content)
        else:
            sound.append(unit)
    if not sound:
        return {}, refused
    try:
        readings = await writing.check(session, sound, written, seconds=seconds)
    except writing.CallFailed as exc:
        # Unconfirmed is not wrong, but it is not usable either.
        return {}, refused | {u.key: (f"its answer was not confirmed ({exc})", written[u.key]) for u in sound}
    accepted: dict[str, dict[str, Any]] = {}
    for unit in sound:
        doubts = [
            f"question {slot.part}: {doubt}" if len(unit.slots) > 1 else doubt
            for slot, question in zip(unit.slots, written[unit.key]["questions"])
            if (doubt := verify.disagreement(slot, question, readings.get(slot.number), level=inputs.level))
        ]
        if doubts:
            refused[unit.key] = ("; ".join(doubts), written[unit.key])
        else:
            accepted[unit.key] = written[unit.key]
    return accepted, refused


# ── Saving ───────────────────────────────────────────────────────────────────


async def _save_progress(
    session: AsyncSession, link_id: uuid.UUID, record: Mapping[str, Any] | None
) -> None:
    """Keep what is confirmed, in its own short transaction. Never on an
    assessment that has started, whose record describes what is being asked."""
    await session.execute(
        update(AssessmentConversation)
        .where(
            AssessmentConversation.job_candidate_link_id == link_id,
            AssessmentConversation.started_at.is_(None),
        )
        .values(composition_json=dict(record) if record is not None else None)
        .execution_options(synchronize_session=False)
    )
    await session.commit()


async def _save(
    session: AsyncSession, job: Job, link: JobCandidateLink, draft: Draft,
    paper: Mapping[str, Mapping[str, Any]], inputs: PaperInputs, blueprint: bp.Blueprint, results: Mapping[str, bool],
) -> QuestionSet:
    """The whole paper in one short transaction, under the conversation's lock.

    A candidate who started an earlier format while this was being written
    keeps those questions, and the paper is thrown away.
    """
    conversation = await _conversation(session, link.id, lock=True)
    if conversation.started_at is not None:
        logger.warning("assessment_paper.discarded_started link_id=%s", link.id)
        return QuestionSet(tuple(await _questions(session, link.id)), created=False)
    versions = {section: registry.version(name) for section, name in writing.WRITERS.items()}
    shared = {
        unit.key: (unit, draft.filled[unit.key]) for unit in draft.units
        if unit.key not in draft.from_bank and not unit.personal and unit.section != bp.SECTION_CODING
    }
    items = draft.from_bank | await bank.add(
        session, shared, inputs, tenant_id=job.tenant_id, prompt_versions=versions,
        model_id=llm_providers.model_for(writing.WRITE_TASK),
    )
    await discard_questions(session, link.id)
    now = datetime.now(timezone.utc)
    rows: list[CandidateQuestion] = []
    plan: list[dict[str, Any]] = []
    for unit in draft.units:
        content = paper[unit.key]
        case = None
        if unit.section == bp.SECTION_CASE:
            case = AssessmentCase(
                id=uuid.uuid4(), tenant_id=job.tenant_id, job_candidate_link_id=link.id,
                ordinal=unit.slots[0].case, title=content["title"], situation=content["situation"],
            )
            session.add(case)
            await session.flush()
        # A bank situation can carry the same skills in another order, and one
        # name can be saved in two buckets: each slot's skill is used once.
        skills: dict[str, list[ContractSkill]] = {}
        for slot in unit.slots:
            skills.setdefault(bp.skill_key(slot.skill.name), []).append(slot.skill)
        source = "bank" if unit.key in draft.from_bank else "personal" if unit.personal else "new"
        for slot, question in zip(unit.slots, content["questions"]):
            skill = skills[question["skill_key"]].pop(0)
            rows.append(CandidateQuestion(
                id=question["id"], tenant_id=job.tenant_id, job_id=job.id, job_candidate_link_id=link.id,
                competency_id=skill.id, ordinal=slot.number, prompt=question["prompt"],
                question_type=slot.question_type, payload_json=question["payload"],
                section=slot.section, case_id=case.id if case else None, case_part=slot.part,
                bank_item_id=items.get(unit.key), weight=slot.weight, generated_at=now,
            ))
            plan.append({"number": slot.number, "section": slot.section, "skill": skill.name,
                         "type": slot.question_type, "source": source})
    session.add_all(rows)
    conversation.mode = MODE_PAPER
    conversation.questions_contract_digest = inputs.contract.digest
    conversation.questions_contract_version = inputs.contract.version
    conversation.questions_failed_at = None
    conversation.composition_json = {
        "version": RECORD_VERSION, "state": "complete", "level": inputs.level,
        "contract_digest": inputs.contract.digest,
        "cycle_id": str(inputs.cycle_id) if inputs.cycle_id else None,
        "blueprint": {"conceptual": blueprint.conceptual, "case_study": blueprint.case_study, "coding": blueprint.coding},
        "plan": plan, "checks": dict(results), "rounds": draft.rounds, "degraded": draft.degraded,
        "prompt_versions": versions, "projects_read_at": draft.projects_read_at.isoformat(),
    }
    await session.flush()
    logger.info(
        "assessment_paper.written link_id=%s level=%s rounds=%d from_bank=%d new_bank_items=%d degraded=%d",
        link.id, inputs.level, draft.rounds, len(draft.from_bank), len(shared), len(draft.degraded),
    )
    return QuestionSet(tuple(rows), created=True)

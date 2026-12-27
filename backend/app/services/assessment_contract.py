"""The ONE read API for a job's assessment contract: its skills, frozen.

WHAT A CONTRACT IS
------------------
Everything every candidate on a job is assessed against, in one frozen value:
the skills in three buckets (Must-have, Nice-to-have, Behavioural), each with
a hidden priority and a hidden "what good evidence looks like" line, the hidden
role summary Sutra wrote at Save, and the grade that decides the question
budget. The recruitment team sees skill NAMES only; everything else here is
internal and crosses no API boundary.

LIVE UNTIL PUBLICATION, SNAPSHOT FOREVER AFTER (BUILD DOCUMENT SECTION 9)
-------------------------------------------------------------------------
A job locks when it is published (owner, 2026-12-27; it replaced the lock at
the first genuine application, `docs/history/job-lock-at-first-application.md`).
Before publication the contract is read from the live rows
(`job_competencies`, `jobs.assessment_context_json`, `jobs.assessment_grade`)
and reports `version=0, locked=False`. `POST /jobs/{id}/publish` calls
`freeze_at_publish` in the SAME transaction as the publication, which writes
an immutable `job_skill_snapshots` row (`source='publish'`). Every candidate
then answers for exactly the same job. An application, an upload, a databank
link and an invitation freeze nothing.

The start keeps `lock_contract` as an idempotent BACKSTOP: it binds the
conversation to the snapshot that already exists, and writes one
(`source='lock'`) only for a job published before the lock moved to
publication that no candidate had started yet. From the first snapshot on,
`load_contract` answers from the latest snapshot, and
`load_contract_for_conversation` answers from the snapshot THAT conversation
is bound to, so no later version can move a candidate who has already started.

"Frozen" (the code says "locked") is the EXISTENCE of a snapshot row, never a
timestamp (rule 8). The database refuses to rewrite one (migrations 0118 and
0131).

THE DIGEST COVERS CONTENT ONLY
------------------------------
`compute_digest` hashes the skills, the role summary and the grade, and never
the version or the lock state. So the live digest at the instant of the freeze
equals the snapshot's digest, and Vaada (the conversation) and Miti (the
grade) can prove they read the same contract by logging the same digest:
`log_digest` is the one format, and a test compares the two.

Migration `0118_skills_contract` carries its own copy of the canonical
form, deliberately (a migration must not change behaviour when this module
does); `tests/test_assessment_contract.py` pins the two as identical.

THE LEADERSHIP CONTEXT IS PART OF THE CONTRACT WHEN ONE EXISTS (2026-09-29)
---------------------------------------------------------------------------
Save Skills freezes the leadership context it was made with as a
`job_leadership_contexts` row and names it in `jobs.assessment_context_json`
(`leadership_context_id`); the snapshot copies the id. The contract then
carries `leadership` (`services/leadership/context.FrozenLeadership`), and the
digest covers that row's own content digest, ONLY when one exists. A contract
with no leadership context hashes to exactly what it hashed to before, so every
snapshot written before 0135 still verifies and the frozen 0118 formula is
unchanged. Yukti, Vaada, the V-HINT Analysis and Miti's rubrics read the leadership
context from HERE, never live: a leadership edit after the freeze cannot move
how an applied candidate is assessed (spec 21, rule 37.9).

SNAPSHOTS AND EVALUATION CYCLES (2026-12-23, migration 0166)
------------------------------------------------------------
A cycle (`services/evaluation_cycles`) is what one AI Matching run froze: the
company, the job settings AND the contract. It never copies the contract; it
names a snapshot here. `snapshot_for_cycle` reuses the latest snapshot when it
says what the job says now, and otherwise writes one with `source='cycle'`:
the frozen skills with the leadership input submitted since publication.

A `cycle` snapshot does NOT freeze the job: `frozen_since` ignores it. Matching
runs only on a published job, which publication already froze. An application
bound to a cycle is questioned and graded against THAT cycle's snapshot
(`load_contract_for_link`, `lock_contract`), whatever the job's latest is.
"""
from __future__ import annotations

import hashlib
import json
import logging
import uuid
from dataclasses import dataclass, replace
from datetime import datetime, timezone
from typing import Any, Iterable, Mapping, Sequence

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.assessment import AssessmentConversation, JobCompetency
from app.models.job import Job
from app.models.candidate import JobCandidateLink
from app.models.evaluation_cycle import JobEvaluationCycle
from app.models.job_skill_snapshot import (
    SNAPSHOT_SOURCE_CYCLE,
    SNAPSHOT_SOURCE_LOCK,
    SNAPSHOT_SOURCE_PUBLISH,
    JobSkillSnapshot,
)
from app.services import audit, locks
from app.services.leadership import context as leadership_context
from app.services.leadership.context import FrozenLeadership

logger = logging.getLogger(__name__)

#: The three buckets, in report order. Equal to `ppi.CATEGORIES` (asserted by
#: the test) and spelled out here so this module does not import `ppi`, which
#: sits on the generation side of the service graph.
BUCKET_MUST_HAVE = "must_have"
BUCKET_NICE_TO_HAVE = "nice_to_have"
BUCKET_BEHAVIOURAL = "behavioural"
BUCKETS: tuple[str, ...] = (BUCKET_MUST_HAVE, BUCKET_NICE_TO_HAVE, BUCKET_BEHAVIOURAL)

#: The two readers that must agree on the contract of one conversation, and
#: the `stage=` value each logs through `log_digest`.
STAGE_VAADA = "vaada"
STAGE_MITI = "miti"
DIGEST_STAGES: tuple[str, ...] = (STAGE_VAADA, STAGE_MITI)

#: `audit_log.action` for the freeze. Publication takes it as the publishing
#: person; the start backstop takes it as the candidate, with no human
#: principal: the row names the job and the conversation.
AUDIT_SKILLS_LOCKED = "job_skills_locked"
_AUDIT_ACTOR_ROLE = "candidate"

#: Server-authored sentences. A route renders them verbatim.
CONTRACT_NOT_READY = (
    "The skills for this job have not been saved yet, so the assessment "
    "cannot start. The hiring team needs to save the skills first."
)
#: The ONE refusal every frozen field answers with: the JD document, the
#: title, the experience band, the grade and every skills write. `{date}` is
#: the day of the FIRST snapshot, which publication writes.
FROZEN_DETAIL = (
    "This job was published and locked on {date}, so no further changes "
    "are allowed."
)


def frozen_detail(frozen_at: datetime) -> str:
    """The frozen sentence for a job first frozen at `frozen_at`.

    A DATE (`28 Sep 2026`), never a count of days: a date is a fact about the
    record, and the no-numbers rule is about assessment signals, not the
    calendar (the closed-applications sentence prints a date the same way).
    """
    return FROZEN_DETAIL.format(date=f"{frozen_at:%d %b %Y}")


class ContractNotReady(RuntimeError):
    """The skills are not saved, so there is nothing to lock or assess."""

    def __init__(self, message: str = CONTRACT_NOT_READY) -> None:
        super().__init__(message)


class SkillsLocked(RuntimeError):
    """A write was attempted on a job whose JD and skills are frozen.

    Carries the moment of the FIRST snapshot, so every refusal says since
    when. There is deliberately no default: a refusal that cannot name the
    date was raised by code that never read the snapshot it claims exists.
    """

    def __init__(self, frozen_at: datetime) -> None:
        self.frozen_at = frozen_at
        self.detail = frozen_detail(frozen_at)
        super().__init__(self.detail)


class ContractNotBound(RuntimeError):
    """A STARTED conversation carries no snapshot binding.

    Every start binds one (`lock_contract`) and migration 0118 bound every
    session that had started before contracts existed, so this is a defect,
    never a state to read around: answering it from the live rows would grade
    a candidate against skills that may have changed since they were asked.
    """


class ContractIntegrityError(RuntimeError):
    """A stored snapshot, or a conversation's stored digest, no longer matches
    the content it names. Raised rather than read past, because a contract
    whose digest does not describe it cannot prove what anybody was assessed
    against."""


@dataclass(frozen=True)
class ContractSkill:
    id: uuid.UUID            # job_competencies.id
    name: str
    bucket: str              # "must_have" | "nice_to_have" | "behavioural"
    priority: int            # 1 = highest, within the bucket
    evidence_line: str       # what good evidence looks like (hidden)


@dataclass(frozen=True)
class AssessmentContract:
    job_id: uuid.UUID
    version: int             # snapshot version; 0 = live, unlocked rows
    locked: bool
    skills: tuple[ContractSkill, ...]
    role_summary: str
    digest: str              # sha256 over the canonical CONTENT (see module doc)
    grade: str               # jobs.assessment_grade, locked with the skills
    locked_at: datetime | None
    #: The leadership context the skills were saved with, or None when no
    #: leadership input applied. Covered by the digest only when present.
    leadership: FrozenLeadership | None = None


# ── The canonical form and the digest ───────────────────────────────────────


def _sort_key(skill: ContractSkill) -> tuple[int, int, str, str]:
    return (BUCKETS.index(skill.bucket), skill.priority, skill.name, str(skill.id))


def canonical_payload(
    skills: Iterable[ContractSkill],
    role_summary: str,
    grade: str,
    leadership_digest: str | None = None,
) -> dict[str, Any]:
    """The exact content the digest covers, in canonical order.

    Bucket order, then priority, then name, then id: total, so two readers of
    the same rows can never serialise them differently. `leadership` is a KEY
    only when a leadership context exists, so a contract without one hashes to
    exactly what it did before Leadership Intelligence (the 0118 formula).
    """
    ordered = sorted(skills, key=_sort_key)
    payload: dict[str, Any] = {
        "grade": grade,
        "role_summary": role_summary,
        "skills": [
            {
                "bucket": skill.bucket,
                "evidence_line": skill.evidence_line,
                "id": str(skill.id),
                "name": skill.name,
                "priority": skill.priority,
            }
            for skill in ordered
        ],
    }
    if leadership_digest is not None:
        payload["leadership"] = {"digest": leadership_digest}
    return payload


def compute_digest(
    skills: Iterable[ContractSkill],
    role_summary: str,
    grade: str,
    leadership_digest: str | None = None,
) -> str:
    """sha256 hex over `canonical_payload`, stable across processes and runs."""
    encoded = json.dumps(
        canonical_payload(skills, role_summary, grade, leadership_digest),
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def log_digest(stage: str, conversation_id: uuid.UUID | str, contract: AssessmentContract) -> None:
    """The one structured line a reader logs: Vaada at the start, Miti at grading.

    ONE FORMAT, so a single query over the logs pairs the two readers of one
    conversation, and a test can prove the two digests are identical:

        assessment_contract.digest stage=<vaada|miti> conversation_id=<id>
            job_id=<id> version=<n> contract_digest=<sha256>

    Identifiers, a version and a hash only: never a skill name, an evidence
    line or the role summary, because an ordinary log is read far more widely
    than the contract it describes. An unknown stage RAISES rather than logging
    a line nobody's query will ever match.
    """
    if stage not in DIGEST_STAGES:
        raise ValueError(
            f"unknown contract digest stage {stage!r}; expected one of {DIGEST_STAGES}"
        )
    logger.info(
        "assessment_contract.digest stage=%s conversation_id=%s job_id=%s "
        "version=%d contract_digest=%s",
        stage, conversation_id, contract.job_id, contract.version, contract.digest,
    )


# ── Reads ────────────────────────────────────────────────────────────────────


async def _job(db: AsyncSession, job_id: uuid.UUID) -> Job:
    job = (await db.execute(select(Job).where(Job.id == job_id))).scalar_one_or_none()
    if job is None:
        raise LookupError(f"job {job_id} not found")
    return job


async def _latest_snapshot(db: AsyncSession, job_id: uuid.UUID) -> JobSkillSnapshot | None:
    return (
        await db.execute(
            select(JobSkillSnapshot)
            .where(JobSkillSnapshot.job_id == job_id)
            .order_by(JobSkillSnapshot.version.desc())
            .limit(1)
        )
    ).scalar_one_or_none()


async def is_locked(db: AsyncSession, job_id: uuid.UUID) -> bool:
    """True once a contract snapshot exists (publication, or for an older job
    its first start). The table, never a stamp: this decides which contract a
    candidate is read against."""
    return await _snapshot_since(db, job_id) is not None


async def _snapshot_since(db: AsyncSession, job_id: uuid.UUID) -> datetime | None:
    """The earliest non-cycle snapshot's `locked_at`. A later version does not
    move the day, and a snapshot a matching run wrote froze nothing."""
    locked_at: datetime | None = (
        await db.execute(
            select(func.min(JobSkillSnapshot.locked_at)).where(
                JobSkillSnapshot.job_id == job_id,
                JobSkillSnapshot.source != SNAPSHOT_SOURCE_CYCLE,
            )
        )
    ).scalar_one()
    return locked_at


async def frozen_since(db: AsyncSession, job_id: uuid.UUID) -> datetime | None:
    """When the job stopped being editable, or None while it is a draft.

    The earlier of its publication and its first snapshot. Publication alone
    locks the edits (belt and braces): a job published before the lock moved
    to publication may carry no snapshot yet (the start backstop, or
    `scripts/backfill_publish_locks`, writes it), and it is locked all the same.
    """
    published: datetime | None = (
        await db.execute(select(Job.ratified_at).where(Job.id == job_id))
    ).scalar_one_or_none()
    moments = [moment for moment in (published, await _snapshot_since(db, job_id)) if moment]
    return min(moments) if moments else None


async def frozen_reason(db: AsyncSession, job_id: uuid.UUID) -> str | None:
    """The frozen sentence for the job, or None when it is not frozen."""
    frozen_at = await frozen_since(db, job_id)
    return None if frozen_at is None else frozen_detail(frozen_at)


async def require_unlocked(db: AsyncSession, job_id: uuid.UUID) -> None:
    """Raise `SkillsLocked` when the job's JD and skills are frozen.

    A writer calls this INSIDE `locks.advisory_xact_lock(SKILLS, job_id)`, so a
    publication (or a start) and an edit cannot interleave.
    """
    frozen_at = await frozen_since(db, job_id)
    if frozen_at is not None:
        raise SkillsLocked(frozen_at)


def _saved(job: Job) -> bool:
    return job.framework_approved_at is not None and job.assessment_context_json is not None


async def skills_saved(db: AsyncSession, job_id: uuid.UUID) -> bool:
    """The Skills step has been saved: the stamp AND the hidden context exist.

    `framework_approved_at` is reused as "skills saved at" (CONTRACT v2); the
    context is required as well, because a saved job whose context was never
    written would hand Vaada and Miti a contract with no role summary written
    by anybody, silently.
    """
    return _saved(await _job(db, job_id))


def _role_summary(job: Job) -> str:
    context = job.assessment_context_json or {}
    return str(context.get("role_summary") or "")


async def _live_skills(db: AsyncSession, job_id: uuid.UUID) -> tuple[ContractSkill, ...]:
    """Active rows, with a per-bucket priority 1..n.

    The priority is the position in (force_rank NULLS LAST, ordinal, name, id)
    rather than the raw `force_rank`, so a bucket whose ranks are unset or
    sparse still reads as a dense 1..n. Migration 0118 rewrote `force_rank` to
    exactly this position for every unlocked job, so for those the two agree.
    """
    rows = (
        await db.execute(
            select(JobCompetency)
            .where(JobCompetency.job_id == job_id, JobCompetency.is_active.is_(True))
            .order_by(
                JobCompetency.category,
                JobCompetency.force_rank.asc().nulls_last(),
                JobCompetency.ordinal,
                JobCompetency.name,
                JobCompetency.id,
            )
        )
    ).scalars().all()
    positions: dict[str, int] = {}
    skills: list[ContractSkill] = []
    for row in rows:
        positions[row.category] = positions.get(row.category, 0) + 1
        skills.append(
            ContractSkill(
                id=row.id,
                name=row.name,
                bucket=row.category,
                priority=positions[row.category],
                evidence_line=row.observable_evidence or "",
            )
        )
    return tuple(sorted(skills, key=_sort_key))


def _skills_from_json(payload: Sequence[Mapping[str, Any]]) -> tuple[ContractSkill, ...]:
    return tuple(
        sorted(
            (
                ContractSkill(
                    id=uuid.UUID(str(item["id"])),
                    name=str(item["name"]),
                    bucket=str(item["bucket"]),
                    priority=int(item["priority"]),
                    evidence_line=str(item["evidence_line"]),
                )
                for item in payload
            ),
            key=_sort_key,
        )
    )


def _skills_to_json(skills: Iterable[ContractSkill]) -> list[dict[str, Any]]:
    return canonical_payload(skills, "", "")["skills"]


def _leadership_digest(leadership: FrozenLeadership | None) -> str | None:
    return leadership.digest if leadership is not None else None


async def _snapshot_leadership(
    db: AsyncSession, snapshot: JobSkillSnapshot
) -> FrozenLeadership | None:
    return await leadership_context.load_frozen(db, snapshot.leadership_context_id)


def _from_snapshot(
    snapshot: JobSkillSnapshot, leadership: FrozenLeadership | None = None
) -> AssessmentContract:
    """The contract a snapshot states. `leadership` is the row the snapshot
    names (`_snapshot_leadership`), read by the async caller; a snapshot that
    names one and is handed none fails its digest, loudly."""
    if (leadership is None) != (snapshot.leadership_context_id is None) or (
        leadership is not None and leadership.context_id != snapshot.leadership_context_id
    ):
        raise ContractIntegrityError(
            f"job_skill_snapshots {snapshot.id} names leadership context "
            f"{snapshot.leadership_context_id} and was read with "
            f"{leadership.context_id if leadership is not None else None}"
        )
    skills = _skills_from_json(snapshot.skills_json or [])
    digest = compute_digest(
        skills, snapshot.role_summary or "", snapshot.grade, _leadership_digest(leadership)
    )
    if digest != snapshot.digest:
        raise ContractIntegrityError(
            f"job_skill_snapshots {snapshot.id} stores digest {snapshot.digest} "
            f"but its content hashes to {digest}"
        )
    return AssessmentContract(
        job_id=snapshot.job_id,
        version=snapshot.version,
        locked=True,
        skills=skills,
        role_summary=snapshot.role_summary or "",
        digest=snapshot.digest,
        grade=snapshot.grade,
        locked_at=snapshot.locked_at,
        leadership=leadership,
    )


async def _read_snapshot(db: AsyncSession, snapshot: JobSkillSnapshot) -> AssessmentContract:
    return _from_snapshot(snapshot, await _snapshot_leadership(db, snapshot))


async def _live_contract(db: AsyncSession, job: Job) -> AssessmentContract:
    skills = await _live_skills(db, job.id)
    role_summary = _role_summary(job)
    # The context the LAST Save Skills froze, named on the saved context. Any
    # edit since makes the skills unsaved (`skills._mark_unsaved`), and only a
    # saved contract is ever frozen, so the name is always the current save's.
    leadership = await leadership_context.load_frozen(
        db, (job.assessment_context_json or {}).get("leadership_context_id")
    )
    return AssessmentContract(
        job_id=job.id,
        version=0,
        locked=False,
        skills=skills,
        role_summary=role_summary,
        digest=compute_digest(
            skills, role_summary, job.assessment_grade, _leadership_digest(leadership)
        ),
        grade=job.assessment_grade,
        locked_at=None,
        leadership=leadership,
    )


async def load_contract(db: AsyncSession, job_id: uuid.UUID) -> AssessmentContract:
    """The latest snapshot when the job is locked, else the live rows.

    The JOB's contract. For one application, `load_contract_for_link`."""
    if await is_locked(db, job_id):
        snapshot = await _latest_snapshot(db, job_id)
        if snapshot is not None:
            return await _read_snapshot(db, snapshot)
    return await _live_contract(db, await _job(db, job_id))


async def load_snapshot(db: AsyncSession, snapshot_id: uuid.UUID) -> AssessmentContract:
    """The contract one snapshot states, verified against its digest."""
    snapshot = await db.get(JobSkillSnapshot, snapshot_id)
    if snapshot is None:
        raise ContractIntegrityError(f"job_skill_snapshots {snapshot_id} is not readable")
    return await _read_snapshot(db, snapshot)


async def _cycle_snapshot(db: AsyncSession, link_id: uuid.UUID) -> JobSkillSnapshot | None:
    """The snapshot named by the cycle this application is bound to, if any."""
    content = (
        await db.execute(
            select(JobEvaluationCycle.content_json)
            .join(JobCandidateLink, JobCandidateLink.evaluation_cycle_id == JobEvaluationCycle.id)
            .where(JobCandidateLink.id == link_id)
        )
    ).scalar_one_or_none()
    if content is None:
        return None
    snapshot_id = uuid.UUID(content["contract"]["snapshot_id"])
    snapshot = await db.get(JobSkillSnapshot, snapshot_id)
    if snapshot is None:
        raise ContractIntegrityError(
            f"application {link_id} is in a cycle whose snapshot {snapshot_id} is not readable"
        )
    return snapshot


async def load_contract_for_link(
    db: AsyncSession, link_id: uuid.UUID, job_id: uuid.UUID
) -> AssessmentContract:
    """What THIS application is assessed against before it starts: its own
    cycle's contract, or the job's when it is in no cycle."""
    snapshot = await _cycle_snapshot(db, link_id)
    if snapshot is not None:
        return await _read_snapshot(db, snapshot)
    return await load_contract(db, job_id)


async def load_contract_for_conversation(
    db: AsyncSession, conversation_id: uuid.UUID
) -> AssessmentContract:
    """The contract THIS conversation runs against.

    Bound: the bound snapshot, and the conversation's stored digest must equal
    it. Not bound and not started: the application's own (`load_contract_for_link`:
    a question written before the start reads what the start will bind). Not
    bound but started: `ContractNotBound`, never a fallback to the live rows.
    """
    conversation = (
        await db.execute(
            select(AssessmentConversation).where(AssessmentConversation.id == conversation_id)
        )
    ).scalar_one_or_none()
    if conversation is None:
        raise LookupError(f"assessment conversation {conversation_id} not found")
    if conversation.skill_snapshot_id is None:
        if conversation.started_at is not None:
            raise ContractNotBound(
                f"assessment conversation {conversation_id} started at "
                f"{conversation.started_at.isoformat()} with no skills snapshot bound"
            )
        return await load_contract_for_link(
            db, conversation.job_candidate_link_id, conversation.job_id
        )
    snapshot = await db.get(JobSkillSnapshot, conversation.skill_snapshot_id)
    if snapshot is None:
        raise ContractIntegrityError(
            f"assessment conversation {conversation_id} is bound to snapshot "
            f"{conversation.skill_snapshot_id}, which is not readable"
        )
    contract = await _read_snapshot(db, snapshot)
    if conversation.contract_digest is not None and conversation.contract_digest != contract.digest:
        raise ContractIntegrityError(
            f"assessment conversation {conversation_id} recorded digest "
            f"{conversation.contract_digest} but its snapshot is {contract.digest}"
        )
    return contract


# ── The freeze ───────────────────────────────────────────────────────────────


async def _lockable_contract(db: AsyncSession, job: Job) -> AssessmentContract | None:
    """The live contract when it may be frozen, else None.

    Saved (the stamp AND the hidden context) and non-empty. Saved and then
    emptied is not a contract anybody can be assessed against: freezing it
    would fix "nothing" as what every later candidate is graded on.
    """
    if not _saved(job):
        return None
    # The last moment leadership input may still reach this job.
    await leadership_context.refresh(db, job)
    live = await _live_contract(db, job)
    return live if live.skills else None


async def _write_snapshot(
    db: AsyncSession,
    job: Job,
    live: AssessmentContract,
    *,
    source: str,
    conversation_id: uuid.UUID | None,
    link_id: uuid.UUID | None,
    application_id: uuid.UUID | None,
    actor_user_id: uuid.UUID | None = None,
    actor_role: str = _AUDIT_ACTOR_ROLE,
) -> JobSkillSnapshot:
    """The ONE writer of a `job_skill_snapshots` row, and of its audit row
    (a `cycle` one has none of its own: the cycle's row says who ran what).

    The caller holds `locks.advisory_xact_lock(SKILLS, job.id)` and has seen
    that nothing has frozen this content. Writes the live contract as the next version and
    ONE `audit_log` row in a single INSERT through `audit.record_action` (the
    2026-09-20 rule). `application_id` is the audit row's application (the
    start's own link for the backstop, None at publication).
    """
    next_version = (
        await db.execute(
            select(func.coalesce(func.max(JobSkillSnapshot.version), 0)).where(
                JobSkillSnapshot.job_id == job.id
            )
        )
    ).scalar_one() + 1
    from app.services.vhint import job_settings  # noqa: PLC0415  (it imports this module)

    context = dict(job.assessment_context_json or {})
    context.pop("role_summary", None)
    # The chosen and suggested level travel with the locked contract (section 2).
    context |= await job_settings.level_record(db, job.id)
    snapshot = JobSkillSnapshot(
        tenant_id=job.tenant_id,
        job_id=job.id,
        version=next_version,
        skills_json=_skills_to_json(live.skills),
        role_summary=live.role_summary,
        context_json=context,
        grade=live.grade,
        digest=live.digest,
        source=source,
        locked_by_conversation_id=conversation_id,
        locked_by_link_id=link_id,
        locked_at=datetime.now(timezone.utc),
        leadership_context_id=(
            live.leadership.context_id if live.leadership is not None else None
        ),
    )
    db.add(snapshot)
    await db.flush()
    if source == SNAPSHOT_SOURCE_CYCLE:
        return snapshot
    metadata: dict[str, Any] = {
        "source": source,
        "version": snapshot.version,
        "contract_digest": snapshot.digest,
    }
    if conversation_id is not None:
        metadata["conversation_id"] = str(conversation_id)
    await audit.record_action(
        db,
        action=AUDIT_SKILLS_LOCKED,
        actor_user_id=actor_user_id,
        actor_role=actor_role,
        tenant_id=job.tenant_id,
        resource_type="job",
        resource_id=job.id,
        job_id=job.id,
        application_id=application_id,
        correlation_id=job.correlation_id,
        new_state={"skills_locked": True, "version": snapshot.version},
        metadata=metadata,
    )
    logger.info(
        "assessment_contract.locked job_id=%s version=%d source=%s contract_digest=%s "
        "conversation_id=%s link_id=%s skills=%d",
        job.id, snapshot.version, source, snapshot.digest,
        conversation_id, link_id, len(live.skills),
    )
    return snapshot


async def freeze_at_publish(
    db: AsyncSession, job: Job, *, actor_user_id: uuid.UUID | None, actor_role: str
) -> AssessmentContract:
    """Freeze the job's JD and skills as it is published. Idempotent.

    Called by the ONE publish path (`api/jobs.publish_job`) in the SAME
    transaction as the publication, so the two commit together and a
    rolled-back publication leaves no snapshot. Under
    `locks.advisory_xact_lock(SKILLS, job.id)`, the lock every skills write and
    every JD, title, band and grade edit takes, so an edit and the publication
    cannot interleave.

    * Already frozen: the latest snapshot, nothing written.
    * Skills saved and non-empty: the live contract becomes the next version
      with `source='publish'`.
    * Otherwise `ContractNotReady`: publication already refused a job whose
      skills are not saved, so this is a defect, never a state to publish past.
    """
    await locks.advisory_xact_lock(db, locks.SKILLS, job.id)
    # Every read below is of the state committed before the lock was taken.
    await db.refresh(job)
    if await is_locked(db, job.id):
        return await load_contract(db, job.id)
    live = await _lockable_contract(db, job)
    if live is None:
        raise ContractNotReady()
    snapshot = await _write_snapshot(
        db, job, live, source=SNAPSHOT_SOURCE_PUBLISH,
        conversation_id=None, link_id=None, application_id=None,
        actor_user_id=actor_user_id, actor_role=actor_role,
    )
    return await _read_snapshot(db, snapshot)


async def snapshot_for_cycle(db: AsyncSession, job: Job) -> tuple[uuid.UUID, AssessmentContract]:
    """The snapshot a new evaluation cycle names: (its id, the contract).

    The job's contract with the leadership input submitted by now. Reuses the
    latest snapshot when it already says exactly that, so a run normally
    writes nothing. The caller holds the SKILLS lock and
    has checked that the skills are saved.
    """
    await leadership_context.refresh(db, job)
    contract = await load_contract(db, job.id)
    if contract.locked:
        # `refresh` leaves a frozen job alone. The cycle is where input a leader
        # submitted after publication joins the contract.
        current = await leadership_context.resolve_for_job(db, job)
        held = contract.leadership
        if not leadership_context.same_input(held.context if held else None, current):
            leadership = None
            if current is not None:
                leadership = leadership_context.frozen_from_row(
                    await leadership_context.record_for_job(
                        db, job, current, held.skill_sources if held else {}
                    )
                )
            contract = replace(
                contract,
                leadership=leadership,
                digest=compute_digest(
                    contract.skills, contract.role_summary, contract.grade,
                    _leadership_digest(leadership),
                ),
            )
    latest = await _latest_snapshot(db, job.id)
    if latest is None or latest.digest != contract.digest:
        latest = await _write_snapshot(
            db, job, contract, source=SNAPSHOT_SOURCE_CYCLE,
            conversation_id=None, link_id=None, application_id=None,
        )
    return latest.id, await _read_snapshot(db, latest)


async def lock_contract(
    db: AsyncSession, job_id: uuid.UUID, conversation_id: uuid.UUID
) -> AssessmentContract:
    """Bind this conversation to the job's frozen contract. Idempotent.

    Called where a conversation's `started_at` is stamped, in the same
    transaction. The job is normally frozen already, by its publication
    (`freeze_at_publish`), and this is the BACKSTOP that binds the
    conversation to that snapshot. Under
    `locks.advisory_xact_lock(SKILLS, job_id)`, so two candidates starting at
    once and an edit racing a start all serialise;
    `uq_job_skill_snapshots_version` is the second line.

    * A conversation already bound gets its own snapshot back, unchanged.
    * An application in an evaluation cycle binds to that cycle's snapshot.
    * Otherwise a job already frozen binds it to the latest snapshot.
    * Otherwise (a job published before the lock moved to publication) the
      skills must be saved and non-empty
      (`ContractNotReady`), and the live contract is written as the next
      version with `source='lock'`. The conversation is bound
      (`skill_snapshot_id` and `contract_digest`) either way.

    Nothing here calls a model, so holding the advisory lock is bounded by the
    caller's own transaction. The grade is frozen with the skills: it is part
    of the snapshot and of the digest.
    """
    await locks.advisory_xact_lock(db, locks.SKILLS, job_id)
    conversation = (
        await db.execute(
            select(AssessmentConversation).where(AssessmentConversation.id == conversation_id)
        )
    ).scalar_one_or_none()
    if conversation is None:
        raise LookupError(f"assessment conversation {conversation_id} not found")
    if conversation.job_id != job_id:
        raise ValueError(
            f"assessment conversation {conversation_id} belongs to job "
            f"{conversation.job_id}, not {job_id}"
        )
    if conversation.skill_snapshot_id is not None:
        return await load_contract_for_conversation(db, conversation_id)

    own = await _cycle_snapshot(db, conversation.job_candidate_link_id)
    snapshot = await _latest_snapshot(db, job_id)
    if not await is_locked(db, job_id):
        job = await _job(db, job_id)
        live = await _lockable_contract(db, job)
        if live is not None:
            snapshot = await _write_snapshot(
                db, job, live, source=SNAPSHOT_SOURCE_LOCK,
                conversation_id=conversation_id,
                link_id=None,
                application_id=conversation.job_candidate_link_id,
            )
        elif own is None:
            raise ContractNotReady()
    snapshot = own or snapshot

    contract = await _read_snapshot(db, snapshot)
    conversation.skill_snapshot_id = snapshot.id
    conversation.contract_digest = contract.digest
    await db.flush()
    return contract

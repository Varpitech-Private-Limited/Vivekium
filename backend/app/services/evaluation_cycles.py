"""Evaluation cycles: the frozen inputs every result of one matching run rests on.

Design: docs/spec/ASSESSMENT_FLOW.md section 1 and docs/architecture/ESD.md
(readiness and cycles); the earlier design is docs/history/removal-assessment-paper-2026-12-25.md.

WHAT A CYCLE IS
---------------
A run of AI Matching freezes what the job was at that moment: the company's
facts, the job and its description, the assessment contract (skills, role
summary, grade, leadership input), the locked V-HINT settings, and who gave
each input. That row (`job_evaluation_cycles`) never changes. An application
joins the latest cycle the first time it is matched (`bind`) and stays in it:
matching, its questions, its grading and its report read THAT cycle, so a later
edit cannot move a result and an old result keeps standing on its own inputs.

HOW IT AGREES WITH THE CONTRACT SNAPSHOT
----------------------------------------
`services/assessment_contract` stays the one owner of the skills contract. A
cycle does not copy it: `content["contract"]` names a `job_skill_snapshots` row
(`assessment_contract.snapshot_for_cycle` picks or writes it), and the digest of
both must match on every read. So "what was this candidate graded against" has
one answer, whichever side asks:

* the conversation binds the snapshot of its application's cycle
  (`assessment_contract.lock_contract`);
* `for_application(...)` and then `contract_of(...)` load the same row.

Before any application the skills stay editable even after a run. The first
application still freezes them (CONTRACT v10); a run does not.

FOR ANOTHER READER
------------------
`inputs_for(session, link_id)` is the ONE reader of the job side of an
application: its job, V-HINT settings and employer as its cycle froze them.
Where no cycle recorded one (the application was never matched, or its cycle was
carried over from before cycles), that reader takes the live row and says so in
`settings_kept`. Nothing else falls back to a live row. The settings hold money:
never put them in a prompt.
"""
from __future__ import annotations

import hashlib
import json
import uuid
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import datetime, timezone
from types import SimpleNamespace
from typing import Any

from sqlalchemy import Integer, case, exists, func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.assessment import AssessmentConversation, FunctionalSkillsReport
from app.models.candidate import JobCandidateLink
from app.models.company import Company
from app.models.evaluation_cycle import JobEvaluationCycle
from app.models.job import Job
from app.models.job_skill_snapshot import JobSkillSnapshot
from app.models.leadership import JobLeadershipContext
from app.models.tenant import Tenant
from app.models.vhint import JobVHintSettings, VHintAnalysis, VHintDecision
from app.services import assessment_contract, locks
from app.services.assessment_contract import AssessmentContract, ContractIntegrityError
from app.services.leadership import context as leadership_context
from app.services.vhint import job_settings

__all__ = [
    "CHANGED_WORDS",
    "EvaluationCycle",
    "NOT_MATCHED_DETAIL",
    "NotMatched",
    "bind",
    "changed_since",
    "company_facts",
    "contract_of",
    "contracts",
    "current",
    "digest_of",
    "for_application",
    "for_links",
    "freeze",
    "in_use",
    "inputs_for",
    "job_as_frozen",
    "links_to_analyse_again",
    "note_change",
    "on_another_contract",
    "settings_version",
]

ORIGIN_RUN = "run"
ORIGIN_BEFORE_CYCLES = "before_cycles"

#: What a person is told changed, in this order.
CHANGED_WORDS: dict[str, str] = {
    "company": "Company profile",
    "job": "Job description and details",
    "skills": "Skills",
    "leadership": "Leadership input",
    "settings": "Job level, outcomes, joining and stay inputs",
}


#: Why nobody is invited, and no paper written, before a run has matched them.
NOT_MATCHED_DETAIL = (
    "Run AI Matching first. The assessment is written from the job details a matching "
    "run keeps, and no run has matched this application yet."
)


class NotMatched(RuntimeError):
    """The application is in no cycle, so there is nothing fixed to assess it on."""

    def __init__(self) -> None:
        super().__init__(NOT_MATCHED_DETAIL)


@dataclass(frozen=True)
class EvaluationCycle:
    id: uuid.UUID
    job_id: uuid.UUID
    version: int
    created_at: datetime
    digest: str
    content: Mapping[str, Any]

    @property
    def snapshot_id(self) -> uuid.UUID:
        return uuid.UUID(str(self.content["contract"]["snapshot_id"]))

    @property
    def contract_digest(self) -> str:
        return str(self.content["contract"]["digest"])

    @property
    def job(self) -> Mapping[str, Any] | None:
        """title, department, department_id, assessment_grade, experience band,
        jd_markdown, jd_json, about_company, compensation_json (MONEY). None on a cycle from
        before cycles."""
        return self.content.get("job")

    @property
    def company(self) -> Mapping[str, Any] | None:
        return self.content.get("company")

    @property
    def settings(self) -> Mapping[str, Any] | None:
        """version, job_grade, outcomes, join_stay, pay and joining window, work
        mode and location. MONEY: never send it to a model."""
        return self.content.get("settings")

    @property
    def before_cycles(self) -> bool:
        return self.content.get("origin") == ORIGIN_BEFORE_CYCLES


def digest_of(content: Mapping[str, Any]) -> str:
    """sha256 hex over the canonical content. Copied by migration 0166."""
    encoded = json.dumps(
        content, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _read(row: JobEvaluationCycle | None) -> EvaluationCycle | None:
    if row is None:
        return None
    if digest_of(row.content_json) != row.digest:
        raise ContractIntegrityError(
            f"job_evaluation_cycles {row.id} no longer matches its digest"
        )
    return EvaluationCycle(
        id=row.id, job_id=row.job_id, version=row.version, created_at=row.created_at,
        digest=row.digest, content=row.content_json,
    )


# ── Reads ────────────────────────────────────────────────────────────────────


async def for_application(session: AsyncSession, link_id: uuid.UUID) -> EvaluationCycle | None:
    """The cycle this application was matched in, or None."""
    return _read(
        (
            await session.execute(
                select(JobEvaluationCycle)
                .join(
                    JobCandidateLink,
                    JobCandidateLink.evaluation_cycle_id == JobEvaluationCycle.id,
                )
                .where(JobCandidateLink.id == link_id)
            )
        ).scalar_one_or_none()
    )


@dataclass(frozen=True)
class Settings:
    """The V-HINT settings of one application, named as on `JobVHintSettings`."""

    version: int
    job_grade: str | None
    outcomes_json: list[dict[str, Any]]
    join_stay_json: dict[str, Any]
    pay_min_inr: int | None
    pay_max_inr: int | None
    joining_window_days: int | None
    work_mode: str | None
    work_location: str | None
    locked: bool


@dataclass(frozen=True)
class ApplicationInputs:
    cycle: EvaluationCycle | None
    job: Any
    settings: Settings | None
    #: The settings are the cycle's, so no later edit can change them.
    settings_kept: bool
    employer: str | None
    #: The job's own words, else the company's: a job created before the Company
    #: Profile was written holds no copy of it.
    about_the_employer: str | None

    @property
    def settings_version(self) -> int:
        """The settings version an Analysis is written against; `settings_version()`
        is the same rule in SQL. 0 is settings that were never locked, which only
        an application without a cycle's settings can have: once they are locked
        it is analysed again, instead of finding the earlier row."""
        return self.settings.version if self.settings is not None and self.settings.locked else 0


async def inputs_for(session: AsyncSession, link_id: uuid.UUID) -> ApplicationInputs:
    """The job, settings and employer this application is assessed, graded and
    reported on. The one place a live row stands in for what no cycle holds."""
    link = await session.get(JobCandidateLink, link_id)
    if link is None:
        raise LookupError(f"application {link_id} not found")
    cycle = await for_application(session, link_id)
    job = await session.get(Job, link.job_id)
    kept = cycle is not None and cycle.settings is not None
    if kept:
        facts, locked = dict(cycle.settings), True
    else:
        row = await job_settings.get(session, link.job_id)
        facts = None if row is None else _settings_facts(row)
        locked = row is not None and row.locked_at is not None
    company = cycle.company if cycle is not None else None
    if company is None:
        company = await company_facts(session, link.tenant_id)
    read = job if cycle is None else job_as_frozen(job, cycle)
    return ApplicationInputs(
        cycle=cycle,
        job=read,
        settings=None if facts is None else Settings(
            outcomes_json=facts.pop("outcomes"), join_stay_json=facts.pop("join_stay"),
            locked=locked, **facts,
        ),
        settings_kept=kept,
        employer=company["name"],
        about_the_employer=(read.about_company or "").strip() or company["about"],
    )


def _kept_version() -> Any:
    return JobEvaluationCycle.content_json["settings"]["version"].astext.cast(Integer)


def settings_version() -> Any:
    """`ApplicationInputs.settings_version` in SQL, for a query that outer joins
    `JobEvaluationCycle` on the application's own and `JobVHintSettings` on the job."""
    return func.coalesce(
        _kept_version(),
        case((JobVHintSettings.locked_at.is_not(None), JobVHintSettings.version)),
        0,
    )


async def links_to_analyse_again(session: AsyncSession, job_id: uuid.UUID) -> list[uuid.UUID]:
    """Graded applications with no decision yet that a lock or a change to the
    settings orders an Analysis for: those still read on the job's own settings,
    and those whose Analysis was never written. One written from the settings a
    cycle kept stands."""
    link_id = FunctionalSkillsReport.job_candidate_link_id
    return list(
        (
            await session.execute(
                select(link_id)
                .join(JobCandidateLink, JobCandidateLink.id == link_id)
                .outerjoin(
                    JobEvaluationCycle,
                    JobEvaluationCycle.id == JobCandidateLink.evaluation_cycle_id,
                )
                .where(
                    FunctionalSkillsReport.job_id == job_id,
                    or_(
                        _kept_version().is_(None),
                        ~exists().where(
                            VHintAnalysis.job_candidate_link_id == link_id,
                            VHintAnalysis.settings_version == _kept_version(),
                        ),
                    ),
                    ~exists().where(VHintDecision.job_candidate_link_id == link_id),
                )
            )
        ).scalars().all()
    )


async def contract_of(session: AsyncSession, cycle: EvaluationCycle) -> AssessmentContract:
    """The skills contract of a cycle. Raises when the two records disagree."""
    contract = await assessment_contract.load_snapshot(session, cycle.snapshot_id)
    if contract.digest != cycle.contract_digest:
        raise ContractIntegrityError(
            f"cycle {cycle.id} names contract {cycle.contract_digest} and its snapshot is "
            f"{contract.digest}"
        )
    return contract


async def contracts(session: AsyncSession, job_id: uuid.UUID) -> list[AssessmentContract]:
    """The skills contract of every cycle of the job, oldest first."""
    rows = (
        await session.execute(
            select(JobEvaluationCycle)
            .where(JobEvaluationCycle.job_id == job_id)
            .order_by(JobEvaluationCycle.version)
        )
    ).scalars().all()
    cycles = [_read(row) for row in rows]
    # One IN query each for the snapshots and the leadership rows they name.
    # Held here so the identity map keeps them: `contract_of` then reads each
    # through `session.get` without another round trip.
    snapshots = (
        await session.execute(
            select(JobSkillSnapshot).where(JobSkillSnapshot.id.in_({c.snapshot_id for c in cycles}))
        )
    ).scalars().all()
    leaders = {s.leadership_context_id for s in snapshots} - {None}
    _held = (
        (
            await session.execute(
                select(JobLeadershipContext).where(JobLeadershipContext.id.in_(leaders))
            )
        ).scalars().all()
        if leaders
        else []
    )
    return [await contract_of(session, cycle) for cycle in cycles]


async def _latest_row(session: AsyncSession, job_id: uuid.UUID) -> JobEvaluationCycle | None:
    return (
        await session.execute(
            select(JobEvaluationCycle)
            .where(JobEvaluationCycle.job_id == job_id)
            .order_by(JobEvaluationCycle.version.desc())
            .limit(1)
        )
    ).scalar_one_or_none()


async def current(session: AsyncSession, job_id: uuid.UUID) -> EvaluationCycle | None:
    """The job's latest cycle: the one a new application joins."""
    return _read(await _latest_row(session, job_id))


async def for_links(
    session: AsyncSession, job_id: uuid.UUID, cycle_ids: Iterable[uuid.UUID | None]
) -> dict[uuid.UUID | None, EvaluationCycle | None]:
    """{an application's own `evaluation_cycle_id`: the cycle it is read in}. An
    application in none yet (None) is read in the job's latest."""
    wanted = set(cycle_ids)
    found: dict[uuid.UUID | None, EvaluationCycle | None] = {}
    if None in wanted:
        found[None] = await current(session, job_id)
    own = [cycle_id for cycle_id in wanted if cycle_id is not None]
    if own:
        for row in (
            await session.execute(
                select(JobEvaluationCycle).where(JobEvaluationCycle.id.in_(own))
            )
        ).scalars():
            found[row.id] = _read(row)
    return found


async def in_use(session: AsyncSession, cycle: EvaluationCycle) -> bool:
    """Whether any application was matched in it."""
    return (
        await session.execute(
            select(JobCandidateLink.id)
            .where(JobCandidateLink.evaluation_cycle_id == cycle.id)
            .limit(1)
        )
    ).scalar_one_or_none() is not None


# ── What the job says now ────────────────────────────────────────────────────


async def company_facts(session: AsyncSession, tenant_id: uuid.UUID) -> dict[str, Any]:
    """The company profile as the Company Profile page collects it."""
    tenant = await session.get(Tenant, tenant_id)
    if tenant is None:
        raise LookupError(f"tenant {tenant_id} not found")
    profile = (
        await session.execute(select(Company).where(Company.tenant_id == tenant_id))
    ).scalar_one_or_none()
    return {
        "name": tenant.name,
        "industry": tenant.industry,
        "headquarters": tenant.headquarters,
        "employee_band": tenant.employee_band,
        "branches": tenant.branches,
        "about": profile.about_company if profile is not None else None,
        "work_life": profile.work_life if profile is not None else None,
        "benefits": profile.benefits_text if profile is not None else None,
    }


def _job_facts(job: Job) -> dict[str, Any]:
    return {
        "title": job.title,
        "department": job.department,
        "department_id": str(job.department_id) if job.department_id else None,
        "assessment_grade": job.assessment_grade,
        "experience_min_years": job.experience_min_years,
        "experience_max_years": job.experience_max_years,
        "jd_markdown": job.jd_markdown,
        "jd_json": job.jd_json,
        "about_company": job.about_company,
        "compensation_json": job.compensation_json,
    }


def job_as_frozen(job: Any, cycle: EvaluationCycle) -> Any:
    """The job as a reader of this cycle sees it: the frozen facts, or the live
    row for a cycle from before cycles, which recorded none."""
    if cycle.job is None:
        return job
    return SimpleNamespace(id=job.id, tenant_id=job.tenant_id, **cycle.job)


def _settings_facts(row: JobVHintSettings) -> dict[str, Any]:
    return {
        "version": row.version,
        "job_grade": row.job_grade,
        "outcomes": list(row.outcomes_json or []),
        "join_stay": dict(row.join_stay_json or {}),
        "pay_min_inr": row.pay_min_inr,
        "pay_max_inr": row.pay_max_inr,
        "joining_window_days": row.joining_window_days,
        "work_mode": row.work_mode,
        "work_location": row.work_location,
    }


def _jsonable(value: Any) -> Any:
    """What PostgreSQL gives back, so the digest written is the digest read."""
    return json.loads(json.dumps(value, ensure_ascii=False, default=str))


def _skills_only(contract: AssessmentContract) -> str:
    return assessment_contract.compute_digest(
        contract.skills, contract.role_summary, contract.grade
    )


async def changed_since(session: AsyncSession, job: Job, cycle: EvaluationCycle) -> list[str]:
    """What the job says differently now, as keys of `CHANGED_WORDS`.

    Derived on every read, never stored. Only what the cycle recorded is
    compared: one from before cycles recorded no company and no description.
    """
    changed: set[str] = set()
    if cycle.company is not None and cycle.company != _jsonable(
        await company_facts(session, job.tenant_id)
    ):
        changed.add("company")
    if cycle.job is not None and cycle.job != _jsonable(_job_facts(job)):
        changed.add("job")
    frozen = await contract_of(session, cycle)
    if _skills_only(frozen) != _skills_only(
        await assessment_contract.load_contract(session, job.id)
    ):
        changed.add("skills")
    if not leadership_context.same_input(
        frozen.leadership.context if frozen.leadership else None,
        await leadership_context.resolve_for_job(session, job),
    ):
        changed.add("leadership")
    if cycle.settings is not None:
        row = await job_settings.get(session, job.id)
        if row is None or cycle.settings != _jsonable(_settings_facts(row)):
            changed.add("settings")
    return [key for key in CHANGED_WORDS if key in changed]


# ── Writes ───────────────────────────────────────────────────────────────────


async def freeze(
    session: AsyncSession,
    job: Job,
    *,
    created_by: uuid.UUID | None,
    task_id: str | None,
    given_by: list[dict[str, Any]],
) -> EvaluationCycle:
    """Write the job's inputs as its next cycle. The ONE writer of a cycle.

    The caller (`evaluation_readiness.start_run`) has checked that nothing is
    missing, under the SKILLS lock this takes again: the lock an application's
    freeze, a skills edit and a JD edit take, so none of them can fall between
    the check and the row.
    """
    await locks.advisory_xact_lock(session, locks.SKILLS, job.id)
    snapshot_id, contract = await assessment_contract.snapshot_for_cycle(session, job)
    row = await job_settings.get(session, job.id)
    content: dict[str, Any] = {
        "origin": ORIGIN_RUN,
        "contract": {
            "snapshot_id": str(snapshot_id),
            "version": contract.version,
            "digest": contract.digest,
        },
        "company": await company_facts(session, job.tenant_id),
        "job": _job_facts(job),
        "given_by": given_by,
    }
    if row is not None and row.locked_at is not None:
        content["settings"] = _settings_facts(row)
    content = _jsonable(content)
    version = (
        await session.execute(
            select(func.coalesce(func.max(JobEvaluationCycle.version), 0)).where(
                JobEvaluationCycle.job_id == job.id
            )
        )
    ).scalar_one() + 1
    cycle = JobEvaluationCycle(
        id=uuid.uuid4(),
        tenant_id=job.tenant_id,
        job_id=job.id,
        version=version,
        content_json=content,
        digest=digest_of(content),
        created_by=created_by,
        created_at=datetime.now(timezone.utc),
        task_id=task_id,
    )
    session.add(cycle)
    await session.flush()
    read = _read(cycle)
    assert read is not None
    return read


async def note_change(session: AsyncSession, cycle: EvaluationCycle) -> None:
    """Stamp the first moment a run saw this cycle's inputs had moved on."""
    await session.execute(
        update(JobEvaluationCycle)
        .where(
            JobEvaluationCycle.id == cycle.id, JobEvaluationCycle.inputs_changed_at.is_(None)
        )
        .values(inputs_changed_at=datetime.now(timezone.utc))
    )


async def on_another_contract(
    session: AsyncSession, link_ids: Iterable[uuid.UUID], cycle: EvaluationCycle
) -> set[uuid.UUID]:
    """The applications whose assessment has started on a contract that is not this
    cycle's. Joining it would grade them on one job and report on another.

    Locks the conversations, in the order the candidate's start does (before the
    application), so no start falls between this answer and the caller's `bind`.
    """
    rows = await session.execute(
        select(
            AssessmentConversation.job_candidate_link_id,
            AssessmentConversation.started_at,
            AssessmentConversation.contract_digest,
        )
        .where(AssessmentConversation.job_candidate_link_id.in_(list(link_ids)))
        .order_by(AssessmentConversation.id)
        .with_for_update()
    )
    return {
        link_id for link_id, started_at, digest in rows
        if started_at is not None and digest != cycle.contract_digest
    }


def bind(link: Any, cycle: EvaluationCycle | None) -> None:
    """Join an application to the cycle it has just been matched in. Once."""
    if cycle is not None and link.evaluation_cycle_id is None:
        link.evaluation_cycle_id = cycle.id

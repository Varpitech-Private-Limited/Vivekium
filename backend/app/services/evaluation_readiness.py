"""May AI Matching run on this job? The ONE check, and the one way to start it.

Design: docs/spec/ASSESSMENT_FLOW.md section 1 and docs/architecture/ESD.md
(readiness and cycles); the earlier design is docs/history/removal-assessment-paper-2026-12-25.md.

`check` reads the tables every time and stores nothing. It asks only for input a
screen collects today:

* the Company Profile's facts and its About text;
* a Hiring Manager on the job who may set how candidates are judged;
* leadership input that was SUBMITTED: a saved version. A generated draft is
  held in the browser and never written, so it cannot count;
* the job level and the five agreed results the company confirmed, the grade
  meanings the hiring team agreed, a disagreement between leaders settled
  (asked only once somebody recorded one), and the joining and stay answers;
* a published job with a job description;
* saved skills, and their approval where the company's policy asks for one;
* the locked V-HINT settings, without which no report is written.

NOBODY HOLDS THE ROLE. An administrator (`complete_evaluation_inputs`) writes
the leadership input for an empty seat, and locks the settings of a job with no
Hiring Manager. The record keeps who and for which role; the checklist says so.
"Holds" means an active account: an invitation nobody accepted holds nothing.

WHAT NEVER WAITS. Creating, publishing, applying and seeing applicants do not
come here. A run that would start by itself (a publish, a new resume) waits
quietly instead: a published job with no cycle IS the waiting state, `wake`
looks again after each input is saved, and the nightly sweep looks once more.
"""
from __future__ import annotations

import logging
import uuid
from collections.abc import Sequence
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import exists, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.assessment import AssessmentConversation
from app.models.background_job import BackgroundJob
from app.models.candidate import JobCandidateLink
from app.models.department import CompanyDepartment
from app.models.enums import UserStatus
from app.models.evaluation_cycle import JobEvaluationCycle
from app.models.job import Job
from app.models.leadership import LeadershipProfile
from app.models.tenant import AuditLog
from app.models.user import User
from app.models.vhint import JobVHintSettings
from app.schemas.evaluation_readiness import (
    CycleOut,
    Readiness,
    ReadinessGroup,
    ReadinessItem,
)
from app.services import (
    assessment_contract,
    evaluation_cycles,
    hiring_approvals,
    hiring_pipeline,
    jd_generation,
)
from app.services import capabilities as caps
from app.services import job_access, job_team, locks
from app.services.audit import audit
from app.services.leadership import context as leadership_context
from app.services.vhint import job_settings, join_stay, spec
from app.workers.dispatch import TaskHandle, dispatch_after_commit, dispatch_once_after_commit

logger = logging.getLogger(__name__)

#: The audit action a run writes. The task-status route reads it back to prove a
#: task id belongs to this job in this tenant.
ACTION_MATCHING_TRIGGERED = "matching_triggered"
MATCHING_TASK = "pickready.run_matching"
WAKE_TASK = "pickready.start_waiting_matching"

ADMINISTRATOR = "Company administrator"
HIRING_MANAGER = caps.JOB_ROLES["hiring_manager"][0]
COMPANY_LEADER = "Company leader"
NOBODY = "Nobody holds this role. A company administrator can complete it on their behalf."

_FACTS = (
    ("industry", "industry"),
    ("headquarters", "headquarters"),
    ("employee_band", "number of employees"),
)


class NotReady(Exception):
    """The run was refused. Carries the checklist the screen shows."""

    def __init__(self, readiness: Readiness) -> None:
        self.readiness = readiness
        self.detail = refusal(readiness)
        super().__init__(self.detail)


def _listed(words: Sequence[str]) -> str:
    return words[0] if len(words) == 1 else f"{', '.join(words[:-1])} and {words[-1]}"


def refusal(readiness: Readiness) -> str:
    missing = [
        item.label for group in readiness.groups for item in group.items if not item.complete
    ]
    return f"AI Matching cannot start yet. Still needed: {_listed(missing)}."


def _name(user: User | None) -> str | None:
    return None if user is None else (user.full_name or user.email)


async def _may(
    session: AsyncSession, job: Job, people: Sequence[job_team.Colleague], capability: str
) -> list[job_team.Colleague]:
    """The active ones among `people` who hold `capability` on this job."""
    if not people:
        return []
    active = set(
        (
            await session.execute(
                select(User.id).where(
                    User.id.in_([person.user_id for person in people]),
                    User.status == UserStatus.active,
                )
            )
        ).scalars()
    )
    here = [person for person in people if person.user_id in active]
    allowed = await job_access.load_many(session, job.tenant_id, here)
    return [
        person
        for person, access in zip(here, allowed, strict=True)
        if access.allows(capability, job.id)
    ]


async def _administrator(session: AsyncSession, job: Job) -> str | None:
    """The first person who may complete an input for an empty role."""
    people = await job_team.who_might_hold(session, job, caps.COMPLETE_EVALUATION_INPUTS)
    able = await _may(session, job, people, caps.COMPLETE_EVALUATION_INPUTS)
    return able[0].name if able else None


# ── The groups ───────────────────────────────────────────────────────────────


async def _company(session: AsyncSession, job: Job, administrator: str | None) -> list[ReadinessItem]:
    facts = await evaluation_cycles.company_facts(session, job.tenant_id)
    missing = [words for key, words in _FACTS if not facts[key]]
    shared = {"owner": administrator, "owner_role": ADMINISTRATOR, "href": "/org/profile"}
    return [
        ReadinessItem(
            key="company_facts", label="Company facts", complete=not missing,
            detail=f"Still missing: {_listed(missing)}." if missing else None, **shared,
        ),
        ReadinessItem(
            key="company_about", label="About the company",
            complete=bool((facts["about"] or "").strip()), **shared,
        ),
    ]


async def _hiring_managers(session: AsyncSession, job: Job) -> tuple[list[str], list[str]]:
    """The names of (this job's active Hiring Managers, those among them who may
    set how candidates are judged)."""
    holders = await job_team.active_holders(session, job.id, "hiring_manager")
    able = await _may(session, job, holders, caps.EDIT_JOB_PHILOSOPHY)
    return [person.name for person in holders], [person.name for person in able]


def _people(
    job: Job, settings: JobVHintSettings | None, holders: list[str], able: list[str],
    locker: str | None,
) -> list[ReadinessItem]:
    locked = settings is not None and settings.locked_at is not None
    complete = bool(able) or locked
    detail = None
    if not complete:
        detail = (
            f"{holders[0]} is the Hiring Manager but may not edit the V-HINT settings. "
            "Allow it on the job's team."
            if holders
            else (
                "Nobody is the Hiring Manager on this job. Add one, or a company administrator "
                "can lock the V-HINT settings on their behalf."
            )
        )
    stood_in = locked and settings.locked_on_behalf_of is not None and not holders
    return [
        ReadinessItem(
            key="hiring_manager", label="Hiring Manager who may set the evaluation",
            complete=complete, detail=detail,
            owner=(able or holders or [None])[0], owner_role=HIRING_MANAGER,
            href=f"/org/jobs/{job.id}#job-people",
            completed_by=locker if stood_in else None,
            on_behalf_of=HIRING_MANAGER if stood_in else None,
        )
    ]


async def _submitted(
    session: AsyncSession, profile: LeadershipProfile, *, label: str, role: str, key: str
) -> ReadinessItem:
    author = (
        await session.get(User, profile.author_user_id) if profile.author_user_id else None
    )
    return ReadinessItem(
        key=key, label=label, complete=True, owner_role=role, href="/org/leadership",
        completed_by=_name(author), on_behalf_of=role if profile.on_behalf else None,
    )


async def _leadership(session: AsyncSession, job: Job) -> list[ReadinessItem]:
    items: list[ReadinessItem] = []
    leaders = await leadership_context.active_company_leaders(session, job.tenant_id)
    owing = [_name(leader) or "" for leader, profile in leaders if profile is None]
    label = "Company leadership input"
    given = await leadership_context.company_input(session, job.tenant_id)
    if given:
        item = await _submitted(
            session, given[0], label=label, role=COMPANY_LEADER, key="company_leadership"
        )
        if owing:
            item.detail = f"{_listed(owing)} can still add theirs."
        items.append(item)
    else:
        items.append(
            ReadinessItem(
                key="company_leadership", label=label, complete=False,
                detail=(
                    "Not submitted yet. A draft does not count." if owing else NOBODY
                ),
                owner=owing[0] if owing else None, owner_role=COMPANY_LEADER,
                href="/org/leadership" if owing else "/org/leadership?for=company",
            )
        )
    if job.department_id is None:
        return items
    department = await session.get(CompanyDepartment, job.department_id)
    name = department.name if department is not None else (job.department or "the department")
    role = f"Head of {name}"
    label = f"{name} leadership input"
    profile = await leadership_context.latest_profile(
        session, job.tenant_id, department_id=job.department_id
    )
    if profile is not None:
        items.append(
            await _submitted(
                session, profile, label=label, role=role, key="department_leadership"
            )
        )
        return items
    head = await leadership_context.active_head(session, job.tenant_id, job.department_id)
    if head is None and department is not None and not department.is_active:
        return items  # A retired department has no seat anybody could fill.
    items.append(
        ReadinessItem(
            key="department_leadership", label=label, complete=False,
            detail="Not submitted yet. A draft does not count." if head else NOBODY,
            owner=_name(head), owner_role=role,
            href="/org/leadership" if head else f"/org/leadership?for={job.department_id}",
        )
    )
    return items


def _settings_items(
    job: Job, settings: JobVHintSettings | None, manager: str | None, locker: str | None
) -> tuple[list[ReadinessItem], list[ReadinessItem]]:
    """(the hiring team's inputs, the report's lock)."""
    locked = settings is not None and settings.locked_at is not None
    behalf = HIRING_MANAGER if locked and settings.locked_on_behalf_of else None
    shared: dict[str, Any] = {
        "owner": manager, "owner_role": HIRING_MANAGER, "href": f"/org/jobs/{job.id}/vhint",
        "completed_by": locker if locked else None, "on_behalf_of": behalf,
    }
    level = settings is not None and settings.job_grade is not None
    outcomes = len(settings.outcomes_json or []) if settings is not None else 0
    confirmed = settings is not None and settings.results_confirmed_at is not None
    lacking = [
        *([] if level else ["the job level"]),
        *([] if outcomes == spec.OUTCOME_COUNT else ["all five agreed results"]),
        *([] if confirmed or outcomes != spec.OUTCOME_COUNT
          else ["the company's confirmation of the five agreed results"]),
    ]
    agreed = settings is not None and settings.grades_agreed_at is not None
    unsettled = job_settings.leaders_unsettled(settings)
    leaders = (
        [
            ReadinessItem(
                key="leaders_settled", label="Leaders' statements settled", complete=False,
                detail="The leaders' statements disagree. Ask them to settle it.", **shared,
            )
        ]
        if unsettled
        else []
    )
    stay = join_stay.missing_for_lock(
        settings.join_stay_json if settings is not None else None,
        settings.pay_min_inr if settings is not None else None,
        settings.pay_max_inr if settings is not None else None,
    )
    return (
        [
            ReadinessItem(
                key="outcomes", label="Job level and five agreed results", complete=not lacking,
                detail=f"Still missing: {_listed(lacking)}." if lacking else None, **shared,
            ),
            ReadinessItem(
                key="grades_agreed", label="Meaning of the grades agreed", complete=agreed,
                detail=None if agreed else "Agree the meaning of the grades before the lock.",
                **shared,
            ),
            *leaders,
            ReadinessItem(
                key="joining_and_stay", label="Joining and stay inputs", complete=not stay,
                detail=f"Still missing: {_listed(stay)}." if stay else None, **shared,
            ),
        ],
        [
            ReadinessItem(
                key="settings_locked", label="V-HINT settings confirmed and locked",
                complete=locked,
                detail=None if locked else (
                    "Everybody this run matches gets a V-HINT Analysis written from the "
                    "locked settings."
                ),
                **shared,
            )
        ],
    )


async def _skills(session: AsyncSession, job: Job, manager: str | None) -> list[ReadinessItem]:
    contract = await assessment_contract.load_contract(session, job.id)
    saved = await assessment_contract.skills_saved(session, job.id) and bool(contract.skills)
    shared = {
        "owner": manager, "owner_role": HIRING_MANAGER, "href": f"/org/jobs/{job.id}#job-skills",
    }
    items = [
        ReadinessItem(
            key="skills_saved", label="Skills saved", complete=saved,
            detail=None if saved else "Save the skills on this job.", **shared,
        )
    ]
    refused = await hiring_approvals.framework_refusal(session, job, saving_skills=False)
    if refused is not None:
        items.append(
            ReadinessItem(
                key="skills_approved", label="Skills and outcomes approved", complete=False,
                detail=refused, **shared,
            )
        )
    return items


async def _waiting_candidates(session: AsyncSession, job: Job) -> str | None:
    """Invited before cycles, on a job that kept no contract: their questions are
    written only once a run has taken them in."""
    count = (
        await session.execute(
            select(func.count())
            .select_from(JobCandidateLink)
            .where(
                JobCandidateLink.job_id == job.id,
                JobCandidateLink.status == hiring_pipeline.ASSESSMENT_INVITED,
                JobCandidateLink.evaluation_cycle_id.is_(None),
                ~exists().where(
                    AssessmentConversation.job_candidate_link_id == JobCandidateLink.id,
                    AssessmentConversation.started_at.is_not(None),
                ),
            )
        )
    ).scalar_one()
    if not count:
        return None
    who = "1 invited candidate is" if count == 1 else f"{count} invited candidates are"
    return (
        f"{who} waiting for AI Matching. Run it, so that the assessment questions can be written."
    )


async def check(session: AsyncSession, job: Job) -> Readiness:
    """Everything AI Matching needs on this job, asked of the tables now."""
    settings = await job_settings.get(session, job.id)
    locker = _name(
        await session.get(User, settings.locked_by)
        if settings is not None and settings.locked_by is not None
        else None
    )
    holders, able = await _hiring_managers(session, job)
    manager = (able or holders or [None])[0]
    administrator = await _administrator(session, job)
    team, report = _settings_items(job, settings, manager, locker)
    has_jd = jd_generation.has_publishable_jd(job)
    here = f"/org/jobs/{job.id}"
    groups = [
        ("company", "Company", await _company(session, job, administrator)),
        ("people", "People and roles", _people(job, settings, holders, able, locker)),
        ("leadership", "Leadership", await _leadership(session, job)),
        ("hiring_team", "Hiring team", team),
        (
            "job", "Job",
            [
                ReadinessItem(
                    key="job_description", label="Job description", complete=has_jd,
                    detail=None if has_jd else "Write the job description.",
                    owner=manager, owner_role=HIRING_MANAGER, href=f"{here}#job-description",
                ),
                ReadinessItem(
                    key="published", label="Job published", complete=job.ratified_at is not None,
                    detail=None if job.ratified_at else "AI Matching runs once the job is published.",
                    href=f"{here}#job-publish",
                ),
            ],
        ),
        ("skills", "Skills", await _skills(session, job, manager)),
        ("report", "V-HINT Analysis", report),
    ]
    cycle = await evaluation_cycles.current(session, job.id)
    changed = await evaluation_cycles.changed_since(session, job, cycle) if cycle else []
    built = [
        ReadinessGroup(
            key=key, label=label, complete=all(item.complete for item in items), items=items
        )
        for key, label, items in groups
    ]
    return Readiness(
        ready=all(group.complete for group in built),
        checked_at=datetime.now(timezone.utc),
        groups=built,
        cycle=CycleOut(version=cycle.version, created_at=cycle.created_at) if cycle else None,
        inputs_changed=bool(changed),
        changed=[evaluation_cycles.CHANGED_WORDS[key] for key in changed],
        waiting=await _waiting_candidates(session, job),
    )


# ── Starting a run ───────────────────────────────────────────────────────────


def _run_key(job_id: uuid.UUID) -> str:
    return f"run_matching:{job_id}"


async def _running(session: AsyncSession, job_id: uuid.UUID) -> str | None:
    """The task id of this job's run that has not finished, if any."""
    found = (
        await session.execute(
            select(BackgroundJob.id).where(
                BackgroundJob.dedupe_key == _run_key(job_id),
                BackgroundJob.state.notin_(("succeeded", "failed")),
            )
        )
    ).scalar_one_or_none()
    return str(found) if found is not None else None


def _given_by(readiness: Readiness) -> list[dict[str, Any]]:
    """Who gave each input, for the cycle's own record."""
    return [
        {
            "input": item.key,
            "completed_by": item.completed_by,
            "on_behalf_of": item.on_behalf_of,
        }
        for group in readiness.groups
        for item in group.items
        if item.completed_by is not None
    ]


async def start_run(
    session: AsyncSession, job: Job, *, actor_user_id: uuid.UUID | None, new_cycle: bool = False
) -> str:
    """Check again under the lock, freeze the inputs when due, start ONE run.
    Returns its task id. Raises `NotReady` and writes nothing when an input is
    missing.

    Two people pressing Run at once: the second waits on the SKILLS lock, finds
    the first one's run unfinished and gets its task id. A cycle is frozen when
    the job has none, when the person asked for a new one and the inputs did
    change, or when they changed before anybody was matched in the last one. So
    the first run to match somebody settles a cycle, and a failed one does not.
    """
    await locks.advisory_xact_lock(session, locks.SKILLS, job.id)
    await session.refresh(job)
    readiness = await check(session, job)
    if not readiness.ready:
        raise NotReady(readiness)
    running = await _running(session, job.id)
    if running is not None:
        return running
    cycle = await evaluation_cycles.current(session, job.id)
    handle: TaskHandle = await dispatch_once_after_commit(
        session, MATCHING_TASK, args=[str(job.id)], dedupe_key=_run_key(job.id),
        resource_type="job", resource_id=job.id,
    )
    if cycle is None or (
        readiness.inputs_changed
        and (new_cycle or not await evaluation_cycles.in_use(session, cycle))
    ):
        cycle = await evaluation_cycles.freeze(
            session, job, created_by=actor_user_id, task_id=handle.id,
            given_by=_given_by(readiness),
        )
    elif readiness.inputs_changed:
        await evaluation_cycles.note_change(session, cycle)
    await audit(
        session,
        tenant_id=job.tenant_id,
        actor_user_id=actor_user_id,
        action=ACTION_MATCHING_TRIGGERED,
        target_type="job",
        target_id=job.id,
        metadata={"task_id": handle.id, "cycle_version": cycle.version},
    )
    return handle.id


async def was_started_for(session: AsyncSession, job: Job, task_id: str) -> bool:
    """Whether `task_id` is a run of THIS job. Asked of the audit row written
    with the dispatch, filtered on the tenant as well as by RLS."""
    return (
        await session.execute(
            select(AuditLog.id)
            .where(
                AuditLog.tenant_id == job.tenant_id,
                AuditLog.action == ACTION_MATCHING_TRIGGERED,
                AuditLog.target_type == "job",
                AuditLog.target_id == str(job.id),
                AuditLog.metadata_json["task_id"].astext == task_id,
            )
            .limit(1)
        )
    ).scalar_one_or_none() is not None


# ── The runs that start by themselves ────────────────────────────────────────


async def cycle_for_new_resume(
    session: AsyncSession, job: Job
) -> evaluation_cycles.EvaluationCycle | None:
    """The cycle a freshly parsed resume is matched in, or None when it waits.

    None when the job has no cycle yet, when the last one was never used and is
    out of date (both start a full run if the job is ready, and that run reads
    this resume), and when the description or the skills changed since: the
    candidate applied to the new ones, so a person starts the new cycle.
    """
    cycle = await evaluation_cycles.current(session, job.id)
    changed = await evaluation_cycles.changed_since(session, job, cycle) if cycle else []
    if cycle is None or (changed and not await evaluation_cycles.in_use(session, cycle)):
        try:
            await start_run(session, job, actor_user_id=None)
        except NotReady:
            logger.info("matching.waiting_for_inputs job_id=%s", job.id)
        return None
    return None if {"job", "skills"} & set(changed) else cycle


def _waiting() -> Any:
    return select(Job).where(
        Job.ratified_at.is_not(None),
        Job.closed_at.is_(None),
        Job.archived_at.is_(None),
        ~exists().where(JobEvaluationCycle.job_id == Job.id),
    )


async def wake(session: AsyncSession, tenant_id: uuid.UUID) -> None:
    """An input was saved: after the commit, look again at the jobs waiting."""
    found = await session.execute(_waiting().where(Job.tenant_id == tenant_id).limit(1))
    if found.scalar_one_or_none() is not None:
        dispatch_after_commit(session, WAKE_TASK, args=[str(tenant_id)])


async def start_waiting(session: AsyncSession, tenant_id: uuid.UUID | None = None) -> int:
    """Start every waiting job whose inputs are now complete. Commits per job,
    so one job's lock is not held while the next is checked."""
    waiting = _waiting().order_by(Job.created_at, Job.id)
    if tenant_id is not None:
        waiting = waiting.where(Job.tenant_id == tenant_id)
    started = still_waiting = 0
    for job in (await session.execute(waiting)).scalars().all():
        try:
            await start_run(session, job, actor_user_id=None)
            started += 1
        except NotReady:
            # The checklist on the job says for what.
            still_waiting += 1
        except assessment_contract.ContractIntegrityError as exc:
            # One damaged job must not keep every other one waiting.
            logger.error("matching.waiting_contract_unreadable job_id=%s error=%s", job.id, exc)
        await session.commit()
    logger.info(
        "matching.waiting_started tenant_id=%s started=%d still_waiting=%d",
        tenant_id, started, still_waiting,
    )
    return started

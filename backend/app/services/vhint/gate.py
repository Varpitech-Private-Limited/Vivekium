"""When a V-HINT Analysis may be written, and what still stops one (D9).

The Analysis is written from two finished parts: the graded report and, for an
assessment that was monitored, the proctoring report. A monitoring concern is
shown in the Analysis and never holds it. Nothing else holds it either: a job
without locked V-HINT settings is analysed on the locked skills contract, and
the Analysis says what it was not told.

`blocked_by` names the missing part in a sentence a person can act on or wait
for, so "no report" always has a reason. `owed` finds the applications whose
two parts exist and whose Analysis does not; the nightly sweep orders them, and
a first failure orders one run of that sweep sooner (`RETRY_AFTER`). `given_up`
is where that ends: nothing orders those again until a person does.
"""
from __future__ import annotations

import uuid
from collections.abc import Iterable
from datetime import datetime, timedelta, timezone

from sqlalchemy import String, and_, cast, exists, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.assessment import AssessmentConversation, FunctionalSkillsReport
from app.models.background_job import STATE_FAILED, TERMINAL_STATES, BackgroundJob
from app.models.candidate import JobCandidateLink
from app.models.evaluation_cycle import JobEvaluationCycle
from app.models.proctoring import ProctoringReport, ProctoringSession
from app.models.vhint import JobVHintSettings, VHintAnalysis, VHintDecision
from app.services import evaluation_cycles

NOT_FINISHED = "The candidate has not finished the assessment yet."
BEING_GRADED = "The assessment is finished and is being graded."
PROCTORING_PENDING = "The assessment is graded. Its proctoring report is being prepared."
WRITING_FAILED = (
    "The V-HINT Analysis could not be written after several attempts. Locking the job's V-HINT "
    "settings, or changing them with a reason, orders it again."
)
PROCTORING_FAILED = (
    "The V-HINT Analysis could not be written, because the record of the assessment session could "
    "not be prepared. Contact support with the application reference, so that it can be ordered "
    "again."
)

TASK = "pickready.generate_vhint_analysis"
SWEEP = "pickready.release_held_assessments"
#: How long after its first failed run an Analysis is ordered once more. The
#: nightly sweep orders every later one.
RETRY_AFTER = timedelta(minutes=30)
#: The sweep's bounds: how recent a graded report must be, how many it orders
#: in one run, and how many recorded failures end the retries of one
#: application. A draft that keeps failing costs model calls each time; past
#: the bound its failed jobs stay visible and a person can order it again.
SWEEP_WINDOW = timedelta(days=7)
SWEEP_BATCH = 200
MAX_FAILURES = 6


def _proctoring_report_missing(link_id):
    """The application was monitored and its proctoring report does not exist."""
    return exists(
        select(ProctoringSession.id)
        .outerjoin(ProctoringReport, ProctoringReport.proctoring_session_id == ProctoringSession.id)
        .where(ProctoringSession.job_candidate_link_id == link_id, ProctoringReport.id.is_(None))
    )


async def blocked_by(session: AsyncSession, link_id: uuid.UUID) -> str | None:
    """The part still missing, as a sentence, or None when both exist."""
    graded = await session.scalar(
        select(FunctionalSkillsReport.id).where(
            FunctionalSkillsReport.job_candidate_link_id == link_id
        )
    )
    if graded is None:
        finished = await session.scalar(
            select(AssessmentConversation.id).where(
                AssessmentConversation.job_candidate_link_id == link_id,
                or_(
                    AssessmentConversation.completed_at.is_not(None),
                    AssessmentConversation.submit_reason.is_not(None),
                ),
            )
        )
        return NOT_FINISHED if finished is None else BEING_GRADED
    if await session.scalar(select(_proctoring_report_missing(link_id))):
        return PROCTORING_PENDING
    return None


def _runs(link_id):
    """The recorded runs of this application's Analysis."""
    return (
        BackgroundJob.kind == TASK,
        BackgroundJob.resource_type == "job_candidate_link",
        BackgroundJob.resource_id == cast(link_id, String),
    )


def _failures(link_id):
    """How many of those runs have failed."""
    return (
        select(func.count())
        .select_from(BackgroundJob)
        .where(*_runs(link_id), BackgroundJob.state == STATE_FAILED)
        .scalar_subquery()
    )


async def failed_before(session: AsyncSession, link_id: uuid.UUID) -> bool:
    return bool(await session.scalar(select(_failures(str(link_id)))))


async def given_up(
    session: AsyncSession, link_ids: Iterable[uuid.UUID]
) -> dict[uuid.UUID, str]:
    """The graded applications of these that no sweep orders any more, each with
    the sentence that says so. One a person has ordered again is not among them
    while its run is open. Read only for an application without a report."""
    link_id = FunctionalSkillsReport.job_candidate_link_id
    lost_session = _proctoring_report_missing(link_id)
    rows = await session.execute(
        select(link_id, lost_session).where(
            link_id.in_(list(link_ids)),
            or_(
                FunctionalSkillsReport.synthesized_at < datetime.now(timezone.utc) - SWEEP_WINDOW,
                and_(~lost_session, _failures(link_id) >= MAX_FAILURES),
            ),
            ~exists(
                select(BackgroundJob.id).where(
                    *_runs(link_id), BackgroundJob.state.not_in(TERMINAL_STATES)
                )
            ),
        )
    )
    return {link: PROCTORING_FAILED if lost else WRITING_FAILED for link, lost in rows}


async def reason_without_analysis(session: AsyncSession, link_id: uuid.UUID) -> str | None:
    """Why an application has no Analysis, for a reader: the missing part, or
    that the retries ended. None while one is simply being written."""
    ended = await given_up(session, [link_id])
    return ended.get(link_id) or await blocked_by(session, link_id)


async def owed(session: AsyncSession, *, tenant_id: uuid.UUID | None = None) -> list[uuid.UUID]:
    """Applications ready for an Analysis of their own settings, without one.

    One a hiring manager has decided on keeps the Analysis it was decided on.
    """
    link_id = FunctionalSkillsReport.job_candidate_link_id
    version = evaluation_cycles.settings_version()
    query = (
        select(link_id)
        .join(JobCandidateLink, JobCandidateLink.id == link_id)
        .outerjoin(
            JobEvaluationCycle, JobEvaluationCycle.id == JobCandidateLink.evaluation_cycle_id
        )
        .outerjoin(JobVHintSettings, JobVHintSettings.job_id == FunctionalSkillsReport.job_id)
        .where(
            FunctionalSkillsReport.synthesized_at >= datetime.now(timezone.utc) - SWEEP_WINDOW,
            ~exists(
                select(VHintAnalysis.id).where(
                    and_(
                        VHintAnalysis.job_candidate_link_id == link_id,
                        VHintAnalysis.settings_version == version,
                    )
                )
            ),
            ~exists(select(VHintDecision.id).where(VHintDecision.job_candidate_link_id == link_id)),
            ~_proctoring_report_missing(link_id),
            _failures(link_id) < MAX_FAILURES,
        )
        .order_by(FunctionalSkillsReport.synthesized_at)
        .limit(SWEEP_BATCH)
    )
    if tenant_id is not None:
        query = query.where(FunctionalSkillsReport.tenant_id == tenant_id)
    return list((await session.execute(query)).scalars().all())

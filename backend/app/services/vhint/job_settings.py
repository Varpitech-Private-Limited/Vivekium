"""Job settings for the V-HINT Analysis and the one-way lock (plan step 2).

V-08 and V-28: HR approves the job before publication (unchanged, J-10 to
J-12); the hiring manager confirms and LOCKS the grade, the five outcomes and
so the emphasis and weighting (V-38 derives both from the grade). Once locked:

* the lock never comes off (the database trigger refuses it too);
* a change to the grade or the outcomes needs a logged reason, and writes a
  new version and one insert-only change row in the same transaction. The
  caller then re-runs the analysis for candidates not yet decided;
* the fact requirements (pay range, joining window, work mode and location)
  are not part of the lock: they feed facts, which are never graded (V-10).
  The lock still needs the pay range set (V-55);
* the Join and Stay inputs (`join_stay_json`, V-55) ARE part of the lock: the
  lock needs every required one, and a change after lock is a new version
  with a reason, like the grade and the outcomes;
* an attached KPI or KRA file (`kpi_file_key`, spec section 6) is read by the
  outcome suggestion and deleted at the lock: the questionnaire is built from
  the locked five, never from the file.
"""
from __future__ import annotations

import logging
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import exists, select
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from app.models.assessment import FunctionalSkillsReport
from app.models.job import Job
from app.models.vhint import JobVHintSettings, JobVHintSettingsChange, VHintDecision
from app.services import job_team, object_storage
from app.services.video import storage as video_storage
from app.services.vhint import join_stay, spec
from app.services.vhint.text_rules import EM_DASH, word_count

logger = logging.getLogger(__name__)

#: The job role that owes these settings.
HIRING_MANAGER = "hiring_manager"

_UNSET = object()


class SettingsRefused(ValueError):
    """A settings write the rules refuse. The message is the server's sentence."""


@dataclass
class SettingsInput:
    job_grade: str | None | object = _UNSET
    outcomes: list[dict[str, Any]] | object = _UNSET
    pay_min_inr: int | None | object = _UNSET
    pay_max_inr: int | None | object = _UNSET
    joining_window_days: int | None | object = _UNSET
    work_mode: str | None | object = _UNSET
    work_location: str | None | object = _UNSET
    #: A partial patch, merged by `join_stay.merge_inputs`.
    join_stay: dict[str, Any] | None | object = _UNSET
    reason: str | None = None


async def get(session: AsyncSession, job_id: uuid.UUID) -> JobVHintSettings | None:
    return (
        await session.execute(select(JobVHintSettings).where(JobVHintSettings.job_id == job_id))
    ).scalars().first()


def report_version(row: JobVHintSettings | None) -> int:
    """The settings version an Analysis is written against. 0 is a job whose
    settings were never locked: it is analysed on the locked skills contract
    alone, and once the settings are locked it is analysed again as version 1
    or later, instead of finding the earlier row and stopping there."""
    return row.version if row is not None and row.locked_at is not None else 0


def clean_outcomes(raw: list[dict[str, Any]]) -> list[dict[str, str]]:
    """Validate and number the outcomes. At most five; five are needed to lock."""
    if len(raw) > spec.OUTCOME_COUNT:
        raise SettingsRefused(f"A job has exactly {spec.OUTCOME_COUNT} performance outcomes.")
    cleaned: list[dict[str, str]] = []
    for index, outcome in enumerate(raw):
        text = str(outcome.get("text") or "").strip()
        source = str(outcome.get("source") or "edited")
        if not text:
            raise SettingsRefused("Each performance outcome needs a short description.")
        if word_count(text) > spec.OUTCOME_MAX_WORDS:
            raise SettingsRefused(
                f"Keep each performance outcome to {spec.OUTCOME_MAX_WORDS} words or fewer."
            )
        if EM_DASH in text:
            raise SettingsRefused("Remove the long dash from the outcome.")
        if source not in spec.OUTCOME_SOURCES:
            raise SettingsRefused("Unknown outcome source.")
        cleaned.append({"id": f"o{index + 1}", "text": text, "source": source})
    return cleaned


def _locked_view(row: JobVHintSettings) -> dict[str, Any]:
    return {
        "job_grade": row.job_grade,
        "outcomes": list(row.outcomes_json or []),
        "join_stay": dict(row.join_stay_json or {}),
    }


async def save(
    session: AsyncSession, *, job: Job, user_id: uuid.UUID | None, change: SettingsInput
) -> tuple[JobVHintSettings, bool]:
    """Write the settings. Returns (row, versioned): `versioned` is True when a
    locked grade or outcome set changed, so the caller re-runs the analysis."""
    row = await get(session, job.id)
    if row is None:
        row = JobVHintSettings(
            tenant_id=job.tenant_id, job_id=job.id, version=1, outcomes_json=[], join_stay_json={}
        )
        session.add(row)

    if change.job_grade is not _UNSET and change.job_grade is not None and change.job_grade not in spec.JOB_GRADES:
        raise SettingsRefused("Choose a job level: Entry Level, Junior, Managerial, Leadership or CXO.")
    if change.work_mode is not _UNSET and change.work_mode is not None and change.work_mode not in spec.WORK_MODES:
        raise SettingsRefused("Choose a work mode: Work from office, Work from home or Hybrid.")
    for name in ("pay_min_inr", "pay_max_inr", "joining_window_days"):
        value = getattr(change, name)
        if value is not _UNSET and value is not None and value < 0:
            raise SettingsRefused("Amounts and days cannot be negative.")
    low = row.pay_min_inr if change.pay_min_inr is _UNSET else change.pay_min_inr
    high = row.pay_max_inr if change.pay_max_inr is _UNSET else change.pay_max_inr
    if low is not None and high is not None and low > high:
        raise SettingsRefused("The lower end of the pay range is above the upper end.")

    for name in ("pay_min_inr", "pay_max_inr", "joining_window_days", "work_mode", "work_location"):
        value = getattr(change, name)
        if value is not _UNSET:
            setattr(row, name, (value.strip() or None) if isinstance(value, str) else value)

    new_grade = row.job_grade if change.job_grade is _UNSET else change.job_grade
    # The level decides the assessment budget grade; derive it here, the one
    # writer of the level. Once candidates have started, the budget they were
    # given is frozen (D5), so a level that would change it is refused.
    budget = spec.ASSESSMENT_GRADE_FOR_LEVEL.get(new_grade or "")
    if budget is not None and budget != job.assessment_grade:
        from app.services import assessment_contract, locks

        await locks.advisory_xact_lock(session, locks.SKILLS, job.id)
        try:
            await assessment_contract.require_unlocked(session, job.id)
        except assessment_contract.SkillsLocked as exc:
            raise SettingsRefused(exc.detail) from None
        job.assessment_grade = budget
    new_outcomes = (
        list(row.outcomes_json or []) if change.outcomes is _UNSET else clean_outcomes(change.outcomes)
    )
    current_join_stay = dict(row.join_stay_json or {})
    try:
        new_join_stay = (
            current_join_stay if change.join_stay is _UNSET or change.join_stay is None
            else join_stay.merge_inputs(current_join_stay, change.join_stay)
        )
    except join_stay.JoinStayRefused as exc:
        raise SettingsRefused(str(exc)) from None
    locked_changed = (
        new_grade != row.job_grade
        or new_outcomes != list(row.outcomes_json or [])
        or new_join_stay != current_join_stay
    )
    versioned = False
    if locked_changed and row.locked_at is not None:
        reason = (change.reason or "").strip()
        if not reason:
            raise SettingsRefused(
                "The settings are locked. A change needs a reason, and it starts a new version."
            )
        if word_count(reason) > spec.CHANGE_REASON_WORD_LIMIT or EM_DASH in reason:
            raise SettingsRefused(
                f"Keep the reason to {spec.CHANGE_REASON_WORD_LIMIT} words, without a long dash."
            )
        if new_grade is None or len(new_outcomes) != spec.OUTCOME_COUNT:
            raise SettingsRefused(
                f"Locked settings keep a job level and exactly {spec.OUTCOME_COUNT} outcomes."
            )
        # A job locked before Join and Stay may carry none; once added, the
        # inputs stay complete.
        missing = join_stay.missing_for_lock(new_join_stay, row.pay_min_inr, row.pay_max_inr)
        if new_join_stay and missing:
            raise SettingsRefused(join_stay.lock_refusal(missing))
        before = _locked_view(row)
        row.job_grade = new_grade
        row.outcomes_json = new_outcomes
        row.join_stay_json = new_join_stay
        session.add(
            JobVHintSettingsChange(
                tenant_id=job.tenant_id,
                job_id=job.id,
                from_version=row.version,
                to_version=row.version + 1,
                reason=reason,
                changed_by=user_id,
                before_json=before,
                after_json=_locked_view(row),
            )
        )
        row.version += 1
        versioned = True
    else:
        row.job_grade = new_grade
        row.outcomes_json = new_outcomes
        row.join_stay_json = new_join_stay
    row.updated_at = datetime.now(timezone.utc)
    await session.flush()
    return row, versioned


async def lock(session: AsyncSession, *, job: Job, user_id: uuid.UUID | None) -> JobVHintSettings:
    """Confirm and lock. One-way: a locked row is refused a second lock."""
    row = await get(session, job.id)
    if row is None or row.job_grade is None or len(row.outcomes_json or []) != spec.OUTCOME_COUNT:
        raise SettingsRefused(
            f"Set the job level and exactly {spec.OUTCOME_COUNT} performance outcomes before locking."
        )
    if row.locked_at is not None:
        raise SettingsRefused("The settings are already locked.")
    missing = join_stay.missing_for_lock(row.join_stay_json, row.pay_min_inr, row.pay_max_inr)
    if missing:
        raise SettingsRefused(join_stay.lock_refusal(missing))
    row.locked_at = datetime.now(timezone.utc)
    row.locked_by = user_id
    # Nobody holds the seat these settings belong to: the record says so.
    row.locked_on_behalf_of = (
        None if await job_team.active_holders(session, job.id, HIRING_MANAGER) else HIRING_MANAGER
    )
    row.updated_at = row.locked_at
    await discard_kpi_file(row)
    await session.flush()
    return row


async def discard_kpi_file(row: JobVHintSettings) -> None:
    """Delete the attached KPI or KRA file (spec section 6, step 4). A store
    failure is logged and keeps the key, so the job-closure purge deletes it."""
    if row.kpi_file_key is None:
        return
    try:
        gone = await run_in_threadpool(video_storage.delete_verified, row.kpi_file_key)
    except object_storage.ObjectStorageError as exc:
        logger.warning("vhint.kpi_delete_failed job_id=%s error=%s", row.job_id, type(exc).__name__)
        return
    if gone:
        row.kpi_file_key = None
    else:
        logger.warning("vhint.kpi_delete_unconfirmed job_id=%s", row.job_id)


async def undecided_links(session: AsyncSession, job_id: uuid.UUID) -> list[uuid.UUID]:
    """Applications with a written report and no decision yet: the ones a lock
    or a settings change (re)analyses (spec section 5)."""
    return list(
        (
            await session.execute(
                select(FunctionalSkillsReport.job_candidate_link_id).where(
                    FunctionalSkillsReport.job_id == job_id,
                    ~exists().where(
                        VHintDecision.job_candidate_link_id
                        == FunctionalSkillsReport.job_candidate_link_id
                    ),
                )
            )
        ).scalars().all()
    )


def as_view(row: JobVHintSettings | None) -> dict[str, Any]:
    """Settings for the portal. Pay and days are the employer's own inputs on
    their own form, not an assessment; no grade or score is here."""
    if row is None:
        return {
            "job_grade": None, "emphasis": None, "outcomes": [],
            "pay_min_inr": None, "pay_max_inr": None, "joining_window_days": None,
            "work_mode": None, "work_location": None,
            "lock_status": spec.NOT_LOCKED, "locked_at": None, "join_stay": {},
            "kpi_file_attached": False,
        }
    return {
        "job_grade": row.job_grade,
        "emphasis": spec.EMPHASIS.get(row.job_grade or ""),
        "outcomes": list(row.outcomes_json or []),
        "pay_min_inr": row.pay_min_inr,
        "pay_max_inr": row.pay_max_inr,
        "joining_window_days": row.joining_window_days,
        "work_mode": row.work_mode,
        "work_location": row.work_location,
        "lock_status": spec.LOCKED if row.locked_at else spec.NOT_LOCKED,
        "locked_at": row.locked_at,
        "join_stay": dict(row.join_stay_json or {}),
        "kpi_file_attached": row.kpi_file_key is not None,
    }

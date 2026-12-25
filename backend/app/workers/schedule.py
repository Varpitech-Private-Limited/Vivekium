"""Timed work: the nightly sweeps, and one-time schedules for work that is due.

CLOUD_WORKLOADS group 4. A sweep every 5 or 15 minutes keeps the database awake
for ever, and the database's awake hours are the largest idle cost. So timed
work has exactly two shapes:

  NIGHTLY. Every sweep in `SCHEDULE` runs once a night, in one window
  (`NIGHTLY_EXPRESSION`, India time). One exception, owner decision W-38
  (2026-12-16): the outbox check `sweep_background_jobs` runs hourly in
  working hours (`WORKING_HOURS_EXPRESSION`), so lost work is found within
  an hour while people use the product and the database still pauses at
  night. The sweeps are idempotent repairs that
  ask the TABLE and do nothing when there is nothing to repair, so running
  them late is safe. A failure inside the day is the queue's business: a
  message that keeps failing is redriven and then dead-lettered, and the
  dead-letter alarm pages within minutes.

  ONE-TIME. Work that is due at a known moment (a reminder, a grace that runs
  out) gets an EventBridge Scheduler one-time schedule created by the code at
  the moment it becomes known (`schedule_once_after_commit`). It sends the
  sweep's own payload to the data-duties queue at the due moment and deletes
  itself afterwards. Nothing exists, and nothing costs, while nothing is due.

WHY THE NIGHTLY LIST LIVES HERE AND NOT ONLY IN TERRAFORM
---------------------------------------------------------
A schedule entry and a task registration have to agree, and this codebase has
paid for them disagreeing: a beat entry fired `pickready.probe_llm_models`
every hour for a whole release after the module it imported was deleted.
`tests/test_task_registry.py` asserts every entry names a registered task, and
`tests/test_schedule_parity.py` asserts `infra/modules/schedules` has exactly
one nightly rule per entry, so neither half can be edited alone.
"""
from __future__ import annotations

import json
import logging
import threading
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any

from app.core.config import get_settings

logger = logging.getLogger(__name__)

#: 02:00 India time, every night. Mirrored by `infra/modules/schedules`.
NIGHTLY_EXPRESSION = "cron(0 2 * * ? *)"
NIGHTLY_TIMEZONE = "Asia/Kolkata"
#: Hourly from 08:00 to 21:00 India time (W-38). Mirrored by `infra/modules/schedules`.
WORKING_HOURS_EXPRESSION = "cron(0 8-21 * * ? *)"
#: 03:00 India time on Sundays: less often than nightly, for work that costs a
#: model call per case (the drift check, Humalligence O4). Mirrored by
#: `infra/modules/schedules`.
WEEKLY_EXPRESSION = "cron(0 3 ? * SUN *)"

#: A one-time schedule fires this long after the moment it was asked for, so
#: the row it is about is past its bound by the time the sweep reads it.
ONE_TIME_MARGIN = timedelta(minutes=1)


@dataclass(frozen=True)
class ScheduledTask:
    task: str
    why: str
    expression: str = NIGHTLY_EXPRESSION

    @property
    def rule(self) -> str:
        """The schedule's name in its group, derived the same way Terraform
        derives it: `pickready.sweep_background_jobs` is `sweep-background-jobs`."""
        return self.task.removeprefix("pickready.").replace("_", "-")


SCHEDULE: tuple[ScheduledTask, ...] = (
    ScheduledTask(
        task="pickready.sweep_background_jobs",
        why=(
            "The outbox check. The queue redrives a failing message and the "
            "dead-letter alarm reports it; this finds a job row nothing is "
            "working on, fails one past its bound with a stated class, and "
            "purges old terminal rows."
        ),
        expression=WORKING_HOURS_EXPRESSION,
    ),
    ScheduledTask(
        task="pickready.refresh_dashboard_views",
        why=(
            "Keeps `dashboard_job_metrics` no staler than a day. No screen "
            "reads the view today (the dashboard reads the live tables), so a "
            "refresh queued after every change would be machinery for nobody."
        ),
    ),
    ScheduledTask(
        task="pickready.reconcile_job_setup",
        why=(
            "Repairs a skills draft that never landed or never reported back. "
            "Never selects a job whose skills a person emptied."
        ),
    ),
    ScheduledTask(
        task="pickready.reconcile_queued_emails",
        why=(
            "Re-dispatches a queued email whose send was lost after its "
            "request committed. The send worker's atomic claim makes a "
            "re-dispatch of a merely slow row a no-op."
        ),
    ),
    ScheduledTask(
        task="pickready.reconcile_mailboxes",
        why=(
            "The safety net behind mailbox push notifications: re-reads every "
            "connected mailbox from its stored cursor (a missed or dropped "
            "notification loses nothing) and renews push subscriptions before "
            "they lapse. Idempotent: a message already seen is a no-op."
        ),
    ),
    ScheduledTask(
        task="pickready.remind_unsaved_skills",
        why=(
            "The nightly check behind the one-time schedule set when a skills "
            "draft lands. Once per job, latched on the job row."
        ),
    ),
    ScheduledTask(
        task="pickready.reconcile_proctoring_sessions",
        why=(
            "Settles abandoned sessions, re-orders a report that never "
            "arrived, and re-queues one whose task was lost."
        ),
    ),
    ScheduledTask(
        task="pickready.reconcile_interviews",
        why=(
            "Ends an interview whose time is over. The nightly check behind "
            "the one-time schedule each interview sets at its deadline."
        ),
    ),
    ScheduledTask(
        task="pickready.release_held_assessments",
        why=(
            "A completed conversation with no report. Dispatched when credits "
            "are granted; this is the check for a dispatch that never arrived "
            "or a run that failed past its attempts."
        ),
    ),
    ScheduledTask(
        task="pickready.reconcile_assessment_credits",
        why="Settles abandoned assessments and their credits on the shared clock.",
    ),
    ScheduledTask(
        task="pickready.reconcile_project_intake",
        why=(
            "Retries verified deletion of temporary project originals and "
            "re-dispatches projects whose processing was lost."
        ),
    ),
    ScheduledTask(
        task="pickready.purge_assessment_media",
        why=(
            "Owner decision D4: a recording is purged at the earlier of its "
            "stored purge date and its job's closure purge, HEAD-confirmed."
        ),
    ),
    ScheduledTask(
        task="pickready.purge_closed_job_assessments",
        why=(
            "Change request 22: a closed job's assessment data is withheld for "
            "thirty days and then deleted. Late and twice are both safe."
        ),
    ),
    ScheduledTask(
        task="pickready.erase_archived_tenant_objects",
        why=(
            "W-43: a deleted company is archived and its stored files are "
            "erased once the retention window passes, HEAD-confirmed."
        ),
    ),
    ScheduledTask(
        task="pickready.reconcile_candidate_erasures",
        why=(
            "Finishes every erasure whose stored objects are not yet deleted, "
            "and never gives up on one."
        ),
    ),
    ScheduledTask(
        task="pickready.reconcile_context_index",
        why=(
            "Indexes documents that have text and no chunk rows, so a lost "
            "dispatch never leaves a resume invisible to retrieval."
        ),
    ),
    ScheduledTask(
        task="pickready.repair_semantic_index",
        why=(
            "Re-embeds chunks that exist and are not searchable by meaning: a "
            "NULL, retired or wrong-width vector. Capped by "
            "retrieval_repair_sweep_batch; 0 pauses it."
        ),
    ),
    ScheduledTask(
        task="pickready.purge_proctoring_events",
        why=(
            "Deletes nothing while `proctoring_event_retention_days` is zero, "
            "which is the platform's current posture."
        ),
    ),
    ScheduledTask(
        task="pickready.sweep_consent_lifecycle",
        why=(
            "Consent renewal, the final warning and the inactivity rule. Every "
            "window is counted in days or months; erasure stays gated on "
            "`consent_auto_deletion_enabled`."
        ),
    ),
    ScheduledTask(
        task="pickready.sweep_bgv_reminders",
        why=(
            "The day-3 chase for an employer who has not answered a "
            "verification request, once per row."
        ),
    ),
    ScheduledTask(
        task="pickready.sweep_bgv_runs",
        why=(
            "V-12: the day 3 and 6 requests, the reply notices and the day 8 "
            "summary. The nightly check behind the one-time schedules a run "
            "and a reply set."
        ),
    ),
    ScheduledTask(
        task="pickready.report_ai_health",
        why=(
            "Humalligence O2: the last day's AI health report, read only. Each "
            "breached threshold logs ai.health, the line the alarm watches; a "
            "command run by hand never reached that log."
        ),
    ),
    ScheduledTask(
        task="pickready.check_ai_drift",
        why=(
            "Humalligence O4: re-grades the fixed synthetic drift set and logs "
            "ai.drift when agreement with the stored run falls below the "
            "threshold. Weekly; does nothing while ai_drift_check_enabled is off."
        ),
        expression=WEEKLY_EXPRESSION,
    ),
    ScheduledTask(
        task="pickready.expire_credit_lots",
        why=(
            "Change request 25: writes the ledger debit for a credit lot past "
            "its expiry, for the account nobody is looking at."
        ),
    ),
)

RULE_NAMES: tuple[str, ...] = tuple(entry.rule for entry in SCHEDULE)


def by_rule(rule: str) -> ScheduledTask:
    for entry in SCHEDULE:
        if entry.rule == rule:
            return entry
    raise KeyError(rule)


# -- One-time schedules ------------------------------------------------------


class ScheduleError(RuntimeError):
    """A one-time schedule could not be created. Raised, never swallowed."""


@dataclass(frozen=True)
class RecordedSchedule:
    name: str
    task: str
    at: datetime


_recorded: list[RecordedSchedule] = []
_recorded_lock = threading.Lock()
_client: Any = None


def _scheduler_client():
    global _client
    if _client is None:
        import boto3
        from botocore.config import Config

        _client = boto3.client(
            "scheduler",
            region_name=get_settings().aws_region,
            config=Config(
                connect_timeout=5,
                read_timeout=10,
                retries={"max_attempts": 2, "mode": "standard"},
            ),
        )
    return _client


def schedule_once(task: str, at: datetime) -> str:
    """Run the sweep `task` once, `ONE_TIME_MARGIN` after `at`. Returns the
    schedule's name.

    The backend is the dispatch backend (`aws`, `local`, `record`), so the two
    can never disagree about whether work runs. The payload is the dispatch
    wire format with an empty `run_id`, exactly what a nightly rule sends.
    """
    from app.workers import dispatch
    from app.workers.registry import resolve

    spec = resolve(task)
    now = datetime.now(timezone.utc)
    due = max(at.astimezone(timezone.utc), now) + ONE_TIME_MARGIN
    # 32 hex characters keep the longest task name inside the 64-character limit.
    name = f"{spec.name.removeprefix('pickready.').replace('_', '-')}-{uuid.uuid4().hex}"[:64]
    mode = dispatch.backend()

    if mode == dispatch.BACKEND_RECORD:
        with _recorded_lock:
            _recorded.append(RecordedSchedule(name=name, task=spec.name, at=due))
        logger.info("schedule.once_recorded task=%s at=%s", spec.name, due.isoformat())
        return name

    if mode == dispatch.BACKEND_LOCAL:
        timer = threading.Timer(
            (due - now).total_seconds(), dispatch.dispatch, args=(spec.name,)
        )
        timer.daemon = True
        timer.start()
        logger.info("schedule.once_local task=%s at=%s", spec.name, due.isoformat())
        return name

    settings = get_settings()
    missing = [
        setting
        for setting in ("schedule_group_name", "scheduler_role_arn", "schedule_target_arn")
        if not getattr(settings, setting)
    ]
    if missing:
        raise ScheduleError(f"one-time schedules need {', '.join(missing)}")
    try:
        _scheduler_client().create_schedule(
            Name=name,
            GroupName=settings.schedule_group_name,
            ScheduleExpression=f"at({due:%Y-%m-%dT%H:%M:%S})",
            ScheduleExpressionTimezone="UTC",
            FlexibleTimeWindow={"Mode": "OFF"},
            ActionAfterCompletion="DELETE",
            Target={
                "Arn": settings.schedule_target_arn,
                "RoleArn": settings.scheduler_role_arn,
                "Input": json.dumps(dispatch.payload_for("", spec, (), {})),
            },
        )
    except Exception as exc:  # noqa: BLE001 -- re-raised as ScheduleError below
        logger.exception("schedule.once_failed task=%s", spec.name)
        raise ScheduleError(f"could not schedule {spec.name}: {type(exc).__name__}") from exc
    logger.info("schedule.once_created task=%s name=%s at=%s", spec.name, name, due.isoformat())
    return name


def schedule_once_after_commit(session: Any, task: str, at: datetime) -> None:
    """`schedule_once` once `session`'s transaction COMMITS.

    A rolled-back transaction schedules nothing. A failure after the commit is
    logged at ERROR by `core/after_commit` and never raised out of `commit()`;
    the nightly rule for the same sweep is the check behind it.
    """
    from app.core.after_commit import on_commit

    on_commit(
        session,
        lambda: schedule_once(task, at),
        label=f"schedule_once task={task} at={at.isoformat()}",
    )


def recorded() -> list[RecordedSchedule]:
    """Only meaningful under the `record` backend. For tests."""
    with _recorded_lock:
        return list(_recorded)


def clear_recorded() -> None:
    with _recorded_lock:
        _recorded.clear()

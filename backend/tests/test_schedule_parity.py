"""The Python schedule and `infra/modules/schedules` must agree.

WHY THIS TEST EXISTS
--------------------
`app/workers/schedule.py` is the source of truth for the nightly sweeps, and
`infra/modules/schedules` mirrors it as EventBridge Scheduler rules. Two copies
of one fact stay honest only when something compares them. The two halves fail
differently and both matter:

  A rule in Terraform with no entry in Python fires a task name the
  application may not have, every night, for ever, with nobody reading it.

  An entry in Python with no rule in Terraform is a sweep that NEVER RUNS, and
  that one is silent by construction: a reconciliation sweep with nothing to
  repair and one that never ran produce the same empty log.

It also pins the cost rule of CLOUD_WORKLOADS group 4: nothing runs more often
than nightly, because a 5 or 15 minute sweep keeps the database awake for ever.
Work that is due at a known moment uses a one-time schedule instead, and the
tests at the bottom pin what `schedule_once` sends.

It parses the Terraform rather than a plan: a plan needs an AWS account, and
this has to hold in CI with no credentials at all.
"""
from __future__ import annotations

import json
import pathlib
import re
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from app.core.config import Settings
from app.workers import dispatch, schedule
from app.workers.schedule import (
    NIGHTLY_EXPRESSION,
    NIGHTLY_TIMEZONE,
    SCHEDULE,
    WEEKLY_EXPRESSION,
    WORKING_HOURS_EXPRESSION,
)

REPO = pathlib.Path(__file__).resolve().parents[2]
MODULE = REPO / "infra" / "modules" / "schedules"
FUNCTIONS = REPO / "infra" / "modules" / "functions"


def _source(folder: pathlib.Path) -> str:
    return "\n".join(path.read_text(encoding="utf-8") for path in sorted(folder.glob("*.tf")))


def _terraform_nightly() -> set[str]:
    match = re.search(r"nightly\s*=\s*toset\(\[(.*?)\]\)", _source(MODULE), re.S)
    assert match, "infra/modules/schedules: the `nightly` task list moved or changed shape"
    return set(re.findall(r'"([\w.]+)"', match.group(1)))


def test_every_nightly_sweep_has_its_rule_and_every_rule_its_sweep() -> None:
    terraform = _terraform_nightly()
    python = {entry.task for entry in SCHEDULE}
    assert terraform, "no tasks parsed: a parser that matches nothing passes by vacuum"

    missing_in_terraform = sorted(python - terraform)
    assert not missing_in_terraform, (
        f"infra/modules/schedules has no rule for {missing_in_terraform}. Those "
        "sweeps would never run."
    )
    missing_in_python = sorted(terraform - python)
    assert not missing_in_python, (
        f"infra/modules/schedules schedules {missing_in_python}, which "
        "app/workers/schedule.py does not declare."
    )
    assert len(SCHEDULE) == len(python), "a task is scheduled twice"


def test_nothing_runs_more_often_than_nightly() -> None:
    """Except the outbox check, hourly in India working hours (W-38). The
    drift check runs weekly, less often than nightly (Humalligence O4)."""
    source = _source(MODULE)
    assert "rate(" not in source, "a rate() rule is a sweep that keeps the database awake"
    expressions = re.findall(r"schedule_expression\s*=\s*(.+)", source)
    assert expressions == [
        f'contains(local.working_hours, each.key) ? "{WORKING_HOURS_EXPRESSION}" : '
        f'contains(local.weekly, each.key) ? "{WEEKLY_EXPRESSION}" : "{NIGHTLY_EXPRESSION}"'
    ], expressions
    match = re.search(r"working_hours\s*=\s*toset\(\[(.*?)\]\)", source, re.S)
    assert match, "infra/modules/schedules: the `working_hours` list moved or changed shape"
    working = {entry.task for entry in SCHEDULE if entry.expression == WORKING_HOURS_EXPRESSION}
    assert set(re.findall(r'"([\w.]+)"', match.group(1))) == working
    assert working == {"pickready.sweep_background_jobs"}, "only the outbox check runs by day"
    match = re.search(r"weekly\s*=\s*toset\(\[(.*?)\]\)", source, re.S)
    assert match, "infra/modules/schedules: the `weekly` list moved or changed shape"
    weekly = {entry.task for entry in SCHEDULE if entry.expression == WEEKLY_EXPRESSION}
    assert set(re.findall(r'"([\w.]+)"', match.group(1))) == weekly
    # Weekly is LESS often than nightly; only the drift check needs it (O4).
    assert weekly == {"pickready.check_ai_drift"}
    assert re.fullmatch(r"cron\(0 \d+ \? \* (MON|TUE|WED|THU|FRI|SAT|SUN) \*\)", WEEKLY_EXPRESSION)
    assert {entry.expression for entry in SCHEDULE} == {
        NIGHTLY_EXPRESSION, WORKING_HOURS_EXPRESSION, WEEKLY_EXPRESSION,
    }
    assert WORKING_HOURS_EXPRESSION == "cron(0 8-21 * * ? *)"
    zones = re.findall(r'schedule_expression_timezone\s*=\s*"([^"]+)"', source)
    assert zones == [NIGHTLY_TIMEZONE], zones
    assert re.fullmatch(r"cron\(0 \d+ \* \* \? \*\)", NIGHTLY_EXPRESSION), (
        f"{NIGHTLY_EXPRESSION} is not once a day"
    )


def test_the_rule_names_are_derived_the_same_way_on_both_sides() -> None:
    assert 'replace(trimprefix(each.key, "pickready."), "_", "-")' in _source(MODULE)
    rules = [entry.rule for entry in SCHEDULE]
    assert len(set(rules)) == len(rules)
    for rule in rules:
        assert re.fullmatch(r"[a-z0-9-]{1,64}", rule), rule


def test_every_scheduled_sweep_carries_a_reason() -> None:
    """A sweep nobody can justify is a sweep nobody will delete."""
    for entry in SCHEDULE:
        assert len(entry.why.split()) >= 8, f"{entry.rule} has no real reason recorded"


def test_the_client_role_names_match_the_functions_module() -> None:
    """infra/production grants `vivekium-wl-<function name>`; that is only the
    role's name while the functions module names both the same way."""
    source = _source(FUNCTIONS)
    assert 'function_name = "${var.name_prefix}-${each.key}"' in source
    assert 'name                 = substr("vivekium-wl-${var.name_prefix}-${each.key}", 0, 64)' in source
    production = (REPO / "infra" / "production" / "main.tf").read_text(encoding="utf-8")
    assert '"vivekium-wl-${module.functions.functions[k].name}"' in production


def test_the_functions_receive_the_schedule_environment() -> None:
    """Without it every one-time schedule is refused and only the nightly check runs."""
    production = (REPO / "infra" / "production" / "main.tf").read_text(encoding="utf-8")
    functions_call = production.split('module "functions" {', 1)[1].split("\n}", 1)[0]
    assert "module.schedules.function_environment" in functions_call

def test_the_function_environment_names_real_settings() -> None:
    outputs = (MODULE / "outputs.tf").read_text(encoding="utf-8")
    block = outputs[outputs.index('output "function_environment"') :]
    names = set(re.findall(r"^\s*([A-Z_]+)\s*=", block, re.M))
    assert names == {"SCHEDULE_GROUP_NAME", "SCHEDULER_ROLE_ARN", "SCHEDULE_TARGET_ARN"}
    example = (REPO / ".env.example").read_text(encoding="utf-8")
    for name in names:
        assert name.lower() in Settings.model_fields, name
        assert f"\n{name}=" in example, f"{name} is not in .env.example"


# -- schedule_once ----------------------------------------------------------


class _FakeScheduler:
    def __init__(self) -> None:
        self.calls: list[dict] = []

    def create_schedule(self, **kwargs) -> dict:
        self.calls.append(kwargs)
        return {"ScheduleArn": "arn"}


def _aws(monkeypatch, **settings) -> _FakeScheduler:
    fake = _FakeScheduler()
    monkeypatch.setattr(dispatch, "backend", lambda: dispatch.BACKEND_AWS)
    monkeypatch.setattr(schedule, "_scheduler_client", lambda: fake)
    values = {
        "schedule_group_name": "vivekium",
        "scheduler_role_arn": "arn:aws:iam::111122223333:role/vivekium-wl-vivekium-scheduler",
        "schedule_target_arn": "arn:aws:sqs:ap-south-1:111122223333:vivekium-data-duties",
        "aws_region": "ap-south-1",
    }
    values.update(settings)
    monkeypatch.setattr(schedule, "get_settings", lambda: SimpleNamespace(**values))
    return fake


def test_a_one_time_schedule_sends_the_sweep_payload_and_deletes_itself(monkeypatch) -> None:
    fake = _aws(monkeypatch)
    at = datetime.now(timezone.utc) + timedelta(hours=48)
    name = schedule.schedule_once("pickready.remind_unsaved_skills", at)

    (call,) = fake.calls
    assert call["Name"] == name and len(name) <= 64
    assert name.startswith("remind-unsaved-skills-")
    assert call["GroupName"] == "vivekium"
    assert call["ActionAfterCompletion"] == "DELETE"
    assert call["ScheduleExpressionTimezone"] == "UTC"
    due = (at + schedule.ONE_TIME_MARGIN).strftime("%Y-%m-%dT%H:%M:%S")
    assert call["ScheduleExpression"] == f"at({due})"
    target = call["Target"]
    assert target["Arn"].endswith(":vivekium-data-duties")
    assert target["RoleArn"].endswith(":role/vivekium-wl-vivekium-scheduler")
    assert json.loads(target["Input"]) == {
        "run_id": "",
        "task": "pickready.remind_unsaved_skills",
        "args": [],
        "kwargs": {},
    }


def test_a_moment_already_past_is_scheduled_for_now(monkeypatch) -> None:
    fake = _aws(monkeypatch)
    before = datetime.now(timezone.utc)
    schedule.schedule_once("pickready.reconcile_proctoring_sessions", before - timedelta(days=1))
    expression = fake.calls[0]["ScheduleExpression"]
    due = datetime.strptime(expression, "at(%Y-%m-%dT%H:%M:%S)").replace(tzinfo=timezone.utc)
    assert before.replace(microsecond=0) + schedule.ONE_TIME_MARGIN <= due
    assert due <= datetime.now(timezone.utc) + schedule.ONE_TIME_MARGIN


def test_missing_configuration_refuses_rather_than_dropping_the_schedule(monkeypatch) -> None:
    fake = _aws(monkeypatch, scheduler_role_arn="")
    with pytest.raises(schedule.ScheduleError, match="scheduler_role_arn"):
        schedule.schedule_once("pickready.reconcile_proctoring_sessions", datetime.now(timezone.utc))
    assert not fake.calls


def test_a_refused_create_is_raised_as_a_schedule_error(monkeypatch) -> None:
    fake = _aws(monkeypatch)

    def refuse(**_kwargs):
        raise RuntimeError("throttled")

    fake.create_schedule = refuse
    with pytest.raises(schedule.ScheduleError, match="RuntimeError"):
        schedule.schedule_once("pickready.remind_unsaved_skills", datetime.now(timezone.utc))


def test_an_unknown_task_is_refused_before_anything_is_created(monkeypatch) -> None:
    from app.workers.registry import UnknownTask

    fake = _aws(monkeypatch)
    with pytest.raises(UnknownTask):
        schedule.schedule_once("pickready.no_such_task", datetime.now(timezone.utc))
    assert not fake.calls


def test_the_record_backend_remembers_the_due_moment(monkeypatch) -> None:
    monkeypatch.setattr(dispatch, "backend", lambda: dispatch.BACKEND_RECORD)
    schedule.clear_recorded()
    at = datetime.now(timezone.utc) + timedelta(minutes=2)
    schedule.schedule_once("pickready.reconcile_proctoring_sessions", at)
    (entry,) = schedule.recorded()
    assert entry.task == "pickready.reconcile_proctoring_sessions"
    assert entry.at == at + schedule.ONE_TIME_MARGIN
    schedule.clear_recorded()


@pytest.mark.parametrize("entry", SCHEDULE, ids=lambda e: e.rule)
def test_every_sweep_name_fits_a_one_time_schedule_name(entry) -> None:
    assert len(f"{entry.rule}-{'0' * 32}") <= 64


def test_the_ai_health_report_runs_nightly_on_both_sides() -> None:
    """Humalligence O2: the `ai.health` alarm watches the worker's log, so the
    report must be a scheduled task, nightly, in Python and in Terraform."""
    task = "pickready.report_ai_health"
    assert task in _terraform_nightly()
    (entry,) = [e for e in SCHEDULE if e.task == task]
    assert entry.expression == NIGHTLY_EXPRESSION
    source = _source(MODULE)
    for listed in ("working_hours", "weekly"):
        match = re.search(rf"{listed}\s*=\s*toset\(\[(.*?)\]\)", source, re.S)
        assert match and task not in match.group(1)

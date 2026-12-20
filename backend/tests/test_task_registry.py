"""Every registered task must be able to RUN, not merely to register.

`@task` binds a name to a function at import time and never looks inside the
body, so a task whose body imports a module that no longer exists registers
perfectly, appears in the registry, is schedulable, and raises
`ModuleNotFoundError` the first time something dispatches it. The failure lands
in a log the caller never reads, and a schedule keeps firing it every hour.

That is not hypothetical: `pickready.probe_llm_models` did
`from app.scripts.probe_llm_models import probe` for the whole period after the
single-vendor consolidation deleted that module (claude.md Part B: "`llm_capacity.py`
... and `scripts/probe_llm_models.py` are deleted"), with a beat entry firing it
every 3600 seconds. Nothing in the suite touched it, because nothing in the
suite ever called it.

The checks below catch different halves:

  * the deferred imports inside every task body resolve, which importing the
    registry alone does NOT prove;
  * every scheduled entry names a task that exists, which catches a schedule
    left pointing at a task somebody deleted; and
  * every task declares a queue, a retry policy that terminates, and a body
    whose signature matches how the runtime will call it.

This module replaces `test_celery_task_imports.py`. The transport changed on
2026-09-04; the failure mode it guards did not.
"""
from __future__ import annotations

import ast
import importlib
import inspect
import pathlib

import pytest

# Imported for its SIDE EFFECT: registration happens at import.
import app.workers.tasks  # noqa: F401
from app.workers.registry import Queue, all_specs, names, resolve
from app.workers.schedule import SCHEDULE

WORKERS = pathlib.Path(__file__).resolve().parents[1] / "app" / "workers"

TASK_PREFIX = "pickready."


def test_the_task_registry_is_not_empty() -> None:
    """A guard on the guard: if the import wiring changed and the registry came
    back empty, every assertion below would pass by vacuum."""
    assert len(names()) >= 20


def test_every_task_name_is_namespaced() -> None:
    """The prefix is what makes a dispatch payload self-describing in a log and
    in a CloudWatch metric filter."""
    stray = [name for name in names() if not name.startswith(TASK_PREFIX)]
    assert not stray, f"task name(s) outside the {TASK_PREFIX!r} namespace: {stray}"


@pytest.mark.parametrize(
    "module_name",
    [
        "app.workers.tasks",
        # The Phase 3 task modules carved out of `tasks` on 2026-09-24 (PLAN-p3
        # WP0). Their bodies import lazily too, so each is swept by name.
        "app.workers.tasks_invitations",
        "app.workers.tasks_media",
        "app.workers.tasks_proctoring",
        "app.workers.tasks_questions",
        # PLAN-p3 WP3: the spoken-answer transcription task.
        "app.workers.tasks_voice",
        # The platform security email (auth hardening, 2026-09-29).
        "app.workers.tasks_security_email",
        # The webhook receiver (task 3.10) and the two tasks it queues.
        "app.workers.tasks_webhooks",
        "app.workers.entrypoints.webhooks",
        "app.workers.dispatch",
        "app.workers.container",
        "app.workers.runtime",
        "app.workers.entrypoints.lambda_worker",
        "app.workers.entrypoints.ecs_task",
    ],
)
def test_every_deferred_import_in_a_worker_module_resolves(module_name: str) -> None:
    """Import every module a worker module imports lazily inside a function.

    Task bodies import lazily on purpose (the API process must not pull the
    worker's dependencies), which is exactly why a stale one survives to
    production. Walking the AST reaches them without executing a single task.
    """
    module = importlib.import_module(module_name)
    source = pathlib.Path(module.__file__).read_text(encoding="utf-8")
    tree = ast.parse(source)

    targets: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            targets.add(node.module)
        elif isinstance(node, ast.Import):
            targets.update(alias.name for alias in node.names)

    unresolved: list[str] = []
    for target in sorted(targets):
        if not target.startswith("app."):
            continue
        try:
            importlib.import_module(target)
        except ImportError as exc:
            unresolved.append(f"{target}: {exc}")
    assert not unresolved, (
        f"{module_name} imports modules that do not exist: {unresolved}"
    )


def test_every_task_module_is_imported_by_the_registration_line() -> None:
    """`registry.resolve` imports `app.workers.tasks` and nothing else, so a
    `tasks_*.py` module that `tasks.py` does not import registers nothing: its
    tasks exist in the source and every dispatch of them raises UnknownTask in
    production. Asked of the FILES, so a new module cannot be forgotten by a
    list that has to be edited too."""
    source = (WORKERS / "tasks.py").read_text(encoding="utf-8")
    imported: set[str] = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.ImportFrom) and node.module == "app.workers":
            imported.update(alias.name for alias in node.names)
    modules = {path.stem for path in WORKERS.glob("tasks_*.py")}
    assert modules, "no tasks_*.py modules found; the sweep has gone vacuous"
    missing = sorted(modules - imported)
    assert not missing, f"task modules never imported by workers/tasks.py: {missing}"


def test_every_scheduled_entry_names_a_registered_task() -> None:
    """A schedule pointing at a name nothing registered is a silent no-op at
    best and an hourly traceback at worst."""
    registered = set(names())
    orphans = {
        entry.rule: entry.task for entry in SCHEDULE if entry.task not in registered
    }
    assert not orphans, f"scheduled rules name unregistered tasks: {orphans}"


def test_every_scheduled_task_runs_without_arguments() -> None:
    """A scheduler sends no arguments, so a sweep that needs one can never run.

    Celery would have accepted the schedule entry and failed at invocation with
    a TypeError in a worker log; there is no worker log to read now, so the
    mismatch is caught here instead.
    """
    needy = []
    for entry in SCHEDULE:
        spec = resolve(entry.task)
        signature = inspect.signature(spec.fn)
        required = [
            parameter
            for parameter in signature.parameters.values()
            if parameter.default is inspect.Parameter.empty
            and parameter.kind
            in (parameter.POSITIONAL_ONLY, parameter.POSITIONAL_OR_KEYWORD)
        ]
        if spec.bind:
            required = required[1:]
        if required:
            needy.append(f"{entry.task}{signature}")
    assert not needy, f"scheduled task(s) require arguments a schedule cannot send: {needy}"


def test_every_scheduled_rule_name_is_unique() -> None:
    """The rule is addressed by name. Two entries sharing one would leave a
    single rule firing whichever task was applied last, silently."""
    rules = [entry.rule for entry in SCHEDULE]
    assert len(rules) == len(set(rules)), f"duplicate rule names in {rules}"


def test_every_retry_policy_terminates() -> None:
    """An unbounded retry is a task that can occupy its function for ever.

    Celery's `max_retries=None` meant "use the default", which is easy to read
    as "no limit". Here the cap is an integer and it is asserted to be one.
    """
    offenders = []
    for spec in all_specs():
        if spec.max_attempts < 1 or spec.max_attempts > 10:
            offenders.append(f"{spec.name}: max_attempts={spec.max_attempts}")
        if spec.backoff_max_seconds > 300:
            offenders.append(
                f"{spec.name}: backoff_max_seconds={spec.backoff_max_seconds}"
            )
    assert not offenders, offenders


def test_every_bound_task_takes_its_context_first() -> None:
    """`bind=True` makes the runtime prepend a `TaskContext`. A task that
    declares it and does not take it fails on its first real dispatch with an
    argument-count error, which is the kind of break a registry can catch."""
    wrong = []
    for spec in all_specs():
        if not spec.bind:
            continue
        first = next(iter(inspect.signature(spec.fn).parameters), None)
        if first is None or "ctx" not in first:
            wrong.append(f"{spec.name}: first parameter is {first!r}")
    assert not wrong, wrong


REPO = WORKERS.parents[2]

#: Every task and the queue it waits in (rebuild 3.5, CLOUD_WORKLOADS group 3).
#: Pinned in full so moving a task between queues is a visible decision here.
EXPECTED_QUEUE = {
    "pickready.razorpay_event": Queue.WAITING_PERSON,
    "pickready.inbound_reply": Queue.WAITING_PERSON,
    "pickready.mailbox_push": Queue.WAITING_PERSON,
    "pickready.send_security_email": Queue.WAITING_PERSON,
    "pickready.process_candidate_project": Queue.WAITING_PERSON,
    "pickready.generate_candidate_questions": Queue.WAITING_PERSON,
    "pickready.generate_job_swot": Queue.WAITING_PERSON,
    "pickready.draft_job_skills": Queue.WAITING_PERSON,
    "pickready.draft_leadership": Queue.WAITING_PERSON,
    "pickready.research_company_profile": Queue.WAITING_PERSON,
    "pickready.transcribe_voice_answer": Queue.WAITING_PERSON,
    "pickready.verify_direct_upload": Queue.WAITING_PERSON,
    "pickready.run_functional_assessment": Queue.SCORING,
    "pickready.generate_proctoring_report": Queue.SCORING,
    "pickready.notify_proctoring_hold": Queue.MAIL,
    "pickready.generate_vhint_analysis": Queue.SCORING,
    "pickready.suggest_vhint_outcomes": Queue.WAITING_PERSON,
    "pickready.suggest_vhint_join_stay": Queue.WAITING_PERSON,
    "pickready.execute_coding_submission": Queue.SCORING,
    "pickready.run_matching": Queue.BULK,
    "pickready.yukti_score_profile": Queue.BULK,
    "pickready.parse_resume": Queue.BULK,
    "pickready.index_document": Queue.BULK,
    "pickready.parse_bgv_reply": Queue.BULK,
    "pickready.process_assessment_video": Queue.BULK,
    "pickready.send_email": Queue.MAIL,
    "pickready.send_lifecycle_email": Queue.MAIL,
    "pickready.send_application_confirmation": Queue.MAIL,
    "pickready.send_assessment_invitation": Queue.MAIL,
    "pickready.send_closure_emails": Queue.MAIL,
    "pickready.send_assessment_reminder": Queue.MAIL,
    "pickready.notify_candidate_of_message": Queue.MAIL,
    "pickready.notify_support_message": Queue.MAIL,
    "pickready.send_bgv_inquiry": Queue.MAIL,
    "pickready.sync_mailbox": Queue.MAIL,
    "pickready.send_credit_warning_email": Queue.MAIL,
    "pickready.send_credit_invoice_email": Queue.MAIL,
    "pickready.cascade_erasure": Queue.DATA_DUTIES,
    "pickready.bgv_auto_maintenance": Queue.DATA_DUTIES,
    "pickready.start_bgv_runs": Queue.DATA_DUTIES,
    "pickready.verify_code_execution_sandbox": Queue.DATA_DUTIES,
    "pickready.release_check": Queue.DATA_DUTIES,
}


def test_every_task_names_a_queue() -> None:
    unqueued = [spec.name for spec in all_specs() if not isinstance(spec.queue, Queue)]
    assert not unqueued, unqueued
    assert {spec.queue for spec in all_specs()} == set(Queue), "a queue nothing uses"


def test_each_task_waits_in_its_queue() -> None:
    """Routing per task. A scheduled sweep is on data-duties (next test); every
    other task is in the table above, so a new task is placed deliberately."""
    scheduled = {entry.task for entry in SCHEDULE}
    # Only the application's own tasks: a test may register a probe task.
    actual = {
        spec.name: spec.queue
        for spec in all_specs()
        if spec.name not in scheduled and spec.fn.__module__.startswith("app.workers.")
    }
    assert actual == EXPECTED_QUEUE


def test_every_scheduled_sweep_waits_in_data_duties() -> None:
    """The nightly and one-time schedules send to the data-duties queue
    (`infra/modules/schedules`), so a sweep declaring another queue would say
    one thing and run in another."""
    wrong = [e.task for e in SCHEDULE if resolve(e.task).queue is not Queue.DATA_DUTIES]
    assert not wrong, wrong


def test_only_video_processing_starts_a_container() -> None:
    assert [spec.name for spec in all_specs() if spec.container] == [
        "pickready.process_assessment_video"
    ]
    assert {spec.placement for spec in all_specs()} == {"ecs", "lambda"}


def test_the_queues_are_the_queues_terraform_creates() -> None:
    import re

    source = (REPO / "infra" / "modules" / "queues" / "variables.tf").read_text(encoding="utf-8")
    created = set(re.findall(r'"([a-z-]+)"\s*=\s*\{\s*visibility_timeout_seconds', source))
    assert created == {queue.value for queue in Queue}


def test_the_deleted_probe_task_is_gone() -> None:
    """Delete rather than deprecate (spec-doc6 section 10.1 rule 4).

    Named rather than left to the sweep above, so a reintroduction fails with
    the reason attached instead of as a generic import error.
    """
    assert "pickready.probe_llm_models" not in names()
    # The DELETED task's rule, by the task it named.
    assert not [e for e in SCHEDULE if e.task == "pickready.probe_llm_models"]
    for module in sorted(WORKERS.glob("tasks*.py")):
        assert "probe_llm_models" not in module.read_text(encoding="utf-8"), module.name


def test_celery_is_gone_from_the_worker_package() -> None:
    """Delete rather than deprecate, again.

    A leftover `celery_app.py` would still import, still register tasks under
    its own registry, and give a reader two answers to "where does this task
    run". The dependency is gone from requirements too, so an import of it
    would be an outright failure rather than a second code path.
    """
    assert not (WORKERS / "celery_app.py").exists()
    for path in WORKERS.rglob("*.py"):
        source = path.read_text(encoding="utf-8")
        assert "import celery" not in source, path
        assert "from celery" not in source, path

    requirements = (
        pathlib.Path(__file__).resolve().parents[1] / "requirements.txt"
    ).read_text(encoding="utf-8")
    for line in requirements.splitlines():
        stripped = line.strip().lower()
        if stripped.startswith("#") or not stripped:
            continue
        assert not stripped.startswith(("celery", "flower", "kombu")), line

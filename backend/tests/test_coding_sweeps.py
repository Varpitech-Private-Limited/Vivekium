"""The coding tasks and the operator's sandbox verification: the verification
is green only when every check ran and passed.
"""
from __future__ import annotations

import uuid

import pytest

from app.services.code_execution import ExecutionOutcome
from app.services.code_execution.fake import FakeProvider, ScriptedRun
from app.services.coding_assessment import sweeps
from app.workers import coding_tasks, registry, schedule
from app.workers.registry import Queue
from app.workers.runtime import PermanentTaskFailure


# ── Verify ──────────────────────────────────────────────────────────────────


def _contained_sandbox(**overrides: ScriptedRun) -> FakeProvider:
    provider = FakeProvider()
    for language, program in sweeps.CANARY_PROGRAMS.items():
        provider.script(program, sweeps.CANARY_STDIN, overrides.get(f"canary_{language}", ScriptedRun(stdout="5\n")))
    contained = {
        "infinite_loop": ScriptedRun(outcome=ExecutionOutcome.TIME_LIMIT),
        "memory_hog": ScriptedRun(outcome=ExecutionOutcome.MEMORY_LIMIT),
        "output_flood": ScriptedRun(outcome=ExecutionOutcome.OUTPUT_LIMIT),
        "process_bomb": ScriptedRun(outcome=ExecutionOutcome.RUNTIME_ERROR),
    }
    for name, _language, source, _ok in sweeps._HOSTILE:
        provider.script(source, "", overrides.get(name, contained[name]))
    provider.script(sweeps._NETWORK_PROGRAM, "", overrides.get("network_attempt", ScriptedRun(stdout="blocked\n")))
    return provider


class _WithSelfChecks(FakeProvider):
    async def self_checks(self):
        return {name: (True, "ok") for name in sweeps.ADAPTER_CHECK_NAMES}


async def test_a_contained_sandbox_with_its_adapter_checks_is_green() -> None:
    provider = _contained_sandbox()
    checked = _WithSelfChecks()
    checked._scripts = provider._scripts
    verdict = await sweeps.verify_sandbox(checked)
    assert verdict.green, verdict.as_dict()
    names = {check.name for check in verdict.checks}
    assert {"canary_python", "canary_java", "canary_cpp", "canary_javascript", "infinite_loop",
            "memory_hog", "output_flood", "process_bomb", "network_attempt",
            "health_after_hostile_runs", *sweeps.ADAPTER_CHECK_NAMES} <= names


async def test_a_skipped_adapter_check_is_not_a_passed_one() -> None:
    verdict = await sweeps.verify_sandbox(_contained_sandbox())
    assert verdict.status == "red"
    skipped = {c.name for c in verdict.checks if c.status == sweeps.CHECK_NOT_PERFORMED}
    assert skipped == set(sweeps.ADAPTER_CHECK_NAMES)


@pytest.mark.parametrize(
    ("override", "failing"),
    [
        ({"network_attempt": ScriptedRun(stdout="open\n")}, "network_attempt"),
        ({"infinite_loop": ScriptedRun(outcome=ExecutionOutcome.OK)}, "infinite_loop"),
        ({"canary_java": ScriptedRun(outcome=ExecutionOutcome.COMPILE_ERROR)}, "canary_java"),
    ],
)
async def test_an_escaping_or_broken_sandbox_is_red(override, failing) -> None:
    provider = _contained_sandbox(**override)
    checked = _WithSelfChecks()
    checked._scripts = provider._scripts
    verdict = await sweeps.verify_sandbox(checked)
    assert verdict.status == "red"
    assert {c.name for c in verdict.checks if c.status == sweeps.CHECK_FAILED} == {failing}


async def test_verification_with_execution_disabled_says_so() -> None:
    assert (await sweeps.verify_sandbox()).status == "disabled"


# ── The tasks and the schedule ──────────────────────────────────────────────


def test_the_coding_tasks_are_registered_where_their_cost_says() -> None:
    assert registry.resolve("pickready.execute_coding_submission").queue is Queue.SCORING
    assert registry.resolve("pickready.verify_code_execution_sandbox").queue is Queue.DATA_DUTIES
    for name in (
        "pickready.execute_coding_submission",
        "pickready.verify_code_execution_sandbox",
    ):
        assert not registry.resolve(name).container
    spec = registry.resolve("pickready.execute_coding_submission")
    assert spec.max_attempts == 3
    from app.services.code_execution import ExecutionUnavailable

    assert spec.retry_on == (ExecutionUnavailable,)


def test_no_coding_task_is_scheduled() -> None:
    by_task = {entry.task: entry for entry in schedule.SCHEDULE}
    assert "pickready.verify_code_execution_sandbox" not in by_task
    assert "pickready.execute_coding_submission" not in by_task


def test_a_submission_defect_is_a_permanent_task_failure() -> None:
    # Execution is disabled in the test settings, so the submission cannot run
    # anywhere: that is a defect to report, not a failure to retry.
    with pytest.raises(PermanentTaskFailure):
        coding_tasks.execute_coding_submission(str(uuid.uuid4()))


def test_the_verification_task_reports_disabled() -> None:
    assert coding_tasks.verify_code_execution_sandbox()["status"] == "disabled"

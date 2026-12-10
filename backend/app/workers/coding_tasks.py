"""The coding execution tasks: the final submission and the operator's sandbox
verification.

`workers/tasks.py` imports this module, so importing the registry registers
every task here. The bodies live in `services/coding_assessment`; these are
the doors, and each says where it runs and how it retries.

QUEUES. The submission is scoring-queue work, the verification data-duties;
seconds of work each. A submission polls
the sandbox for at most `coding_submission_poll_deadline_seconds` per attempt
and its ticket is committed before it polls, so an attempt the platform kills
loses nothing that the next attempt does not collect.

RETRIES. Only `ExecutionUnavailable` is retried in the invocation: the sandbox
was briefly unreachable, busy or slow. A `SubmissionDefect` (a refused
request, a key that fails its digest, code that no longer matches what was
accepted) becomes `PermanentTaskFailure`, because retrying it produces the
same refusal; the row stays open.
"""
from __future__ import annotations

import logging
import uuid

from app.services.code_execution import ExecutionUnavailable
from app.workers.registry import Queue, task
from app.workers.runtime import PermanentTaskFailure, _run
from app.workers.runtime import worker_session as _worker_session

logger = logging.getLogger(__name__)


@task(
    name="pickready.execute_coding_submission",
    queue=Queue.SCORING,
    rls="bypass",
    rls_reason=(
        "one tenant's work, not yet proven under tenant_worker_session (PLAN-p7 3.3 "
        "converts only with a real-Postgres read-back test)"
    ),
    max_attempts=3,
    backoff_seconds=5.0,
    backoff_max_seconds=60.0,
    retry_on=(ExecutionUnavailable,),
)
def execute_coding_submission(submission_id: str):
    """Run a final coding answer against its hidden tests, then review it.

    Dispatched after the candidate's submit commits
    (`coding_assessment.submissions.accept_final`). Idempotent: every stage checks the row before it writes, under the
    submission's advisory lock.
    """
    from app.services.coding_assessment import submissions

    async def _task():
        async with _worker_session() as session:
            try:
                report = await submissions.execute_submission(session, uuid.UUID(str(submission_id)))
            except submissions.SubmissionDefect as exc:
                raise PermanentTaskFailure(f"coding submission {submission_id}: {exc}") from exc
        logger.info(
            "coding_submission.task submission_id=%s outcome=%s execution=%s review=%s scoring=%s",
            report.submission_id, report.outcome, report.execution_status,
            report.review_status, report.scoring_dispatched,
        )
        return {
            "outcome": report.outcome,
            "execution_status": report.execution_status,
            "review_status": report.review_status,
            "scoring_dispatched": report.scoring_dispatched,
        }

    return _run(_task())


@task(
    name="pickready.verify_code_execution_sandbox",
    queue=Queue.DATA_DUTIES,
    rls="bypass",
    rls_reason="an operator probe of the code sandbox; it belongs to no tenant",
)
def verify_code_execution_sandbox():
    """The operator's acceptance check for the sandbox. NOT scheduled.

    Invoked by hand (`aws lambda invoke --invocation-type RequestResponse`)
    before `CODE_EXECUTION_BACKEND` is turned on. Returns the structured
    verdict; only `status: green` means every check ran and passed.
    """
    from app.services.coding_assessment import sweeps

    async def _task():
        return (await sweeps.verify_sandbox()).as_dict()

    return _run(_task())

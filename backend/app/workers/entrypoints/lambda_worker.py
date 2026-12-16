"""AWS Lambda entry point for the worker functions: SQS batches in, partial
batch failures out.

Two functions run this handler (`infra/modules/functions`): `worker` consumes
the queues a person waits on (waiting-person, mail) with a short timeout, and
`worker-long` consumes scoring, bulk and data-duties with the longest one. The
event source mappings report `ReportBatchItemFailures`, so this returns the
message ids that failed and SQS deletes the rest. A failed message is offered
again after its queue's visibility timeout and dead-lettered after five
receives, and the dead-letter alarm pages.

Each record body is the wire format `dispatch.payload_for` produces (from a
dispatch, a sweep re-drive, or a nightly or one-time schedule), and nothing
else is accepted: a body this cannot read is a programming error, not a variant
to be tolerated, and guessing at it would run some other task than the one that
was asked for. The `container=True` task is not run here; its message starts a
Fargate task (`workers/container.py`).

WHY THE PLATFORM BUDGET IS PASSED INTO THE RETRY LOOP
-----------------------------------------------------
`context.get_remaining_time_in_millis()` is the only honest source for how long
this invocation has left. Without it the retry loop would be reasoning about a
budget it invented, and a delivery task with a sixty-second backoff would
happily start a retry with forty seconds left and be killed mid-send. Killed
mid-send is the expensive case: the SES call may already have been
accepted, so the retry that follows sends the message twice.
"""
from __future__ import annotations

import json
import logging
from typing import Any

from app.workers import container
from app.workers.entrypoints import bootstrap
from app.workers.registry import resolve
from app.workers.runtime import PermanentTaskFailure, run_task

bootstrap()
logger = logging.getLogger(__name__)


def _body(record: dict[str, Any]) -> dict[str, Any]:
    body = json.loads(record["body"])
    if not isinstance(body, dict) or not body.get("task"):
        raise ValueError("a task message must carry a 'task' name")
    return body


def handle(record: dict[str, Any], remaining) -> None:
    """Run (or, for the container task, start) one message. Raises on failure."""
    body = _body(record)
    if resolve(body["task"]).container:
        container.start(body, record["messageId"])
        return
    run_task(body, remaining_seconds=remaining)


def lambda_handler(event: Any, context: Any) -> dict[str, Any]:
    records = event.get("Records") if isinstance(event, dict) else None
    if not isinstance(records, list):
        # Raised, not returned. A malformed event that answers 200 is an
        # invocation the platform records as a success and nobody investigates.
        raise ValueError("the worker accepts SQS batches only")

    def remaining() -> float:
        getter = getattr(context, "get_remaining_time_in_millis", None)
        if getter is None:
            # Only reachable outside Lambda (a local invoke, a test). The
            # runtime's own default budget applies instead of a fabricated one.
            from app.workers.runtime import DEFAULT_BUDGET_SECONDS

            return DEFAULT_BUDGET_SECONDS
        # A margin, so the last thing this invocation does is record the
        # failure rather than being killed while writing it.
        return max(0.0, (getter() / 1000.0) - 5.0)

    failures: list[dict[str, str]] = []
    for record in records:
        try:
            handle(record, remaining)
        except PermanentTaskFailure as exc:
            # Wrong input fails the same way every time. `run_task` has
            # recorded it on the ledger; a batch failure would only replay it
            # five times and page the dead-letter alarm (REL-D06).
            logger.error(
                "worker.message_permanent_failure message_id=%s error=%s",
                record.get("messageId"), type(exc).__name__,
            )
        except Exception as exc:  # noqa: BLE001 -- reported to SQS as this item's failure
            # `run_task` has already recorded and logged a task failure; this
            # line adds which message it was, for the dead-letter trail.
            logger.error(
                "worker.message_failed message_id=%s error=%s",
                record.get("messageId"), type(exc).__name__,
            )
            failures.append({"itemIdentifier": record["messageId"]})
    return {"batchItemFailures": failures}

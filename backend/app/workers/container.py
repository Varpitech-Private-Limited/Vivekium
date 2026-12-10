"""Start the one container task from its queue message.

`process_assessment_video` is CPU work for many minutes (CLOUD_WORKLOADS group
5), so it does not run in the worker function. The worker that receives its
message calls `start`, which asks ECS for one on-demand Fargate task carrying
the message's payload, and returns. The task runs `entrypoints/ecs_task`, which
claims the job and runs the body through the same `runtime.run_task` as every
other task.

WHO HOLDS `iam:PassRole`
------------------------
Starting a task passes the media task's two roles. Only the worker function
that consumes the queue of the `container=True` task holds that grant, scoped
to those two roles and to ECS; the API only sends messages and can start
nothing (this replaces the separate trigger function the old deployment used
for the same reason).

A REFUSAL IS RAISED, NEVER SWALLOWED
------------------------------------
`ecs:RunTask` answers 200 and reports per-task failures in a `failures` list.
Reading that list is the whole point: on 2026-11-01 refusals against the vCPU
quota were lost for a day because nothing waited for the answer. A refusal
raises `ContainerRefused`, so the worker reports the message as failed and SQS
offers it again after the queue's visibility timeout, then dead-letters it
(the dead-letter alarm pages). A capacity refusal of a tracked run is also
written to the ledger first (`jobs.block_for_capacity`), so a screen says the
system is busy instead of showing a job that looks queued for ever.

`clientToken` is the SQS message id: a redelivery of one message cannot start
two tasks, while a re-driven job (a new message) can start one.
"""
from __future__ import annotations

import json
import logging
from typing import Any

from app.core.config import get_settings
from app.workers.entrypoints.ecs_task import TASK_ENV

logger = logging.getLogger(__name__)

#: `RunTask` refusal reasons that mean "no room right now" rather than "this
#: request is wrong". The vCPU quota message has no stable code, so it is
#: matched on its wording, as is the `RESOURCE:` family ECS documents.
CAPACITY_MARKERS = (
    "limit on the number of vcpus",
    "resource:",
    "capacity is unavailable",
    "insufficient",
)

_REQUIRED = ("cluster", "task_definition", "container", "subnets", "security_groups")

_client: Any = None


class ContainerRefused(RuntimeError):
    """ECS declined to start the task. `failure_class` is capacity or refused."""

    def __init__(self, failure_class: str, message: str) -> None:
        super().__init__(f"[{failure_class}] {message}")
        self.failure_class = failure_class


def classify(reasons: list[str]) -> str:
    joined = " ".join(reasons).lower()
    return "capacity" if any(marker in joined for marker in CAPACITY_MARKERS) else "refused"


def _ecs_client():
    global _client
    if _client is None:
        import boto3
        from botocore.config import Config

        _client = boto3.client(
            "ecs",
            region_name=get_settings().aws_region,
            config=Config(
                connect_timeout=5,
                read_timeout=15,
                retries={"max_attempts": 3, "mode": "standard"},
            ),
        )
    return _client


def reset_client() -> None:
    global _client
    _client = None


def _target() -> dict[str, Any]:
    target = get_settings().media_task or {}
    missing = [key for key in _REQUIRED if not target.get(key)]
    if missing:
        raise ContainerRefused("refused", f"MEDIA_TASK is missing {', '.join(missing)}")
    return target


def start(body: dict[str, Any], token: str) -> str:
    """Start one Fargate task for `body`; return its ARN or raise
    `ContainerRefused`. `token` is the SQS message id (see the docstring)."""
    target = _target()
    run_id = str(body.get("run_id") or "")
    response = _ecs_client().run_task(
        clientToken=token[:64],
        cluster=target["cluster"],
        taskDefinition=target["task_definition"],
        launchType="FARGATE",
        count=1,
        propagateTags="TASK_DEFINITION",
        # The run id, so a stopped task in the console names its ledger row.
        startedBy=run_id[:36] or "worker",
        networkConfiguration={
            "awsvpcConfiguration": {
                "subnets": list(target["subnets"]),
                "securityGroups": list(target["security_groups"]),
                # Private subnets with a NAT route; no public address.
                "assignPublicIp": "DISABLED",
            }
        },
        overrides={
            "containerOverrides": [
                {
                    "name": target["container"],
                    "environment": [{"name": TASK_ENV, "value": json.dumps(body)}],
                }
            ]
        },
    )
    failures = response.get("failures") or []
    tasks = response.get("tasks") or []
    if failures or not tasks:
        reasons = [str(f.get("reason")) for f in failures] or ["no task and no failure"]
        failure_class = classify(reasons)
        logger.error(
            "container.refused class=%s task=%s run_id=%s reasons=%s",
            failure_class, body.get("task"), run_id, "|".join(reasons),
        )
        if failure_class == "capacity" and run_id:
            from app.workers import jobs
            from app.workers.runtime import _ledger

            _ledger(jobs.block_for_capacity, run_id, "run_task_capacity")
        raise ContainerRefused(
            failure_class, f"ecs:RunTask refused {body.get('task')}: {'; '.join(reasons)}"
        )
    task_arn = tasks[0]["taskArn"]
    logger.info("container.started task=%s run_id=%s task_arn=%s", body.get("task"), run_id, task_arn)
    return task_arn

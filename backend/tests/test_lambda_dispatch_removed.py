"""Dispatch by Lambda invoke and the trigger function are gone (rebuild 3.5).

A task declares one of five queues (`registry.Queue`) and `dispatch` sends one
SQS message to it; the worker functions consume the queues and the worker that
receives the video task's message starts its Fargate task
(`workers/container.py`). So nothing may bring back the route enum, the invoke
of a named worker or trigger function, the trigger's redrive counter, or the
two zip functions as live code. Their sources live on only under
`infra/legacy/lambda/`, packaged by the old pilot Terraform until that
deployment retires.
"""
from __future__ import annotations

import re

from tests.removal_sweep import BACKEND, REPO, normalised, sweep

THIS_FILE = BACKEND / "tests" / "test_lambda_dispatch_removed.py"

GONE = re.compile(
    r"\bRoute\.(?:LAMBDA|ECS)\b|\broute=Route\b|\bimport (?:Route\b|\(?\s*Route,)"
    r"|\b(?:TRIGGER|WORKER)_FUNCTION\b|\b_lambda_client\b|\bdispatch_attempt\b"
    r"|readypick-assessment-trigger|readypick-task-worker"
    r"|(?<!legacy/)\blambda/(?:assessment_trigger|inbound_email)\b"
)

#: The old pilot deployment, live until it retires, and its own deploy script.
EXEMPT = (
    THIS_FILE,
    REPO / "infra" / "legacy",
    REPO / "scripts" / "update-lambda-code.sh",
)


def test_the_pattern_matches_samples() -> None:
    for sample in (
        "@task(name='x', route=Route.LAMBDA)",
        "if spec.route is Route.ECS:",
        "from app.workers.registry import Route, task",
        "function = TRIGGER_FUNCTION",
        "_lambda_client().invoke(",
        'payload["dispatch_attempt"]',
        "FunctionName=readypick-task-worker",
        "source_dir = ../lambda/assessment_trigger",
    ):
        assert GONE.search(normalised(sample)[0]), sample
    for sample in (
        "infra/legacy/lambda/inbound_email/handler.py",
        "row.dispatch_attempts",
        "APIRoute",
        "from tests.test_yukti_run_matching_db import Router, _drop",
        "from app.workers.registry import Queue, task",
    ):
        assert not GONE.search(sample), sample


def test_the_sweep_walks_real_trees() -> None:
    """A mis-rooted walk would pass by seeing nothing."""
    assert len(sweep(re.compile(r"\bqueue=Queue\.\w+"))) >= 40


def test_the_zip_functions_left_the_application_tree() -> None:
    assert not (REPO / "lambda").exists()
    assert (REPO / "infra" / "legacy" / "lambda" / "assessment_trigger" / "handler.py").is_file()


def test_nothing_dispatches_through_a_named_function() -> None:
    hits = sweep(GONE, exempt=EXEMPT)
    assert not hits, hits

"""The on-demand container task is gone (W-106).

Video processing was the one task that ran as a Fargate task started from its
queue message. It left with session recording, so the start path
(`workers/container`), its entry point, the `MEDIA_TASK` setting, the
`container=True` registry flag and the `media_task` Terraform module went too.
Every task now runs in the worker function that consumes its queue. Ledger rows
with `route = 'ecs'` may still exist and are only read, so the column value is
not swept.
"""
from __future__ import annotations

import re

from tests.removal_sweep import BACKEND, REPO, normalised, sweep

THIS_FILE = BACKEND / "tests" / "test_container_task_removed.py"

GONE = re.compile(
    r"\bworkers[./]container\b|\bworkers import container\b"
    r"|\bentrypoints[./]ecs_task\b|\bMEDIA_TASK\b"
    r"|\bmedia_task\b|\bContainerRefused\b|\bblock_for_capacity\b"
    r"|\bcontainer=(?:True|container)\b|\bspec\.placement\b|\bstart_media\b"
)

EXEMPT = (THIS_FILE,)


def test_the_pattern_matches_samples() -> None:
    for sample in (
        "from app.workers import container",
        "python -m app.workers.entrypoints.ecs_task",
        "MEDIA_TASK = jsonencode({",
        'module "media_task" {',
        "except ContainerRefused:",
        "await jobs.block_for_capacity(session, run_id, detail)",
        "@task(name='x', container=True)",
        "route=spec.placement",
        'data "aws_iam_policy_document" "start_media" {',
    ):
        assert GONE.search(normalised(sample)[0]), sample
    for sample in (
        'route="lambda"',
        "STATE_CAPACITY_BLOCKED",
        "a container is killed mid-run",
        "ecs-tasks.amazonaws.com",
    ):
        assert not GONE.search(sample), sample


def test_the_module_and_entry_point_files_are_gone() -> None:
    assert not (BACKEND / "app" / "workers" / "container.py").exists()
    assert not (BACKEND / "app" / "workers" / "entrypoints" / "ecs_task.py").exists()
    assert not (REPO / "infra" / "modules" / "media_task").exists()


def test_nothing_starts_a_container_task() -> None:
    hits = sweep(GONE, exempt=EXEMPT)
    assert not hits, hits

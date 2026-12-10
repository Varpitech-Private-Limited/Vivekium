"""The phase 2 placeholder image is gone (rebuild phase 3 task 3.1, 2026-12-03).

The functions and the media task run the two real images: Python from
`backend/` and Node from `frontend/`. Nothing builds, scans, tests or names
`infra/placeholder` any more, and no function runs a placeholder handler.
"""
from __future__ import annotations

import re

from tests.removal_sweep import BACKEND, REPO, sweep

THIS_FILE = BACKEND / "tests" / "test_placeholder_image_removed.py"

GONE = re.compile(r"infra/placeholder|handler\.(?:api|web|worker)\b|\bTF_VAR_image_digest\b")


def test_the_sweep_pattern_matches_a_sample() -> None:
    assert GONE.search("context: infra/placeholder")
    assert GONE.search('command = "handler.web"')
    assert not GONE.search("app.workers.entrypoints.lambda_worker.lambda_handler")


def test_the_placeholder_folder_is_gone() -> None:
    assert not (REPO / "infra" / "placeholder").exists()


def test_nothing_names_the_placeholder() -> None:
    hits = sweep(GONE, exempt=(THIS_FILE,))
    assert not hits, hits

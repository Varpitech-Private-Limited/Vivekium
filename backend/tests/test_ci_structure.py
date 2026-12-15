"""The CI workflow keeps one required result and a split backend suite."""
from __future__ import annotations

import pathlib

import yaml

CI = pathlib.Path(__file__).resolve().parents[2] / ".github" / "workflows" / "ci.yml"


def _jobs() -> dict:
    return yaml.safe_load(CI.read_text(encoding="utf-8"))["jobs"]


def test_ci_passed_waits_for_every_other_ci_job_and_runs_even_when_one_fails():
    jobs = _jobs()
    gate = jobs["ci-passed"]
    assert gate["name"] == "CI passed" and gate["if"] == "always()"
    others = set(jobs) - {"ci-passed"}
    assert set(gate["needs"]) == others, sorted(others ^ set(gate["needs"]))


def test_the_backend_suite_is_split_and_its_required_check_keeps_its_name():
    jobs = _jobs()
    assert jobs["backend-shards"]["strategy"]["matrix"]["shard"] == [1, 2, 3, 4]
    assert jobs["backend-tests"]["name"] == "Backend tests and agent evaluation"
    assert jobs["backend-tests"]["if"] == "always()"
    assert "backend-shards" in jobs["backend-tests"]["needs"]

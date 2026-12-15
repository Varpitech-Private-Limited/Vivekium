"""The harness regression gate cannot approve itself (HARNESS.md section 8).

CI used to restore `harness-runs/baselines.json` from the Actions cache, and
`harness gate` ESTABLISHED a baseline whenever none was there, so an evicted
cache let a regression approve itself. The approved baseline is now the
committed file `backend/harness/baselines.json`, CI copies it in, and CI calls
`gate --require-baseline`, which answers `unavailable` (exit 3) instead of
promoting. Pure file and process-argument tests; no database.
"""
from __future__ import annotations

import json
import pathlib
import re
import shutil

import pytest
import yaml

from harness import cli
from harness.artifacts import ArtifactStore
from harness.baseline import load_thresholds, promote
from harness.run import Check, RunRecord
from harness.scenario import Tier

REPO = pathlib.Path(__file__).resolve().parents[2]
COMMITTED = REPO / "backend" / "harness" / "baselines.json"
SCENARIOS = REPO / "backend" / "harness" / "scenarios"
CI = REPO / ".github" / "workflows" / "ci.yml"


def _finished_run(
    store: ArtifactStore, run_id: str, started_at: str, scenario_id: str = "smoke.one"
) -> str:
    run = RunRecord(
        run_id=run_id,
        started_at=started_at,
        scenario_id=scenario_id,
        scenario_version=1,
        tier=Tier.SMOKE,
        world="w",
        workload=("s",),
        faults=(),
        seed=1,
        dispatch_backend="record",
        git_sha="deadbeef",
        git_branch="b",
        git_dirty=False,
        dataset_versions={},
    )
    run.checks.append(Check(kind="state", expression="x", expected=1, actual=1, passed=True))
    run.finish()
    store.begin(run)
    store.write_manifest(run)
    return run_id


def _gate(store: ArtifactStore, *flags: str) -> int:
    return cli.main(["--artifacts", str(store.root), "gate", *flags])


def test_a_missing_baseline_fails_when_the_flag_is_given(tmp_path: pathlib.Path) -> None:
    store = ArtifactStore(tmp_path / "harness-runs")
    _finished_run(store, "1" * 32, "2026-12-01T09:00:00+00:00")
    assert _gate(store, "--require-baseline") == cli.EXIT_UNAVAILABLE
    assert not store.baselines_path.exists(), "the gate promoted a run it was told not to"


def test_without_the_flag_a_local_run_still_establishes_one(tmp_path: pathlib.Path) -> None:
    store = ArtifactStore(tmp_path / "harness-runs")
    _finished_run(store, "1" * 32, "2026-12-01T09:00:00+00:00")
    assert _gate(store) == cli.EXIT_OK
    assert "smoke" in json.loads(store.baselines_path.read_text(encoding="utf-8"))


def test_a_committed_baseline_is_self_sufficient(tmp_path: pathlib.Path) -> None:
    """The registry snapshots the numbers, so the run it names need not exist.

    Copy only `baselines.json` into a fresh store (which is all CI does), add a
    new run of the same scenario, and the gate compares and passes.
    """
    source = ArtifactStore(tmp_path / "source")
    promote(_finished_run(source, "1" * 32, "2026-12-01T09:00:00+00:00"), source)

    ci = ArtifactStore(tmp_path / "ci")
    ci.root.mkdir()
    shutil.copy(source.baselines_path, ci.baselines_path)
    _finished_run(ci, "2" * 32, "2026-12-02T09:00:00+00:00")
    assert _gate(ci, "--require-baseline") == cli.EXIT_OK


def test_a_tier_missing_from_the_committed_baseline_still_fails(tmp_path: pathlib.Path) -> None:
    """One tier covered is not all tiers covered."""
    store = ArtifactStore(tmp_path / "harness-runs")
    promote(_finished_run(store, "1" * 32, "2026-12-01T09:00:00+00:00"), store)
    other = _finished_run(store, "2" * 32, "2026-12-02T09:00:00+00:00", "regression.two")
    manifest = store.path_for(other, "manifest.json")
    body = json.loads(manifest.read_text(encoding="utf-8"))
    body["tier"] = "regression"
    manifest.write_text(json.dumps(body), encoding="utf-8")
    assert _gate(store, "--require-baseline") == cli.EXIT_UNAVAILABLE


# ── The committed baseline ───────────────────────────────────────────────────


def _scenario_ids() -> dict[str, str]:
    """scenario id -> tier, from the scenario files themselves."""
    found: dict[str, str] = {}
    for path in sorted(SCENARIOS.glob("*.yaml")):
        body = yaml.safe_load(path.read_text(encoding="utf-8"))
        found[str(body["id"])] = str(body["tier"])
    return found


def test_the_committed_baseline_covers_every_tier_with_a_real_scenario() -> None:
    assert COMMITTED.is_file(), "backend/harness/baselines.json is the approved baseline"
    registry = json.loads(COMMITTED.read_text(encoding="utf-8"))
    scenarios = _scenario_ids()
    assert len(scenarios) >= 20, "the scenario scan found almost nothing"
    # Every tier a scenario belongs to has a baseline: the performance tier is
    # run on a manual dispatch, and the dispatch is gated like any other run.
    assert set(registry) == set(scenarios.values())
    thresholds = load_thresholds()
    for tier, entry in registry.items():
        assert entry["tier"] == tier
        assert scenarios.get(entry["scenario_id"]) == tier, (
            f"the {tier} baseline names {entry['scenario_id']!r}, which is not a "
            "scenario of that tier; the gate would answer unavailable"
        )
        assert entry["status"] == "pass", f"the {tier} baseline was taken from a failing run"
        assert set(entry["metrics"]) >= set(thresholds), tier


# ── The workflow ─────────────────────────────────────────────────────────────


def _harness_job() -> str:
    text = CI.read_text(encoding="utf-8")
    start = text.index("\n  harness:\n")
    end = text.index("\n  golden-journey:", start)
    return text[start:end]


def test_ci_gates_against_the_committed_file_and_has_no_cache_for_it() -> None:
    job = _harness_job()
    assert "backend/harness/baselines.json" in job
    assert "gate --require-baseline" in job
    assert not re.search(r"actions/cache", job), "a cached baseline can be evicted"
    assert "harness-baselines-" not in job

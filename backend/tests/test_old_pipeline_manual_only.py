"""The old pipeline is manual only, and its pull request gates live in ci.yml
(rebuild tasks 2.12 and 2.13). A merge to main runs `release`, never `deploy`.

The check names are the ones branch protection requires, so ci.yml must keep
them exactly.
"""

from __future__ import annotations

import pathlib

import yaml

ROOT = pathlib.Path(__file__).resolve().parents[2]
WORKFLOWS = ROOT / ".github" / "workflows"

REQUIRED_CHECKS = {
    "Backend tests and agent evaluation",
    "Harness (smoke, regression, integration, adversarial, safety)",
    "Golden end-to-end journey",
    "Frontend tests, design gate and build",
    "Analysis service tests",
    "Typing, structure and vendor honesty",
    "Security scan",
    "Terraform gates",
    "The production approval gate exists",
}


def _load(name: str) -> dict:
    return yaml.safe_load((WORKFLOWS / name).read_text(encoding="utf-8"))


def _triggers(workflow: dict) -> dict:
    # PyYAML reads YAML 1.1, where the bare key `on` is the boolean True.
    triggers = workflow.get(True, workflow.get("on"))
    return {triggers: None} if isinstance(triggers, str) else dict(triggers)


def test_deploy_runs_only_by_hand() -> None:
    triggers = _triggers(_load("deploy.yml"))
    assert set(triggers) == {"workflow_dispatch"}, triggers


def test_ci_carries_every_required_check_name() -> None:
    names = {job.get("name") for job in _load("ci.yml")["jobs"].values()}
    missing = REQUIRED_CHECKS - names
    assert not missing, f"ci.yml lacks required checks: {sorted(missing)}"


def test_ci_still_uploads_the_trivy_results() -> None:
    """The required "Trivy" check is the code scanning result of this upload."""
    steps = _load("ci.yml")["jobs"]["security-scan"]["steps"]
    assert any(str(s.get("uses", "")).startswith("github/codeql-action/upload-sarif") for s in steps)


def test_release_applies_only_behind_the_production_environment() -> None:
    release = _load("release.yml")
    assert set(_triggers(release)) == {"push"}
    apply = release["jobs"]["apply"]
    environment = apply.get("environment")
    name = environment.get("name") if isinstance(environment, dict) else environment
    assert name == "production"


def test_no_workflow_uses_pull_request_target() -> None:
    for path in WORKFLOWS.glob("*.y*ml"):
        assert "pull_request_target" not in _triggers(yaml.safe_load(path.read_text(encoding="utf-8"))), path.name

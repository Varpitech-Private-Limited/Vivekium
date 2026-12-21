"""The pilot deployment and the code only it used are gone (2026-12-14).

Register rows 10 and 17 (code part) and the Q-26 leftovers: `analysis-service/`,
`infra/legacy/`, the manual `deploy.yml` and the scripts that drove the pilot's
ECS services, the two agent Lambda handlers in `workers/entrypoints/agents.py`,
the in-process coalescer `services/coalescing.py` (its one used name,
`TenantScopeMissing`, now lives in `services/tools/executor.py`) and the
uncalled `RequestTrace.add_cost`. Records: `docs/history/removal-*-2026-12-14.md`.
"""
from __future__ import annotations

import importlib
import re

import pytest

from app.services.observability.trace import RequestTrace
from tests.removal_sweep import BACKEND, REPO, _repository_files, normalised, sweep

THIS_FILE = BACKEND / "tests" / "test_pilot_infra_removed.py"

GONE = re.compile(
    r"analysis-service|\banalysis_service\b|infra/legacy|workflows/deploy\.yml"
    r"|build-images-remote|deploy-services\.sh|update-lambda-code|verify-deployment\.sh"
    r"|run-migration\.sh|rotate-app-db-credential|pilot-baseline\.sh|mirror-judge0-images"
    r"|smoke-test\.sh|mint-smoke-token"
    r"|entrypoints\.agents|jd_generation_handler|company_profile_handler"
    r"|services\.coalescing|coalescing\.py|\bsingle_flight\b|\bcached_derivation\b"
    r"|\badd_cost\b"
)

_ABSENT = (
    REPO / "analysis-service",
    REPO / "infra" / "legacy",
    REPO / ".github" / "workflows" / "deploy.yml",
    REPO / "lambda",
    REPO / "scripts" / "build-images-remote.sh",
    REPO / "scripts" / "deploy-services.sh",
    REPO / "scripts" / "update-lambda-code.sh",
    REPO / "scripts" / "verify-deployment.sh",
    REPO / "scripts" / "run-migration.sh",
    REPO / "scripts" / "rotate-app-db-credential.sh",
    REPO / "scripts" / "pilot-baseline.sh",
    REPO / "scripts" / "mirror-judge0-images.sh",
    REPO / "scripts" / "smoke-test.sh",
    REPO / "scripts" / "mint-smoke-token.py",
    BACKEND / "app" / "workers" / "entrypoints" / "agents.py",
    BACKEND / "app" / "services" / "coalescing.py",
)


def test_the_pattern_matches_samples() -> None:
    for sample in (
        "context: ../analysis-service",
        "run: ./infra/legacy/validate.sh",
        "from app.services.coalescing import TenantScopeMissing",
        "trace.add_cost(model, 1, 2)",
        "./scripts/update-lambda-code.sh pilot",
        "app.workers.entrypoints.agents.jd_generation_handler",
    ):
        assert GONE.search(normalised(sample)[0]), sample
    for sample in ("proctoring_" + "analysis_service", "infra/check-no-wildcard-iam.py", "release.yml"):
        assert not GONE.search(sample), sample


def test_the_sweep_walks_real_trees() -> None:
    """A mis-rooted walk would pass by seeing nothing."""
    assert len(sweep(re.compile(r"\bqueue=Queue\.\w+"))) >= 40


def test_the_removed_files_are_gone() -> None:
    """Asked of git (tracked or unignored files), because ignored local residue
    such as a Terraform state or a model cache is the owner's to delete."""
    files = _repository_files()
    # A listed file, or a directory holding one.
    listed = files | {parent for f in files for parent in f.parents}
    present = [str(path) for path in _ABSENT if path.resolve() in listed]
    assert not present, present
    for module in ("app.services.coalescing", "app.workers.entrypoints.agents"):
        with pytest.raises(ModuleNotFoundError):
            importlib.import_module(module)
    assert not hasattr(RequestTrace, "add_cost")


def test_the_wildcard_iam_check_moved_rather_than_left() -> None:
    assert (REPO / "infra" / "check-no-wildcard-iam.py").is_file()
    from app.services.tools.executor import TenantScopeMissing

    assert issubclass(TenantScopeMissing, ValueError)


def test_nothing_names_the_removed_pieces() -> None:
    hits = sweep(GONE, exempt=(THIS_FILE,))
    assert not hits, hits

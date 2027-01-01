"""The callerless code removed on 2027-01-01 stays removed.

Record: docs/history/removal-dead-code-2027-01-01.md. Each module or script
had no importer in the product; a module that comes back must come back with a
caller, and then it leaves this list.
"""
from __future__ import annotations

import importlib.util
import re

import pytest

from tests.removal_sweep import BACKEND, REPO, sweep

GONE_MODULES = (
    "app.scripts.ai_baseline",
    "app.scripts.backfill_catalog_jds",
    "app.scripts.backfill_job_descriptions",
    "app.scripts.legacy_reset",
    "app.scripts.seed_testers",
    "app.scripts.validate_auth",
    "app.scripts.validate_stack",
    "app.services.hiring.department_models",
    "app.services.hiring.layers",
    "app.services.hiring.situations",
    "app.services.observability.sla",
    "app.services.prompt_cache",
    "app.services.verification.email",
    "app.services.verification.ppi_report",
    "app.services.verification.probes",
    "app.services.video.lifecycle",
)

#: Dotted or slashed, as an import, a task string or a path in a document.
PATTERN = re.compile(
    "|".join(
        re.escape(name.removeprefix("app.")).replace(r"\.", r"[./]") + r"\b"
        for name in GONE_MODULES
    )
    + r"|\bjd_generation_system\b"
)


@pytest.mark.parametrize("name", GONE_MODULES)
def test_a_removed_module_does_not_come_back(name: str) -> None:
    assert importlib.util.find_spec(name) is None


def test_nothing_live_names_a_removed_module() -> None:
    hits = sweep(
        PATTERN,
        exempt=(BACKEND / "tests" / "test_dead_code_2027_removed.py", REPO / "docs" / "history"),
    )
    assert not hits, hits

"""The Job SWOT is gone from the platform (owner 2026-12-21). This keeps it gone.

Deleted: the SWOT document and its four routes, the reporting-authority intake
models, the generation task and its stale-window setting, the `swot_analysis`
task type, the `edit_swot` capability, the Bodha agent that wrote it, the SWOT
input to the Sutra skills draft and assessment context, the SWOT needs Yukti
ranked against, the JD-versus-SWOT contradiction axis, the runbook SWOT
instrument, and every frontend surface.

KEPT, unread and unwritten, until a contract migration after this release
(docs/operations/LEGACY_TABLES.md): the tables `job_swot_intakes` and
`job_swot_analyses`, the columns `jobs.swot_completed_at`,
`jobs.skills_drafted_swot_version` and `job_competencies.swot_origin`, and the
`edit_swot` grant rows. The previous release runs on this schema during a
rollout, so dropping them in the same change would break it.
"""
from __future__ import annotations

import importlib.util
import re
import typing

from app.config import llm_providers
from app.core.config import Settings
from app.main import app
from app.services import capabilities
from app.services.agents import identity
from app.services.tools import permissions
from app.workers.registry import names
from tests.removal_sweep import BACKEND, REPO, normalised, sweep

PATTERN = re.compile(r"swot", re.I)

#: Live code and configuration on both sides. `backend/tests` is not swept: the
#: older removal tests name what they forbid, and this file does too.
ROOTS = (
    BACKEND / "app",
    BACKEND / "harness",
    BACKEND / "scripts",
    REPO / "frontend" / "app",
    REPO / "frontend" / "components",
    REPO / "frontend" / "lib",
    REPO / "infra",
    REPO / "scripts",
    REPO / ".github",
    REPO / ".env.example",
)

_RUNBOOK = BACKEND / "app" / "services" / "hiring" / "runbook_data"
EXEMPT = (
    # Verbatim extracts of the Hiring Philosophy runbook, a source document
    # that keeps its text with a dated note; `test_runbook_parity` binds them.
    _RUNBOOK / "department_models.yaml",
    _RUNBOOK / "dimensions.yaml",
    _RUNBOOK / "precedence.yaml",
    _RUNBOOK / "situation_types.yaml",
    # Names the kept history tables and column so a legacy reset preserves them.
    BACKEND / "app" / "scripts" / "legacy_reset.py",
)


def test_no_live_source_mentions_the_swot() -> None:
    assert PATTERN.search(normalised("a Job\n SWOT")[0]), "the detector is blind"
    hits = sweep(PATTERN, exempt=EXEMPT, roots=ROOTS)
    assert not hits, hits


def test_the_modules_and_files_are_gone() -> None:
    assert importlib.util.find_spec("app.services.swot_analysis") is None
    assert not (BACKEND / "app" / "prompts" / "swot_analysis_system.txt").exists()
    assert not (_RUNBOOK / "swot_instrument.yaml").exists()
    assert not (REPO / "frontend" / "components" / "job-swot-analysis.tsx").exists()


def test_no_route_task_setting_capability_task_type_or_agent_is_left() -> None:
    paths = list(app.openapi()["paths"])
    assert any(path.endswith("/jobs/{job_id}/skills") for path in paths)
    assert not [path for path in paths if "swot" in path.lower()]
    assert "pickready.draft_job_skills" in names()
    assert not [task for task in names() if "swot" in task]
    assert not [field for field in Settings.model_fields if "swot" in field]
    assert not [cap for cap in capabilities.ALL_CAPABILITIES if "swot" in cap]
    for grants in capabilities.DEFAULT_PERMISSION_MATRIX.values():
        assert not [cap for cap in grants if "swot" in str(cap)]
    task_types = typing.get_args(llm_providers.TaskType)
    assert "skills_drafting" in task_types
    assert not [task for task in task_types if "swot" in task]
    assert "bodha" not in identity.AGENTS
    assert "bodha" not in permissions.NAMED_AGENTS
    assert "swot" not in permissions.AGENTS

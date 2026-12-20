"""The per-job leaders system is gone (owner 2026-12-20, W-54). This keeps it gone.

Deleted: the invitation and guest routes, the role brief and the gate it put in
front of publishing, the reminder sweep and its setting, and three capabilities.

KEPT: the tables 0153 made (they may hold a customer's words), and
`role_brief` as a SOURCE word, because contracts frozen before then carry it.
"""
from __future__ import annotations

import importlib.util
import re

from app.core.config import Settings
from app.main import app
from app.services import capabilities
from app.workers import schedule
from app.workers.registry import names
from tests.removal_sweep import BACKEND, DEFAULT_ROOTS, REPO, normalised, sweep

CAPABILITIES = ("invite_job_leaders", "view_job_leader_inputs", "confirm_role_brief")
PATTERN = re.compile(
    "|".join(
        (
            *CAPABILITIES,
            *(name.upper() for name in CAPABILITIES),
            r"remind_job_leaders",
            r"leader_reminder_days",
            r"LEADER_REMINDER_DAYS",
            r"tasks_leader_inputs",
            r"role_gate\b",
            r"/role-brief",
            r"/leader-inputs",
            r"JobLeaderInvite",
            r"JobLeaderInput",
            r"JobRoleBrief",
        )
    )
)
#: The two tests that have to name what they forbid or migrate.
EXEMPT = (
    BACKEND / "tests" / "test_job_leaders_removed.py",
    BACKEND / "tests" / "test_leadership_three_fields_migration.py",
)
#: The frontend has its own suite and its own owner.
ROOTS = tuple(root for root in DEFAULT_ROOTS if REPO / "frontend" not in root.parents)


def test_no_live_source_names_the_job_leaders_code() -> None:
    assert PATTERN.search(normalised("from x import\n role_gate")[0]), "the detector is blind"
    assert len(ROOTS) >= 8
    hits = sweep(PATTERN, exempt=EXEMPT, roots=ROOTS)
    assert not hits, hits


def test_the_modules_are_gone() -> None:
    for module in (
        "app.api.job_leaders",
        "app.schemas.job_leaders",
        "app.models.leader_inputs",
        "app.services.leadership.job_inputs",
        "app.services.leadership.leader_emails",
        "app.services.leadership.role_gate",
        "app.services.leadership.brief",
        "app.workers.tasks_leader_inputs",
    ):
        assert importlib.util.find_spec(module) is None, module


def test_no_route_task_schedule_setting_or_capability_is_left() -> None:
    paths = list(app.openapi()["paths"])
    assert any(path.startswith("/api/v1/leadership") for path in paths)
    assert not [p for p in paths if re.search(r"/leaders\b|/leader-inputs|/role-brief", p)]
    tasks = set(names())
    assert "pickready.send_closure_emails" in tasks
    assert "pickready.remind_job_leaders" not in tasks
    assert "pickready.remind_job_leaders" not in {entry.task for entry in schedule.SCHEDULE}
    assert "leader_reminder_days" not in Settings.model_fields
    assert not set(CAPABILITIES) & set(capabilities.ALL_CAPABILITIES)
    for grants in capabilities.DEFAULT_PERMISSION_MATRIX.values():
        assert not set(CAPABILITIES) & set(grants)

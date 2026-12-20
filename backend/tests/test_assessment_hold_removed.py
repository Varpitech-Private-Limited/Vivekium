"""Assessments are never paused for a decision, and consent is one tick.

Owner 2026-12-21 (walkthrough line 104): every candidate finishes the
assessment despite warnings; the attempts, the warnings and the recording are
still recorded and given to the hiring team. The recruiter's hold after the
third attempt (P-33), its waiting screen, its "Assessments waiting for your
decision" card with Continue and Stop, its email and its task are gone.

Owner 2026-12-21 (walkthrough line 1246): the consent checklist before the
assessment is ONE agreement to the Terms of Service and Privacy Policy; the
per-item Stage B list and the optional "copy of my analysis" tick are gone.

Kept on purpose: the `recruiter_decision` value in the pause CHECK and the
three historical event types (`RECRUITER_CONTINUED`, `RECRUITER_STOPPED`,
`HOLD_ENDED_AT_CLOSURE`), so sessions from before still read.
"""
from __future__ import annotations

import importlib
import re

import pytest

from app.main import app
from tests.removal_sweep import BACKEND, REPO, sweep

THIS_FILE = BACKEND / "tests" / "test_assessment_hold_removed.py"

GONE = re.compile(
    r"notify_proctoring_hold|proctoring_hold|services\.proctoring\.hold\b|HoldOut\b|HoldState\b"
    r"|HoldOverlay|hold-overlay|held-assessments|HeldAssessments?Out|HeldAssessmentsCard"
    r"|HELD_DETAIL|HOLD_MESSAGE|PAUSE_RECRUITER_DECISION|STATE_AWAITING_DECISION|awaiting_decision"
    r"|DECISION_CONTINUED|DECISION_STOPPED|end_at_closure|Assessments waiting for your decision"
    r"|assert_all_items_ticked|ITEMS_REQUIRED_DETAIL|STAGE_B_KEYS|report_download_text"
    r"|I agree to each of these|copy of my analysis"
)

_ABSENT = (
    BACKEND / "app" / "services" / "proctoring" / "hold.py",
    REPO / "frontend" / "components" / "proctoring" / "held-assessments-card.tsx",
    REPO / "frontend" / "components" / "proctoring" / "hold-overlay.tsx",
)


def test_the_sweep_pattern_matches_a_sample() -> None:
    assert GONE.search("HeldAssessmentsCard")
    assert GONE.search("pickready.notify_proctoring_hold")
    assert GONE.search("Please agree: I agree to each of these")


def test_the_hold_module_and_screens_are_gone() -> None:
    missing = [str(path) for path in _ABSENT if path.exists()]
    assert not missing, missing
    with pytest.raises(ModuleNotFoundError):
        importlib.import_module("app.services.proctoring.hold")


def test_no_route_decides_a_held_assessment() -> None:
    paths = {getattr(route, "path", "") for route in app.routes}
    assert not [path for path in paths if path.endswith("/held") or path.endswith("/hold")]


def test_nothing_names_the_hold_or_the_checklist() -> None:
    hits = sweep(GONE, exempt=(THIS_FILE,))
    assert not hits, hits

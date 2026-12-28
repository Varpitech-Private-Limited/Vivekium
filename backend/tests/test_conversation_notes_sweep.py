"""The Conversation notes note facts only, and nothing of the old proctoring
verdicts is left (owner, 2026-12-28; build document sections 1 and 5).

Removed: the warning counter and its setting, the warning pause and its
acknowledgement route, the monitoring termination and its setting, the
fast-typing note and its settings, the camera and face events, and the
"Integrity review" menu item. Kept on purpose: the stored columns
(`warnings_used`, `path`, `warning_issued`, `warning_number`) and the two
historical outcomes, so rows of sessions before still read.
"""
from __future__ import annotations

import ast
import re

from app.services.proctoring import catalog, phrasing
from tests.removal_sweep import BACKEND, REPO, sweep

THIS_FILE = BACKEND / "tests" / "test_conversation_notes_sweep.py"
PHRASING = BACKEND / "app" / "services" / "proctoring" / "phrasing.py"

GONE = re.compile(
    r"proctoring_max_warnings|PROCTORING_MAX_WARNINGS|max_warnings|maxWarnings|warningsUsed"
    r"|integrity_failure_termination|INTEGRITY_FAILURE_TERMINATION"
    r"|assessment_warning_pause_max_seconds|ASSESSMENT_WARNING_PAUSE_MAX_SECONDS"
    r"|fast_entry_|FAST_TEXT_ENTRY|warnings/ack|acknowledge_warning|acknowledgeWarning"
    r"|WarningAckOut|WarningModal|warning-modal|outcome_for_termination|\bwarning_message\("
    r"|KEYBOARD_SHORTCUT_BLOCKED|onShortcutBlocked|Integrity review"
)

#: Tests that name a removed identifier to prove it is refused or skipped.
_EXEMPT = (
    THIS_FILE,
    BACKEND / "tests" / "test_proctoring_catalog.py",
    BACKEND / "tests" / "test_proctoring_phrasing.py",
    BACKEND / "tests" / "test_proctoring_report.py",
    BACKEND / "tests" / "test_proctoring_rules.py",
    BACKEND / "tests" / "test_proctoring_config.py",
    BACKEND / "tests" / "test_proctoring_api.py",
    BACKEND / "tests" / "test_env_example_parity.py",
    BACKEND / "tests" / "test_candidate_table_removed.py",
    REPO / "frontend" / "lib" / "demo-backend" / "proctoring.test.ts",
    # The Runbook's band table, read by Miti: its HOLD band is named
    # "Integrity review". Miti is not this change's to edit; reported to the
    # owner of the grading lane.
    BACKEND / "app" / "services" / "hiring" / "runbook_data" / "bands.yaml",
)

#: Camera, face, identity and device-pause identifiers.
CAMERA = re.compile(r"^(CAMERA|FACE_|IDENTITY|DEVICE_|LOW_LIGHT|SECOND_PERSON|MIC_)")


def test_the_sweep_pattern_matches_a_sample() -> None:
    for sample in ("proctoring_max_warnings", "FAST_TEXT_ENTRY", "Integrity review", "warnings/ack"):
        assert GONE.search(sample), sample
    assert CAMERA.search("FACE_ABSENT_BRIEF") and CAMERA.search("CAMERA_STREAM_FAILED")


def test_nothing_names_the_removed_warning_termination_or_fast_typing() -> None:
    hits = sweep(GONE, exempt=_EXEMPT)
    assert not hits, hits


def test_the_catalog_offers_no_camera_or_face_event() -> None:
    assert len(catalog.CATALOG) > 5
    assert not [name for name in catalog.CATALOG if CAMERA.search(name)]


def test_no_route_acknowledges_a_warning() -> None:
    from app.main import app

    paths = list(app.openapi()["paths"])
    assert any(path.endswith("/proctoring/sessions/{session_id}/heartbeat") for path in paths)
    assert not [path for path in paths if "warnings" in path]


def _client_strings() -> list[str]:
    """Every string literal in phrasing.py except the docstrings and the
    banned-word list itself: everything a client can read."""
    tree = ast.parse(PHRASING.read_text(encoding="utf-8"))
    skip: set[int] = set()
    for node in ast.walk(tree):
        body = getattr(node, "body", None)
        if isinstance(body, list) and body and isinstance(body[0], ast.Expr):
            skip.add(id(body[0].value))
        if isinstance(node, ast.AnnAssign | ast.Assign):
            targets = [node.target] if isinstance(node, ast.AnnAssign) else node.targets
            if any(isinstance(t, ast.Name) and t.id == "FORBIDDEN_WORDS" for t in targets):
                skip.update(id(n) for n in ast.walk(node))
    return [
        node.value for node in ast.walk(tree)
        if isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in skip
        and " " in node.value
    ]


def test_no_banned_word_is_in_a_client_sentence() -> None:
    strings = _client_strings()
    assert len(strings) > 20, "the sweep read nothing"
    assert any("Conversation notes" in s for s in strings), "positive control"
    offenders = [
        (word, s) for s in strings for word in phrasing.FORBIDDEN_WORDS
        if re.search(rf"(?<![a-z]){re.escape(word)}", s, re.IGNORECASE)
    ]
    assert not offenders, offenders[:8]

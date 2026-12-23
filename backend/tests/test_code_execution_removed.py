"""The code sandbox and everything around it is gone (register S-20, W-89).

Candidate code is checked for syntax and reviewed by AI, never run. The Run
button, the hidden tests, the answer-key table's readers and writers, the
Judge0 adapter and its tasks and settings may not come back. The three tables
stay in the database, unmapped (`docs/operations/LEGACY_TABLES.md`)."""
from __future__ import annotations

import re

from app.core.config import Settings
from app.workers.registry import all_specs
from tests.removal_sweep import BACKEND, REPO, sweep

GONE = re.compile(
    r"services[./]code_execution\b|import code_execution\b|\bCODE_EXECUTION_(?:BACKEND|MAX|TIME|LANGUAGE|LIMIT|POLL)"
    r"|\bcoding_assessment\b|\bassessment_coding\b|\bcoding_tasks\b|\bcoding_seed\b"
    r"|\bjudge0(?!-images)|models[./]coding\b|schemas[./]coding\b"
    r"|\bCoding(?:Run|Submission|QuestionKey)\b|\bcoding_(?:runs|submissions|question_keys)\b"
    r"|execute_coding_submission|verify_code_execution_sandbox"
    r"|probe_code_execution|reconcile_coding_submissions|\bCODING_(?:REVIEW|PROBE)_"
    r"|\bCODING_(?:RUN|SUBMISSION|SANDBOX)_|ASSESSMENT_TIME_CODING_SECONDS"
    r"|coding-run-results|coding-submit-button|assessment/coding-answer|assessment/coding-contract"
    r"|CodingPayloadViewV2|CodingVisibleTestView",
    re.IGNORECASE,
)
EXEMPT = (
    BACKEND / "tests" / "test_code_execution_removed.py",
    # Names the package in its own docstring's history of what replaced what.
    BACKEND / "tests" / "test_coding_read_only_evaluation_removed.py",
    # The table still exists, so its UPDATE revoke does too.
    BACKEND / "app" / "scripts" / "provision_app_db_role.py",
)


def test_the_pattern_matches_a_sample() -> None:
    for sample in (
        "from app.services import code_execution",
        "app/services/coding_assessment/runs.py",
        "JUDGE0_URL=",
        "CODE_EXECUTION_BACKEND=disabled",
        "SELECT status FROM coding_runs",
        "pickready.execute_coding_submission",
        'import { CodingRunResults } from "./coding-run-results"',
    ):
        assert GONE.search(sample), sample


def test_nothing_names_the_sandbox() -> None:
    hits = sweep(GONE, exempt=EXEMPT)
    assert not hits, "\n".join(map(str, hits))


def test_its_settings_and_tasks_are_gone() -> None:
    retired = re.compile(r"code_execution_|judge0_|coding_|assessment_time_coding")
    assert not [name for name in Settings.model_fields if retired.match(name)]
    assert not [spec.name for spec in all_specs() if "coding_submission" in spec.name or "sandbox" in spec.name]


def test_its_folders_are_gone() -> None:
    for path in (
        BACKEND / "app" / "services" / "code_execution",
        BACKEND / "app" / "services" / "coding_assessment",
        BACKEND / "tests" / "fixtures" / "vendor" / "judge0",
        REPO / "scripts" / "mirror-judge0-images.sh",
    ):
        assert not list(path.glob("*.py")) and not path.is_file(), path

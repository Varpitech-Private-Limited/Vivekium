"""The question writer the assessment paper replaced is gone (register W-89): its
modules, prompts, model tasks and settings may not come back beside the new one."""
from __future__ import annotations

import re

from app.config.llm_providers import MODEL_FOR_TASK
from app.core.config import Settings
from tests.removal_sweep import BACKEND, REPO, sweep

GONE = re.compile(
    r"services[./]assessment_questions\b"
    r"|services import assessment_questions\b"
    r"|assessment_formats[./](?:generation|composition|coding_generation)\b"
    r"|assessment_formats import (?:generation|composition|coding_generation)\b"
    r"|assessment_question_generation|assessment_evidence_anchoring"
    r"|assessment_format_(?:mcq_single|mcq_multi|fill_blank)\b"
    r"|assessment_question_floor_|ASSESSMENT_QUESTION_FLOOR_"
    r"|assessment_weight_(?:evidence|short_answer|mcq|fill_blank|coding)|ASSESSMENT_(?:SHARE|WEIGHT)_",
)
#: Swept trees: shared documents are corrected by the change that merges the lanes.
ROOTS = (BACKEND / "app", BACKEND / "harness", BACKEND / "tests", REPO / ".env.example")


def test_the_pattern_matches_a_sample() -> None:
    for sample in ("from app.services.assessment_questions import budget",
                   "from app.services.assessment_formats import composition",
                   "ASSESSMENT_QUESTION_FLOOR_CXO=15"):
        assert GONE.search(sample), sample


def test_nothing_names_the_old_writer() -> None:
    assert not sweep(GONE, exempt=(BACKEND / "tests" / "test_old_question_writer_removed.py",), roots=ROOTS)


def test_its_model_tasks_and_settings_are_gone() -> None:
    assert not {"question_generation", "format_composition", "coding_question_generation"} & set(MODEL_FOR_TASK)
    retired = re.compile(r"assessment_(question_floor|share|weight|composition|anchor|misconception)_")
    assert not [name for name in Settings.model_fields if retired.match(name)]

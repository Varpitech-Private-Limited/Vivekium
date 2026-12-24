"""The paper's question side is gone (register W-106): its writer, blind
checker, bank, blueprint and rules, their prompts, model tasks, settings and
sample script may not come back beside the interview's writer
(`services/assessment_conversation`). The coding review stays, to drain the
reviews completed papers still owe."""
from __future__ import annotations

import re

from app.config.llm_providers import MODEL_FOR_TASK
from app.core.config import Settings
from app.prompts import registry
from tests.removal_sweep import BACKEND, REPO, sweep

GONE = re.compile(
    r"assessment_paper[./](?:generation|writing|bank|blueprint|verify|inputs)\b"
    r"|assessment_paper import [\w, ]*\b(?:generation|writing|bank|blueprint|verify|inputs)\b"
    r"|\bPaperIncomplete\b|\bPaperInputs\b|\bsample_papers\b"
    r"|assessment_paper_(?:writing|check|conceptual|case|coding)\b|assessment_paper_check_\w+"
    r"|question_bank_(?:use_limit|min_answers|too_easy|too_hard)|QUESTION_BANK_(?:USE_LIMIT|MIN_ANSWERS|TOO_)"
)

EXEMPT = (
    BACKEND / "tests" / "test_assessment_paper_writer_removed.py",
    # Grading-report's change removes `_record_bank_outcomes`: no new question
    # carries a bank item, and the call reaches the bank only for one that does.
    BACKEND / "app" / "services" / "functional_assessment.py",
    # The interview engine's change rewrites the assessment's harness
    # scenarios, which still sit and write a paper.
    BACKEND / "harness" / "workload.py",
    BACKEND / "harness" / "doubles" / "paper_model.py",
    BACKEND / "harness" / "scenarios" / "adversarial_an_unconfirmed_key_is_never_served.yaml",
    # The paper's demo content, which the demo's own change removes with the
    # paper screens; its comments name the modules it was modelled on.
    REPO / "frontend" / "lib" / "demo-backend" / "content" / "papers",
)


def test_the_pattern_matches_a_sample() -> None:
    for sample in (
        "from app.services.assessment_paper import bank, generation",
        "from app.services.assessment_paper.inputs import PaperInputs",
        "python -m app.scripts.sample_papers",
        "QUESTION_BANK_USE_LIMIT=20",
        '"assessment_paper_check": MODEL_TERRA',
    ):
        assert GONE.search(sample), sample
    assert not GONE.search("from app.services.assessment_paper import coding_review, syntax")


def test_nothing_names_the_paper_writer() -> None:
    assert not sweep(GONE, exempt=EXEMPT)


def test_its_model_tasks_prompts_and_settings_are_gone() -> None:
    assert not {"assessment_paper_writing", "assessment_paper_check"} & set(MODEL_FOR_TASK)
    assert not [name for name in registry.names() if name.startswith("assessment_paper_")]
    assert not [name for name in Settings.model_fields if name.startswith("question_bank_")]

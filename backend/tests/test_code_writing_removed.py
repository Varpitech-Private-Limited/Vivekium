"""Nobody is asked to write or recall code (Final Build Document section 5).

Jobs that write or review code are shown 10 to 20 lines of invented code and
asked what it does, where it fails or what to change; the report says "Code
reading and reasoning was checked. Code writing was not tested." The last
code-writing path, the paper's coding review and its syntax check
(`services/assessment_paper/`, the `coding_paper_review` prompt, the
`coding_quality_review` task and the `coding_review` schema), is removed, and
this sweep keeps it removed. Stored coding answers of completed papers keep
whatever review they already carry; `miti.paper` reads them as stored."""
from __future__ import annotations

import re

from app.config import llm_providers, output_schemas
from app.prompts import registry
from tests.removal_sweep import BACKEND, sweep

GONE = re.compile(
    r"services[./]assessment_paper\b|services import assessment_paper\b|\bcoding_review\b(?!_)"
    r"|\bcoding_quality_review\b|\bcoding_paper_review\b|\bsyntax_child\b|\bPAPER_CODING\b"
)
EXEMPT = (
    BACKEND / "tests" / "test_code_writing_removed.py",
    # Their own samples and lists of what they keep removed.
    BACKEND / "tests" / "test_assessment_paper_writer_removed.py",
    BACKEND / "tests" / "test_paper_delivery_removed.py",
    BACKEND / "tests" / "test_llm_task_routing.py",
    # The paper's grading reads reviews completed papers already hold; its
    # docstring names where they came from.
    BACKEND / "app" / "services" / "miti" / "paper.py",
)


def test_the_pattern_matches_a_sample() -> None:
    for sample in (
        "from app.services.assessment_paper import coding_review",
        "app/services/assessment_paper/syntax.py",
        '"coding_quality_review": "terra"',
        "registry.render('coding_paper_review')",
        "locks.PAPER_CODING",
    ):
        assert GONE.search(sample), sample
    # The miti failure codes of stored reviews are not the reviewer.
    assert not GONE.search('FAILURE_CODING_REVIEW_FAILED = "coding_review_failed"')


def test_nothing_names_the_code_writing_path() -> None:
    hits = sweep(GONE, exempt=EXEMPT)
    assert not hits, "\n".join(map(str, hits))


def test_its_task_schema_prompt_and_folder_are_gone() -> None:
    assert "coding_quality_review" not in llm_providers.TIER_FOR_TASK
    assert "coding_review" not in output_schemas.SCHEMAS
    assert "coding_paper_review" not in registry.names()
    assert not list((BACKEND / "app" / "services" / "assessment_paper").glob("*.py"))


def test_the_question_check_refuses_asking_for_code() -> None:
    from app.services.assessment_conversation import style

    for question in (
        "Write a function that removes duplicate orders from the daily file, please?",
        "Can you write a SQL query that finds the late settlements in the ledger?",
        "How would you code the retry loop for the payment client you built?",
    ):
        assert style.defects(question), question

"""The PPI question writer is gone (2026-12-25): `ppi_interview.write_question`,
its payload builder, its evidence brief and its prompt `ppi_write_question`.
Nothing called it; the AI interview (`assessment_conversation.writer`) writes
every question and its rubric. `DEFAULT_RUBRIC` and `load_for_link` stay."""
from __future__ import annotations

import re

from app.prompts import registry
from app.services import ppi_interview
from tests.removal_sweep import BACKEND, sweep

GONE = re.compile(
    r"ppi_interview\.(?:write_question|request_payload|build_evidence_brief|EvidenceBrief|department_hints"
    r"|is_rubric_scored|RUBRIC_BANDS|_class_instructions|_matching_probe)\b"
    r"|ppi_interview import [\w, ]*\b(?:write_question|request_payload|build_evidence_brief|EvidenceBrief)\b"
    r"|\bppi_write_question\b"
)

EXEMPT = (
    BACKEND / "tests" / "test_ppi_writer_removed.py",
    # Names and seconds of test files, never a reference.
    BACKEND / "tests" / "shard_durations.json",
)


def test_the_pattern_matches_a_sample() -> None:
    for sample in (
        "await ppi_interview.write_question(session=None)",
        "from app.services.ppi_interview import write_question",
        'registry.render("ppi_write_question")',
        "ppi_interview._matching_probe(question, probes)",
    ):
        assert GONE.search(sample), sample
    assert not GONE.search("from app.services.ppi_interview import DEFAULT_RUBRIC")
    assert not GONE.search("await ppi_interview.load_for_link(session, link.id)")


def test_nothing_names_the_ppi_writer() -> None:
    assert not sweep(GONE, exempt=EXEMPT)


def test_only_the_standard_and_the_loader_remain() -> None:
    assert sorted(ppi_interview.__all__) == ["DEFAULT_RUBRIC", "load_for_link"]
    assert not hasattr(ppi_interview, "write_question")
    assert "ppi_write_question" not in registry.names()

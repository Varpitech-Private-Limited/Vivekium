"""The Department Evidence Graph and the PPI context are gone (2026-12-25):
`hiring/evidence_graph.py` and `vaada_context.py` were read only by the PPI
question writer, removed the same day (`test_ppi_writer_removed.py`). Vaada
is the AI interview (`assessment_conversation`). The Runbook data they read
(`runbook_data/*.yaml`) stays: other readers and the parity tests use it."""
from __future__ import annotations

import importlib.util
import re

from app.services.agents import identity
from tests.removal_sweep import BACKEND, sweep

GONE = re.compile(
    r"hiring\.evidence_graph\b|hiring import [\w, ]*\bevidence_graph\b|\bvaada_context\b|\bVaadaContext\b"
)

EXEMPT = (
    BACKEND / "tests" / "test_evidence_graph_removed.py",
    # Names and seconds of test files, never a reference.
    BACKEND / "tests" / "shard_durations.json",
)


def test_the_pattern_matches_a_sample() -> None:
    for sample in (
        "from app.services.hiring import evidence_graph",
        "from app.services.hiring import ontology, evidence_graph",
        '"app.services.hiring.evidence_graph"',
        "from app.services.vaada_context import VaadaContext",
    ):
        assert GONE.search(sample), sample
    assert not GONE.search("from app.services.hiring import department_models, layers")


def test_nothing_names_the_evidence_graph_or_the_ppi_context() -> None:
    assert not sweep(GONE, exempt=EXEMPT)


def test_the_modules_are_gone_and_vaada_names_the_interview() -> None:
    assert importlib.util.find_spec("app.services.hiring.evidence_graph") is None
    assert importlib.util.find_spec("app.services.vaada_context") is None
    vaada = identity.get(identity.VAADA)
    assert "app.services.assessment_conversation.writer" in vaada.implemented_by

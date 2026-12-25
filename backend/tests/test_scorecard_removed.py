"""The frozen matrix's read half and the matrix form of G1 are gone
(2026-12-25): `hiring/scorecard.py` and `hiring.gates.scorecard_gate`. Their
last reader was the evidence graph behind the PPI question writer, removed the
same day. G1 is `hiring.gates.contract_gate`, asked by the live grader
(`miti.live.load_contract`) of the locked skills contract."""
from __future__ import annotations

import importlib.util
import re

from app.services.hiring import gates
from tests.removal_sweep import BACKEND, sweep

GONE = re.compile(
    r"hiring\.scorecard\b|hiring/scorecard\b|hiring import [\w, ]*\bscorecard\b"
    r"|\bscorecard_gate\b|\brequire_frozen_matrix\b|\bload_frozen_matrix\b|\bScorecardNotFrozen\b"
)

EXEMPT = (
    BACKEND / "tests" / "test_scorecard_removed.py",
    # Each records the deletion in words, or asserts the name stays absent.
    BACKEND / "tests" / "test_agent_gates.py",
    BACKEND / "tests" / "test_miti_live.py",
    BACKEND / "tests" / "test_miti_pipeline.py",
    BACKEND / "tests" / "test_siddhi_live.py",
    BACKEND / "app" / "services" / "miti" / "live.py",
    BACKEND / "app" / "services" / "siddhi" / "synthesis.py",
    BACKEND / "app" / "services" / "ppi.py",
    BACKEND / "app" / "scripts" / "legacy_reset.py",
    # Names and seconds of test files, never a reference.
    BACKEND / "tests" / "shard_durations.json",
)


def test_the_pattern_matches_a_sample() -> None:
    for sample in (
        "from app.services.hiring import scorecard",
        "await scorecard.require_frozen_matrix(session, job_id)",
        "gates.scorecard_gate(matrix_items=[], approved_at=None)",
        '"app.services.hiring.scorecard"',
    ):
        assert GONE.search(sample), sample
    assert not GONE.search("gates.contract_gate(contract)")


def test_nothing_names_the_frozen_matrix_reader() -> None:
    assert not sweep(GONE, exempt=EXEMPT)


def test_the_module_is_gone_and_g1_is_the_contract_gate() -> None:
    assert importlib.util.find_spec("app.services.hiring.scorecard") is None
    assert not hasattr(gates, "scorecard_gate")
    assert gates.run_gate(gates.G1, contract=None).blocking

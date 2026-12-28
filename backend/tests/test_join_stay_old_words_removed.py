"""The old Join and Stay words are gone (build document section 1, item 4).

"Joining Prediction" is "Likely to join" and "Stay Prediction" is "Likely to
stay" (for the employer's years). The report block that carried statement,
rationale and signals (`Prediction`) is the `Likely` block with seven graded
checks, and `services/vhint/predictions.py` is `likely.py`.

Kept on purpose: `likely.from_stored`, which reads a block stored before
section 6 in today's shape (the analysis row is insert-only), and the
intelligence dictionary's metric names, which the dashboard lane owns.
"""
from __future__ import annotations

import importlib
import re

import pytest

from tests.removal_sweep import BACKEND, REPO, sweep

THIS_FILE = BACKEND / "tests" / "test_join_stay_old_words_removed.py"

GONE = re.compile(
    r"Joining Prediction|Stay Prediction|Joining and Stay Predictions"
    # One import statement only: the sweep collapses whitespace, so `[^\n]*` would
    # run to the end of the file.
    r"|vhint\.predictions\b|vhint import [\w, (]*\bpredictions\b|predictions\.(?:joining|stay|block)\b"
    r"|\bPredictionSection\b|type Prediction\b|\bPrediction\[\"signals\"\]"
)

_EXEMPT = (
    THIS_FILE,
    # Public-page copy tests list the old words to prove they are absent.
    REPO / "frontend" / "lib" / "landing-copy.test.tsx",
)


def test_the_sweep_pattern_matches_a_sample() -> None:
    assert GONE.search('title="Joining Prediction"')
    assert GONE.search("from app.services.vhint import likely, predictions")
    assert GONE.search("type Prediction = {")
    assert not GONE.search("Likely to join")
    assert not GONE.search('vhint import gate from x import y; relation in ("predictions",)')


def test_the_old_module_is_gone() -> None:
    assert not (BACKEND / "app" / "services" / "vhint" / "predictions.py").exists()
    with pytest.raises(ModuleNotFoundError):
        importlib.import_module("app.services.vhint.predictions")


def test_nothing_names_the_old_words() -> None:
    hits = sweep(GONE, exempt=_EXEMPT)
    assert not hits, hits

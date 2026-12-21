"""The shared removal sweep (`tests/removal_sweep.py`) answers as it always did.

`matches` normalises with one regex substitution and builds the offset map
only for a text that hits. These pin it to the original per-character
normaliser, so the speed-up cannot quietly reintroduce the line-break blind
spot the helper exists to close.
"""
from __future__ import annotations

import re

from tests.removal_sweep import BACKEND, DEFAULT_ROOTS, REPO, _files, matches, normalised, sweep

#: Every whitespace class `str.isspace` knows, including the odd ones.
_ODD_TEXT = (
    "alpha\n\n  beta\tgamma\r\ndelta\x0bepsilon\x0czeta\x1cX\x1dY\x1eZ\x1f"
    "eta\u00a0theta\u2003iota\u2028kappa\u3000lambda  \n mu"
)


def _reference(pattern: re.Pattern[str], text: str) -> list[tuple[int, str]]:
    flat, offsets = normalised(text)
    return [
        (text.count("\n", 0, offsets[m.start()]) + 1, m.group(0))
        for m in pattern.finditer(flat)
    ]


def test_matches_agrees_with_the_per_character_normaliser() -> None:
    for pattern in (
        r"beta gamma", r"delta epsilon zeta", r"X Y Z eta", r"theta iota kappa",
        r"lambda mu", r"alpha beta", r"[a-z]+ [a-z]+", r"nothing here",
    ):
        compiled = re.compile(pattern)
        assert matches(compiled, _ODD_TEXT) == _reference(compiled, _ODD_TEXT), pattern
    assert matches(re.compile("lambda mu"), _ODD_TEXT) == [(4, "lambda mu")]


def test_a_name_wrapped_across_lines_is_found_on_its_first_line() -> None:
    text = "one\ntwo\nretired\n    feature\nthree"
    assert matches(re.compile("retired feature"), text) == [(3, "retired feature")]


def test_the_default_tree_is_swept_and_skips_what_it_must() -> None:
    files = _files(DEFAULT_ROOTS)
    assert len(files) > 500
    names = {f.relative_to(REPO).as_posix() for f in files}
    assert "backend/tests/removal_sweep.py" in names
    assert not any("/alembic/versions/" in n or "/node_modules/" in n for n in names)
    assert "backend/tests/shard_durations.json" not in names


def test_an_exempt_directory_exempts_everything_under_it() -> None:
    pattern = re.compile(r"WHAT A SWEEP COVERS BY DEFAULT")
    assert sweep(pattern, roots=(BACKEND / "tests",)) != []
    assert sweep(pattern, roots=(BACKEND / "tests",), exempt=(BACKEND / "tests",)) == []

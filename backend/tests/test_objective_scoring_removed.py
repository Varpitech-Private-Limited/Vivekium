"""The objective scorer is gone (AI-08, 2026-12-26): `assessment_formats.
scoring.score`, `score_fill_blank`, `score_mcq_single`, `score_mcq_multi`,
`match_blank`, `normalise_blank`, `semantically_equivalent` and its prompt
`assessment_fill_blank_equivalence`. Nothing in `app/` called `score`; the AI
interview asks no multiple choice and no fill in the blank (W-106). What stays
is `correctness_word` and the stored outcome words, read by the transcript and
the earlier report view."""
from __future__ import annotations

import re

from app.prompts import registry
from app.services.assessment_formats import scoring
from tests.removal_sweep import BACKEND, sweep

GONE = re.compile(
    r"\b(?:semantically_equivalent|score_fill_blank|score_mcq_single|score_mcq_multi"
    r"|match_blank|normalise_blank|_parse_equivalence|FillBlankResult|ObjectiveScore"
    r"|assessment_fill_blank_equivalence)\b"
    r"|\b(?:format_)?scoring\.score\("
)

EXEMPT = (
    BACKEND / "tests" / "test_objective_scoring_removed.py",
    BACKEND / "tests" / "shard_durations.json",
)


def test_the_pattern_matches_a_sample() -> None:
    for sample in (
        "await format_scoring.score(session, 'fill_blank', payload, answer)",
        "scoring.score_mcq_single(payload, answer)",
        "monkeypatch.setattr(format_scoring, 'semantically_equivalent', fake)",
        'registry.render("assessment_fill_blank_equivalence")',
    ):
        assert GONE.search(sample), sample
    assert not GONE.search("format_scoring.correctness_word(score)")
    assert not GONE.search("yukti.scoring.score_candidate(x)")


def test_nothing_names_the_objective_scorer() -> None:
    assert not sweep(GONE, exempt=EXEMPT)


def test_only_the_word_projection_remains() -> None:
    assert sorted(scoring.__all__) == ["CORRECTNESS_WORDS", "correctness_word"]
    assert not hasattr(scoring, "score")
    assert "assessment_fill_blank_equivalence" not in registry.names()

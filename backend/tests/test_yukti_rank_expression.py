"""The AI Match key and the offline blend's rules (`yukti.ranking`).

Pinned:
* the AI Match key is the pre score alone (item 8): no report, ratio or cap;
* the offline blend applies the Must-have cap AFTER the blend, as a `min`;
* the grade word at inclusive-upward boundaries.

The SQL blend and its parity grid went with the Candidate Dashboard's blended
grade (build document 2026-12-27, item 8).
"""
from __future__ import annotations

import pytest

from app.services import rating
from app.services.yukti import config, ranking

STATUSES = ("pending", "scored", "not_assessed", "legacy")


def test_the_cap_is_applied_after_the_blend() -> None:
    """Overall 74 with a failed Must-have, a perfect resume and the default
    70/30 ratio: the blend is 81.8, and the cap brings it back to the ceiling,
    which grades Partly Matching. Applied inside the blend (to the overall
    alone) it would have come out Matching."""
    key = ranking.rank_score(100.0, "scored", 74, True, 70)
    assert key == ranking.must_have_ceiling()
    assert ranking.grade_word(key) == rating.GRADE_PARTLY
    uncapped = ranking.rank_score(100.0, "scored", 74, False, 70)
    assert uncapped == pytest.approx(81.8)
    assert ranking.grade_word(uncapped) == rating.GRADE_MATCHING


def test_a_candidate_below_the_ceiling_stays_below_it() -> None:
    """A `min`, never an assignment: the cap must not promote the weakest."""
    assert ranking.rank_score(20.0, "scored", 30, True, 70) == pytest.approx(27.0)


def test_the_ceiling_is_the_one_runbook_number() -> None:
    from app.services.miti import caps

    assert ranking.must_have_ceiling() == caps.band_ceiling(
        caps.BAND_CONSIDER_WITH_RESERVATIONS
    )
    assert rating.grade_for_percent(ranking.must_have_ceiling()) == rating.GRADE_PARTLY


def test_the_ranked_statuses_are_the_configs_words() -> None:
    assert set(ranking.RANKED_STATUSES) == {config.STATUS_SCORED, config.STATUS_LEGACY}
    assert set(STATUSES) == set(config.STATUSES)


def test_the_ai_match_key_is_the_pre_score_alone() -> None:
    """Item 8 (build document 2026-12-27): the list's AI Match never reads the
    report, the tenant ratio or the Must-have cap."""
    sql = ranking.pre_score_sql()
    assert "yukti_pre_score" in sql
    for blended in ("overall_score", "must_have_failed", "yukti_assessment_weight_pct"):
        assert blended not in sql
    assert "overall_score" not in ranking.grade_filter_sql(rating.GRADE_MATCHING)
    with pytest.raises(ValueError):
        ranking.pre_score_sql(link="l; DROP TABLE jobs")


@pytest.mark.parametrize(
    "score, word",
    [
        (90.0, rating.GRADE_HIGHLY),
        (89.99999999999999, rating.GRADE_HIGHLY),
        (75.0, rating.GRADE_MATCHING),
        (74.9, rating.GRADE_PARTLY),
        (60.0, rating.GRADE_PARTLY),
        (59.9, rating.GRADE_NOT),
        (None, None),
    ],
)
def test_the_grade_word_is_inclusive_upward(score, word) -> None:
    assert ranking.grade_word(score) == word

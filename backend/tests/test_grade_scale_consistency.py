"""The two client-facing word sets, asserted across every module that publishes them.

V-17 and V-18 (owner, 2026-12-09) replaced the one-scale rule of P-03 with a
pair: the overall phrase (Highly Matching, Matching, Partly Matching, Not
Matching) and the parameter grade (Very High, High, Medium, Low). Both live in
`services/rating.py`, share the cut-points 90 / 75 / 60 (inclusive upward), and
move together position by position. The next-round labels of V-29 are the
third word set and live beside them.

The publishers are the report's `rating_label`, the ranked table's AI Match
word (`yukti.ranking.grade_word`), and every one
is swept here rather than spot-checked in its own file, because a per-module
test is exactly what was in place while two of them disagreed.

Full-range, not sampled: a boundary bug is a bug at one point.
"""
from app.services import functional_assessment, rating
from app.services.vhint import grades as vhint_grades
from app.services.yukti import ranking

#: 0.0 to 100.0 in tenths.
SCORES = [tenths / 10.0 for tenths in range(0, 1001)]


def test_the_ai_match_word_is_the_phrase_set() -> None:
    for score in SCORES:
        assert ranking.grade_word(score) == rating.grade_for_percent(score), f"at {score}"


def test_rating_label_is_an_alias() -> None:
    for score in SCORES:
        assert functional_assessment.rating_label(score) == rating.grade_for_percent(score), f"at {score}"


def test_the_phrase_set_is_v17() -> None:
    assert rating.GRADES == ("Highly Matching", "Matching", "Partly Matching", "Not Matching")


def test_the_parameter_set_is_v18() -> None:
    assert rating.PARAMETER_GRADES == ("Very High", "High", "Medium", "Low")


def test_the_next_round_labels_are_v29() -> None:
    assert rating.NEXT_ROUND_LABELS == (
        "Proceed", "Proceed with focus areas", "Hold", "Do not proceed",
    )


def test_the_two_sets_move_together_at_every_point() -> None:
    """A score that reads Partly Matching as a phrase reads Medium as a grade."""
    for score in SCORES:
        phrase = rating.grade_for_percent(score)
        word = rating.parameter_grade_for_percent(score)
        assert rating.GRADES.index(phrase) == rating.PARAMETER_GRADES.index(word), f"at {score}"


def test_the_vhint_grades_are_words_with_no_cut_points() -> None:
    """V-HINT 5.0 grades are the five words of the Final Build Document section
    7, given per sub-parameter and combined in order; no score turns into one."""
    assert vhint_grades.ALL_GRADES == ("Very High", "High", "Medium", "Low", "Not enough information")
    assert not hasattr(vhint_grades, "grade_for_percent")


def test_none_in_none_out() -> None:
    assert rating.parameter_grade_for_percent(None) is None
    assert rating.parameter_word_for_phrase(None) is None


def test_the_published_order_descends_with_the_score() -> None:
    samples = (95.0, 80.0, 65.0, 20.0)
    assert [rating.grade_for_percent(s) for s in samples] == list(rating.GRADES)
    assert [rating.parameter_grade_for_percent(s) for s in samples] == list(rating.PARAMETER_GRADES)


def test_the_cut_points_are_ninety_seventyfive_sixty() -> None:
    assert rating.grade_for_percent(90) == rating.GRADE_HIGHLY
    assert rating.grade_for_percent(89.99) == rating.GRADE_MATCHING
    assert rating.grade_for_percent(75) == rating.GRADE_MATCHING
    assert rating.grade_for_percent(74.99) == rating.GRADE_PARTLY
    assert rating.grade_for_percent(60) == rating.GRADE_PARTLY
    assert rating.grade_for_percent(59.99) == rating.GRADE_NOT
    assert rating.parameter_grade_for_percent(90) == rating.PARAM_VERY_HIGH
    assert rating.parameter_grade_for_percent(75) == rating.PARAM_HIGH
    assert rating.parameter_grade_for_percent(60) == rating.PARAM_MEDIUM
    assert rating.parameter_grade_for_percent(59.99) == rating.PARAM_LOW


def test_no_publisher_carries_its_own_cut_points() -> None:
    """One implementation per concept: cut-points live in rating.py only."""
    for module in (ranking, functional_assessment, vhint_grades):
        for banned in ("HIGHLY_THRESHOLD", "MODERATELY_THRESHOLD", "MATCHING_THRESHOLD"):
            assert not hasattr(module, banned), (
                f"{module.__name__} re-declared {banned}; cut-points live in rating.py"
            )

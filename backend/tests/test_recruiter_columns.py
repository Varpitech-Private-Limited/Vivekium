"""The derived recruiter words: words or an honest None, never a guess.

CTC Match and the notice bucket (read by Yukti's answer words) and the
Candidates list's Compensation column (build document 2026-12-27, section 10).
Every function here is pure, so the whole truth table runs with no database and
no clock. The None cases matter most: a job with no budget yields NO word,
because the alternative is a fabricated comparison beside a hiring decision.
"""
from __future__ import annotations

import pytest

from app.services import recruiter_columns as rc


# ── parse_ctc_rupees ─────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("4,00,000", 400_000),          # the form's own worked example
        ("400000", 400_000),            # plain rupees
        ("4 LPA", 400_000),             # lakhs per annum
        ("4.5lpa", 450_000),            # no space, fractional
        ("12L", 1_200_000),             # the L suffix
        ("12 lakhs", 1_200_000),
        ("Rs. 6,50,000 per annum", 650_000),  # prose around the number
        ("18", 1_800_000),              # bare small number reads as lakhs
        ("999", 99_900_000),            # still under the 1000 threshold
        ("1000", 1000),                 # at 1000, rupees as typed
        ("1.15 crore", 11_500_000),     # the owner's resume: once read as 1.15 lakh
        ("Rs 1.15 crore", 11_500_000),
        ("1.15 Cr", 11_500_000),
        ("1.15 Cr.", 11_500_000),
        ("\u20b91.15cr", 11_500_000),
        ("2 crores", 20_000_000),
        ("INR 1.2 Cr per annum", 12_000_000),
        ("1,15,00,000", 11_500_000),    # crore in Indian digit grouping
        ("INR 1,15,00,000 p.a.", 11_500_000),
        ("115 lakh", 11_500_000),
        ("115 lakh per annum", 11_500_000),
    ],
)
def test_ctc_parsing_reads_what_candidates_actually_type(raw, expected):
    assert rc.parse_ctc_rupees(raw) == expected


@pytest.mark.parametrize("raw", [None, "", "   ", "negotiable", "N/A", "-"])
def test_ctc_parsing_refuses_a_non_answer(raw):
    assert rc.parse_ctc_rupees(raw) is None


def test_a_crore_expectation_is_above_a_lakh_budget():
    """The owner's report: "Rs 1.15 crore" against a 25 lakh budget read Matching."""
    assert rc.compensation_word("Rs 1.15 crore", 2_500_000, 3_000_000) == rc.COMPENSATION_NOT_MATCHING
    assert rc.ctc_match("1.15 Cr", _RANGE) == rc.CTC_ABOVE


# ── stated_expected_pay (the resume, read by code) ───────────────────────────


@pytest.mark.parametrize(
    ("resume", "stated"),
    [
        ("Asha Rao\nExpected pay: Rs 1.15 crore\nSkills: Kafka", "Rs 1.15 crore"),
        ("Current CTC: 18 LPA\nExpected CTC - 25 LPA (negotiable)", "25 LPA"),
        ("Current CTC 18 LPA | Expected CTC 22-25 LPA", "22-25 LPA"),
        ("Expected Salary (Annual): \u20b9 1.15 Cr.", "\u20b9 1.15 Cr."),
        ("Salary Expectation: INR 30,00,000 per annum", "INR 30,00,000 per annum"),
        ("Expectation: 40 lakh per annum", "40 lakh per annum"),
        ("Expected C.T.C.: 1.2 Cr", "1.2 Cr"),
    ],
)
def test_the_resume_expected_pay_is_read_as_written(resume, stated):
    assert rc.stated_expected_pay(resume) == stated


@pytest.mark.parametrize(
    "resume",
    [
        None,
        "",
        "Current CTC: 18 LPA",                       # current pay is not an expectation
        "Present salary Rs 12,00,000 per annum",
        "Expectations: to grow in a product team",   # no amount
        "Expected CTC: as per company norms",
        "I expected the migration to take 3 months",
        "Expected\n25 LPA",                          # a label and an amount on different lines
    ],
)
def test_no_expected_pay_is_read_where_none_is_stated(resume):
    assert rc.stated_expected_pay(resume) is None


_HUNDREDS_OF_DIGITS = "9" * 400


@pytest.mark.parametrize(
    "raw", [_HUNDREDS_OF_DIGITS, f"{_HUNDREDS_OF_DIGITS} crore", "1" + "0" * 400, "101 crore"]
)
def test_an_amount_past_any_pay_is_no_amount_and_never_raises(raw):
    """400 digits float to inf, and int(inf) raises: it would break the list."""
    assert rc.parse_ctc_rupees(raw) is None
    assert rc.compensation_word(raw, 2_500_000, 3_000_000) == rc.COMPENSATION_NOT_STATED


def test_the_ceiling_itself_is_still_an_amount():
    assert rc.parse_ctc_rupees("100 crore") == 1_000_000_000


@pytest.mark.parametrize(
    "resume",
    [
        f"Expected pay: {_HUNDREDS_OF_DIGITS}",
        "Expected CTC: 1," + ",".join(["00"] * 200),
        "Expected CTC: 1.123456 Cr",
    ],
)
def test_a_resume_amount_past_the_bound_is_not_read(resume):
    assert rc.stated_expected_pay(resume) is None


def test_a_trailing_comma_is_not_part_of_the_amount():
    assert rc.stated_expected_pay("Expected CTC: 25,00,000, negotiable") == "25,00,000"


def test_the_stored_key_is_one_the_compensation_guard_strips():
    from app.services import compensation_guard

    assert compensation_guard.strip_keys({rc.RESUME_EXPECTED_PAY_KEY: "25 LPA", "skills": []}) == {
        "skills": []
    }


# ── ctc_match ────────────────────────────────────────────────────────────────

_RANGE = {"ctc_min": 400_000, "ctc_max": 1_200_000}


def test_ctc_within_above_below():
    assert rc.ctc_match("6,00,000", _RANGE) == rc.CTC_WITHIN
    assert rc.ctc_match("15 LPA", _RANGE) == rc.CTC_ABOVE
    assert rc.ctc_match("2,00,000", _RANGE) == rc.CTC_BELOW


def test_ctc_boundaries_are_inclusive_ties_go_to_the_candidate():
    """House rule 8: exactly at either end is WITHIN the range."""
    assert rc.ctc_match("4,00,000", _RANGE) == rc.CTC_WITHIN
    assert rc.ctc_match("12,00,000", _RANGE) == rc.CTC_WITHIN


def test_ctc_match_is_none_when_either_side_is_silent():
    assert rc.ctc_match("6,00,000", None) is None
    assert rc.ctc_match("6,00,000", {}) is None
    assert rc.ctc_match("6,00,000", {"range_lpa": "15-22"}) is None  # legacy shape
    assert rc.ctc_match(None, _RANGE) is None
    assert rc.ctc_match("negotiable", _RANGE) is None
    # An inverted or non-positive range is a data defect, not a comparison.
    assert rc.ctc_match("6,00,000", {"ctc_min": 9, "ctc_max": 2}) is None


# ── notice_period_bucket ─────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("option", "bucket"),
    [
        ("Immediate", "Immediate"),
        ("15 days", "Within 30 days"),
        ("30 days", "Within 30 days"),
        ("45 days", "30 to 60 days"),
        ("60 days", "30 to 60 days"),
        ("90 days", "60 to 90 days"),
        ("Serving notice period", "Serving notice"),
    ],
)
def test_every_form_option_has_a_bucket(option, bucket):
    """Keyed by the form's own options, so the two lists cannot drift."""
    from app.services.application_validation import NOTICE_PERIOD_OPTIONS

    assert option in NOTICE_PERIOD_OPTIONS
    assert rc.notice_period_bucket(option) == bucket


def test_the_form_option_list_is_fully_covered():
    """A NEW option added to the form must land in a bucket or this fails."""
    from app.services.application_validation import NOTICE_PERIOD_OPTIONS

    for option in NOTICE_PERIOD_OPTIONS:
        assert rc.notice_period_bucket(option) is not None, option


def test_free_text_day_counts_bucket_inclusively():
    assert rc.notice_period_bucket("120 days") == "Above 90 days"
    assert rc.notice_period_bucket("one month, 30 days really") == "Within 30 days"
    assert rc.notice_period_bucket(None) is None
    assert rc.notice_period_bucket("depends") is None


# ── compensation_word (section 10) ───────────────────────────────────────────


@pytest.mark.parametrize(
    "expected, word",
    [
        ("25,00,000", rc.COMPENSATION_MATCHING),      # at the top of the budget
        ("10 LPA", rc.COMPENSATION_MATCHING),         # below the budget
        ("26 LPA", rc.COMPENSATION_MARGINAL),
        ("30,00,000", rc.COMPENSATION_MARGINAL),      # at the limit
        ("31 LPA", rc.COMPENSATION_NOT_MATCHING),
        (None, rc.COMPENSATION_NOT_STATED),
        ("negotiable", rc.COMPENSATION_NOT_STATED),
    ],
)
def test_compensation_against_budget_and_limit(expected, word):
    assert rc.compensation_word(expected, 2_500_000, 3_000_000) == word


def test_above_the_budget_with_no_limit_is_not_matching():
    assert rc.compensation_word("26 LPA", 2_500_000, None) == rc.COMPENSATION_NOT_MATCHING


def test_no_budget_means_no_word():
    assert rc.compensation_word("26 LPA", None, 3_000_000) is None


def test_the_compensation_words_are_the_owners():
    assert {
        rc.COMPENSATION_MATCHING, rc.COMPENSATION_MARGINAL,
        rc.COMPENSATION_NOT_MATCHING, rc.COMPENSATION_NOT_STATED,
    } == {"Matching", "Marginally matching", "Not matching", "Not stated"}

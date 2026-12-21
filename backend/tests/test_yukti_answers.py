"""The application answers: words shown beside the grade, never scored (S-21)."""
from __future__ import annotations

import pytest

from app.services import application_validation, recruiter_columns
from app.services.yukti import answers, config

RANGE = {"ctc_min": 1_200_000, "ctc_max": 1_800_000}


@pytest.mark.parametrize(
    ("expected", "word"),
    [
        ("15,00,000", recruiter_columns.CTC_WITHIN),
        ("18 LPA", recruiter_columns.CTC_WITHIN),  # the inclusive upper edge
        ("10 LPA", recruiter_columns.CTC_BELOW),
        ("25,00,000", recruiter_columns.CTC_ABOVE),
    ],
)
def test_each_ctc_answer_becomes_the_columns_word(expected: str, word: str) -> None:
    assert answers.words({"expected_ctc": expected}, RANGE) == {config.VALIDATION_CTC: word}


@pytest.mark.parametrize("option", application_validation.NOTICE_PERIOD_OPTIONS)
def test_every_notice_option_reads_through_its_bucket(option: str) -> None:
    bucket = recruiter_columns.notice_period_bucket(option)
    assert answers.words({"notice_period": option}, None) == {config.VALIDATION_NOTICE: bucket}


@pytest.mark.parametrize(
    ("ticked", "word"),
    [
        (list(application_validation.DOCUMENTS), "All documents available"),
        (["PAN card"], "Some documents available"),
        ([], "No documents available"),
    ],
)
def test_the_ticked_documents_become_a_word(ticked: list, word: str) -> None:
    got = answers.words({application_validation.DOCUMENTS_KEY: ticked}, None)
    assert got == {config.VALIDATION_DOCUMENTS: word}


@pytest.mark.parametrize("validation", [None, {}, "not a dict", []])
def test_no_answers_is_no_words(validation) -> None:
    assert dict(answers.words(validation, RANGE)) == {}


def test_unparseable_answers_are_absent() -> None:
    got = answers.words(
        {"expected_ctc": "negotiable", "notice_period": "", "documents_available": "soon"},
        RANGE,
    )
    assert dict(got) == {}


def test_ctc_without_a_job_range_is_not_compared() -> None:
    got = answers.words({"expected_ctc": "25,00,000", "notice_period": "Immediate"}, None)
    assert dict(got) == {config.VALIDATION_NOTICE: "Immediate"}


def test_the_words_never_carry_the_amount() -> None:
    for word in answers.words({"expected_ctc": "15,00,000"}, RANGE).values():
        assert not any(ch.isdigit() for ch in word)

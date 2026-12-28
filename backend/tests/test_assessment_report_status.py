"""The report availability words the candidate lists and the report route read
(2026-09-05 dashboard spec, sections 4.1 to 4.3). Moved with the module from
the retired video access tests on 2026-12-28."""
from __future__ import annotations

from app.services import assessment_report_status as report_status


def test_mode_labels_are_the_specified_words() -> None:
    assert report_status.mode_label("video_interview") == "Video interview"
    assert report_status.mode_label("conversational") == "Conversational"
    # No session yet is Not started, never a claimed mode.
    assert report_status.mode_label(None) == "Not started"


def test_vhint_word_derivation_matches_the_report_presence() -> None:
    assert (
        report_status.vhint_status(opens=True, finished=True, given_up="never read")
        == ("Available", None)
    )
    # Finished assessment, synthesis not delivered yet: in flight.
    assert report_status.vhint_status(opens=False, finished=True)[0] == "Processing"
    # An unfinished assessment is not a report in flight.
    assert report_status.vhint_status(opens=False, finished=False)[0] == "Not available"
    # One nothing orders any more says so, and is not in flight either.
    assert (
        report_status.vhint_status(opens=False, finished=True, given_up="It could not be written.")
        == ("Not available", "It could not be written.")
    )


def test_proctoring_word_reuses_the_existing_report_presence() -> None:
    word = report_status.proctoring_status_word
    assert word(has_proctoring_report=True, has_proctoring_session=True) == "Available"
    assert word(has_proctoring_report=False, has_proctoring_session=True) == "Processing"
    assert word(has_proctoring_report=False, has_proctoring_session=False) == "Not available"

"""An earlier report read into the 4.0 shape from what was recorded
(register W-94, checklist D16): nothing is graded again, nothing is invented
and what was never collected reads Not assessed."""
from __future__ import annotations

import json

import pytest

from app.schemas.vhint_report import VHintReport
from app.services.vhint import legacy
from tests.vhint_earlier_fixture import content, dimension, older_report, recorded

NOT_ASSESSED = "Not assessed"


def built(**changes) -> dict:
    payload = legacy.build(recorded(**changes))
    VHintReport.model_validate(payload)
    return payload


def before_the_analysis(**changes) -> dict:
    return built(
        content=None, report=older_report(), overall_grade="Partly Matching",
        group_grades={"must_have": "Partly Matching", "behavioural": "Matching"}, **changes,
    )


@pytest.mark.parametrize(
    ("recorded_word", "phrase"),
    [
        ("Very High", "Highly Matching"), ("High", "Matching"), ("Medium", "Partly Matching"),
        ("Low", "Not Matching"), ("Matching", "Matching"), (None, NOT_ASSESSED),
        ("Not assessed", NOT_ASSESSED), ("Excellent", NOT_ASSESSED),
    ],
)
def test_the_old_words_keep_their_position(recorded_word: str | None, phrase: str) -> None:
    assert legacy.match_word(recorded_word) == phrase


def test_a_version_three_analysis_keeps_its_recorded_grades() -> None:
    report = built()
    assert report["from_earlier_assessment"] is True
    assert [(p["key"], p["grade"]) for p in report["parameters"]] == [
        ("job_requirements", "Matching"), ("functional_alignment", "Highly Matching"),
        ("business_match", "Partly Matching"), ("performance_outcomes", "Not Matching"),
    ]
    assert [point["grade"] for point in report["overall"]["radar"]] == [
        p["grade"] for p in report["parameters"]
    ]
    assert report["overall"]["grade"] == "Partly Matching"
    assert report["overall"]["recommendation"] == "Hold"
    assert report["overall"]["must_have_note"] == legacy.MUST_HAVE_CAP
    outcomes = report["parameters"][3]["groups"][0]["lines"]
    assert [line["grade"] for line in outcomes] == [
        "Highly Matching", "Partly Matching", "Not Matching"
    ]
    # Read in today's shape: the stored word is the grade; the old signals
    # carried no grade, so there are no checks.
    assert (report["joining"]["grade"], report["stay"]["grade"]) == ("High", "Medium")
    assert report["stay"]["remark"] == "Growth matters most to this candidate."
    assert report["stay"]["questions"] == ["What would keep you here for two years?"]
    assert report["joining"]["checks"] == report["stay"]["checks"] == []


def test_the_skill_rows_carry_what_was_found_and_where() -> None:
    first = built()["parameters"][0]
    must, nice, capabilities = first["groups"]
    assert [(line["name"], line["grade"]) for line in must["lines"]] == [
        ("Test design", "Highly Matching"), ("API testing", "Not Matching"),
    ]
    assert [(e["source"], e["status"]) for e in must["lines"][0]["evidence"]] == [
        ("Assessment", "Observed in assessment"), ("Resume", "Candidate-reported"),
    ]
    assert [(line["name"], line["grade"]) for line in nice["lines"]] == [
        ("Playwright", NOT_ASSESSED)
    ]
    assert "Ownership" in [line["name"] for line in capabilities["lines"]]
    assert first["gaps"] == ["API testing"]
    assert first["coverage"].endswith("Not assessed: Playwright.")


def test_a_skill_with_a_score_and_no_assessment_is_not_graded() -> None:
    row = dimension("must_have", "Go", 0, "Nothing was asked.")
    row.assessment_status = "not_assessed"
    lines = built(dims=[row])["parameters"][0]["groups"][0]["lines"]
    assert [(line["name"], line["grade"]) for line in lines] == [("Go", NOT_ASSESSED)]


def test_a_report_older_than_the_analysis_says_what_it_never_collected() -> None:
    report = before_the_analysis()
    assert report["overall"]["grade"] == "Partly Matching"
    assert report["overall"]["recommendation"] == legacy.NO_RECOMMENDATION
    first, *rest = report["parameters"]
    assert first["remarks"] == "Tests carefully. The API work is thin."
    assert first["probes"] == ["Which API did you test last?"]
    assert first["contradictions"] == ["Team size: The resume and the answer differ."]
    for block in rest:
        assert (block["grade"], block["remarks"]) == (NOT_ASSESSED, legacy.NOT_COLLECTED)
        assert block["groups"] == block["chart"] == block["probes"] == block["gaps"] == []
    for key in ("joining", "stay"):
        assert report[key]["grade"] == "Not enough information"
        assert report[key]["remark"] == legacy.NOT_COLLECTED


def test_nothing_recorded_means_nothing_said() -> None:
    """No skill, no summary, no answer: every grade reads Not assessed."""
    report = built(content=None, report=None, dims=[], exchanges=[], facts={}, group_grades={})
    grades = {report["overall"]["grade"], *(p["grade"] for p in report["parameters"])}
    assert grades == {NOT_ASSESSED}
    assert report["joining"]["grade"] == report["stay"]["grade"] == "Not enough information"
    assert report["overall"]["strengths"] == report["overall"]["gaps"] == []
    assert report["candidate"]["facts"] == []
    assert report["transcript"]["sections"] == []


def test_the_first_analyses_kept_counts_and_no_reader_sees_them() -> None:
    old = content()
    for sub in old["parameters"]["A"]["sub"]:
        sub["evidence"] = {"demonstrated": 731, "partly": 732, "not_shown": 733}
    shown = json.dumps(built(content=old, dims=[]))
    assert not any(count in shown for count in ("731", "732", "733"))


def test_the_transcript_is_whole_in_order_and_as_answered() -> None:
    answered = recorded().exchanges
    answered[0].answer = "By what breaks \u2014 for a customer."
    report = built(exchanges=answered)
    items = [item for section in report["transcript"]["sections"] for item in section["items"]]
    assert [item["number"] for item in items] == [1, 2, 3]
    # The candidate's own words are never rewritten; the prose around them is.
    assert items[0]["answer"] == "By what breaks \u2014 for a customer."
    assert "\u2014" not in json.dumps(report | {"transcript": None}, ensure_ascii=False)
    assert (items[1]["result"], items[1]["correct_answer"]) == ("Right", "201")
    assert items[0]["result"] is None and items[0]["correct_answer"] is None
    assert (items[2]["answer"], items[2]["result"]) == ("No response recorded",) * 2


def test_a_kept_answer_carries_the_recorded_remark() -> None:
    report = built()
    first = report["transcript"]["sections"][0]["items"][0]
    assert first["explanation"] == "Puts the customer first and gives no example."

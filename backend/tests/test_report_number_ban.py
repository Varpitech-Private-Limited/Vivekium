"""The serialiser-level number ban, walked over every export format (D8).

    spec-doc6 §4.5: "A test walks every field of a rendered V-HINT payload, in
    every export format, and asserts no numeric score, band value, percentage,
    or dimension figure is present. This is the enforcement of D8."

    spec-doc6 D8: the Vivekium Score "renders in the candidate list and
    nowhere else. It must be technically impossible for it to enter a delivered
    report."

The format is `FunctionalReportOut`, the graded assessment's API response. The
V-HINT report and its PDF have their own closed shape, whose fields
`test_vhint_report_delivery.py` holds to words. The text-level ban is tested
below, because an email that quotes a report would reach for exactly it.

WHAT THIS FILE ASSERTS THAT A GREP COULD NOT
-----------------------------------------------
That the walker visited the field. A "no violations" assertion cannot tell a
clean payload from a walker that stopped at the first level, so
`test_the_walk_reaches_every_leaf_of_the_payload` pins the reached-path set and
`test_a_number_hidden_at_every_depth_is_found` plants one at each depth.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

import pytest
from pydantic import ValidationError

from app.schemas.assessments import FunctionalReportOut
from app.schemas.reports import ReadyPickNoteOut
from app.services.siddhi import numbers

GENERATED_AT = datetime(2026, 8, 29, tzinfo=timezone.utc)


def _dimension(name: str) -> dict:
    return {
        "name": name,
        "description": "What the job asks of this criterion.",
        "grade": "Matching",
        "required_level": "Matching",
        "remark": (
            "Described owning the migration end to end, naming the rollback "
            "they wrote and the on-call week they spent watching it settle."
        ),
    }


def _axes() -> list[dict]:
    return [
        {
            "axis": axis,
            "requirement_band": "Matching",
            "requirement_index": 3,
            "candidate_band": "Matching",
            "candidate_index": 3,
        }
        for axis in ("Architecture", "Delivery", "Judgement")
    ]


def _payload() -> dict:
    return {
        "id": uuid.uuid4(),
        "job_candidate_link_id": uuid.uuid4(),
        "reference_code": "K7QP-2M4X-9TB1",
        "grade": "non_managerial",
        "ai_score": [_dimension("Skills present")],
        "overall_grade": "Matching",
        "overall_summary": "Consistent evidence of ownership across the stack.",
        "must_have": [_dimension("Distributed Systems")],
        "nice_to_have": [_dimension("Observability")],
        "behavioural": [_dimension("Judgement under pressure")],
        "technical": [],
        "validation": {
            "captured": True,
            "fields": [
                # A CTC and a notice period are numbers the candidate typed.
                # They are the one thing the report reproduces untouched.
                {"label": "Current CTC", "value": "1800000", "group": "Application"},
                {"label": "Notice period", "value": "60 days", "group": "Application"},
                {
                    "label": "Why does this role interest you?",
                    "value": "I want to own reliability for a platform at scale.",
                    "group": "Application",
                },
            ],
        },
        "gap_analysis": {
            "focus_summary": "Spend the interview on incident judgement.",
            "must_have_cap_applied": False,
            "groups": [
                {
                    "category": "must_have",
                    "label": "Must-have",
                    "items": [],
                    "no_gaps_statement": "No Must-have gaps identified.",
                },
                {
                    "category": "behavioural",
                    "label": "Behavioural Competencies",
                    "items": [
                        {
                            "name": "Judgement under pressure",
                            "grade": "Partly Matching",
                            "remark": "Named the outage but not the decision.",
                            "probes": ["Walk through the call you made first."],
                        }
                    ],
                    "no_gaps_statement": None,
                },
            ],
        },
        "suggested_interview_questions": [],
        "radar_charts": [
            {"key": "overall", "title": "Overall", "axes": _axes()},
            {"key": "must_have", "title": "Must-have", "axes": _axes()},
            {"key": "nice_to_have", "title": "Nice-to-have", "axes": _axes()},
        ],
        "radar_bands": ["Highly Matching", "Matching", "Partly Matching", "Not Matching"],
        "radar_series": ["Job requirement", "Candidate"],
        "synthesized_at": GENERATED_AT,
        "immutable": True,
    }


def _report_out() -> FunctionalReportOut:
    return FunctionalReportOut(**_payload())


# ── The Proctoring Report travels inside the payload ─────────────────────────


def _proctoring_section() -> dict:
    """A populated Proctoring Report, composed by the real composer.

    Built rather than hand-written, because a hand-written fixture would only
    prove that a dict somebody typed carries no number. What has to hold is
    that the SENTENCES the product generates carry none, including their
    spelled-out counts and approximate durations.
    """
    import uuid as _uuid
    from datetime import timedelta

    from app.models.proctoring import OUTCOME_COMPLETED, QUALITY_GOOD
    from app.services.proctoring import catalog as proctoring_catalog
    from app.services.proctoring import report as proctoring_report

    start = datetime(2026, 8, 29, 10, 0, tzinfo=timezone.utc)

    class _Session:
        id = _uuid.uuid4()
        consented_at = start
        started_at = start
        ended_at = start + timedelta(minutes=38)
        outcome = OUTCOME_COMPLETED
        warnings_used = 2
        termination_reason = None
        session_quality = QUALITY_GOOD

    def _view(event_type: str, minute: int, duration_ms=None, warning_number=None):
        return proctoring_report.EventView(
            event_type=event_type,
            occurred_at=start + timedelta(minutes=minute),
            duration_ms=duration_ms,
            path=proctoring_catalog.spec_for(event_type).path,
            warning_issued=warning_number is not None,
            warning_number=warning_number,
            metadata={},
        )

    content = proctoring_report.compose(
        candidate_name="Fixture Candidate",
        assessment_name="Tatva Assessment for Platform Engineer",
        ps=_Session(),
        events=[
            _view("WINDOW_FOCUS_LOST", 3, 9_000, warning_number=1),
            _view("DEVICE_DETECTED_PHONE", 11, 30_000, warning_number=2),
            _view("FACE_ABSENT_BRIEF", 19, 7_000),
            _view("BLOCKED_ACTION_ATTEMPTED", 22),
            _view("FAST_TEXT_ENTRY", 26, 40_000),
        ],
    )
    return {**content, "generated_at": GENERATED_AT}


def test_a_report_carrying_a_proctoring_section_still_serialises() -> None:
    """The Proctoring Report is the final section of the delivered V-HINT
    payload, so it passes through the same serialiser-level ban as everything
    else. A count rendered as a digit anywhere in it would refuse the whole
    document, which is the correct failure and a loud one."""
    payload = _payload()
    payload["proctoring"] = _proctoring_section()
    report = FunctionalReportOut(**payload)
    assert report.proctoring is not None
    assert not numbers.scan(report, path="vhint.json")


# ── The clean report survives ────────────────────────────────────────────────


def test_a_clean_report_serialises() -> None:
    """The ban must not be so blunt that a real report cannot be delivered.

    Asserted first, because a check that refuses everything passes every leak
    test and ships nothing.
    """
    report = _report_out()
    numbers.assert_clean(report, where="vhint.json")
    assert report.model_dump()["overall_grade"] == "Matching"


# ── The walk actually walks ──────────────────────────────────────────────────


def test_the_walk_reaches_every_leaf_of_the_payload() -> None:
    """A "no violations" result proves nothing if the walker stopped early.

    Every field of the response model has to be reached, including the ones
    nested three containers deep, which is where a score would actually be
    hidden.
    """
    paths = set(numbers.known_paths(_report_out()))
    for expected in (
        "payload.overall_summary",
        "payload.ai_score[0].remark",
        "payload.must_have[0].grade",
        "payload.radar_charts[0].axes[0].candidate_index",
        "payload.gap_analysis.groups[1].items[0].probes[0]",
        "payload.validation.fields[0].value",
        "payload.radar_bands[0]",
        "payload.immutable",
    ):
        assert expected in paths, expected


@pytest.mark.parametrize(
    "mutate,where",
    [
        (lambda p: p.__setitem__("ready_pick_score", 82), "top level"),
        (lambda p: p["must_have"][0].__setitem__("score", 74), "a dimension row"),
        (
            lambda p: p["gap_analysis"]["groups"][1]["items"][0].__setitem__(
                "score", 61
            ),
            "a gap item",
        ),
        (
            lambda p: p["gap_analysis"].__setitem__("composite", 68.5),
            "the gap section",
        ),
        (lambda p: p["radar_charts"][0].__setitem__("score", 74), "a chart"),
    ],
)
def test_a_number_hidden_at_every_depth_is_found(mutate, where) -> None:
    """One planted number per depth. Depth is exactly what a leak relies on."""
    payload = _payload()
    mutate(payload)
    violations = numbers.scan(payload)
    assert violations, where
    assert any(v.rule == numbers.RULE_NUMERIC_FIELD for v in violations)


# ── The Vivekium Score, specifically ───────────────────────────────────────


def test_an_undeclared_score_never_enters_the_json_response_at_all() -> None:
    """The first of two independent stops. A response model is a closed shape,
    so a score handed to it from a route is dropped before serialisation."""
    payload = _payload()
    payload["ready_pick_score"] = 82
    assert "ready_pick_score" not in FunctionalReportOut(**payload).model_dump()


def test_a_declared_score_field_makes_the_response_model_refuse_to_construct() -> None:
    """The second stop, and the one D8 is actually about.

    The realistic leak is not a stray dict key; it is somebody adding
    `ready_pick_score: int` to the response model because the dashboard needs
    it, in a release where the report and the candidate list are being worked on
    together. That change now fails at construction, on every report, rather
    than shipping the number to a client.
    """

    class ReportWithAScore(FunctionalReportOut):
        ready_pick_score: int = 82

    # Pydantic wraps a validator's ValueError, so the type on the way out is
    # ValidationError and the ban's own message travels inside it. Asserted on
    # the message rather than the class for exactly that reason: what has to
    # survive is the field name, which is what tells the next reader which line
    # to revert.
    with pytest.raises(ValidationError) as caught:
        ReportWithAScore(**_payload())
    assert "ready_pick_score" in str(caught.value)
    assert "numeric_field" in str(caught.value)


def test_a_band_value_and_a_confidence_number_are_both_refused() -> None:
    payload = _payload()
    payload["band_value"] = 3
    payload["confidence_score"] = 0.82
    violations = numbers.scan(payload)
    assert {v.path for v in violations} == {"payload.band_value", "payload.confidence_score"}


# ── Prose, not only fields ───────────────────────────────────────────────────


@pytest.mark.parametrize(
    "remark",
    [
        "They scored 82 on distributed systems and should be advanced.",
        "Rated 7/10 against the required level for this competency.",
        "This candidate sits in the top 12% of the applicant pool.",
        "Matching (74) on the evidence recorded in the conversation.",
        "Cut checkout latency by 30% over the migration window.",
        "A 68 percent match against the role as defined.",
    ],
)
def test_score_shaped_prose_is_refused_wherever_it_appears(remark: str) -> None:
    """A number does not have to be a field. The remark is written by a model
    that has just been asked to assess somebody, which is precisely where
    "demonstrates strong 8/10 capability" comes from."""
    payload = _payload()
    payload["must_have"][0]["remark"] = remark
    violations = numbers.scan(payload)
    assert violations, remark
    assert all(v.rule == numbers.RULE_SCORE_PROSE for v in violations)


@pytest.mark.parametrize(
    "remark",
    [
        "Rates 8 out of 10 on the rubric written for this competency.",
        "Sits at 8 out of 10 for depth against what the role asks.",
        "Scored 7 out of 12 across the questions probing this item.",
    ],
)
def test_a_score_stated_out_of_a_total_is_refused_in_a_report(remark: str) -> None:
    """The gap this closes, measured on 2026-09-03: every one of these passed
    the whole ban.

    `conversation_guardrails.contains_forbidden_number` carries an out-of-N
    pattern, and it deliberately restricts the denominator and refuses to fire
    when a word follows, because it guards INTERVIEWER SPEECH where
    "7 out of 10 services" is ordinary technical content. In a delivered report
    a trailing word is just what a sentence looks like, so that restriction
    left the most natural way a model states a score wide open. The rule is
    report-specific and lives with the other two report-specific rules.
    """
    payload = _payload()
    payload["must_have"][0]["remark"] = remark
    violations = numbers.scan(payload)
    assert violations, remark
    assert all(v.rule == numbers.RULE_SCORE_PROSE for v in violations)


def test_ordinary_technical_language_in_a_remark_is_not_refused() -> None:
    """The hard part is the distinction, not the detection. A remark naming the
    candidate's own work is the report doing its job."""
    payload = _payload()
    payload["must_have"][0]["remark"] = (
        "Brought p99 latency under 200ms on the checkout path by moving the "
        "session lookup behind a cache, and named the rollback they wrote."
    )
    assert numbers.scan(payload) == []


def test_a_score_in_an_email_body_is_refused() -> None:
    with pytest.raises(numbers.NumberInDeliveredReport):
        numbers.assert_text_clean(
            "The candidate scored 82 and is Highly Matching.",
            where="vhint.email_body",
        )


# ── The two exemptions, both narrow ──────────────────────────────────────────


def test_the_radar_band_index_is_allowed_only_inside_a_chart() -> None:
    """A radar has no geometry without a radius, and the four grades ARE the
    axis. The licence is that narrow: the same field name anywhere else in the
    payload is a disclosed score."""
    assert numbers.scan(_payload()) == []
    payload = _payload()
    payload["candidate_index"] = 3
    violations = numbers.scan(payload)
    assert [v.path for v in violations] == ["payload.candidate_index"]


def test_the_candidates_own_submission_may_carry_numbers() -> None:
    """A current CTC is an amount and a notice period is a count of days. The
    Validation section is the candidate's own unrated submission reproduced
    exactly as submitted, and a product that withheld or reworded it would have
    falsified an application field in a document a client decides from."""
    payload = _payload()
    payload["validation"]["fields"].append(
        {"label": "Expected CTC", "value": 2400000, "group": "Application"}
    )
    assert numbers.scan(payload) == []


def test_a_score_smuggled_into_the_validation_section_is_still_refused() -> None:
    """The verbatim exemption relaxes the numeric-field rule and hands over to
    the score-shaped-key rule. A Vivekium Score does not become acceptable by
    being put somewhere the candidate's own answers live."""
    payload = _payload()
    payload["validation"]["ready_pick_score"] = 82
    violations = numbers.scan(payload)
    assert [v.rule for v in violations] == [numbers.RULE_SCORE_KEY]


def test_a_candidates_own_words_are_never_scanned_for_prose_violations() -> None:
    """Refusing to deliver a report because an applicant wrote "I scored 82 in
    my entrance exam" would withhold the document over the one section the
    product promises to reproduce untouched."""
    payload = _payload()
    payload["validation"]["fields"][2]["value"] = (
        "I scored 82 in the entrance exam and placed in the top 5% of my batch."
    )
    assert numbers.scan(payload) == []


# ── Booleans, dates and identifiers are not numbers ──────────────────────────


def test_a_boolean_flag_is_not_a_score() -> None:
    """`isinstance(True, int)` is True, which would otherwise make every
    `immutable: true` in the product a violation."""
    assert numbers.scan({"immutable": True, "must_have_cap_applied": False}) == []


def test_a_timestamp_and_a_uuid_are_not_scores() -> None:
    assert numbers.scan(
        {"synthesized_at": GENERATED_AT, "id": uuid.uuid4()}
    ) == []


# ── The note the dashboard renders ───────────────────────────────────────────


def test_the_ready_pick_note_response_carries_the_sentence_and_no_refs() -> None:
    """A ref is an internal audit locator. It identifies a row and authorises
    nothing, and a locator shipped to a browser is one somebody will eventually
    read back as permission."""
    note = ReadyPickNoteOut(sentence="Strongest on Distributed Systems, graded Matching.")
    assert note.model_dump() == {
        "sentence": "Strongest on Distributed Systems, graded Matching."
    }
    assert "evidence_refs" not in note.model_dump()

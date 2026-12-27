"""Join and Stay pure rules (spec section 18): inputs, lock needs, answers,
scrub, grades and tenure tags. No database."""
from __future__ import annotations

from datetime import date

import time

import pytest
from pydantic import ValidationError

from app.schemas.assessment_conversation import (
    JOIN_STAY_EXPLAIN_MAX_CHARS,
    JOIN_STAY_MAX_CHOICES,
    JoinStayAnswerIn,
)
from app.services.vhint import join_stay as js

TODAY = date(2026, 12, 14)
OFFER = {k: {"level": "Offered", "example": None} for k in js.DRIVER_KEYS}
FULL = {
    "stay_horizon_years": 3, "needed_by_date": "2027-01-31", "max_notice_days": 30,
    "notice_buyout_allowed": True, "decision_days_after_final_round": 5,
    "role_offer": OFFER,
}


def test_lock_needs_pay_every_field_and_six_offers() -> None:
    assert len(js.missing_for_lock({}, None, None)) == 1 + 5 + 6
    assert js.missing_for_lock(FULL, 1, 2) == []
    assert js.missing_for_lock(FULL, 1, None) == ["the pay range"]
    assert js.is_complete(FULL) and not js.is_complete({})
    sentence = js.lock_refusal(["a", "b", "c"])
    assert sentence == "Answer the Join and Stay questions before locking: a, b and c."


def test_merge_validates_and_merges_per_driver() -> None:
    merged = js.merge_inputs(FULL, {"role_offer": {"pay_path": {"level": "Partly", "example": "Review at a year"}}})
    assert merged["role_offer"]["pay_path"]["level"] == "Partly"
    assert merged["role_offer"]["growth"]["level"] == "Offered"
    assert js.merge_inputs(FULL, {"notice_buyout_allowed": False}).get("notice_buyout_limit_inr") is None
    for bad in (
        {"stay_horizon_years": 0}, {"stay_horizon_years": True}, {"max_notice_days": 366},
        {"needed_by_date": "31-01-2027"}, {"decision_days_after_final_round": 91},
        {"role_offer": {"growth": {"level": "Maybe"}}}, {"role_offer": {"fun": {"level": "Offered"}}},
        {"past_leavers_note": "word " * 61}, {"retention_note": "a \u2014 b"}, {"other": 1},
        {"role_offer": {"scope": {"level": "Offered", "example": "word " * 26}}},
    ):
        with pytest.raises(js.JoinStayRefused):
            js.merge_inputs(FULL, bad)


SECTION_6 = (
    "What have you heard about this company? Is there anything you want cleared up? "
    "Please do not give names.",
    "If you had two offers today, how would you choose?",
    "Why do you want to leave? Choose up to two.",
    "Do you need to move soon, are you waiting for the right role, or only exploring?",
    "Choose your top three, in order: pay, role, career growth, next grade, culture, "
    "location, flexibility.",
    "If your present company fixed this, would you stay?",
    "Could the same problem exist here?",
    "What must be true for you to stay for 3 years? Choose up to two.",
)
STATED = {
    "expected_pay": {"value": "Stated", "vs_requirement": "Within range"},
    "notice": {"value": "30 days", "vs_requirement": "Within the joining window"},
    "work_mode_location": {"value": "Office", "vs_requirement": "Matches"},
}


def _say(key: str, *choices: str, why: str | None = None) -> dict:
    return js.clean_answer(key, {"choices": list(choices), "explanation": why})


def _answers(**over: dict) -> dict:
    base = {
        "urgency": _say("urgency", "I am waiting for the right role"),
        "top_three": _say("top_three", "Role", "Career growth", "Pay"),
        "leave_reason": _say("leave_reason", "Growth"),
        "same_problem": _say("same_problem", "I do not think so"),
        "counter_fix": _say("counter_fix", "No, I would still leave"),
        "other_offers": _say("other_offers", "Yes, in early talks"),
        "two_offers": _say("two_offers", "Role"),
        "heard": _say("heard", "Support for the role"),
        "must_be_true": _say("must_be_true", "A clear path to grow"),
        "growth": _say("growth", "Leading a team"),
        "manager": _say("manager", "Freedom with clear goals"),
        "daily_work": _say("daily_work", "Most of it suits me, and I have questions"),
        "hiring": _say("hiring", "Fine so far"),
    }
    base.update(over)
    return base


def test_about_twelve_questions_with_the_eight_of_section_6() -> None:
    listed = js.questions(3)
    assert 12 <= len(listed) <= 14
    texts = [q["text"] for q in listed]
    assert all(text in texts for text in SECTION_6)
    assert js.questions(None)[8]["text"].endswith("the period this employer expects? Choose up to two.")
    for q in listed:
        assert q["options"] and q["checks"] and q["employer_sees"]
        assert all(c in js.CHECK_LABELS for c in q["checks"])
    # Every check is fed by a question or by an application fact.
    fed = {c for q in listed for c in q["checks"]} | {
        "pay_offer", "notice", "family_location", "ties"
    }
    assert fed == set(js.CHECK_LABELS)
    private = {q["key"]: q["notice"] for q in listed if q["private"]}
    assert private["heard"] == private["two_offers"] == js.PRIVATE_NOTICE
    assert "only the topic" in js.PRIVATE_NOTICE
    # Facts the application already holds are never asked again.
    assert not {"notice", "earliest_join_date", "expected_pay", "location"} & set(js.QUESTION_KEYS)


def test_answers_are_validated() -> None:
    assert js.clean_answer("urgency", None) == {"skipped": True}
    assert _say("top_three", "Pay", "Role", "Culture")["choices"] == ["Pay", "Role", "Culture"]
    for key, answer in (
        ("urgency", {"choices": ["Maybe"]}),
        ("urgency", {"choices": ["I am only exploring", "I need to move soon"]}),
        ("top_three", {"choices": ["Pay", "Pay"]}),
        ("top_three", {"choices": []}),
        ("urgency", {"choices": ["I am only exploring"], "explanation": "word " * 41}),
        ("nope", {"choices": ["x"]}),
        ("urgency", "text"),
    ):
        with pytest.raises(js.JoinStayRefused):
            js.clean_answer(key, answer)


def test_long_or_hostile_text_is_refused_before_any_pattern_runs() -> None:
    hostile = "a." * 50000
    started = time.perf_counter()
    with pytest.raises(js.JoinStayRefused):
        js.clean_answer("urgency", {"choices": ["I am only exploring"], "explanation": hostile})
    # The patterns are bounded too: even the longest allowed text is quick.
    for text in ("a." * 200, "a@" * 200, "Mr " * 133, "1-" * 200, "Ab " * 133):
        js.redact_names(text[: js.EXPLAIN_MAX_CHARS])
        js.redact_names(hostile)
    assert time.perf_counter() - started < 1.0
    assert JOIN_STAY_EXPLAIN_MAX_CHARS == js.EXPLAIN_MAX_CHARS
    assert JOIN_STAY_MAX_CHOICES == max(q.pick for q in js.QUESTIONS)
    with pytest.raises(ValidationError):
        JoinStayAnswerIn.model_validate(
            {"key": "urgency", "answer": {"choices": ["I am only exploring"], "explanation": hostile}}
        )
    with pytest.raises(ValidationError):
        JoinStayAnswerIn.model_validate({"key": "top_three", "answer": {"choices": ["Pay"] * 4}})


def test_protected_topics_and_names_are_removed_before_storing() -> None:
    out = _say(
        "same_problem", "It could",
        why="Mr. Rao in HR told me so. I am planning to get married next year. "
            "The team lead Anita Desai left \u2014 so did others.",
    )
    assert "married" not in out["explanation"] and "\u2014" not in out["explanation"]
    assert "Rao" not in out["explanation"] and "Anita" not in out["explanation"]
    assert js.NAME_REMOVED in out["explanation"]
    assert js.redact_names("Write to a.b@x.com or +91 98450 12345.").count(js.NAME_REMOVED) == 2
    assert js.redact_names("I live in Pune and like Java.") == "I live in Pune and like Java."
    assert js.scrub("My health is poor.") == ""
    assert js.scrub("I work in health insurance.") == "I work in health insurance."
    assert js.mentions_protected_topic("She is pregnant") and not js.mentions_protected_topic("Great team")
    assert js.banned_word("A good match") == "match" and js.banned_word("Likely to join") is None


def test_private_answers_show_only_the_topic() -> None:
    secret = "The old CFO shouted at everyone in town halls"
    answers = _answers(
        heard=_say("heard", "Leadership", why=secret),
        two_offers=_say("two_offers", "Pay", why=f"{secret} again"),
        leave_reason=_say("leave_reason", "Manager", why=secret),
        counter_fix=_say("counter_fix", "I might stay", why=secret),
    )
    shown = {i["key"]: i["answer"] for i in js.employer_items(answers, 3)}
    assert shown["heard"] == "Private answer. Topic for discussion: leadership."
    assert shown["two_offers"] == "Private answer. Topic for discussion: pay."
    assert shown["leave_reason"] == "Working relationship with the manager."
    assert shown["counter_fix"] == "A counter-offer may need attention."
    assert shown["urgency"] == "I am waiting for the right role."
    graded = js.grade(answers, FULL, STATED)
    seen = " ".join(
        [*shown.values(), *(c.reason for p in (graded.join, graded.stay) for c in p.checks),
         *graded.join.held, *graded.stay.held, *js.shown_words(answers, "join"),
         *js.shown_words(answers, "stay")]
    )
    assert "shouted" not in seen and "CFO" not in seen
    assert len(js.private_words(answers)) == 4
    open_answer = _answers(urgency=_say("urgency", "I need to move soon", why="My lease ends."))
    assert js.shown("urgency", open_answer["urgency"]) == 'I need to move soon. "My lease ends."'
    assert js.shown("heard", js.clean_answer("heard", None)) == js.SKIPPED_LINE


def test_seven_checks_each_with_a_grade_and_a_reason() -> None:
    graded = js.grade(_answers(), FULL, STATED)
    for part, checks in ((graded.join, js.JOIN_CHECKS), (graded.stay, js.STAY_CHECKS)):
        assert [c.key for c in part.checks] == [k for k, _ in checks]
        assert all(c.grade in (*js.GRADES, js.NOT_ENOUGH) and c.reason for c in part.checks)
        assert all(chr(8212) not in c.reason and not js.banned_word(c.reason) for c in part.checks)
    assert (graded.join.grade, graded.stay.grade) == ("High", "Very High")


def test_combine_takes_the_middle_and_the_lower_middle() -> None:
    vh, h, m, lo = js.GRADES
    assert js.combine([vh, h, lo]) == h
    assert js.combine([vh, h, m, lo]) == m
    assert js.combine([vh, js.NOT_ENOUGH, js.NOT_ENOUGH, js.NOT_ENOUGH]) == js.NOT_ENOUGH
    assert js.combine([]) == js.NOT_ENOUGH


def test_join_is_not_very_high_when_pay_offers_or_notice_is_unknown_or_only_exploring() -> None:
    best = _answers(
        urgency=_say("urgency", "I need to move soon"),
        other_offers=_say("other_offers", "No"),
        hiring=_say("hiring", "Clear and quick"),
    )
    offered = js.grade(best, FULL, STATED)
    assert offered.join.grade == "Very High" and not offered.join.held
    for answers, stated in (
        (best, {**STATED, "expected_pay": {"vs_requirement": "Not answered"}}),
        (best, {**STATED, "notice": {"vs_requirement": "Not answered"}}),
        ({k: v for k, v in best.items() if k != "other_offers"}, STATED),
        ({**best, "urgency": _say("urgency", "I am only exploring")}, STATED),
    ):
        held = js.grade(answers, FULL, stated).join
        assert held.grade != "Very High"


def test_stay_rules() -> None:
    full = js.grade(_answers(), FULL, STATED)
    assert full.stay.grade == "Very High"
    for gone in ("leave_reason", "growth", "manager"):
        held = js.grade({k: v for k, v in _answers().items() if k != gone}, FULL, STATED).stay
        assert held.grade != "Very High"
    could = js.grade(_answers(same_problem=_say("same_problem", "It could")), FULL, STATED).stay
    assert could.grade == "High" and "also exist here" in could.held[-1]
    no_growth = FULL | {"role_offer": OFFER | {"growth": {"level": "Not offered", "example": None}}}
    assert js.grade(_answers(), no_growth, STATED).stay.grade in ("Medium", "Low")


def test_negative_feedback_alone_does_not_lower_a_grade() -> None:
    calm = js.grade(_answers(heard=_say("heard", "Nothing in particular")), FULL, STATED)
    loud = js.grade(_answers(heard=_say("heard", "Work culture", why="Awful place.")), FULL, STATED)
    assert [c.grade for c in calm.join.checks] == [c.grade for c in loud.join.checks]
    assert (calm.join.grade, calm.stay.grade) == (loud.join.grade, loud.stay.grade)
    fit = loud.join.checks[0]
    assert "topic to clear up" in fit.reason and "Awful" not in fit.reason


def test_nothing_answered_is_not_enough_information() -> None:
    graded = js.grade({}, None, None)
    assert graded.join.grade == graded.stay.grade == js.NOT_ENOUGH


def test_tenure_tags_resolve_at_read_time() -> None:
    rows = [{"employer": "A", "source": "From the candidate"}, {"employer": "B", "source": "From the candidate"}]
    content = {"stay": {"tenure": rows}}
    bgv = {"employers": [{"name": "  a ", "status": "Employer confirmed"}, {"name": "B", "status": "Differs"}]}
    out = js.resolve_tenure_sources(content, bgv)
    assert [r["source"] for r in out["stay"]["tenure"]] == ["Confirmed by employer", "From the candidate"]
    assert content["stay"]["tenure"][0]["source"] == "From the candidate"
    assert js.resolve_tenure_sources(None, bgv) is None


def test_wording_and_no_em_dash() -> None:
    assert js.stay_line(1) == "Likely to stay for 1 year" and js.stay_line(3) == "Likely to stay for 3 years"
    import pathlib
    src = pathlib.Path(js.__file__).read_text(encoding="utf-8")
    assert chr(8212) not in src
    for line in js.SURVEY.values():
        assert "does not affect the grade" in line

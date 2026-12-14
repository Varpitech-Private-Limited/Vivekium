"""Join and Stay pure rules (spec section 18): inputs, lock needs, answers,
scrub, grades and tenure tags. No database."""
from __future__ import annotations

from datetime import date

import pytest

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


def test_questions_and_answers() -> None:
    qs = js.questions()
    assert [q["key"] for q in qs][:2] == ["notice", "other_offers"] and len(qs) == 11
    assert qs[3]["options"] == ["Would stay", "Would consider", "Would leave"]
    assert js.clean_answer("notice", None) == {"skipped": True}
    assert js.clean_answer("notice", {"notice_days": 90, "negotiable": "Yes"})["notice_days"] == 90
    assert js.clean_answer("other_offers", {"status": "None", "decision_date": "2027-01-01"})["decision_date"] is None
    for key, bad in (
        ("notice", {"notice_days": 400, "negotiable": "Yes"}),
        ("counter_offer", {"stance": "Maybe"}),
        ("top_drivers", {"drivers": ["growth", "growth"]}),
        ("top_drivers", {"drivers": []}),
        ("top_drivers", {"drivers": ["a", "b", "c", "d"]}),
        ("earliest_join_date", {"date": "soon"}),
        ("keep_words", {"text": "word " * 121}),
        ("past_jobs", {"jobs": []}),
        ("past_jobs", {"jobs": [{"employer": "X", "from": "2022-05", "to": "2021-05", "reason": "", "ended_by": "My choice"}]}),
        ("nope", {"text": "x"}),
    ):
        with pytest.raises(js.JoinStayRefused):
            js.clean_answer(key, bad)


def test_protected_topics_are_removed_and_em_dash_replaced() -> None:
    out = js.clean_answer(
        "keep_words",
        {"text": "A good manager. I am planning to get married next year. Room to grow \u2014 learn."},
    )
    assert out["text"] == "A good manager. Room to grow - learn."
    assert js.scrub("My health is poor.") == ""
    assert js.scrub("I work in health insurance.") == "I work in health insurance."
    assert js.mentions_protected_topic("She is pregnant") and not js.mentions_protected_topic("Great team")
    assert js.banned_word("A good match") == "match" and js.banned_word("Likely to join") is None


def _answers(**over):
    base = {
        "notice": {"notice_days": 90, "negotiable": "Yes"},
        "other_offers": {"status": "None", "decision_date": None},
        "counter_offer": {"stance": "Would consider"},
        "interest_in_role": {"text": "First choice"},
        "top_drivers": {"drivers": ["growth", "manager_style", "pay_path"]},
        "past_jobs": {"jobs": [
            {"employer": "A", "from": "2018-01", "to": "2020-01", "reason": "growth", "ended_by": "My choice"},
            {"employer": "B", "from": "2020-02", "to": "2022-02", "reason": "growth", "ended_by": "My choice"},
        ]},
    }
    base.update(over)
    return base


def test_priya_sample_join_high_stay_medium() -> None:
    inputs = js.merge_inputs(FULL, {"role_offer": {"pay_path": {"level": "Partly"}}})
    join = js.grade_join(_answers(), inputs, pay_fit="Within range", today=TODAY)
    assert join.grade == "High"
    stay = js.grade_stay(_answers(), inputs)
    assert stay.grade == "Medium"
    assert [(d["key"], d["fit"]) for d in stay.drivers] == [
        ("growth", "Fits"), ("manager_style", "Fits"), ("pay_path", "Partly fits")]
    assert all("Rs" not in f.word for f in join.facts + stay.facts)


def test_grade_counts_and_not_assessed() -> None:
    assert [js.grade_from_counts(*c) for c in ((0, 0), (0, 1), (0, 2), (1, 0), (2, 0))] == [
        "Very High", "High", "Medium", "Medium", "Low"]
    assert js.grade_join({}, FULL, pay_fit=None, today=TODAY).grade == "Not assessed"
    skipped = {k: {"skipped": True} for k in js.JOIN_GRADED}
    assert js.grade_join(skipped, FULL, pay_fit="Within range", today=TODAY).grade == "Not assessed"
    assert js.grade_stay({"past_jobs": _answers()["past_jobs"]}, FULL).grade == "Not assessed"


def test_notice_branches() -> None:
    def notice(**a):
        r = js.grade_join({"notice": a}, FULL | {"notice_buyout_allowed": a.pop("buy", True)}, pay_fit=None, today=TODAY)
        return next(f for f in r.facts if f.key == "notice").state
    assert notice(notice_days=20, negotiable="No") == js.LINES_UP
    assert notice(notice_days=90, negotiable="No") == js.CONFLICT
    assert notice(notice_days=90, negotiable="Yes") == js.LINES_UP
    assert notice(notice_days=90, negotiable="Yes", buy=False) == js.OPEN
    late = {"notice": {"notice_days": 20, "negotiable": "No"}, "earliest_join_date": {"date": "2027-03-01"}}
    assert next(f for f in js.grade_join(late, FULL, pay_fit=None, today=TODAY).facts if f.key == "notice").state == js.CONFLICT


def test_low_when_two_conflicts_and_pay_not_set_is_not_counted() -> None:
    a = _answers(notice={"notice_days": 90, "negotiable": "No"}, counter_offer={"stance": "Would stay"})
    r = js.grade_join(a, FULL, pay_fit="Job requirement not set", today=TODAY)
    assert r.grade == "Low" and all(f.key != "pay" for f in r.facts)


def test_tenure_ignores_layoffs_and_never_conflicts() -> None:
    jobs = [{"employer": "A", "from": "2020-01", "to": "2020-06", "reason": "", "ended_by": "Layoff or closure"}]
    a = {"top_drivers": {"drivers": ["growth"]}, "past_jobs": {"jobs": jobs}}
    assert js.tenure_months(a) == []
    r = js.grade_stay(a, FULL)
    assert r.grade == "Very High" and all(f.key != "tenure" for f in r.facts)
    short = {"top_drivers": a["top_drivers"], "past_jobs": _answers()["past_jobs"]}
    assert js.grade_stay(short, FULL | {"stay_horizon_years": 2}).grade == "Very High"
    assert js.grade_stay(short, FULL | {"stay_horizon_years": 5}).grade == "High"


def test_tenure_tags_resolve_at_read_time() -> None:
    rows = js.tenure_rows(_answers())
    assert {r["source"] for r in rows} == {"From the candidate"}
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

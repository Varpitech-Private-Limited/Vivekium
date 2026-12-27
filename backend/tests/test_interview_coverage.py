"""The coverage ledger, the three gates and the time control (Final Build
Document section 4), as pure code: no database, no model."""
from __future__ import annotations

import uuid
from types import SimpleNamespace

import pytest

from app.services.assessment_conversation import coverage as cv


def _skill(bucket: str, name: str, priority: int = 1) -> SimpleNamespace:
    return SimpleNamespace(id=uuid.uuid4(), name=name, bucket=bucket, priority=priority)


SKILLS = [
    _skill("must_have", "Payments reconciliation"), _skill("must_have", "SQL", 2),
    _skill("nice_to_have", "Kafka"), _skill("behavioural", "Ownership"),
]
OUTCOMES = ["Close the books in 3 days", "Cut reconciliation breaks by half", "", "Ship two releases a month"]


def _ledger() -> dict:
    return cv.new_ledger(SKILLS, OUTCOMES)


def _ids(ledger: dict, group: str) -> list[str]:
    return [i["id"] for i in cv.items(ledger) if i["group"] == group]


def test_every_sub_parameter_of_section_4_is_on_the_ledger() -> None:
    ledger = _ledger()
    groups = [i["group"] for i in cv.items(ledger)]
    assert groups.count(cv.JOIN) == 7 and groups.count(cv.STAY) == 7
    assert groups.count(cv.MUST_HAVE) == 2 and groups.count(cv.NICE_TO_HAVE) == 1
    assert groups.count(cv.CAPABILITY) == 1 and groups.count(cv.AI_SKILLS) == 1
    assert groups.count(cv.FUNCTION_AREA) == 4 and groups.count(cv.BUSINESS_AREA) == 4
    assert groups.count(cv.AGREED_RESULT) == 3, "empty results are dropped"
    assert groups.count(cv.AFTER_JOINING) == 1
    assert {i["mark"] for i in cv.items(ledger)} == {cv.NOT_ASKED}
    # Impact, Delivery, Scale and Consistency are graded from results, never asked.
    assert not any(i["label"] in cv.GRADED_FROM_RESULTS for i in cv.items(ledger))


def test_the_order_is_join_and_stay_then_must_haves_results_business_functional_nice() -> None:
    order = [i["group"] for i in cv.items(_ledger())]
    firsts = list(dict.fromkeys(order))
    assert firsts == [cv.JOIN, cv.STAY, cv.MUST_HAVE, cv.AGREED_RESULT, cv.AFTER_JOINING, cv.BUSINESS_AREA,
                      cv.FUNCTION_AREA, cv.CAPABILITY, cv.AI_SKILLS, cv.NICE_TO_HAVE]


def test_limits_add_to_ninety_minutes_and_at_most_five_results() -> None:
    assert sum(cv.PART_LIMITS.values()) == 90
    ledger = cv.new_ledger(SKILLS, [f"Result {n}" for n in range(8)])
    assert len(_ids(ledger, cv.AGREED_RESULT)) == 5


def test_a_job_without_a_must_have_cannot_be_planned() -> None:
    with pytest.raises(ValueError):
        cv.new_ledger([_skill("behavioural", "Ownership")], [])


# ── Gate 1 ───────────────────────────────────────────────────────────────────


def _all_covers(ledger: dict) -> list[list[str]]:
    return [[i["id"]] for i in cv.conversation_items(ledger)]


def test_gate_one_passes_when_every_sub_parameter_is_linked() -> None:
    ledger = _ledger()
    assert cv.uncovered(ledger, _all_covers(ledger), cv.JOIN_STAY_QUESTIONS) == []


def test_gate_one_names_a_sub_parameter_removed_from_the_plan() -> None:
    ledger = _ledger()
    covers = _all_covers(ledger)
    removed = covers.pop(3)
    assert cv.uncovered(ledger, covers, cv.JOIN_STAY_QUESTIONS) == removed


def test_gate_one_names_a_join_and_stay_check_its_step_does_not_ask() -> None:
    ledger = _ledger()
    keys = [k for k in cv.JOIN_STAY_QUESTIONS if k != "leave_reason"]
    assert cv.uncovered(ledger, _all_covers(ledger), keys) == ["stay:past_pattern"]


def test_join_and_stay_reads_the_step_s_own_questions_and_checks() -> None:
    from app.services.vhint import join_stay

    assert set(cv.JOIN_STAY_QUESTIONS) == set(join_stay.QUESTION_KEYS)
    ids = {i["id"] for i in cv.items(_ledger()) if i["part"] == cv.JOIN_STAY}
    assert ids == {f"join:{k}" for k, _ in join_stay.JOIN_CHECKS} | {f"stay:{k}" for k, _ in join_stay.STAY_CHECKS}
    # Graded from the facts, so linked to the step itself.
    assert set(cv.FACT_CHECKS) <= ids


# ── Marks ────────────────────────────────────────────────────────────────────


def test_enough_needs_example_own_part_and_result_and_enough_words() -> None:
    ledger = _ledger()
    must = _ids(ledger, cv.MUST_HAVE)[0]
    verdicts = cv.clean_verdicts([{"id": must, "mark": "Enough", "missing": ["result"]}], [must])
    assert verdicts[0].mark == cv.PARTLY, "Enough with a core piece missing is Partly"
    verdicts = cv.clean_verdicts([{"id": must, "mark": "Enough", "missing": []}], [must])
    cv.apply_answer(ledger, [must], verdicts, words=12, seconds=60)
    assert cv.by_id(ledger)[must]["mark"] == cv.PARTLY, "too little said for a 75-word remark"
    cv.apply_answer(ledger, [must], verdicts, words=60, seconds=60)
    assert cv.by_id(ledger)[must]["mark"] == cv.ENOUGH


def test_the_agent_can_only_mark_what_the_question_covers() -> None:
    ledger = _ledger()
    must, other = _ids(ledger, cv.MUST_HAVE)
    verdicts = cv.clean_verdicts(
        [{"id": other, "mark": "Enough", "missing": []}, {"id": must, "mark": "Bogus"}], [must],
    )
    assert verdicts == []


def test_enough_is_never_lowered_or_revisited() -> None:
    ledger = _ledger()
    must = _ids(ledger, cv.MUST_HAVE)[0]
    cv.apply_answer(ledger, [must], [cv.Verdict(must, cv.ENOUGH, ())], words=80, seconds=30)
    cv.apply_answer(ledger, [must], [cv.Verdict(must, cv.PARTLY, ("result",))], words=5, seconds=30)
    assert cv.by_id(ledger)[must]["mark"] == cv.ENOUGH
    assert cv.follow_up_target(ledger, [must]) is None


def test_no_verdict_leaves_a_covered_item_partly_with_the_core_missing() -> None:
    ledger = _ledger()
    must = _ids(ledger, cv.MUST_HAVE)[0]
    cv.apply_answer(ledger, [must], [], words=30, seconds=30)
    item = cv.by_id(ledger)[must]
    assert item["mark"] == cv.PARTLY and item["missing"] == list(cv.CORE)


# ── Follow-ups ───────────────────────────────────────────────────────────────


def test_a_follow_up_asks_only_the_missing_point_and_at_most_twice() -> None:
    ledger = _ledger()
    must = _ids(ledger, cv.MUST_HAVE)[0]
    cv.apply_answer(ledger, [must], [cv.Verdict(must, cv.PARTLY, ("result", "why"))], words=50, seconds=30)
    assert cv.follow_up_target(ledger, [must]) == (must, "result")
    for _ in range(2):
        cv.apply_answer(ledger, [must], [cv.Verdict(must, cv.PARTLY, ("result",))], words=5, seconds=10,
                        follow_up_for=must)
    assert cv.follow_up_target(ledger, [must]) is None, "two follow-ups on one item, no more"
    assert cv.may_close(_close_all_but(ledger, must)), "Partly with no follow-up left does not hold the close"


def test_no_follow_up_text_is_a_bare_explain_more() -> None:
    for text in cv.FOLLOW_UP_TEXT.values():
        assert "more detail" not in text.casefold() and "explain" not in text.casefold()
        assert len(text.split()) <= 35 and text.endswith("?")


# ── Gate 2 ───────────────────────────────────────────────────────────────────


def _close_all_but(ledger: dict, keep: str) -> dict:
    for item in cv.conversation_items(ledger):
        if item["id"] != keep:
            item.update(mark=cv.ENOUGH, missing=[], asked=True)
    return ledger


def test_gate_two_holds_while_anything_is_not_asked_except_at_the_limit() -> None:
    ledger = _ledger()
    must = _ids(ledger, cv.MUST_HAVE)[0]
    _close_all_but(ledger, must)
    assert not cv.may_close(ledger)
    assert cv.may_close(ledger, at_limit=True)
    cv.apply_answer(ledger, [must], [cv.Verdict(must, cv.PARTLY, ("why",))], words=50, seconds=30)
    assert not cv.may_close(ledger), "Partly with a follow-up available holds the close"
    cv.apply_answer(ledger, [must], [cv.Verdict(must, cv.ENOUGH, ())], words=50, seconds=30, follow_up_for=must)
    assert cv.may_close(ledger)


def test_join_and_stay_is_marked_from_its_step_and_never_holds_the_close() -> None:
    ledger = _ledger()
    answered = {key: key != "leave_reason" for key in cv.JOIN_STAY_QUESTIONS}
    cv.mark_join_stay(ledger, answered)
    table = cv.by_id(ledger)
    assert table["stay:past_pattern"]["mark"] == cv.PARTLY
    assert table["join:real_interest"]["mark"] == cv.ENOUGH
    assert all(i["part"] != cv.JOIN_STAY for i in cv.open_items(ledger))


def test_not_asked_at_the_limit_is_a_system_problem_and_never_low() -> None:
    ledger = _ledger()
    must = _ids(ledger, cv.MUST_HAVE)[0]
    _close_all_but(ledger, must)
    cv.mark_join_stay(ledger, {key: True for key in cv.JOIN_STAY_QUESTIONS})
    assert cv.record_system_problem(ledger) == [must]
    need = next(n for n in cv.report_needs(ledger) if n.item_id == must)
    assert need.not_enough_reason == cv.NOT_ASKED_SYSTEM_REASON
    report = {n.item_id: {"grade": "High", "proof_level": "Strong", "source": "Answers", "remark": "x"}
              for n in cv.report_needs(ledger)}
    report[must] = {"grade": "Low", "proof_level": "Weak", "source": "Answers", "remark": "x"}
    assert any("never asked" in w for w in cv.coverage_complete_for_report(ledger, report))
    report[must] = {"grade": "Not enough information", "reason": need.not_enough_reason}
    assert cv.coverage_complete_for_report(ledger, report) == []


def test_gate_three_names_what_the_report_is_missing() -> None:
    ledger = _ledger()
    wrong = cv.coverage_complete_for_report(ledger, {})
    assert len(wrong) == len(cv.items(ledger))


# ── Time control and the next question ───────────────────────────────────────


def _pool(ledger: dict) -> list[dict]:
    return [{"ordinal": 2001 + n, "covers": [i["id"]]} for n, i in enumerate(cv.conversation_items(ledger))]


def test_the_next_question_follows_the_order() -> None:
    ledger = _ledger()
    decision = cv.choose_next(ledger, _pool(ledger), cv.Timing(elapsed=0, total=90 * 60))
    assert decision.action == cv.ASK
    first_must = _ids(ledger, cv.MUST_HAVE)[0]
    assert next(q for q in _pool(ledger) if q["ordinal"] == decision.ordinal)["covers"] == [first_must]


def test_running_late_combines_two_or_three_open_items() -> None:
    ledger = _ledger()
    timing = cv.Timing(elapsed=50 * 60, total=90 * 60)
    assert cv.is_late(ledger, timing)
    pool = _pool(ledger)
    decision = cv.choose_next(ledger, pool, timing)
    assert decision.action == cv.WRITE and 2 <= len(decision.items) <= 3
    musts = _ids(ledger, cv.MUST_HAVE)
    pool.append({"ordinal": 2999, "covers": musts})
    assert cv.choose_next(ledger, pool, timing) == cv.Decision(cv.ASK, 2999)


def test_a_question_touching_anything_enough_is_never_chosen() -> None:
    ledger = _ledger()
    musts = _ids(ledger, cv.MUST_HAVE)
    cv.apply_answer(ledger, [musts[0]], [cv.Verdict(musts[0], cv.ENOUGH, ())], words=80, seconds=10)
    pool = [{"ordinal": 2001, "covers": musts}, {"ordinal": 2002, "covers": [musts[1]]}]
    assert cv.choose_next(ledger, pool, cv.Timing(elapsed=60, total=90 * 60)).ordinal == 2002


def test_everything_enough_closes() -> None:
    ledger = _ledger()
    for item in cv.conversation_items(ledger):
        item.update(mark=cv.ENOUGH, missing=[], asked=True)
    assert cv.choose_next(ledger, [], cv.Timing(elapsed=600, total=90 * 60)).action == cv.CLOSE


def test_a_part_over_its_limit_hurries() -> None:
    ledger = _ledger()
    ledger["part_seconds"] = {cv.JOB_REQUIREMENTS: 36 * 60}
    timing = cv.Timing(elapsed=0, total=90 * 60)
    assert cv.over_limit(ledger, cv.JOB_REQUIREMENTS, timing)
    assert cv.choose_next(ledger, _pool(ledger), timing).action == cv.WRITE


def test_extra_time_scales_the_limits() -> None:
    timing = cv.Timing(elapsed=0, total=120 * 60)
    assert timing.asked_once_by == 80 * 60
    assert timing.part_limit(cv.JOB_REQUIREMENTS) > 35 * 60


# ── What the candidate sees ──────────────────────────────────────────────────


def test_progress_counts_without_topic_names() -> None:
    ledger = _ledger()
    must = _ids(ledger, cv.MUST_HAVE)[0]
    cv.apply_answer(ledger, [must], [cv.Verdict(must, cv.ENOUGH, ())], words=80, seconds=10)
    rows = cv.progress(ledger)
    assert {"label": "Must-have needs", "covered": 1, "total": 2} in rows
    names = {s.name for s in SKILLS} | set(OUTCOMES)
    assert not any(name and name in str(rows) for name in names)
    assert cv.progress_line(ledger) == "Must-have needs: 1 of 2 covered"


# ── The resume study ─────────────────────────────────────────────────────────


def test_the_resume_study_needs_a_real_example_for_shown() -> None:
    ledger = _ledger()
    must = _ids(ledger, cv.MUST_HAVE)
    text = "Built the payments reconciliation service that matched settlements daily. Used SQL."
    raw = [
        {"id": must[0], "mark": "Shown", "example": "built the payments reconciliation service"},
        {"id": must[1], "mark": "Shown", "example": "Wrote a SQL engine"},
    ]
    study = cv.clean_study(raw, ledger, text)
    assert study[must[0]]["mark"] == cv.SHOWN
    assert study[must[1]] == {"mark": cv.CLAIMED}, "an example not in the resume is not proof"
    kafka = _ids(ledger, cv.NICE_TO_HAVE)[0]
    assert study[kafka] == {"mark": cv.MISSING}
    assert set(study) == {i["id"] for i in cv.studied(ledger)}


def test_the_deterministic_study_never_marks_shown() -> None:
    ledger = _ledger()
    study = cv.deterministic_study(ledger, "Ten years of SQL.")
    assert cv.SHOWN not in {row["mark"] for row in study.values()}
    assert study[_ids(ledger, cv.MUST_HAVE)[1]]["mark"] == cv.CLAIMED


def test_report_flags() -> None:
    flags = cv.report_flags({"code_reading_checked": True}, extra_time_minutes=30)
    assert flags["code_reading_sentence"] == "Code reading and reasoning was checked. Code writing was not tested."
    assert flags["extra_time_sentence"] == "Extra time given"
    assert cv.report_flags(None)["code_reading_sentence"] is None

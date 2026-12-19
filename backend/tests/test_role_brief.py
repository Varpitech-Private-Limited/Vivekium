"""The role brief is deterministic, attributed, and never hides a disagreement."""
from __future__ import annotations

import pytest

from app.services.leadership import brief, job_inputs


def _leader(name: str, leader_type: str, **answers) -> dict:
    return {"invite_id": name, "name": name, "leader_type": leader_type, "answers": answers}


def _result(outcome: str, measure: str) -> list[dict]:
    return [{"outcome": outcome, "measure": measure}]


def test_leaders_who_add_to_each_other_are_merged_with_who_said_what() -> None:
    content, conflicts = brief.consolidate(
        [
            _leader("Asha", "ceo", business_direction="Open two new regions."),
            _leader("Ravi", "cxo", business_direction="Win larger customers."),
        ]
    )
    topic = content[brief.BUSINESS_DIRECTION]
    assert conflicts == []
    assert topic["text"] == "Open two new regions.\nWin larger customers."
    assert [(s["name"], s["leader_type"]) for s in topic["said"]] == [("Asha", "ceo"), ("Ravi", "cxo")]


@pytest.mark.parametrize(
    ("topic", "first", "second", "kind"),
    [
        (
            brief.EXPECTED_RESULTS,
            _result("Cut the time to hire", "30 days"),
            _result("Cut time to hire", "45 days"),
            brief.KIND_DIFFERENT_TARGET,
        ),
        (
            brief.EXPECTED_RESULTS,
            _result("Publish the margin report", "every week"),
            _result("Publish the margin report", "every quarter"),
            brief.KIND_DIFFERENT_TARGET,
        ),
        (
            brief.JUDGED_ON,
            "Growing revenue from existing customers",
            "Keeping engineers on the platform squad",
            brief.KIND_DIFFERENT_ANSWER,
        ),
        (
            brief.LEADERSHIP_EXPECTATIONS,
            "Approve releases before they ship",
            "Do not approve releases before they ship",
            brief.KIND_DIFFERENT_TARGET,
        ),
    ],
    ids=["target", "measure", "different-results", "negation"],
)
def test_a_disagreement_is_listed_and_nobody_is_chosen(topic, first, second, kind) -> None:
    content, conflicts = brief.consolidate(
        [_leader("Asha", "ceo", **{topic: first}), _leader("Ravi", "cxo", **{topic: second})]
    )
    assert [(c["topic"], c["kind"]) for c in conflicts] == [(topic, kind)]
    assert [s["name"] for s in conflicts[0]["statements"]] == ["Asha", "Ravi"]
    assert content[topic]["text"] == ""
    assert len(content[topic]["said"]) == 2


def test_the_same_answer_twice_is_one_line_and_no_conflict() -> None:
    answer = _result("Cut the time to hire", "30 days")
    content, conflicts = brief.consolidate(
        [_leader("Asha", "ceo", expected_results=answer), _leader("Ravi", "md", expected_results=answer)]
    )
    assert conflicts == []
    assert content[brief.EXPECTED_RESULTS]["text"] == "Cut the time to hire: 30 days"


def test_the_companys_words_settle_a_conflict_until_a_leader_changes_theirs() -> None:
    asha = _leader("Asha", "ceo", judged_on="Cut support backlog to 10 tickets")
    ravi = _leader("Ravi", "cxo", judged_on="Cut support backlog to 50 tickets")
    content, conflicts = brief.consolidate([asha, ravi])
    content, conflicts = brief.apply_edits(
        content, conflicts, {brief.JUDGED_ON: "Cut support backlog to 20 tickets"}
    )
    assert conflicts == []
    # An unrelated rebuild keeps the edit; a changed answer opens the topic again.
    kept, none = brief.consolidate([asha, ravi], content)
    assert none == [] and kept[brief.JUDGED_ON]["text"] == "Cut support backlog to 20 tickets"
    ravi["answers"]["judged_on"] = "Cut support backlog to 70 tickets"
    again, reopened = brief.consolidate([asha, ravi], content)
    assert len(reopened) == 1 and again[brief.JUDGED_ON]["text"] == ""


def test_emptying_a_topic_does_not_settle_it() -> None:
    content, conflicts = brief.consolidate(
        [
            _leader("Asha", "ceo", judged_on="Cut support backlog to 10 tickets"),
            _leader("Ravi", "cxo", judged_on="Cut support backlog to 50 tickets"),
        ]
    )
    content, conflicts = brief.apply_edits(content, conflicts, {brief.JUDGED_ON: "  "})
    assert "settle the disagreement on: What the role will be judged on" in brief.missing_for_confirm(
        content, conflicts
    )


def test_what_the_assessment_reads_leaves_out_protected_lines_and_says_so() -> None:
    content, _ = brief.apply_edits(
        {}, [],
        {
            brief.JUDGED_ON: "Ship the 2.5 release on time\nWe prefer young candidates under 30",
            brief.LEADERSHIP_EXPECTATIONS: "A good culture fit",
        },
    )
    kept, left_out = brief.context_lines(content)
    assert kept == [(brief.JUDGED_ON, "Ship the 2.5 release on time")]
    assert {line["reason"] for line in left_out} == {
        brief.REASON_PROTECTED, brief.REASON_CULTURE_FIT,
    }


def test_each_leader_is_asked_what_the_role_is_judged_on_and_what_results_they_expect() -> None:
    for topics in job_inputs.TOPICS_FOR_TYPE.values():
        assert {brief.JUDGED_ON, brief.EXPECTED_RESULTS} <= set(topics)
    assert brief.BUSINESS_DIRECTION in job_inputs.TOPICS_FOR_TYPE["ceo"]
    assert brief.FUNCTION_MANDATE in job_inputs.TOPICS_FOR_TYPE["functional_head"]


def test_answers_are_bounded_to_the_leaders_own_topics_and_checked_before_they_are_sent() -> None:
    clean = job_inputs.clean_answers(
        "ceo",
        {
            "business_direction": "  Grow \u2014 carefully  ",
            "function_mandate": "not asked of a CEO",
            "expected_results": [{"outcome": "Grow", "measure": ""}],
        },
    )
    assert clean["business_direction"] == "Grow, carefully"
    assert "function_mandate" not in clean
    assert set(job_inputs.answer_problems("ceo", clean)) == {
        brief.LEADERSHIP_EXPECTATIONS, brief.JUDGED_ON, brief.EXPECTED_RESULTS,
    }

"""Repeated grading (lane L4 Q3, approved 2026-12-26; setting GRADING_CASCADE).

One grade by default. With the cascade on: a second grade when the skill is a
Must-have or the first grade sits on a band edge; a third, on
`answer_adjudication`, when the two disagree; the median band wins; the
spread and every grading model are stored per answer; two bands of spread on
a Must-have routes to the existing human review path. Code picks, the same
for every candidate. No database."""
from __future__ import annotations

import json
import uuid
from types import SimpleNamespace

import pytest

from app.config import llm_providers
from app.core.config import get_settings
from app.services import rating
from app.services.assessment_contract import ContractSkill
from app.services.miti import aggregation, interview, items
from app.services.miti.grades import ANSWER_GRADED, REVIEW_GRADE_SPREAD, SkillGrade
from tests import miti_fixtures as mf


@pytest.fixture(autouse=True)
def _criterion_rubrics(monkeypatch):
    """Everything here is CRITERION_RUBRICS behaviour; off is tested in
    tests/test_criterion_rubrics_setting.py."""
    monkeypatch.setattr(get_settings(), "criterion_rubrics", True)

RUBRIC = {"what_good_looks_like": "Explains it.", "bands": {
    "Highly Matching": "a", "Matching": "b", "Partly Matching": "c", "Not Matching": "d"}}
ANSWER = "I designed the retry queue and measured the drop in failed orders each week."


def _say(band: str, position: str = "mid") -> str:
    return json.dumps({"band": band, "position": position, "reason": "It names the work plainly."})


class _Judge:
    def __init__(self, *responses: str) -> None:
        self.responses = list(responses)
        self.tasks: list[str] = []

    async def __call__(self, task, messages, **kwargs):
        self.tasks.append(task)
        return self.responses[min(len(self.tasks), len(self.responses)) - 1]


@pytest.fixture
def cascade(monkeypatch):
    monkeypatch.setattr(get_settings(), "grading_cascade", True)


async def _grade(judge: _Judge, bucket: str = "must_have"):
    skill = ContractSkill(id=mf.skill_id("Retries"), name="Retries", bucket=bucket, priority=1, evidence_line="x")
    question = SimpleNamespace(
        id=uuid.uuid4(), competency_id=skill.id, prompt="How did you build retries?", rubric_json=RUBRIC,
        question_type=interview.QUESTION_TYPE, weight=None, payload_json={}, resume_anchor=None, ordinal=1,
    )
    record = SimpleNamespace(answer_json={"main": ANSWER, "input": "typed"}, ai_evaluation_json=None, auto_score=None)
    context = items.ItemContext(tenant_id=uuid.uuid4(), job_id=uuid.uuid4(), link_id=uuid.uuid4(),
                                candidate_id=uuid.uuid4())
    grade = await items.evaluate_skill(
        None, context=context, skill=skill, questions=[question], answers={str(question.id): [ANSWER]},
        locators={}, structured={str(question.id): record}, invoke=judge,
    )
    return grade, record.ai_evaluation_json[items.GRADING_KEY]


async def test_off_one_grade_even_for_a_must_have() -> None:
    judge = _Judge(_say("Matching", "low"))
    grade, grading = await _grade(judge)
    assert judge.tasks == [items.EVALUATION_TASK] and grading["spread"] == 0
    assert grade.score == items.band_score("Matching", "low")


async def test_on_a_must_have_is_graded_twice_and_agreeing_grades_stand(cascade) -> None:
    judge = _Judge(_say("Matching"), _say("Matching", "high"))
    grade, grading = await _grade(judge)
    assert judge.tasks == [items.EVALUATION_TASK] * 2
    assert grade.score == items.band_score("Matching", "mid"), "the first grade in the median band"
    model = llm_providers.model_for(items.EVALUATION_TASK)
    assert grading == {"models": [model, model], "spread": 0, "dropped_quotes": 0}


async def test_on_a_nice_to_have_inside_its_band_is_graded_once(cascade) -> None:
    judge = _Judge(_say("Matching", "mid"))
    await _grade(judge, "nice_to_have")
    assert judge.tasks == [items.EVALUATION_TASK]


@pytest.mark.parametrize(("band", "position", "edge"), [
    ("Matching", "low", True), ("Matching", "high", True), ("Highly Matching", "high", False),
    ("Not Matching", "low", False), ("Partly Matching", "mid", False),
])
async def test_a_band_edge_earns_a_second_grade(cascade, band, position, edge) -> None:
    judge = _Judge(_say(band, position))
    await _grade(judge, "nice_to_have")
    assert len(judge.tasks) == (2 if edge else 1)


async def test_disagreeing_grades_are_adjudicated_and_the_median_band_wins(cascade) -> None:
    judge = _Judge(_say("Highly Matching", "low"), _say("Partly Matching"), _say("Matching", "low"))
    grade, grading = await _grade(judge, "nice_to_have")
    assert judge.tasks == [items.EVALUATION_TASK, items.EVALUATION_TASK, items.ADJUDICATION_TASK]
    assert grade.grade == rating.GRADE_MATCHING and grade.score == items.band_score("Matching", "low")
    assert grading["spread"] == 2
    assert grading["models"] == [llm_providers.model_for(t) for t in judge.tasks]
    assert grade.items[0].doubt is None, "a spread routes to a person only on a Must-have"


async def test_two_bands_of_spread_on_a_must_have_routes_to_a_person(cascade) -> None:
    judge = _Judge(_say("Highly Matching"), _say("Partly Matching"), _say("Partly Matching", "high"))
    grade, grading = await _grade(judge)
    assert grade.grade == rating.GRADE_PARTLY and grading["spread"] == 2
    assert grade.items[0].doubt == REVIEW_GRADE_SPREAD
    out = aggregation.aggregate((), skill_grades=[grade])
    assert out.needs_human_review and any("disagreed" in r and "Retries" in r for r in out.review_reasons)


async def test_one_band_of_spread_on_a_must_have_does_not(cascade) -> None:
    judge = _Judge(_say("Matching"), _say("Partly Matching"), _say("Matching"))
    grade, grading = await _grade(judge)
    assert grading["spread"] == 1 and grade.items[0].doubt is None


async def test_a_failed_second_grade_is_recorded_and_the_first_stands(cascade, caplog) -> None:
    judge = _Judge(_say("Matching"), "not json")
    with caplog.at_level("WARNING"):
        grade, grading = await _grade(judge)
    assert grade.status == ANSWER_GRADED and grade.grade == rating.GRADE_MATCHING
    assert any(r.getMessage().startswith("miti.cascade_degraded grade=second") for r in caplog.records)
    assert len(grading["models"]) == 2


def test_the_rule_reads_grades_never_a_confidence() -> None:
    """`settle` and `on_band_edge` read only the band and the position."""
    a = items.Judgement(95, None, None, rating.GRADE_HIGHLY, "mid")
    b = items.Judgement(67, None, None, rating.GRADE_PARTLY, "mid")
    c = items.Judgement(82, None, None, rating.GRADE_MATCHING, "high")
    assert items.settle([a, b, c]) is c and items.spread_of([a, b, c]) == 2
    assert items.settle([b, c, a]) is c


def test_a_spread_skill_without_the_doubt_is_not_routed() -> None:
    plain = SkillGrade(skill_id=uuid.uuid4(), name="Docker", bucket="nice_to_have", priority=1,
                       status=ANSWER_GRADED, score=82, grade=rating.GRADE_MATCHING)
    assert not any("disagreed" in r for r in aggregation.aggregate((), skill_grades=[plain]).review_reasons)


async def test_a_failed_third_grade_settles_on_the_worse_band_and_goes_to_a_person(cascade) -> None:
    """Review G1: two grades disagree and the adjudication fails. An outage
    never moves a grade up: the worse band stands and a person reads it."""
    judge = _Judge(_say("Highly Matching", "low"), _say("Matching"), "not json")
    grade, grading = await _grade(judge, "nice_to_have")
    assert judge.tasks[-1] == items.ADJUDICATION_TASK
    assert grade.grade == rating.GRADE_MATCHING
    assert grade.items[0].doubt == REVIEW_GRADE_SPREAD and grading["spread"] == 1


def test_settle_takes_the_worse_band_of_two() -> None:
    a = items.Judgement(95, None, None, rating.GRADE_HIGHLY, "mid")
    b = items.Judgement(82, None, None, rating.GRADE_MATCHING, "mid")
    assert items.settle([a, b]) is b and items.settle([b, a]) is b

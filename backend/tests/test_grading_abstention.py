"""The abstention threshold (lane L4 T3): calibrated on human labels,
INACTIVE until they exist, and it says so. Fixtures only, no database."""
from __future__ import annotations

import json
import uuid
from types import SimpleNamespace

import pytest

from app.core.config import get_settings
from app.services import rating
from app.services.assessment_contract import ContractSkill
from app.services.miti import abstention, anchors, interview, items
from tests import miti_fixtures as mf


@pytest.fixture(autouse=True)
def _criterion_rubrics(monkeypatch):
    """Everything here is CRITERION_RUBRICS behaviour; off is tested in
    tests/test_criterion_rubrics_setting.py."""
    monkeypatch.setattr(get_settings(), "criterion_rubrics", True)

H, M, P, N = rating.GRADES


def _labels(spread: int, agree: int, disagree: int) -> list[abstention.Labelled]:
    return [abstention.Labelled(spread, M, M)] * agree + [abstention.Labelled(spread, M, N)] * disagree


def test_inactive_below_the_label_floor_and_says_so() -> None:
    rule = abstention.calibrate(_labels(2, 10, 10))
    assert not rule.active and rule.threshold is None and rule.status.startswith("inactive")
    assert not rule.doubtful(3)


def test_the_threshold_is_the_smallest_spread_people_disagreed_with() -> None:
    labels = _labels(0, 20, 2) + _labels(1, 8, 4) + _labels(2, 2, 6)
    rule = abstention.calibrate(labels)
    assert rule.active and rule.threshold == 2
    assert rule.doubtful(2) and rule.doubtful(3) and not rule.doubtful(1)


def test_active_with_no_doubtful_spread_abstains_on_nothing() -> None:
    rule = abstention.calibrate(_labels(0, 25, 1) + _labels(2, 8, 2))
    assert rule.active and rule.threshold is None and not rule.doubtful(3)


def test_only_complete_human_labels_count() -> None:
    cases = [
        {"human_verified": True, "expected_label": M, "model_band": P, "grading_spread": 1},
        {"human_verified": False, "expected_label": M, "model_band": P, "grading_spread": 1},
        {"human_verified": True, "expected_label": M, "model_band": "Good", "grading_spread": 1},
        {"human_verified": True, "expected_label": M, "model_band": P, "grading_spread": True},
        {"human_verified": True, "expected_label": M, "model_band": P},
    ]
    assert abstention.labels_from(cases) == [abstention.Labelled(1, P, M)]


def test_the_shipped_set_leaves_it_inactive() -> None:
    anchors.cases.cache_clear()
    abstention.current.cache_clear()
    assert abstention.current().active is False


async def test_an_active_rule_routes_a_doubtful_grade_to_a_person(monkeypatch) -> None:
    monkeypatch.setattr(get_settings(), "grading_cascade", True)
    monkeypatch.setattr(get_settings(), "grading_abstention", True)
    monkeypatch.setattr(abstention, "current", lambda: abstention.Abstention(True, 1, "active"))
    said = iter([("Matching", "low"), ("Partly Matching", "mid"), ("Matching", "mid")])

    async def judge(task, messages, **kwargs):
        band, position = next(said)
        return json.dumps({"band": band, "position": position, "reason": "It names the work."})

    skill = ContractSkill(id=mf.skill_id("Go"), name="Go", bucket="nice_to_have", priority=1, evidence_line="x")
    question = SimpleNamespace(
        id=uuid.uuid4(), competency_id=skill.id, prompt="Why Go?", question_type=interview.QUESTION_TYPE,
        rubric_json={"bands": {g: g.lower() for g in rating.GRADES}}, weight=None, payload_json={}, ordinal=1,
    )
    record = SimpleNamespace(answer_json={"main": "I chose Go for its runtime and measured the latency drop."},
                             ai_evaluation_json=None)
    grade = await items.evaluate_skill(
        None, context=items.ItemContext(uuid.uuid4(), uuid.uuid4(), uuid.uuid4(), uuid.uuid4()), skill=skill,
        questions=[question], answers={str(question.id): [record.answer_json["main"]]}, locators={},
        structured={str(question.id): record}, invoke=judge,
    )
    assert grade.items[0].doubt == abstention.ABSTAINED and grade.grade == M

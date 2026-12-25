"""The interview's slot plan, decided in code (W-106). No database, no model."""
from __future__ import annotations

import uuid
from collections import Counter

import pytest

from app.services.assessment_contract import ContractSkill
from app.services.assessment_conversation import slots
from app.services.vhint.spec import JOB_GRADES

EARLY, SENIOR = ("Entry Level", "Junior"), ("Managerial", "Leadership", "CXO")


def _skills(must: int = 5, nice: int = 5, behavioural: int = 5) -> tuple[ContractSkill, ...]:
    return tuple(
        ContractSkill(id=uuid.uuid4(), name=f"{bucket} {n}", bucket=bucket, priority=n, evidence_line="Has done it.")
        for bucket, count in (("must_have", must), ("nice_to_have", nice), ("behavioural", behavioural))
        for n in range(1, count + 1)
    )


def test_the_levels_are_the_job_form_s_own() -> None:
    assert set(EARLY + SENIOR) == set(JOB_GRADES)


@pytest.mark.parametrize("level", JOB_GRADES)
@pytest.mark.parametrize("sizes", [(1, 0, 1), (5, 5, 5), (3, 1, 2), (5, 0, 5), (1, 5, 1)])
def test_every_level_gets_its_exact_count_and_kinds(level, sizes) -> None:
    plan = slots.plan_for(_skills(*sizes), level)
    kinds = Counter(s.slot for s in plan)
    if level in EARLY:
        assert len(plan) == 25 and kinds == {"concept": 10, "project": 9, "situation": 6}
    else:
        assert len(plan) == 15 and kinds == {"project": 3, "depth": 4, "strategy": 4, "leadership": 4}
    assert [s.position for s in plan] == list(range(1, len(plan) + 1)) == list(range(1, slots.total_for(level) + 1))


@pytest.mark.parametrize("level", JOB_GRADES)
@pytest.mark.parametrize("sizes", [(1, 0, 1), (5, 5, 5), (5, 0, 5), (2, 3, 4)])
def test_every_must_have_and_behavioural_skill_is_asked(level, sizes) -> None:
    skills = _skills(*sizes)
    plan = slots.plan_for(skills, level)
    asked = {s.competency_id for s in plan}
    assert {str(s.id) for s in skills if s.bucket != "nice_to_have"} <= asked
    by_id = {str(s.id): s for s in skills}
    assert all(s.competency_id in by_id and by_id[s.competency_id].name == s.skill_name for s in plan)
    # People slots measure behavioural skills; work slots the job's own skills.
    for s in plan:
        bucket = by_id[s.competency_id].bucket
        if s.slot in ("situation", "leadership"):
            assert bucket == "behavioural"
        elif s.slot in ("concept", "project", "depth"):
            assert bucket != "behavioural"


@pytest.mark.parametrize("level", JOB_GRADES)
def test_about_half_is_prepared_and_the_first_two_always(level) -> None:
    plan = slots.plan_for(_skills(), level)
    prepared = [s for s in plan if s.phase == slots.PREPARED]
    assert len(prepared) == (13 if level in EARLY else 8)
    assert {1, 2} <= {s.position for s in prepared}
    favoured = {"concept", "situation"} if level in EARLY else {"depth", "strategy"}
    assert sum(s.slot in favoured for s in prepared) >= len(prepared) - 2
    assert all(s.phase == slots.LIVE for s in plan if s not in prepared)


@pytest.mark.parametrize("level", JOB_GRADES)
def test_the_plan_is_the_same_every_time_and_interleaved(level) -> None:
    skills = _skills(4, 2, 3)
    first, again = slots.plan_for(skills, level), slots.plan_for(tuple(reversed(skills)), level)
    assert first == again
    kinds = [s.slot for s in first]
    assert all(kinds[n] != kinds[n + 1] for n in range(len(kinds) - 1)), kinds


def test_concepts_are_asked_about_claimed_skills_first() -> None:
    skills = _skills(3, 2, 1)
    claimed = {slots.skill_key("must_have 3")}
    plan = slots.plan_for(skills, "Junior", claimed=claimed)
    assert next(s for s in plan if s.slot == "concept").skill_name == "must_have 3"


def test_two_reserves_wait_outside_the_positions() -> None:
    for level in JOB_GRADES:
        reserves = slots.reserves_for(_skills(), level)
        assert [r.position for r in reserves] == list(slots.RESERVE_ORDINALS)
        assert all(r.position > slots.total_for(level) for r in reserves)
        assert {r.slot for r in reserves} & {"project"} and {r.slot for r in reserves} & {"situation", "leadership"}


def test_a_plan_round_trips_through_its_record() -> None:
    plan = slots.plan_for(_skills(), "CXO")
    assert [slots.Slot.from_json(s.as_json()) for s in plan] == plan


def test_an_unknown_level_falls_back_and_says_so() -> None:
    assert slots.level_of("Junior", "managerial") == ("Junior", False)
    assert slots.level_of(None, "managerial") == ("Managerial", True)
    assert slots.level_of("Senior", "non_managerial") == ("Junior", True)
    with pytest.raises(ValueError, match="unknown job level"):
        slots.plan_for(_skills(), "Senior")


def test_a_contract_without_a_must_have_or_behavioural_skill_is_refused() -> None:
    with pytest.raises(ValueError):
        slots.plan_for(_skills(0, 2, 2), "Junior")
    with pytest.raises(ValueError):
        slots.plan_for(_skills(2, 2, 0), "CXO")


def test_a_skill_s_key_is_its_own_in_any_script() -> None:
    assert slots.skill_key("  C++ / Go ") == "c++ go"
    assert slots.skill_key("Données") == slots.skill_key("DONNÉES")


@pytest.mark.parametrize("level", JOB_GRADES)
@pytest.mark.parametrize("sizes", [(1, 0, 1), (2, 1, 1), (5, 5, 5)])
def test_one_skill_asked_again_in_one_kind_takes_another_angle(level, sizes) -> None:
    # The live writer is handed the same skill and kind several times when a job
    # has few skills; without a different angle it writes the same question.
    plan = slots.plan_for(_skills(*sizes), level)
    by_key: dict[tuple[str, str], list[str]] = {}
    for slot in plan:
        by_key.setdefault((slot.slot, slot.competency_id), []).append(slot.angle)
    for (kind, _skill), angles in by_key.items():
        assert all(angles), "every slot has an angle"
        unique = min(len(angles), len(slots.ANGLES[kind]))
        assert len(set(angles[:unique])) == unique, (kind, angles)
    restored = [slots.Slot.from_json(slot.as_json()) for slot in plan]
    assert restored == plan, "the angle survives the stored plan"
    reserves = slots.reserves_for(_skills(*sizes), level)
    assert all(slot.angle for slot in reserves)

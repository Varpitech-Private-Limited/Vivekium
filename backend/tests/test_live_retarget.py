"""A live question's skill and angle from the thinnest Must-have evidence
(lane L4 I1; setting LIVE_ANGLE_FROM_EVIDENCE). Pure, no database."""
from __future__ import annotations

import uuid
from app.services.assessment_contract import ContractSkill
from app.services.assessment_conversation import slots

SKILLS = (
    ContractSkill(uuid.uuid4(), "Reconciliation", "must_have", 1, "x"),
    ContractSkill(uuid.uuid4(), "Python", "must_have", 2, "x"),
    ContractSkill(uuid.uuid4(), "Reporting", "nice_to_have", 3, "x"),
    ContractSkill(uuid.uuid4(), "Ownership", "behavioural", 1, "x"),
)
PLAN = slots.plan_for(SKILLS, "Junior")
MUST = [str(s.id) for s in SKILLS if s.bucket == "must_have"]
RECON, PYTHON = MUST


def _live(kind: str, competency: str) -> slots.Slot:
    return next(s for s in PLAN if s.phase == slots.LIVE and s.slot == kind and s.competency_id == competency)


def test_a_live_work_question_moves_to_the_thinnest_must_have() -> None:
    slot = _live(slots.PROJECT, RECON)
    moved = slots.retarget(PLAN, slot.position, {RECON: 400, PYTHON: 20}, MUST)
    assert moved.competency_id == PYTHON and moved.skill_name == "Python" and moved.slot == slot.slot
    used = {s.angle for s in PLAN if s.slot == slots.PROJECT and s.competency_id == PYTHON}
    assert moved.angle in slots.ANGLES[slots.PROJECT] and moved.angle not in used


def test_it_stays_when_its_own_skill_is_the_thinnest() -> None:
    slot = _live(slots.PROJECT, RECON)
    assert slots.retarget(PLAN, slot.position, {RECON: 5, PYTHON: 50}, MUST) == slot


def test_a_tie_goes_to_the_higher_priority_must_have() -> None:
    slot = _live(slots.PROJECT, PYTHON)
    assert slots.retarget(PLAN, slot.position, {}, MUST).competency_id == RECON


def test_people_and_prepared_slots_never_move() -> None:
    people = [s for s in PLAN if s.slot == slots.SITUATION and s.phase == slots.LIVE]
    prepared = next(s for s in PLAN if s.phase == slots.PREPARED and s.slot == slots.CONCEPT)
    assert people, "the Junior plan writes some situation questions live"
    assert all(slots.retarget(PLAN, s.position, {RECON: 999}, MUST) == s for s in people)
    assert slots.retarget(PLAN, prepared.position, {RECON: 999}, MUST) == prepared


def test_a_skill_asked_nowhere_else_keeps_its_question() -> None:
    slot = _live(slots.PROJECT, RECON)
    alone = [s for s in PLAN if s.competency_id != RECON or s.position == slot.position]
    assert slots.retarget(alone, slot.position, {RECON: 400, PYTHON: 0}, MUST) == slot


def test_the_rule_is_deterministic() -> None:
    slot = _live(slots.PROJECT, RECON)
    evidence = {RECON: 300, PYTHON: 30}
    assert len({slots.retarget(PLAN, slot.position, evidence, MUST) for _ in range(5)}) == 1

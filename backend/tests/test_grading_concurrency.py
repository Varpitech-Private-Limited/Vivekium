"""Skills graded in parallel (lane L4 Q6; setting GRADING_CONCURRENCY).

The model calls run concurrently under the limit; the passage reads come
before them and the ledger writes after them, one skill at a time in
contract order, so no database work shares the session with a model call.
The grades are the same as one at a time. No database."""
from __future__ import annotations

import asyncio
import time
import uuid
from types import SimpleNamespace

import pytest

from app.core.config import get_settings
from app.services.assessment_contract import ContractSkill
from app.services.assessment_pipeline import evidence as answer_evidence
from app.services.miti import interview, items
from tests import miti_fixtures as mf

DELAY = 0.2
NAMES = ("Kafka", "Go", "SQL", "Terraform")
RUBRIC = {"75_89": "Names the trade-off."}
ANSWER = "I rebuilt the ingest pipeline and cut the nightly batch from hours to minutes."


class World:
    def __init__(self) -> None:
        self.events: list[tuple[str, str]] = []
        self.in_flight = 0

    async def invoke(self, task, messages, **kwargs):
        self.in_flight += 1
        name = next(n for n in NAMES if n in messages[1]["content"])
        self.events.append(("model_start", name))
        # Later skills answer first, so completion order is the reverse of contract order.
        await asyncio.sleep(DELAY * (1 - NAMES.index(name) / 10))
        self.events.append(("model_end", name))
        self.in_flight -= 1
        return '{"band": "75_89", "position": "mid", "reason": "It names the trade-off."}'

    async def ledger(self, session, *, skill_name, **kwargs):
        assert self.in_flight == 0, "a ledger write ran while a model call was in flight"
        self.events.append(("write", skill_name))

    async def passages(self, session, *, skill, **kwargs):
        assert self.in_flight == 0, "a passage read ran while a model call was in flight"
        self.events.append(("read", skill.name))
        return SimpleNamespace(pieces=(), text="", degraded=False, reason=None)


def _inputs():
    skills = [ContractSkill(id=mf.skill_id(n), name=n, bucket="must_have", priority=1, evidence_line="x") for n in NAMES]
    questions = [
        SimpleNamespace(id=uuid.uuid4(), competency_id=s.id, prompt=f"How did you use {s.name}?", rubric_json=RUBRIC,
                        question_type=None, weight=None, payload_json={}, resume_anchor=None)
        for s in skills
    ]
    answers = {str(q.id): [ANSWER] for q in questions}
    locators = {str(q.id): [SimpleNamespace(message_id=uuid.uuid4())] for q in questions}
    return skills, questions, answers, locators


async def _run(monkeypatch, limit: int) -> tuple[World, tuple, float]:
    monkeypatch.setattr(get_settings(), "grading_concurrency", limit)
    world = World()
    monkeypatch.setattr(answer_evidence, "backfill_answer_evidence", world.ledger)
    skills, questions, answers, locators = _inputs()
    context = items.ItemContext(tenant_id=uuid.uuid4(), job_id=uuid.uuid4(), link_id=uuid.uuid4(),
                                candidate_id=uuid.uuid4())
    began = time.monotonic()
    out = await items.evaluate_skills(
        None, context=context, skills=skills, questions=questions, answers=answers, locators=locators,
        structured={}, invoke=world.invoke, passages=world.passages,
    )
    return world, out, time.monotonic() - began


async def test_parallel_grading_is_faster_and_grades_the_same(monkeypatch) -> None:
    _, one_at_a_time, slow = await _run(monkeypatch, 1)
    world, parallel, fast = await _run(monkeypatch, 4)
    assert slow >= DELAY * 3.4
    assert fast < DELAY * 2, f"four skills under a limit of four took {fast:.2f}s"
    def same(grades):
        return [(g.name, g.status, g.score, g.grade, [(i.status, i.score, i.method) for i in g.items]) for g in grades]

    assert same(parallel) == same(one_at_a_time)
    assert [g.name for g in parallel] == list(NAMES)


async def test_database_work_is_sequential_and_in_contract_order(monkeypatch) -> None:
    world, _, _ = await _run(monkeypatch, 4)
    kinds = [kind for kind, _ in world.events]
    reads = [n for k, n in world.events if k == "read"]
    writes = [n for k, n in world.events if k == "write"]
    assert reads == writes == list(NAMES)
    # Every read before the first model call; every write after the last one.
    assert max(i for i, k in enumerate(kinds) if k == "read") < kinds.index("model_start")
    assert min(i for i, k in enumerate(kinds) if k == "write") > max(i for i, k in enumerate(kinds) if k == "model_end")
    ends = [n for k, n in world.events if k == "model_end"]
    assert ends == list(reversed(NAMES)), "the models finished out of order, and the writes did not follow them"


async def test_the_limit_bounds_the_calls_in_flight(monkeypatch) -> None:
    peak = 0
    world = World()
    original = world.invoke

    async def counted(task, messages, **kwargs):
        nonlocal peak
        result = asyncio.ensure_future(original(task, messages, **kwargs))
        await asyncio.sleep(0)
        peak = max(peak, world.in_flight)
        return await result

    monkeypatch.setattr(get_settings(), "grading_concurrency", 2)
    monkeypatch.setattr(answer_evidence, "backfill_answer_evidence", world.ledger)
    skills, questions, answers, locators = _inputs()
    context = items.ItemContext(tenant_id=uuid.uuid4(), job_id=uuid.uuid4(), link_id=uuid.uuid4(),
                                candidate_id=uuid.uuid4())
    await items.evaluate_skills(None, context=context, skills=skills, questions=questions, answers=answers,
                                locators=locators, structured={}, invoke=counted, passages=world.passages)
    assert peak == 2


@pytest.mark.parametrize("limit", [1, 3])
async def test_an_interview_answer_word_is_stored_either_way(monkeypatch, limit) -> None:
    monkeypatch.setattr(get_settings(), "grading_concurrency", limit)
    world = World()
    monkeypatch.setattr(answer_evidence, "backfill_answer_evidence", world.ledger)
    skills, questions, answers, locators = _inputs()
    records = {}
    for q in questions:
        q.question_type = interview.QUESTION_TYPE
        records[str(q.id)] = SimpleNamespace(answer_json={"main": ANSWER, "input": "typed"}, ai_evaluation_json=None)
    context = items.ItemContext(tenant_id=uuid.uuid4(), job_id=uuid.uuid4(), link_id=uuid.uuid4(),
                                candidate_id=uuid.uuid4())
    await items.evaluate_skills(None, context=context, skills=skills, questions=questions, answers=answers,
                                locators=locators, structured=records, invoke=world.invoke, passages=world.passages)
    assert [r.ai_evaluation_json["grade_word"] for r in records.values()] == ["Matching"] * len(NAMES)

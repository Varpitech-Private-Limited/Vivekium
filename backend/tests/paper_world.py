"""One seeded assessment paper: seven questions, a linked case of three, a coding task.

Built on `conversation_world`, so the application, the invitation, the consent
and the proctoring session are the rows the product writes. The keys, the
option levels, what a choice shows and every unseen question carry a CANARY, so
a test can assert on the whole response text.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import text

from app.core.db import superadmin_scope
from tests import conversation_world as cw

BASE = f"{cw.BASE}/papers"
SECRET = "SECRET-CANARY"
SINGLE, MULTI, SECOND, CASE_1, CASE_2, CASE_3, CODING = range(7)


#: Option ids are opaque strings; the names on the left exist only in the tests.
IDS = {"a": "q7Zk1xPd", "b": "0mVt9", "c": "Yh3_wR", "d": "eK8s2LbN"}


def _options() -> list[dict[str, str]]:
    return [{"id": option, "text": f"Text {option}"} for option in IDS.values()]


SINGLE_PAYLOAD = {"options": _options(), "correct_option_id": IDS["a"], "explanation": SECRET}
MULTI_PAYLOAD = {"options": _options(), "correct_option_ids": [IDS["a"], IDS["b"]], "explanation": SECRET}
CASE_PAYLOAD = {
    "options": [
        {"id": option, "text": f"Text {option}", "level": level, "shows": f"{SECRET} shows"}
        for option, level in zip(IDS.values(), ("strongest", "acceptable", "weak", "harmful"))
    ],
    "explanation": SECRET,
}
CODING_PAYLOAD = {
    "language": "python", "starter_code": "def solve():\n    ...\n",
    "constraints": "One pass.", "expected_approach": f"{SECRET} approach",
}
QUESTIONS: tuple[tuple[str, str, dict[str, Any]], ...] = (
    ("mcq_single", "conceptual", SINGLE_PAYLOAD),
    ("mcq_multi", "conceptual", MULTI_PAYLOAD),
    ("mcq_single", "conceptual", SINGLE_PAYLOAD),
    ("case_single", "case_study", CASE_PAYLOAD),
    ("case_single", "case_study", CASE_PAYLOAD),
    ("case_single", "case_study", CASE_PAYLOAD),
    ("coding", "coding", CODING_PAYLOAD),
)
CHOICE = {"selected_option_id": IDS["a"]}
CODE = {"language": "python", "code": "def solve():\n    return 1\n"}


def pick(option: str) -> dict[str, str]:
    return {"selected_option_id": IDS[option]}


def picks(*options: str) -> dict[str, list[str]]:
    return {"selected_option_ids": [IDS[option] for option in options]}


async def run(factory, sql: str, **params: Any) -> None:
    async with factory() as s:
        async with s.begin():
            async with superadmin_scope(s):
                await s.execute(text(sql), params)


async def add_questions(factory, world: cw.World) -> None:
    from app.models.assessment import CandidateQuestion
    from app.models.assessment_paper import AssessmentCase, QuestionBankItem

    case_id = uuid.uuid4()
    async with factory() as s:
        async with s.begin():
            async with superadmin_scope(s):
                s.add(AssessmentCase(
                    id=case_id, tenant_id=world.tenant, job_candidate_link_id=world.link,
                    ordinal=1, title="The late release", situation="A release slipped by a week.",
                ))
                bank_item = QuestionBankItem(
                    id=uuid.uuid4(), tenant_id=world.tenant, source_job_id=world.job,
                    kind="question", section="conceptual", job_level="Junior",
                    role_family="Engineer", skill_key="skill", content_json={},
                    fingerprint=uuid.uuid4().hex,
                )
                s.add(bank_item)
                await s.flush()
                world.bank_item = bank_item.id
                part = 0
                for ordinal, (kind, section, payload) in enumerate(QUESTIONS):
                    part += kind == "case_single"
                    question_id = uuid.uuid4()
                    world.questions.append(question_id)
                    s.add(CandidateQuestion(
                        id=question_id, tenant_id=world.tenant, job_id=world.job,
                        job_candidate_link_id=world.link, competency_id=world.skills["must_have"],
                        prompt=f"PROMPT-{ordinal}", ordinal=ordinal, question_type=kind,
                        payload_json=payload, section=section,
                        weight=5.0 if kind == "coding" else 1.0,
                        case_id=case_id if kind == "case_single" else None,
                        case_part=part if kind == "case_single" else None,
                        bank_item_id=bank_item.id,
                    ))


async def seed(
    factory, *, candidate_id: uuid.UUID, questions: bool = True, consented: bool = True,
    **kwargs: Any,
) -> cw.World:
    world = await cw.seed(
        factory, candidate_id=candidate_id, plan=(), consented=consented, **kwargs
    )
    await cw.set_conversation(factory, world, mode="paper")
    if consented:
        await run(
            factory,
            "UPDATE assessment_consents SET report_download = 'consented', "
            "report_download_version = 2 WHERE conversation_id = :c",
            c=str(world.conversation),
        )
    if questions:
        await add_questions(factory, world)
    return world


async def age(factory, world: cw.World, *, minutes: float) -> None:
    """Move the start back, as if `minutes` had passed since."""
    started = datetime.now(timezone.utc) - timedelta(minutes=minutes)
    await cw.set_conversation(
        factory, world, started_at=started, deadline_at=started + timedelta(minutes=60)
    )


async def answers(factory, world: cw.World) -> dict[int, Any]:
    rows = await cw.committed(
        factory, "SELECT * FROM assessment_answers WHERE conversation_id = :c",
        c=str(world.conversation),
    )
    return {world.questions.index(row.question_id): row for row in rows}


class Sitting:
    """One browser tab on one paper."""

    def __init__(self, http, world: cw.World) -> None:
        self.http, self.world = http, world
        self.url = f"{BASE}/{world.link}"

    def read(self):
        return self.http.get(self.url)

    def start(self):
        return self.http.post(f"{self.url}/start")

    def open(self, index: int):
        return self.http.get(f"{self.url}/questions/{self.world.questions[index]}")

    def put(self, index: int, answer, action: str = "submit"):
        return self.http.put(
            f"{self.url}/questions/{self.world.questions[index]}",
            json={"answer": answer, "action": action},
        )

    def submit(self):
        return self.http.post(f"{self.url}/submit", json={"confirm": True})

    def states(self, body: dict) -> list[str]:
        return [item["status"] for item in body["items"]]

    def shown(self, body: dict) -> int | None:
        return None if body["question"] is None else body["question"]["number"] - 1


def ok(response) -> dict:
    assert response.status_code == 200, response.text
    return response.json()

"""One invited interview on the real tables, for the engine's tests (W-106).

Built on `conversation_world`, so the application, the invitation, the consent
and the proctoring session are the rows the product writes. `seed` adds what
`generation.prepare` would have written: the plan in `composition_json` and the
main questions as `candidate_questions` rows (`question_type = 'interview'`,
`ordinal` = position), and binds the application to an evaluation cycle, which
the readiness gate requires (W-92).

`Tab` is one browser tab on it: start, respond, draft.
"""
from __future__ import annotations

import json
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

from app.core.db import superadmin_scope
from tests import conversation_world as cw
from tests import evaluation_fixtures

BASE = cw.BASE
#: A desktop Chrome, as the browser policy reads it.
CHROME = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)
#: The count of main questions per level. Owned by `slots.py` (lane
#: question-writer); restated here as the expectation the engine must honour.
TOTAL_BY_LEVEL = {"Entry Level": 25, "Junior": 25, "Managerial": 15, "Leadership": 15, "CXO": 15}
#: Fifteen words: relevant and long enough, so it moves on.
LONG = "I designed the settlement service, chose Postgres for locking, and cut the run by half."
#: Fourteen words: one short of moving on.
FOURTEEN = "I designed the settlement service and chose Postgres because the locking model fit well."
SHORT = "I do not know."


def slot_for(position: int, total: int) -> str:
    if total == 25:
        return "concept" if position <= 10 else ("project" if position <= 19 else "situation")
    if position <= 3:
        return "project"
    return "depth" if position <= 7 else ("strategy" if position <= 11 else "leadership")


def composition(total: int, level: str) -> dict[str, Any]:
    return {
        "format": "ai_interview_v1",
        "total": total,
        "level": level,
        "slots": [
            {"position": p, "slot": slot_for(p, total), "skill": "Payments reconciliation",
             "competency_id": None, "phase": "prepared"}
            for p in range(1, total + 1)
        ],
        "reserves_used": 0,
        "degradations": [],
    }


async def add_questions(factory, world: cw.World, positions: range | list[int], total: int) -> None:
    from app.models.assessment import CandidateQuestion

    async with factory() as s:
        async with s.begin():
            async with superadmin_scope(s):
                for position in positions:
                    question_id = uuid.uuid4()
                    world.questions.append(question_id)
                    s.add(CandidateQuestion(
                        id=question_id, tenant_id=world.tenant, job_id=world.job,
                        job_candidate_link_id=world.link,
                        competency_id=world.skills["must_have"],
                        prompt=f"Main question {position}: how did you reconcile settlements?",
                        ordinal=position, rubric_json={"bands": "hidden"},
                        question_type="interview", section=slot_for(position, total),
                        payload_json={"slot": slot_for(position, total), "written": "prepared"},
                        weight=1.0,
                    ))


async def seed(
    factory,
    *,
    candidate_id: uuid.UUID,
    level: str = "Junior",
    written: int | None = None,
    cycle: bool = True,
    consented: bool = True,
    **kwargs: Any,
) -> cw.World:
    """An invited interview with `written` main questions in place (all of
    them by default)."""
    total = TOTAL_BY_LEVEL[level]
    world = await cw.seed(factory, candidate_id=candidate_id, plan=(), consented=consented, **kwargs)
    columns: dict[str, Any] = {
        "mode": "conversational",
        "composition_json": json.dumps(composition(total, level)),
    }
    if cycle:
        from app.services import evaluation_cycles

        cycle_id = await evaluation_fixtures.freeze(world.job)
        await run(
            factory, "UPDATE job_candidate_links SET evaluation_cycle_id = :c WHERE id = :l",
            c=str(cycle_id), l=str(world.link),
        )
        async with factory() as s:
            async with superadmin_scope(s):
                found = await evaluation_cycles.for_application(s, world.link)
        columns["questions_contract_digest"] = found.contract_digest
    await cw.set_conversation(factory, world, **columns)
    if consented:
        # The tick on the terms configured now (`assessment_consent.is_current`).
        from app.core.config import get_settings
        from app.services.assessment_consent import SHARING_VERSION

        await run(
            factory,
            "UPDATE assessment_consents SET report_download = 'consented', "
            "report_download_version = :v, consent_version = :cv WHERE conversation_id = :c",
            v=SHARING_VERSION, cv=get_settings().assessment_consent_version,
            c=str(world.conversation),
        )
    await add_questions(factory, world, range(1, (total if written is None else written) + 1), total)
    return world


async def run(factory, sql: str, **params: Any) -> None:
    from sqlalchemy import text

    async with factory() as s:
        async with s.begin():
            async with superadmin_scope(s):
                await s.execute(text(sql), params)


async def age(factory, world: cw.World, *, minutes: float) -> None:
    """Move the start back, as if `minutes` had passed since."""
    started = datetime.now(timezone.utc) - timedelta(minutes=minutes)
    await cw.set_conversation(
        factory, world, started_at=started, deadline_at=started + timedelta(minutes=60)
    )


def client(candidate: Any):
    from fastapi.testclient import TestClient

    from app.main import app

    return TestClient(app, cookies=candidate.cookies(), headers={"user-agent": CHROME})


def ok(response) -> dict:
    assert response.status_code == 200, response.text
    return response.json()


class Tab:
    """One browser tab on one interview."""

    def __init__(self, http, world: cw.World) -> None:
        self.http, self.world = http, world
        self.view: dict | None = None

    def readiness(self) -> dict:
        return ok(self.http.get(f"{BASE}/conversations/links/{self.world.link}/readiness"))

    def start(self):
        response = self.http.post(f"{BASE}/conversations/links/{self.world.link}/start")
        if response.status_code == 200:
            self.view = response.json()
        return response

    def respond(self, answer: str, *, turn_seq: int | None = None, input: str = "typed", **extra):
        seq = turn_seq if turn_seq is not None else self.view["turn_seq"]
        response = self.http.post(
            f"{BASE}/conversations/{self.world.conversation}/respond",
            json={"turn_seq": seq, "answer": answer, "input": input, **extra},
        )
        if response.status_code == 200:
            self.view = response.json()
        return response

    def draft(self, answer: str):
        return self.http.put(
            f"{BASE}/conversations/{self.world.conversation}/draft",
            json={"turn_seq": self.view["turn_seq"], "answer": answer},
        )

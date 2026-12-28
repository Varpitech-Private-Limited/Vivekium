"""One invited interview on the real tables, for the engine's tests (W-106).

Built on `conversation_world`, so the application, the invitation, the consent
and the proctoring session are the rows the product writes. `seed` adds what
`generation.prepare` would have written: the coverage ledger in
`coverage_json`, the plan in `composition_json` (engine `coverage`) and the
prepared questions as `candidate_questions` rows waiting at ordinals 2001 and
up, each covering up to three sub-parameters, and binds the application to an
evaluation cycle, which the readiness gate requires (W-92). `script_agent`
doubles the conversation agent.

`Tab` is one browser tab on it: start, respond, draft.
"""
from __future__ import annotations

import json
import math
import uuid
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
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
#: Fifteen words: relevant and long enough not to be short.
LONG = "I designed the settlement service, chose Postgres for locking, and cut the run by half."
#: Fourteen words: one short of fifteen.
FOURTEEN = "I designed the settlement service and chose Postgres because the locking model fit well."
SHORT = "I do not know."
#: A clear answer: a real example, the person's own part, why and the result,
#: in more words than a 75-word remark needs from it.
FULL = (
    "At the bank I owned the settlement reconciliation service. I rewrote the matching rules myself because "
    "partial payments were missed, added a daily check of unmatched items, and tested it against a month of "
    "real files. Breaks fell from about two hundred a day to under twenty, and the close moved a day earlier."
)
#: Sub-parameters per prepared question.
COVERS_PER_QUESTION = 3


def ledger_for(world: cw.World) -> dict[str, Any]:
    from app.services.assessment_conversation import coverage

    skills = [SimpleNamespace(id=world.skills[bucket], name=name, bucket=bucket, priority=n)
              for n, (bucket, (name, _)) in enumerate(cw.SKILLS.items(), 1)]
    return coverage.new_ledger(skills, [])


def conversation_ids(ledger: dict[str, Any]) -> list[str]:
    from app.services.assessment_conversation import coverage

    return [item["id"] for item in coverage.conversation_items(ledger)]


def chunks(ids: list[str], count: int) -> list[list[str]]:
    """`count` questions that together cover every id, in order."""
    size = max(1, math.ceil(len(ids) / count)) if count else 0
    return [ids[at:at + size] for at in range(0, len(ids), size)] if count else []


def composition(level: str, pool: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "format": "ai_interview_v1", "engine": "coverage", "total": 0, "level": level, "pool": pool,
        "writes_code": False, "degradations": [],
    }


async def add_questions(factory, world: cw.World, covers: list[list[str]]) -> list[dict[str, Any]]:
    """Prepared questions at ordinals 2001 and up; returns the plan's pool."""
    from app.models.assessment import CandidateQuestion

    pool = []
    async with factory() as s:
        async with s.begin():
            async with superadmin_scope(s):
                for n, items in enumerate(covers):
                    question_id = uuid.uuid4()
                    world.questions.append(question_id)
                    ordinal = 2001 + n
                    s.add(CandidateQuestion(
                        id=question_id, tenant_id=world.tenant, job_id=world.job,
                        job_candidate_link_id=world.link,
                        competency_id=world.skills["must_have"],
                        prompt=f"Main question {n + 1}: how did you reconcile settlements?",
                        ordinal=ordinal, rubric_json={"bands": "hidden"},
                        question_type="interview", section="project",
                        payload_json={"slot": "project", "written": "prepared", "covers": items,
                                      "kind": "past_experience"},
                        weight=1.0,
                    ))
                    pool.append({"ordinal": ordinal, "covers": items, "kind": "past_experience"})
    return pool


def script_agent(monkeypatch, *, mark: str = "Enough", missing: tuple[str, ...] = ()) -> list[dict]:
    """The conversation agent, scripted: every covered sub-parameter gets
    `mark` (an answer of `FULL`'s length is Enough unless said otherwise).
    Returns the calls."""
    from app.services.assessment_conversation import agent, coverage

    calls: list[dict] = []

    async def _assess(*, level, question, answers, covers, minutes_left):
        calls.append({"answers": list(answers), "covers": [c["id"] for c in covers]})
        said = " ".join(answers)
        given = mark if len(said.split()) >= coverage.MIN_ENOUGH_WORDS else "Partly"
        gaps = () if given == "Enough" else (missing or ("result",))
        return agent.Reading(
            verdicts=tuple(coverage.Verdict(c["id"], given, gaps) for c in covers),
            follow_up="", follow_up_for="", signal="none",
        )

    monkeypatch.setattr(agent, "assess", _assess)
    return calls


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
    """An invited interview with `written` prepared questions that together
    cover every sub-parameter (enough of three each by default; 0: none)."""
    world = await cw.seed(factory, candidate_id=candidate_id, plan=(), consented=consented, **kwargs)
    ledger = ledger_for(world)
    ids = conversation_ids(ledger)
    count = math.ceil(len(ids) / COVERS_PER_QUESTION) if written is None else written
    pool = await add_questions(factory, world, chunks(ids, count))
    columns: dict[str, Any] = {
        "mode": "conversational",
        "composition_json": json.dumps(composition(level, pool)) if pool or written != 0 else None,
        "coverage_json": json.dumps(ledger),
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
        factory, world, started_at=started, deadline_at=started + timedelta(minutes=90)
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

    def ready(self):
        """Press Ready: the question on screen opens and its time starts."""
        response = self.http.post(
            f"{BASE}/conversations/{self.world.conversation}/ready",
            json={"turn_seq": self.view["turn_seq"]},
        )
        if response.status_code == 200:
            self.view = response.json()
        return response

    def _open(self, seq: int) -> None:
        """A tab answers as a candidate does: Ready first, on the turn on screen.
        A refused Ready (an interview already over) leaves the answer to say why."""
        if self.view and self.view.get("awaiting_ready") and seq == self.view["turn_seq"]:
            self.ready()

    def respond(
        self, answer: str, *, turn_seq: int | None = None, input: str = "typed", press_ready: bool = True,
        **extra,
    ):
        seq = turn_seq if turn_seq is not None else self.view["turn_seq"]
        if press_ready:
            self._open(seq)
        response = self.http.post(
            f"{BASE}/conversations/{self.world.conversation}/respond",
            json={"turn_seq": seq, "answer": answer, "input": input, **extra},
        )
        if response.status_code == 200:
            self.view = response.json()
            if press_ready and self.view.get("awaiting_ready"):
                # The next turn opens as the candidate presses Ready, so its words are read.
                opened = self.ready()
                if opened.status_code == 200:
                    return opened
        return response

    def draft(self, answer: str):
        self._open(self.view["turn_seq"])
        return self.http.put(
            f"{BASE}/conversations/{self.world.conversation}/draft",
            json={"turn_seq": self.view["turn_seq"], "answer": answer},
        )

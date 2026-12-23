"""Assessment papers on the real tables, for sitting one and for grading one.

Built on `conversation_world`, so the application, the invitation, the consent
and the proctoring session are the rows the product writes. `seed` opens one of
two papers:

- `questions=True`: seven questions nobody has opened, a linked case of three
  and a coding task. The keys, the option levels, what a choice shows and every
  unseen question carry a CANARY, so a test can assert on the whole response.
- `questions=[Q(...), ...]`: a submitted paper answered as each `Q` says. The
  rows are what the paper's own finish writes: objective and case answers carry
  `auto_score`, a coding answer carries the review in `ai_evaluation_json`, a
  blank has no row.
"""
from __future__ import annotations

import uuid
from collections.abc import Sequence
from dataclasses import dataclass, field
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


# ── A submitted paper, answered as named ─────────────────────────────────────

SITUATION = (
    "Settlement for three lenders is late on the last working day, and the only "
    "engineer who knows the export is on leave."
)
#: The points a case option is worth, by its hidden level.
CASE_POINTS = {"strongest": 1.0, "acceptable": 0.7, "weak": 0.3, "harmful": 0.0}

#: What each choice shows. Also what the report's evidence must read.
SHOWS = {
    "strongest": "Protects the lenders first and keeps the rest of the team informed.",
    "acceptable": "Moves the work forward but tells the lenders late.",
    "weak": "Waits for the absent engineer while the deadline passes.",
    "harmful": "Sends unchecked figures to the lenders to save time.",
}


@dataclass
class Q:
    """One question and what the candidate did with it.

    `answer`: for a case, the level chosen; for `single`, True or False; for
    `multi`, the points earned; for `coding`, the band, "failed" (a review that
    gave up) or "owed" (not reviewed yet). None is a blank.
    """

    bucket: str
    kind: str = "single"
    answer: Any = True
    bank: bool = False
    id: uuid.UUID = field(default_factory=uuid.uuid4)
    bank_item_id: uuid.UUID | None = None


def _payload(q: Q) -> dict[str, Any]:
    if q.kind == "case":
        return {
            "options": [
                {"id": letter, "text": f"{SHOWS[level]} Then review the week.", "level": level,
                 "shows": SHOWS[level]}
                for letter, level in zip("abcd", CASE_POINTS)
            ],
            "explanation": "Lenders act on what they are told, so telling them early comes first.",
        }
    if q.kind == "coding":
        return {
            "prompt_md": "Return the settlements that do not reconcile.",
            "languages": ["python"], "starter_code": {"python": ""},
        }
    options = [
        {"id": "a", "text": "Compare the ledger with the bank file"},
        {"id": "b", "text": "Rerun the export until it agrees"},
        {"id": "c", "text": "Match on reference and amount"},
        {"id": "d", "text": "Delete the unmatched rows"},
    ]
    if q.kind == "multi":
        return {"options": options, "correct_option_ids": ["a", "c"],
                "explanation": "Both checks find a break without changing the data."}
    return {"options": options, "correct_option_id": "a",
            "explanation": "The bank file is the independent record."}


_TYPE = {"single": "mcq_single", "multi": "mcq_multi", "case": "case_single", "coding": "coding"}
_SECTION = {"single": "conceptual", "multi": "conceptual", "case": "case_study", "coding": "coding"}


def _answer(q: Q) -> tuple[dict[str, Any], float | None, dict[str, Any] | None]:
    if q.kind == "case":
        letter = dict(zip(CASE_POINTS, "abcd"))[q.answer]
        return {"selected_option_id": letter}, CASE_POINTS[q.answer], None
    if q.kind == "multi":
        return {"selected_option_ids": ["a"]}, float(q.answer), None
    if q.kind == "coding":
        review = {
            "owed": None,
            "failed": {"band": None, "not_assessed": True},
        }.get(q.answer, {
            "band": q.answer,
            "reasoning": "The solution reads both files and reports the breaks.",
            "strengths": ["Clear structure"], "gaps": ["No check for an empty file"],
            "syntax_ok": True,
        })
        return {"language": "python", "code": "def breaks(a, b):\n    return a - b\n"}, None, review
    return {"selected_option_id": "a" if q.answer else "b"}, 1.0 if q.answer else 0.0, None


async def _store(
    factory, world: cw.World, *, title: str, situation: str, questions: list[dict[str, Any]],
    answers: list[dict[str, Any]] | None = None,
) -> None:
    """The one insertion of a paper: its case, its questions, any answers."""
    from app.models.assessment import AssessmentAnswer, CandidateQuestion
    from app.models.assessment_paper import AssessmentCase

    case_id = uuid.uuid4()
    async with factory() as s:
        async with s.begin():
            async with superadmin_scope(s):
                s.add(AssessmentCase(
                    id=case_id, tenant_id=world.tenant, job_candidate_link_id=world.link,
                    ordinal=1, title=title, situation=situation,
                ))
                await s.flush()
                part = 0
                for row in questions:
                    is_case = row["question_type"] == "case_single"
                    part += is_case
                    world.questions.append(row["id"])
                    s.add(CandidateQuestion(
                        tenant_id=world.tenant, job_id=world.job, job_candidate_link_id=world.link,
                        weight=5.0 if row["question_type"] == "coding" else 1.0,
                        case_id=case_id if is_case else None, case_part=part if is_case else None,
                        **row,
                    ))
                await s.flush()
                for row in answers or ():
                    s.add(AssessmentAnswer(
                        id=uuid.uuid4(), tenant_id=world.tenant,
                        conversation_id=world.conversation, **row,
                    ))


async def add_questions(factory, world: cw.World) -> None:
    from app.models.assessment_paper import QuestionBankItem

    world.bank_item = uuid.uuid4()
    async with factory() as s:
        async with s.begin():
            async with superadmin_scope(s):
                s.add(QuestionBankItem(
                    id=world.bank_item, tenant_id=world.tenant, source_job_id=world.job,
                    kind="question", section="conceptual", job_level="Junior",
                    role_family="Engineer", skill_key="skill", content_json={},
                    fingerprint=uuid.uuid4().hex,
                ))
    await _store(
        factory, world, title="The late release", situation="A release slipped by a week.",
        questions=[
            {
                "id": uuid.uuid4(), "ordinal": ordinal, "prompt": f"PROMPT-{ordinal}",
                "competency_id": world.skills["must_have"], "question_type": kind,
                "payload_json": payload, "section": section, "bank_item_id": world.bank_item,
            }
            for ordinal, (kind, section, payload) in enumerate(QUESTIONS)
        ],
    )


async def _add_answered(factory, world: cw.World, questions: Sequence[Q]) -> None:
    now = datetime.now(timezone.utc)
    answered = []
    for q in questions:
        if q.answer is None:
            continue
        answer, points, review = _answer(q)
        answered.append({
            "question_id": q.id, "question_type": _TYPE[q.kind], "answer_json": answer,
            "submitted_at": now, "auto_score": points, "ai_evaluation_json": review,
        })
    await _store(
        factory, world, title="Late settlement", situation=SITUATION,
        questions=[
            {
                "id": q.id, "ordinal": ordinal, "competency_id": world.skills[q.bucket],
                "prompt": f"What do you do first about the {cw.SKILLS[q.bucket][0]} break?",
                "question_type": _TYPE[q.kind], "payload_json": _payload(q),
                "section": _SECTION[q.kind], "bank_item_id": q.bank_item_id,
            }
            for ordinal, q in enumerate(questions, 1)
        ],
        answers=answered,
    )


async def seed(
    factory, *, candidate_id: uuid.UUID, questions: bool | Sequence[Q] = True,
    consented: bool = True, grade: str | None = None, **kwargs: Any,
) -> cw.World:
    submitted = not isinstance(questions, bool)
    if submitted:
        kwargs["started"] = True
    world = await cw.seed(
        factory, candidate_id=candidate_id, plan=(), consented=consented, **kwargs
    )
    columns: dict[str, Any] = {"mode": "paper"}
    if submitted:
        columns |= {
            "status": "completed", "completed_at": datetime.now(timezone.utc),
            "submit_reason": "candidate", "grade": grade or "non_managerial",
        }
    await cw.set_conversation(factory, world, **columns)
    if consented:
        await run(
            factory,
            "UPDATE assessment_consents SET report_download = 'consented', "
            "report_download_version = 2 WHERE conversation_id = :c",
            c=str(world.conversation),
        )
    if submitted:
        await _add_answered(factory, world, questions)
    elif questions:
        await add_questions(factory, world)
    return world


async def add_project(
    factory: Any, candidate_id: uuid.UUID, *, skill: str, status: str = "processed",
    files: dict[str, bytes] | None = None, **over: Any,
) -> None:
    """A project whose files bear on `skill`. With a status that is not ready
    it is one the readers could not finish."""
    from tests.test_project_skills import KAFKA_FILES, project_from

    cited = {"capabilities": [{"capability": skill, "evidence": ["E1"]}]}
    project = project_from(
        files or KAFKA_FILES, status=status, candidate_id=candidate_id,
        **{"ai_interpretation_json": cited} | over,
    )
    async with factory() as s:
        async with s.begin():
            async with superadmin_scope(s):
                s.add(project)


async def drop_projects(factory: Any, candidate_id: uuid.UUID) -> None:
    async with factory() as s:
        async with s.begin():
            async with superadmin_scope(s):
                await s.execute(
                    text("DELETE FROM candidate_projects WHERE candidate_id = :c"),
                    {"c": candidate_id},
                )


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

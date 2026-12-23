"""A submitted assessment paper on the real tables, for grading and report tests.

Built on `conversation_world`: the same tenant, job, candidate, locked
contract and proctoring session, with the conversation turned into a paper and
its questions replaced by the ones a test names. The rows are what the paper's
own finish writes: objective and case answers carry `auto_score`, a coding
answer carries the review in `ai_evaluation_json`, a blank has no row.
"""
from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import text

from app.core.db import superadmin_scope
from tests import conversation_world as cw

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


async def seed(
    factory: Any,
    *,
    candidate_id: uuid.UUID,
    questions: list[Q],
    proctored: bool = True,
    grade: str = "non_managerial",
) -> cw.World:
    world = await cw.seed(
        factory, candidate_id=candidate_id, started=True, proctored=proctored,
    )
    now = datetime.now(timezone.utc)
    import json

    async with factory() as s:
        async with s.begin():
            async with superadmin_scope(s):
                await s.execute(
                    text("DELETE FROM candidate_questions WHERE job_candidate_link_id = :l"),
                    {"l": world.link},
                )
                await s.execute(
                    text(
                        "UPDATE assessment_conversations SET mode = 'paper', status = 'completed', "
                        "completed_at = :n, submit_reason = 'candidate', grade = :g WHERE id = :c"
                    ),
                    {"n": now, "g": grade, "c": world.conversation},
                )
                case_id = uuid.uuid4()
                await s.execute(
                    text(
                        "INSERT INTO assessment_cases (id, tenant_id, job_candidate_link_id, "
                        "ordinal, title, situation) VALUES (:i, :t, :l, 1, 'Late settlement', :s)"
                    ),
                    {"i": case_id, "t": world.tenant, "l": world.link, "s": SITUATION},
                )
                part = 0
                for ordinal, q in enumerate(questions, 1):
                    is_case = q.kind == "case"
                    part += is_case
                    await s.execute(
                        text(
                            "INSERT INTO candidate_questions (id, tenant_id, job_id, "
                            "job_candidate_link_id, competency_id, ordinal, prompt, question_type, "
                            "payload_json, weight, section, case_id, case_part, bank_item_id) "
                            "VALUES (:i, :t, :j, :l, :k, :o, :p, :ty, CAST(:pl AS jsonb), :w, "
                            ":s, :ca, :cp, :b)"
                        ),
                        {
                            "i": q.id, "t": world.tenant, "j": world.job, "l": world.link,
                            "k": world.skills[q.bucket], "o": ordinal,
                            "p": f"What do you do first about the {cw.SKILLS[q.bucket][0]} break?",
                            "ty": _TYPE[q.kind], "pl": json.dumps(_payload(q)),
                            "w": 5.0 if q.kind == "coding" else 1.0, "s": _SECTION[q.kind],
                            "ca": case_id if is_case else None, "cp": part if is_case else None,
                            "b": q.bank_item_id,
                        },
                    )
                    if q.answer is None:
                        continue
                    answer, points, review = _answer(q)
                    await s.execute(
                        text(
                            "INSERT INTO assessment_answers (id, tenant_id, conversation_id, "
                            "question_id, question_type, answer_json, submitted_at, auto_score, "
                            "ai_evaluation_json) VALUES (:i, :t, :c, :q, :ty, CAST(:a AS jsonb), "
                            ":n, :s, CAST(:e AS jsonb))"
                        ),
                        {
                            "i": uuid.uuid4(), "t": world.tenant, "c": world.conversation,
                            "q": q.id, "ty": _TYPE[q.kind], "a": json.dumps(answer), "n": now,
                            "s": points, "e": json.dumps(review) if review else None,
                        },
                    )
    return world


async def add_project(
    factory: Any, candidate_id: uuid.UUID, *, skill: str, status: str = "processed", **over: Any
) -> None:
    """A project whose files bear on `skill`. With a status that is not ready
    it is one the readers could not finish."""
    from tests.test_project_skills import KAFKA_FILES, project_from

    project = project_from(
        KAFKA_FILES, status=status, candidate_id=candidate_id,
        ai_interpretation_json={"capabilities": [{"capability": skill, "evidence": ["E1"]}]},
        **over,
    )
    async with factory() as s:
        async with s.begin():
            async with superadmin_scope(s):
                s.add(project)


async def contract_evidence(session: Any, link_id: Any) -> list[dict[str, Any]]:
    """`project_evidence_for_skills` as the project lane agreed it, read from
    the real rows. `use_contract_evidence` steps aside once the real one is in."""
    from app.models.candidate import JobCandidateLink
    from app.services import assessment_contract
    from app.services.projects.context import ready_projects
    from app.services.projects.evidence import finding, place
    from app.services.projects.skills import supporting_units

    link = await session.get(JobCandidateLink, link_id)
    contract = await assessment_contract.load_contract(session, link.job_id)
    return [
        {
            "skill": skill.name, "project_id": str(project.id), "project": f"Project {number}",
            "statement": finding(unit), "path": place(unit),
            "contribution": project.contribution_json.get("statement"),
            "ownership_claim": project.contribution_json.get("ownership_claim"),
        }
        for skill in contract.skills
        for number, project in enumerate(await ready_projects(session, link.candidate_id), 1)
        for unit in supporting_units(project, skill.name)
    ]


def use_contract_evidence(monkeypatch: Any) -> None:
    from app.services.miti import live
    from app.services.projects import skills
    from app.services.vhint import generation

    if not hasattr(skills, "project_names"):
        for module in (live, generation):
            monkeypatch.setattr(module, "project_evidence_for_skills", contract_evidence)


async def drop_projects(factory: Any, candidate_id: uuid.UUID) -> None:
    async with factory() as s:
        async with s.begin():
            async with superadmin_scope(s):
                await s.execute(
                    text("DELETE FROM candidate_projects WHERE candidate_id = :c"),
                    {"c": candidate_id},
                )

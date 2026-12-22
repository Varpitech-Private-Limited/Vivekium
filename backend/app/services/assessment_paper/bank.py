"""The questions one company reuses for similar jobs at the same level (A18, A19).

A row is claimed for a paper, or added by one, never both. It holds a question
or a whole situation in the shape `verify` describes, and nothing drawn from a
candidate: `add` refuses a personal unit, and the writer of a bankable one was
never sent a resume (`writing.write_request`).

A claim and an add name the tenant, because the worker that calls them bypasses
RLS; an outcome names the one row the graded question was stamped with.
"""
from __future__ import annotations

import hashlib
import json
import uuid
from typing import Any, Iterable, Mapping, Sequence

from sqlalchemy import case, func, literal, or_, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.models.assessment_paper import QuestionBankItem
from app.services.assessment_paper import blueprint as bp
from app.services.assessment_paper import verify, writing
from app.services.assessment_paper.inputs import PaperInputs
from app.services.assessment_paper.verify import Unit

ACTIVE, RETIRED = "active", "retired"


def unit_skill_key(unit: Unit) -> str:
    """What the unit measures: one skill, or the set a situation covers."""
    keys = sorted(bp.skill_key(slot.skill.name) for slot in unit.slots)
    joined = " + ".join(keys)
    return joined if len(joined) <= 255 else hashlib.sha256(joined.encode()).hexdigest()


def fingerprint(content: Mapping[str, Any]) -> str:
    """The same words are the same item, whatever order the options are in."""
    said = [content["situation"]] + [
        "|".join([q["prompt"], (q["payload"].get("code") or {}).get("text", ""),
                  *sorted(o["text"] for o in q["payload"]["options"])])
        for q in content["questions"]
    ]
    return hashlib.sha256(json.dumps([" ".join(s.casefold().split()) for s in said]).encode()).hexdigest()


def _fits(unit: Unit, content: Mapping[str, Any]) -> bool:
    questions = content["questions"]
    return len(questions) == len(unit.slots) and all(
        question["question_type"] == slot.question_type
        and bool(question["payload"].get("code")) == slot.shows_code
        for slot, question in zip(unit.slots, questions)
    )


async def claim(
    session: AsyncSession,
    units: Sequence[Unit],
    inputs: PaperInputs,
    *,
    tenant_id: uuid.UUID,
    seen_items: Iterable[uuid.UUID],
    seen_texts: Sequence[str],
    project_names: Sequence[str],
) -> dict[str, tuple[uuid.UUID, dict[str, Any]]]:
    """{unit key: (bank item, content)}, each counted as used once.

    In the caller's transaction, which the caller commits with the record of
    what it claimed. The rows are locked in id order and read again under the
    lock, so two papers cannot both take the last use of an item.
    """
    limit = get_settings().question_bank_use_limit
    wanted = {unit.key: unit_skill_key(unit) for unit in units}
    if not wanted:
        return {}
    rows = (
        await session.execute(
            select(QuestionBankItem)
            .where(
                QuestionBankItem.tenant_id == tenant_id,
                QuestionBankItem.status == ACTIVE,
                QuestionBankItem.use_count < limit,
                QuestionBankItem.job_level == inputs.level,
                QuestionBankItem.role_family == inputs.role_family,
                QuestionBankItem.skill_key.in_(set(wanted.values())),
                QuestionBankItem.id.not_in(set(seen_items)),
            )
            .order_by(QuestionBankItem.use_count, func.random())
        )
    ).scalars().all()
    taken: dict[str, QuestionBankItem] = {}
    texts = list(seen_texts)
    for unit in units:
        for row in rows:
            if row in taken.values() or row.skill_key != wanted[unit.key] or not _fits(unit, row.content_json):
                continue
            mine = [verify.visible_text(q) for q in row.content_json["questions"]]
            if any(verify.same_question(one, other) for one in mine for other in texts):
                continue
            if verify.unit_defects(unit, row.content_json, project_names):
                continue
            taken[unit.key] = row
            texts += mine
            break
    if not taken:
        return {}
    free = set((
        await session.execute(
            select(QuestionBankItem.id)
            .where(
                QuestionBankItem.id.in_([row.id for row in taken.values()]),
                QuestionBankItem.status == ACTIVE,
                QuestionBankItem.use_count < limit,
            )
            .order_by(QuestionBankItem.id)
            .with_for_update()
        )
    ).scalars())
    await _count_use(session, free, limit)
    return {
        unit.key: (taken[unit.key].id, _placed(unit, taken[unit.key].content_json))
        for unit in units if unit.key in taken and taken[unit.key].id in free
    }


def _placed(unit: Unit, content: Mapping[str, Any]) -> dict[str, Any]:
    """A bank item as it stands on this paper: options lettered for its place."""
    return {
        "title": content["title"], "situation": content["situation"],
        "questions": [writing.arrange(q, slot.number) for slot, q in zip(unit.slots, content["questions"])],
    }


async def _count_use(session: AsyncSession, ids: set[uuid.UUID], limit: int) -> None:
    last = QuestionBankItem.use_count + 1 >= limit
    await session.execute(
        update(QuestionBankItem)
        .where(QuestionBankItem.id.in_(ids))
        .values(
            use_count=QuestionBankItem.use_count + 1,
            status=case((last, RETIRED), else_=QuestionBankItem.status),
            retired_reason=case((last, "use_limit"), else_=QuestionBankItem.retired_reason),
            retired_at=case((last, func.now()), else_=QuestionBankItem.retired_at),
        )
        .execution_options(synchronize_session=False)
    )


async def add(
    session: AsyncSession,
    units: Mapping[str, tuple[Unit, Mapping[str, Any]]],
    inputs: PaperInputs,
    *,
    tenant_id: uuid.UUID,
    prompt_versions: Mapping[str, str],
    model_id: str,
) -> dict[str, uuid.UUID]:
    """{unit key: its new bank item}. The paper that wrote it is its first use.

    Two first candidates can write the same words at the same moment; the
    second then counts a use of the first one's row.
    """
    added: dict[str, uuid.UUID] = {}
    ordered = sorted(units.items(), key=lambda item: fingerprint(item[1][1]))
    for key, (unit, content) in ordered:
        if unit.personal or unit.section == bp.SECTION_CODING:
            raise ValueError("only a question written without the candidate enters the bank")
        statement = insert(QuestionBankItem).values(
            tenant_id=tenant_id, source_job_id=inputs.contract.job_id,
            kind="case" if unit.section == bp.SECTION_CASE else "question",
            section=unit.section, job_level=inputs.level, role_family=inputs.role_family,
            skill_key=unit_skill_key(unit), content_json=dict(content), parts=len(unit.slots),
            fingerprint=fingerprint(content), use_count=1,
            prompt_version=prompt_versions[unit.section], model_id=model_id,
        )
        added[key] = (
            await session.execute(
                statement.on_conflict_do_update(
                    constraint="uq_question_bank_fingerprint",
                    set_={"use_count": QuestionBankItem.use_count + 1},
                ).returning(QuestionBankItem.id)
            )
        ).scalar_one()
    return added


async def record_outcome(
    session: AsyncSession, *, bank_item_id: uuid.UUID | None, points: float
) -> None:
    """Tell the bank how one answer went, in the grader's own transaction.

    Call it once for each question ANSWERED on a paper, when the paper is first
    graded, with the 0 to 1 points it earned. A blank says nothing about the
    question and is not reported. A personal question has no bank item and is
    ignored. One UPDATE, so concurrent graders add up instead of overwriting.

    An item nearly everybody gets right, or nearly everybody gets wrong, tells
    two people apart no longer and is retired once enough answers say so.
    """
    if bank_item_id is None:
        return
    if not 0.0 <= points <= 1.0:
        raise ValueError("points are between 0 and 1")
    settings = get_settings()
    answered = QuestionBankItem.answered_count + 1
    average = (QuestionBankItem.score_total + points) / answered
    enough = answered >= settings.question_bank_min_answers * QuestionBankItem.parts
    judged = (QuestionBankItem.status == ACTIVE) & enough
    easy = judged & (average >= settings.question_bank_too_easy)
    hard = judged & (average <= settings.question_bank_too_hard)
    await session.execute(
        update(QuestionBankItem)
        .where(QuestionBankItem.id == bank_item_id)
        .values(
            answered_count=answered,
            score_total=QuestionBankItem.score_total + points,
            status=case((or_(easy, hard), literal(RETIRED)), else_=QuestionBankItem.status),
            retired_reason=case(
                (easy, "too_easy"), (hard, "too_hard"), else_=QuestionBankItem.retired_reason
            ),
            retired_at=case((or_(easy, hard), func.now()), else_=QuestionBankItem.retired_at),
        )
        .execution_options(synchronize_session=False)
    )

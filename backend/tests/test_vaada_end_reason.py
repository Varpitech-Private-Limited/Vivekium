"""WHY an interview ended, recorded where somebody can read it later.

A new interview writes one of two words: `prompts_exhausted` when every main
question was answered, `generation_failed` when no question could be written
(W-106). One ended by the clock or by proctoring says so in `submit_reason`
and records no end reason. The older words stay in the vocabulary because
rows written before carry them.

Three properties:

  1. the engine writes only those two words;
  2. the vocabulary is one vocabulary: the model's CHECK and the migrations
     restate the same words, because a model and a migration are not
     importable from each other here;
  3. the reason NEVER reaches a client.
"""
from __future__ import annotations

import ast
import asyncio
import pathlib

import pytest

from app.models.assessment import END_REASON_VALUES
from app.services.assessment_conversation import turns

BACKEND = pathlib.Path(__file__).resolve().parents[1]


def _declared(migration: str, name: str) -> tuple[str, ...]:
    """A migration's list, read WITHOUT importing it: a migration is a dated
    record, and importing one runs its body against whatever alembic state
    exists."""
    tree = ast.parse((BACKEND / "alembic" / "versions" / migration).read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        target = None
        if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            target = node.target.id
        elif isinstance(node, ast.Assign) and len(node.targets) == 1:
            first = node.targets[0]
            target = first.id if isinstance(first, ast.Name) else None
        if target == name and node.value is not None:
            return tuple(ast.literal_eval(node.value))
    raise AssertionError(f"{migration} no longer declares {name}")


def test_the_vocabulary_is_one_vocabulary() -> None:
    before = _declared("0169_ai_interview.py", "END_REASONS")
    assert before == _declared("0116_assessment_end_reason.py", "END_REASONS")
    assert END_REASON_VALUES == (*before, turns.END_GENERATION_FAILED)


def test_the_engine_writes_only_its_two_words() -> None:
    tree = ast.parse(pathlib.Path(turns.__file__).read_text(encoding="utf-8"))
    written = {
        ast.unparse(node.value)
        for node in ast.walk(tree)
        if isinstance(node, ast.Assign)
        and any(isinstance(t, ast.Attribute) and t.attr == "end_reason" for t in node.targets)
    }
    assert written == {
        "END_PROMPTS_EXHAUSTED if reason == REASON_CANDIDATE else None",
        "END_GENERATION_FAILED",
    }, written
    assert {turns.END_PROMPTS_EXHAUSTED, turns.END_GENERATION_FAILED} <= set(END_REASON_VALUES)


def test_the_database_refuses_a_reason_outside_the_vocabulary() -> None:
    """The CHECK, against the real constraint rather than the model's copy."""
    import sqlalchemy as sa
    from sqlalchemy.ext.asyncio import create_async_engine
    from sqlalchemy.pool import NullPool

    from app.core.config import get_settings

    async def _probe() -> str:
        engine = create_async_engine(get_settings().database_url, poolclass=NullPool)
        try:
            async with engine.connect() as conn:
                row = (
                    await conn.execute(
                        sa.text(
                            "SELECT pg_get_constraintdef(oid) FROM pg_constraint "
                            "WHERE conname = 'ck_assessment_conversations_end_reason'"
                        )
                    )
                ).first()
                return "" if row is None else str(row[0])
        finally:
            await engine.dispose()

    loop = asyncio.new_event_loop()
    try:
        definition = loop.run_until_complete(_probe())
    except OSError:
        pytest.skip("no migrated database reachable")
    finally:
        loop.close()
    assert definition, "the end_reason CHECK is absent from the database"
    for reason in END_REASON_VALUES:
        assert f"'{reason}'" in definition, reason


def test_no_response_schema_carries_the_end_reason() -> None:
    """Every client-visible field is a field on a model under `app/schemas`. A
    candidate reading why their interview ended beside it reads a verdict."""
    offenders = [
        str(path.relative_to(BACKEND))
        for path in sorted((BACKEND / "app" / "schemas").rglob("*.py"))
        if "end_reason" in path.read_text(encoding="utf-8")
    ]
    assert not offenders, offenders

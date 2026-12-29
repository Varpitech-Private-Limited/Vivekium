"""`backfill_resume_expected_pay`: an already-parsed resume gets the expected
pay it states, read by code, and nothing else changes.

Real tables; every outcome read from a SECOND connection after the script's own
commit. Each run names its profiles (`only`), because the eligibility query is
platform wide and another suite's rows must neither pass nor fail a test here.
"""
from __future__ import annotations

import json
import uuid

import pytest
from sqlalchemy import text

from app.core.db import superadmin_scope
from app.scripts import backfill_resume_expected_pay as backfill
from app.services import recruiter_columns
from tests import skills_fixtures as fx

KEY = recruiter_columns.RESUME_EXPECTED_PAY_KEY


async def _execute(sql: str, params: dict) -> None:
    async with fx.sessions()() as session:
        async with session.begin():
            async with superadmin_scope(session):
                await session.execute(text(sql), params)


async def _parsed(profile: uuid.UUID) -> dict:
    async with fx.sessions()() as session:
        async with superadmin_scope(session):
            return (
                await session.execute(
                    text("SELECT parsed_fields_json FROM profiles WHERE id = :p"), {"p": profile}
                )
            ).scalar_one()


@pytest.fixture
async def profiles():
    w = await fx.seed()
    candidate = uuid.uuid4()
    await _execute(
        "INSERT INTO candidates (id, tenant_id, email, full_name) VALUES (:c, :t, :e, 'Asha Rao')",
        {"c": candidate, "t": w.tenant, "e": f"{candidate.hex[:10]}@example.test"},
    )
    made: dict[str, uuid.UUID] = {}
    for name, resume, parsed in (
        ("states", "Kafka\nCurrent CTC: 60 LPA\nExpected pay: Rs 1.15 crore", {"skills": ["Kafka"]}),
        ("current_only", "Kafka\nCurrent CTC: 60 LPA", {"skills": ["Kafka"]}),
        ("unparsed", "Expected CTC: 25 LPA", None),
    ):
        made[name] = uuid.uuid4()
        await _execute(
            "INSERT INTO profiles (id, candidate_id, resume_text, parsed_fields_json) "
            "VALUES (:p, :c, :r, CAST(:f AS jsonb))",
            {"p": made[name], "c": candidate, "r": resume,
             "f": json.dumps(parsed) if parsed is not None else None},
        )
    yield made
    await fx.drop(w)


async def test_a_dry_run_counts_and_writes_nothing(profiles) -> None:
    status, lines = await backfill.run(apply=False, only=list(profiles.values()), factory=fx.sessions())
    assert status == 0
    assert lines == ["2 parsed resume(s) read; an expected pay would be stored for 1"]
    assert KEY not in await _parsed(profiles["states"])


async def test_apply_stores_the_stated_pay_and_only_that(profiles) -> None:
    await backfill.run(apply=True, only=list(profiles.values()), factory=fx.sessions())
    assert await _parsed(profiles["states"]) == {"skills": ["Kafka"], KEY: "Rs 1.15 crore"}
    assert await _parsed(profiles["current_only"]) == {"skills": ["Kafka"]}
    assert await _parsed(profiles["unparsed"]) is None  # the parse will write it
    # Idempotent: a second run finds the stored one already written.
    _, lines = await backfill.run(apply=True, only=list(profiles.values()), factory=fx.sessions())
    assert lines == ["1 parsed resume(s) read; an expected pay stored for 0"]


def test_the_worker_task_applies_the_one_loop_and_logs_counts_only(monkeypatch, caplog) -> None:
    """Production has no shell: the operator sends this task once. It runs the
    script's own loop with apply on, and its log line carries counts, no pay."""
    import logging

    from app.workers import registry, tasks_backfill

    seen: dict = {}

    async def _loop(**kwargs):
        seen.update(kwargs)
        return 3, 1

    monkeypatch.setattr(backfill, "backfill", _loop)
    with caplog.at_level(logging.INFO, logger=tasks_backfill.__name__):
        assert tasks_backfill.backfill_resume_expected_pay() == {"read": 3, "stored": 1}
    assert seen["apply"] is True and seen["factory"] is not None
    assert [r.getMessage() for r in caplog.records] == ["backfill_resume_expected_pay read=3 stored=1"]
    spec = next(s for s in registry.all_specs() if s.name == "pickready.backfill_resume_expected_pay")
    assert (spec.max_attempts, spec.rls) == (1, registry.RLS_BYPASS)

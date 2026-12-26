"""Calibration tables (Humalligence F3) on fixtures, and the SQL on Postgres."""
from __future__ import annotations

from sqlalchemy import text

from app.core.db import superadmin_scope
from app.scripts import calibration_tables as ct
from tests import skills_fixtures as fx


def _rows():
    rows = []
    for n in range(25):  # tenant A, software: 25 Matching, 10 hired
        rows.append({"tenant_id": "A", "job_family": "software", "grade_word": "Matching",
                     "join_word": "High", "stay_word": "Medium", "outcome": "hired" if n < 10 else "rejected"})
    for _ in range(3):  # tenant B, finance: too few to say anything
        rows.append({"tenant_id": "B", "job_family": "finance", "grade_word": "Matching",
                     "join_word": None, "stay_word": "Low", "outcome": "hired"})
    rows.append({"tenant_id": "B", "job_family": "finance", "grade_word": "Matching",
                 "join_word": "High", "stay_word": "Low", "outcome": None})  # no outcome yet: excluded
    return rows


def test_pooled_family_and_tenant_tables_with_a_minimum_count() -> None:
    t = ct.tables(_rows(), min_count=20)
    pooled = t["grade_word"]["platform"]["all"]["Matching"]
    assert pooled["n"] == 28 and pooled["outcomes"]["hired"] == 13 and pooled["hired_share"] == round(13 / 28, 4)
    assert t["grade_word"]["job_family"]["software"]["Matching"]["hired_share"] == 0.4
    assert t["grade_word"]["job_family"]["finance"]["Matching"] == {"n": 3, "status": ct.NOT_ENOUGH}
    assert t["grade_word"]["tenant"]["B"]["Matching"]["status"] == ct.NOT_ENOUGH
    # A missing join word is not counted under any word.
    assert t["join_word"]["platform"]["all"]["High"]["n"] == 25
    assert t["stay_word"]["tenant"]["B"]["Low"] == {"n": 3, "status": ct.NOT_ENOUGH}


def test_no_outcomes_is_empty_tables() -> None:
    assert ct.tables([])["grade_word"]["platform"] == {}


async def test_the_sql_runs_on_postgres() -> None:
    async with fx.sessions()() as session:
        async with session.begin():
            await session.execute(text("SET TRANSACTION READ ONLY"))
            async with superadmin_scope(session):
                rows = await ct.load(session)
    assert isinstance(rows, list)

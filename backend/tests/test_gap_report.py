"""Gap reports (Humalligence T4) on fixtures, and the SQL on Postgres."""
from __future__ import annotations

from sqlalchemy import text

from app.core.db import superadmin_scope
from app.scripts import gap_report as gr
from tests import skills_fixtures as fx


def test_answer_gaps_split_by_modality_length_and_confidence() -> None:
    rows = [
        {"grade_word": "Matching", "input": "typed", "words": 30, "confidence": None},
        {"grade_word": None, "input": "voice", "words": 10, "confidence": 0.6},
        {"grade_word": "Matching", "input": "voice", "words": 150, "confidence": 0.95},
        {"grade_word": None, "input": "voice", "words": 80, "confidence": None},
    ]
    gaps = gr.answer_gaps(rows)
    assert gaps["modality"]["spoken"] == {"n": 3, "words": {"Matching": 1, "Not assessed": 2}, "not_assessed_rate": 0.6667}
    assert gaps["modality"]["typed"]["not_assessed_rate"] == 0.0
    assert set(gaps["length_band"]) == {"short", "medium", "long"}
    assert gaps["recogniser_confidence"][gr.NOT_RECORDED]["n"] == 2
    assert gaps["recogniser_confidence"]["low"]["not_assessed_rate"] == 1.0


def test_resume_gaps_split_full_and_truncated() -> None:
    rows = [{"status": "scored", "truncated": False}, {"status": "not_assessed", "truncated": True},
            {"status": "scored", "truncated": True}]
    assert gr.resume_gaps(rows) == {"full": {"n": 1, "not_assessed_rate": 0.0},
                                    "truncated": {"n": 2, "not_assessed_rate": 0.5}}


async def test_the_sql_runs_on_postgres() -> None:
    async with fx.sessions()() as session:
        async with session.begin():
            await session.execute(text("SET TRANSACTION READ ONLY"))
            async with superadmin_scope(session):
                answers, resumes = await gr.load(session)
    assert isinstance(answers, list) and isinstance(resumes, list)

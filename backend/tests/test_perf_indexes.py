"""Migration 0170_perf_indexes: each index exists and the planner uses it.

`enable_seqscan` is off so an empty test table still shows which index the
query can use; a query that cannot use the index would still seq-scan.
"""
from __future__ import annotations

import importlib.util
import pathlib

from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from app.core.config import get_settings


MIGRATION_PATH = pathlib.Path(__file__).resolve().parents[1] / "alembic" / "versions" / "0170_perf_indexes.py"

ID = "'00000000-0000-0000-0000-000000000001'"
QUERIES = {
    "ix_assessment_consents_link": (
        f"SELECT id FROM assessment_consents WHERE job_candidate_link_id = {ID} "
        "ORDER BY consented_at DESC LIMIT 1"
    ),
    "ix_vhint_analyses_job_only": (
        f"SELECT id FROM vhint_analyses WHERE job_id = {ID} ORDER BY settings_version DESC"
    ),
    "ix_vhint_decisions_job": f"SELECT id FROM vhint_decisions WHERE job_id = {ID} ORDER BY created_at",
    "ix_assessment_conversations_unclosed": (
        "SELECT id FROM assessment_conversations WHERE started_at IS NOT NULL "
        "AND submit_reason IS NULL AND deadline_at < now()"
    ),
    "ix_functional_reports_synthesized": (
        "SELECT id FROM functional_skills_reports WHERE synthesized_at < now() - interval '1 hour'"
    ),
    "ix_jobs_tenant_created": (
        f"SELECT id FROM jobs WHERE tenant_id = {ID} ORDER BY created_at DESC, id LIMIT 20"
    ),
}


def _migration():
    spec = importlib.util.spec_from_file_location("migration_0170", MIGRATION_PATH)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def test_every_index_has_a_query_and_the_downgrade_names_them_all() -> None:
    names = {name for name, _ in _migration().INDEXES}
    assert names == set(QUERIES)
    source = MIGRATION_PATH.read_text(encoding="utf-8")
    assert "DROP INDEX CONCURRENTLY IF EXISTS" in source.split("def downgrade(")[1]
    assert "drop_index" not in source.split("def downgrade(")[0]


async def test_the_planner_uses_each_index() -> None:
    engine = create_async_engine(get_settings().database_url)
    try:
        async with engine.connect() as conn:
            await conn.execute(text("SET enable_seqscan = off"))
            # An empty table makes a sort free; refuse it so an ordered query must
            # take the index that already holds its order.
            await conn.execute(text("SET enable_sort = off"))
            for name, sql in QUERIES.items():
                exists = await conn.scalar(
                    text("SELECT count(*) FROM pg_indexes WHERE indexname = :n"), {"n": name}
                )
                assert exists == 1, name
                plan = "\n".join((await conn.execute(text(f"EXPLAIN {sql}"))).scalars())
                assert name in plan, f"{name} not used:\n{plan}"
    finally:
        await engine.dispose()

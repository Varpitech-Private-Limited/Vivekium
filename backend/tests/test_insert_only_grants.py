"""SVC-13 / X-08: rotating the app DB credential never re-opens an insert-only table.

`provision_app_db_role` re-runs a blanket `GRANT ... ON ALL TABLES` on every
rotation. This runs its exact statements against the migrated test database,
inside a transaction that is rolled back, and asserts the app role's UPDATE and
DELETE privileges are the same afterwards as the migrations left them.
"""
from __future__ import annotations

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from app.core.config import get_settings
from app.scripts import provision_app_db_role as provision

ROLE = "pickready_app"

_DENIED = (
    "SELECT c.relname FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace "
    "WHERE n.nspname = 'public' AND c.relkind IN ('r', 'p') "
    "AND has_table_privilege(:role, c.oid, 'INSERT') "
    "AND NOT has_table_privilege(:role, c.oid, :privilege)"
)


async def _denied(conn, privilege: str) -> set[str]:
    rows = await conn.execute(text(_DENIED), {"role": ROLE, "privilege": privilege})
    return set(rows.scalars().all())


@pytest.mark.asyncio
async def test_rotation_grants_leave_insert_only_tables_without_update() -> None:
    engine = create_async_engine(get_settings().database_url, pool_size=1, max_overflow=0)
    try:
        try:
            conn = await engine.connect()
        except Exception:  # noqa: BLE001 -- "no database here"
            pytest.skip("no database reachable")
        trans = await conn.begin()
        try:
            before = {p: await _denied(conn, p) for p in ("UPDATE", "DELETE")}
            # The script's list names only tables the migrations really revoked.
            for table, privileges in provision.INSERT_ONLY_REVOKES:
                for privilege in privileges.split(", "):
                    assert table in before[privilege], (table, privilege)
            for statement in provision._CANONICAL_GRANTS:
                await conn.execute(text(statement.format(role=f'"{ROLE}"')))
            after = {p: await _denied(conn, p) for p in ("UPDATE", "DELETE")}
            assert after == before
            assert "candidate_consent_events" in after["UPDATE"]
        finally:
            await trans.rollback()
            await conn.close()
    finally:
        await engine.dispose()

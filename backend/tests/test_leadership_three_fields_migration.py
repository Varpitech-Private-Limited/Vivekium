"""Migration 0154: up and down, inside one transaction that is rolled back.

DDL is transactional in Postgres, so the shared database is left as it was
(the `test_skills_contract_migration.py` precedent).
"""
from __future__ import annotations

import importlib.util
import pathlib
import uuid

import pytest
from alembic.operations import Operations
from alembic.runtime.migration import MigrationContext
from sqlalchemy import inspect as sa_inspect
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.pool import NullPool

from app.core.config import get_settings

PATH = (
    pathlib.Path(__file__).resolve().parents[1]
    / "alembic" / "versions" / "0154_leadership_three_fields.py"
)
_spec = importlib.util.spec_from_file_location("m0154", PATH)
migration = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(migration)

INSERT_PROFILE = text(
    "INSERT INTO leadership_profiles (id, tenant_id, author_user_id, author_role, version, "
    "company_requirements, compiled_json) VALUES (:i, :t, :u, 'ceo', 1, 'x', '{}'::jsonb)"
)


async def _in_rolled_back_transaction(work) -> None:
    engine = create_async_engine(get_settings().database_url, poolclass=NullPool)
    try:
        async with engine.connect() as connection:
            transaction = await connection.begin()
            try:
                await connection.execute(text("SELECT set_config('app.bypass_rls', 'on', true)"))
                await connection.run_sync(work)
            finally:
                await transaction.rollback()
    finally:
        await engine.dispose()


def _company(connection) -> tuple[uuid.UUID, list[uuid.UUID]]:
    tenant, founders = uuid.uuid4(), [uuid.uuid4(), uuid.uuid4()]
    connection.execute(
        text("INSERT INTO tenants (id, name, domain, spf_dkim_status) VALUES (:t, 'M', :d, 'pending')"),
        {"t": tenant, "d": f"{tenant}.m0154.test"},
    )
    for founder in founders:
        connection.execute(
            text("INSERT INTO users (id, tenant_id, email, role, status) "
                 "VALUES (:u, :t, :e, 'ceo', 'active')"),
            {"u": founder, "t": tenant, "e": f"{founder.hex}@m0154.test"},
        )
    return tenant, founders


def _columns(connection, table: str) -> set[str]:
    return {column["name"] for column in sa_inspect(connection).get_columns(table)}


def _allowed(connection) -> list[str]:
    return list(
        connection.execute(
            text("SELECT role FROM role_permissions WHERE tenant_id IS NULL AND allowed "
                 "AND capability = 'manage_departments'")
        ).scalars()
    )


def _leader_feedback(connection) -> set[bool]:
    return set(
        connection.execute(
            text("SELECT allowed FROM role_permissions WHERE tenant_id IS NULL "
                 "AND capability = 'give_ai_feedback' AND role IN ('ceo', 'md', 'functional_head')")
        ).scalars()
    )


def _retired_grants(connection) -> int:
    return connection.execute(
        text("SELECT count(*) FROM role_permissions WHERE capability = ANY(:c)"),
        {"c": list(migration.RETIRED_CAPABILITIES)},
    ).scalar_one()


async def test_the_migration_round_trips() -> None:
    def _work(connection) -> None:
        tenant, founders = _company(connection)
        with Operations.context(MigrationContext.configure(connection)):
            migration.downgrade()
            assert "goals" not in _columns(connection, "leadership_profiles")
            assert "role_title" not in _columns(connection, "users")
            assert _allowed(connection) == []
            assert _leader_feedback(connection) == {True}
            # A grant the release before seeded, on this company too.
            for owner in (None, tenant):
                connection.execute(
                    text("INSERT INTO role_permissions (id, tenant_id, role, capability, allowed) "
                         "VALUES (gen_random_uuid(), :t, 'client', 'confirm_role_brief', true)"),
                    {"t": owner},
                )
            migration.upgrade()
        assert "goals" in _columns(connection, "leadership_profiles")
        assert "role_title" in _columns(connection, "users")
        assert _allowed(connection) == ["client"]
        assert _retired_grants(connection) == 0
        assert _leader_feedback(connection) == {False}
        # The retired tables keep a customer's words.
        for table in ("job_leader_invites", "job_leader_inputs", "job_role_briefs",
                      "leadership_department_expectations"):
            assert sa_inspect(connection).has_table(table), table
        # Two people in one role each have a stream; one person has one version 1.
        for founder in founders:
            connection.execute(INSERT_PROFILE, {"i": uuid.uuid4(), "t": tenant, "u": founder})
        with pytest.raises(IntegrityError, match=migration.COMPANY_STREAM):
            with connection.begin_nested():
                connection.execute(
                    INSERT_PROFILE, {"i": uuid.uuid4(), "t": tenant, "u": founders[0]}
                )

    await _in_rolled_back_transaction(_work)


async def test_the_downgrade_refuses_to_drop_what_people_wrote() -> None:
    def _work(connection) -> None:
        tenant, _founders = _company(connection)
        connection.execute(
            text("UPDATE users SET role_title = 'Founder' WHERE tenant_id = :t"), {"t": tenant}
        )
        with Operations.context(MigrationContext.configure(connection)):
            with pytest.raises(DBAPIError, match="refusing to downgrade"):
                migration.downgrade()

    await _in_rolled_back_transaction(_work)

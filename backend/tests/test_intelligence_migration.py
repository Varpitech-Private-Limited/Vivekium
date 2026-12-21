"""Migration 0164 on a database that already has jobs and hires.

Down, seed as the previous release would have left it, up, read. All inside one
transaction that is rolled back (the 0154 precedent).
"""
from __future__ import annotations

import importlib.util
import pathlib
import uuid
from datetime import date, datetime, timedelta, timezone

import pytest
from alembic.operations import Operations
from alembic.runtime.migration import MigrationContext
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.pool import NullPool

from app.core.config import get_settings

PATH = pathlib.Path(__file__).resolve().parents[1] / "alembic" / "versions" / "0164_intelligence_layer.py"
_spec = importlib.util.spec_from_file_location("m0164", PATH)
migration = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(migration)

PUBLISHED = datetime(2026, 5, 1, 6, 0, tzinfo=timezone.utc)
ALL_STATED = "hr_configuration_items, recruitment_expenses, requisition_baselines, requisition_changes, post_joining_outcomes"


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


class _Old:
    """Rows as the release before this one writes them."""

    def __init__(self, connection) -> None:
        self.c, self.tenant, self.recruiter = connection, uuid.uuid4(), uuid.uuid4()
        self.run("INSERT INTO tenants (id, name, domain, spf_dkim_status) VALUES (:t, 'M', :d, 'pending')",
                 d=f"{self.tenant}.m0164.test")
        self.run("INSERT INTO users (id, tenant_id, email, role, status) VALUES (:u, :t, :e, 'recruiter', 'active')",
                 u=self.recruiter, e=f"{self.recruiter}@m0164.test")

    def run(self, statement: str, **params):
        if ":t" in statement:
            params["t"] = self.tenant
        return self.c.execute(text(statement), params)

    def job(self, published: datetime | None = PUBLISHED, **extra) -> uuid.UUID:
        job = uuid.uuid4()
        columns = {"ratified_at": published, "closed_at": None, "archived_at": None} | extra
        self.run(
            "INSERT INTO jobs (id, tenant_id, title, jd_json, status, ratified_at, closed_at, archived_at) "
            "VALUES (:i, :t, 'Engineer', '{}', 'ratified', :ratified_at, :closed_at, :archived_at)", i=job, **columns)
        return job

    def link(self, job, status: str, history: list[tuple[str, datetime]]) -> uuid.UUID:
        link, candidate = uuid.uuid4(), uuid.uuid4()
        self.run("INSERT INTO candidates (id, tenant_id, email) VALUES (:c, :t, :e)",
                 c=candidate, e=f"{candidate}@m0164.test")
        self.run("INSERT INTO job_candidate_links (id, tenant_id, job_id, candidate_id, source, status, created_at, "
                 "status_updated_at) VALUES (:l, :t, :j, :c, 'fresh', :s, :a, :a)",
                 l=link, j=job, c=candidate, s=status, a=PUBLISHED + timedelta(days=1))
        for stage, moment in history:
            self.run("INSERT INTO pipeline_status (id, tenant_id, job_candidate_link_id, status, at) "
                     "VALUES (gen_random_uuid(), :t, :l, :s, :a)", l=link, s=stage, a=moment)
        return link

    def rows(self, statement: str, **params) -> list[tuple]:
        return [tuple(row) for row in self.run(statement, **params)]


async def test_the_backfill_states_only_what_was_recorded() -> None:
    def _work(connection) -> None:
        connection.execute(text(f"TRUNCATE {ALL_STATED}"))
        with Operations.context(MigrationContext.configure(connection)):
            migration.downgrade()
            old = _Old(connection)
            hired, waiting, closed, draft = (
                old.job(), old.job(), old.job(closed_at=PUBLISHED + timedelta(days=9)), old.job(published=None))
            offered = PUBLISHED + timedelta(days=10)
            # 20:00 UTC on 20 May is already 21 May in India.
            joined = datetime(2026, 5, 20, 20, 0, tzinfo=timezone.utc)
            first = old.link(hired, "joined", [("offered", offered), ("joined", joined)])
            second = old.link(hired, "joined", [("offer_extended", offered), ("joined", joined + timedelta(days=5))])
            pending = old.link(waiting, "applied", [])
            old.run("INSERT INTO job_assignments (tenant_id, job_id, user_id, assignment_role) "
                    "VALUES (:t, :j, :u, 'recruiter')", j=waiting, u=old.recruiter)
            migration.upgrade()

        requisitions = {row[0]: row[1:] for row in old.rows(
            "SELECT job_id, approved_at, approval_source, legacy, positions, priority, business_unit, approval_required, "
            "submitted_total FROM job_requisitions WHERE tenant_id = :t")}
        assert set(requisitions) == {hired, waiting, closed}  # a draft has nothing approved
        assert draft not in requisitions
        for values in requisitions.values():
            assert values == (PUBLISHED, "publication", True, None, None, None, None, None)
        slots = old.rows("SELECT job_id, number, status, job_candidate_link_id, joined_on, reason "
                         "FROM position_slots WHERE tenant_id = :t ORDER BY number")
        assert sorted(slots, key=str) == sorted([
            (hired, 1, "filled", first, date(2026, 5, 21), None),
            (hired, 2, "filled", second, date(2026, 5, 26), None),
            (waiting, 1, "open", None, None, None),
            (closed, 1, "closed", None, None, "The job was closed"),
        ], key=str)
        offers = old.rows("SELECT job_candidate_link_id, sent_at, accepted_on, joined_on FROM application_offers "
                          "WHERE tenant_id = :t ORDER BY joined_on")
        # No acceptance was ever recorded, so none is claimed.
        assert offers == [(first, offered, None, date(2026, 5, 21)), (second, offered, None, date(2026, 5, 26))]
        assert old.rows("SELECT job_candidate_link_id, action_type, owner_user_id, due_at FROM workflow_actions "
                        "WHERE tenant_id = :t") == [(pending, "profile_review", old.recruiter, None)]
        assert old.rows("SELECT count(*) FROM requisition_baselines WHERE tenant_id = :t") == [(0,)]
        granted = {row[0] for row in old.rows(
            "SELECT role FROM role_permissions WHERE tenant_id IS NULL AND allowed "
            "AND capability = 'manage_intelligence_configuration'")}
        assert granted == {"client", "recruitment_manager", "hr_manager"}

        # The first edit after the upgrade is compared with the job as it stood.
        facts = old.rows("SELECT recorded_facts ->> 'title' FROM job_requisitions WHERE job_id = :j", j=hired)
        assert facts == [("Engineer",)]

    await _in_rolled_back_transaction(_work)


async def test_the_backfilled_facts_match_what_the_code_reads() -> None:
    """Two spellings of one snapshot: a difference would record a change nobody made."""
    from app.services import intelligence_requisitions as r

    def _work(connection) -> None:
        old = _Old(connection)
        job = old.job()
        old.run("UPDATE jobs SET department = 'Sales', experience_min_years = 2, experience_max_years = 4, "
                "jd_markdown = 'text' WHERE id = :j", j=job)
        old.run("INSERT INTO job_vhint_settings (id, tenant_id, job_id, job_grade, grade_names_legacy, pay_min_inr, "
                "pay_max_inr, work_location) VALUES (gen_random_uuid(), :t, :j, 'Senior', true, 1, 2, 'Pune')", j=job)
        for name in ("SQL", "python"):
            old.run("INSERT INTO job_competencies (id, tenant_id, job_id, category, name, ordinal, is_active, "
                    "required_level) VALUES (gen_random_uuid(), :t, :j, 'must_have', :n, 1, true, 80)", j=job, n=name)
        legacy = " ".join(f"WHEN '{a}' THEN '{b}'" for a, b in migration.LEGACY_LEVELS)
        backfilled = old.rows(
            f"SELECT {migration._FACTS.format(legacy_levels=legacy)} FROM jobs j "
            "LEFT JOIN job_vhint_settings v ON v.job_id = j.id WHERE j.id = :j", j=job)[0][0]
        live = old.rows(f"SELECT {r._FACTS_SQL} {r.JOB_FROM} WHERE j.id = :j", j=job)[0][0]
        assert backfilled == live
        assert (live["level"], live["must_have_skills"]) == ("Managerial", "python, SQL")

    await _in_rolled_back_transaction(_work)


async def test_the_downgrade_refuses_to_drop_what_hr_wrote() -> None:
    def _work(connection) -> None:
        old = _Old(connection)
        old.run("INSERT INTO hr_configuration_items (tenant_id, kind, values_json, effective_from) "
                "VALUES (:t, 'time_target', '{\"days\": 5}', '2026-01-01')")
        with Operations.context(MigrationContext.configure(connection)):
            with pytest.raises(DBAPIError, match="will not delete them"):
                migration.downgrade()

    await _in_rolled_back_transaction(_work)

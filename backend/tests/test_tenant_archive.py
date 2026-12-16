"""Deleting a company archives it (W-43; SEC-D11, X-01).

Real Postgres: the archive runs through `services/tenant_deletion` in a bypass
scope, the result is read back from a second session, and another tenant reads
through the RLS-enforcing app role (`tenant_scope`). Only the object store's
delete is replaced, so the enumeration SQL is the real one.
"""
from __future__ import annotations

import re
import uuid
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.core.config import get_settings
from app.core.db import superadmin_scope, tenant_scope
from app.models.enums import Role, UserStatus
from app.models.tenant import Tenant
from app.models.user import User
from app.services import erasure, resume_storage, tenant_deletion
from tests.removal_sweep import BACKEND, REPO, sweep


@pytest.fixture
async def factory():
    engine = create_async_engine(get_settings().database_url, poolclass=NullPool)
    try:
        async with engine.connect():
            pass
    except OSError:
        await engine.dispose()
        pytest.skip("no database reachable at DATABASE_URL")
    yield async_sessionmaker(engine, expire_on_commit=False)
    await engine.dispose()


async def test_archive_hides_locks_keeps_and_schedules(factory, monkeypatch) -> None:
    a, b = uuid.uuid4(), uuid.uuid4()
    user, job, cand, prof = uuid.uuid4(), uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
    key = f"resumes/{uuid.uuid4().hex}.pdf"
    marker = uuid.uuid4().hex[:8]
    try:
        async with factory() as session, session.begin():
            async with superadmin_scope(session):
                for tid in (a, b):
                    await session.execute(
                        text("INSERT INTO tenants (id, name, domain, spf_dkim_status) "
                             "VALUES (:t, :n, :d, 'pending')"),
                        {"t": str(tid), "n": f"arch-{tid}", "d": f"{tid}.arch.test"},
                    )
                session.add(User(
                    id=user, tenant_id=a, role=Role.client, status=UserStatus.active,
                    email=f"arch-{marker}@arch.test",
                ))
                await session.flush()
                await session.execute(
                    text("INSERT INTO jobs (id, tenant_id, title, jd_json, status) "
                         "VALUES (:j, :t, 'Engineer', '{}'::jsonb, 'draft')"),
                    {"j": str(job), "t": str(a)},
                )
                # consent_databank true on purpose: still never shown to B.
                await session.execute(
                    text("INSERT INTO candidates (id, tenant_id, full_name, email, consent_databank) "
                         "VALUES (:c, :t, :n, :e, true)"),
                    {"c": str(cand), "t": str(a), "n": f"arch-{marker}",
                     "e": f"cand-{marker}@arch.test"},
                )
                await session.execute(
                    text("INSERT INTO profiles (id, candidate_id, source_tenant_id, resume_text, "
                         "resume_public_id, resume_storage_provider, resume_url) "
                         "VALUES (:p, :c, :t, 'resume', :k, :prov, :url)"),
                    {"p": str(prof), "c": str(cand), "t": str(a), "k": key,
                     "prov": resume_storage.STORAGE_PROVIDER, "url": f"s3://bucket/{key}"},
                )
                await session.execute(
                    text("INSERT INTO credit_ledger (id, tenant_id, event_type, subunits_delta, "
                         "idempotency_key) VALUES (:i, :t, 'completed_assessment', -60, :k)"),
                    {"i": str(uuid.uuid4()), "t": str(a), "k": f"arch-{marker}"},
                )

        async with factory() as session, session.begin():
            async with superadmin_scope(session):
                tenant = await session.get(Tenant, a)
                done = await tenant_deletion.archive_tenant(session, tenant, actor_user_id=None)
        assert done["users_locked"] == 1 and done["jobs_closed"] == 1

        async with factory() as session, session.begin():
            async with superadmin_scope(session):
                row = (await session.execute(text(
                    "SELECT t.status, t.objects_erase_due_at, t.deleted_at, "
                    "(SELECT status FROM users WHERE id = :u), "
                    "(SELECT closed_at FROM jobs WHERE id = :j), "
                    "(SELECT count(*) FROM credit_ledger WHERE tenant_id = :t), "
                    "(SELECT tenant_id FROM candidates WHERE id = :c), "
                    "(SELECT source_tenant_id FROM profiles WHERE id = :p) "
                    "FROM tenants t WHERE t.id = :t"
                ), {"u": str(user), "j": str(job), "t": str(a), "c": str(cand),
                    "p": str(prof)})).one()
        status, due, deleted_at, user_status, closed_at, ledger, cand_tenant, prof_tenant = row
        assert status == "deleted"
        days = get_settings().tenant_archive_object_retention_days
        assert abs((due - deleted_at) - timedelta(days=days)) < timedelta(seconds=1)
        assert user_status == "disabled" and closed_at is not None
        assert ledger == 1  # the payment ledger is kept
        assert cand_tenant == a and prof_tenant == a  # never released to NULL

        # Another tenant reads none of A's candidates or profiles (RLS).
        async with factory() as session, session.begin():
            async with tenant_scope(session, b):
                seen = (await session.execute(text(
                    "SELECT count(*) FROM candidates WHERE id = :c"), {"c": str(cand)})).scalar_one()
                seen += (await session.execute(text(
                    "SELECT count(*) FROM profiles WHERE id = :p"), {"p": str(prof)})).scalar_one()
        assert seen == 0

        # Not due yet: the sweep leaves it alone.
        async with factory() as session, session.begin():
            async with superadmin_scope(session):
                due_now = await tenant_deletion.tenants_due_for_erasure(session)
        assert a not in {t.id for t in due_now}

        deleted: list[str] = []

        def fake_delete(entry: dict[str, str]) -> bool:
            deleted.append(entry["key"])
            return True

        monkeypatch.setattr(erasure, "delete_object_verified", fake_delete)
        later = datetime.now(timezone.utc) + timedelta(days=days + 1)
        async with factory() as session, session.begin():
            async with superadmin_scope(session):
                due_later = [
                    t for t in await tenant_deletion.tenants_due_for_erasure(session, now=later)
                    if t.id == a
                ]
                assert len(due_later) == 1
                assert await tenant_deletion.erase_objects(session, due_later[0])
        assert key in deleted
        async with factory() as session, session.begin():
            async with superadmin_scope(session):
                erased = (await session.execute(text(
                    "SELECT objects_erased_at FROM tenants WHERE id = :t"), {"t": str(a)})).scalar_one()
        assert erased is not None
    finally:
        async with factory() as session, session.begin():
            async with superadmin_scope(session):
                for sql in (
                    "DELETE FROM profiles WHERE id = :p",
                    "DELETE FROM candidates WHERE id = :c",
                    "DELETE FROM tenants WHERE id IN (:a, :b)",
                ):
                    await session.execute(text(sql), {"p": str(prof), "c": str(cand),
                                                      "a": str(a), "b": str(b)})


#: The hard delete is gone; nothing in the product may remove a tenant row.
HARD_DELETE = re.compile(
    r"tenant_deletion\.delete_tenant|DELETE FROM tenants\b|session\.delete\(tenant\)"
    r"|Tenant\.__table__\.delete\("
)


def test_the_sweep_pattern_matches_a_sample() -> None:
    assert HARD_DELETE.search("await session.delete(tenant)")


def test_no_hard_tenant_delete_remains() -> None:
    roots = (BACKEND / "app", BACKEND / "scripts", REPO / "scripts", REPO / "infra")
    assert not sweep(HARD_DELETE, roots=roots)

"""Deleting a company archives it (W-43; SEC-D11, X-01).

Real Postgres: the archive runs through `services/tenant_deletion` in a bypass
scope, the result is read back from a second session, and another tenant reads
through the RLS-enforcing app role (`tenant_scope`). Only the object store's
delete is replaced, so the enumeration SQL is the real one.
"""
from __future__ import annotations

import re
import uuid
from datetime import timedelta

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
from tests.support.tenant_cleanup import purge_tenants_sql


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


async def _files_become_due(session, tenant: uuid.UUID) -> None:
    await session.execute(
        text("UPDATE tenants SET objects_erase_due_at = now() - interval '1 minute' "
             "WHERE id = :t"),
        {"t": str(tenant)},
    )


async def test_a_deleted_company_leaves_the_candidates_own_files(factory, monkeypatch) -> None:
    """W-43 schedules the COMPANY's files. A person with an account keeps their
    resume, photo, project files and verification documents (V-47) until they
    delete the profile themselves, and then those go."""
    a, person_user = uuid.uuid4(), uuid.uuid4()
    sourced, twin, person, elsewhere = (uuid.uuid4() for _ in range(4))
    mark = uuid.uuid4().hex
    company = f"resumes/{mark}-sourced"  # on two people this company sourced
    shared = f"resumes/{mark}-shared"  # also on a person outside this company
    own = {f"resumes/{mark}-own", f"photos/{mark}", f"project-intake/{mark}",
           f"bgv-documents/{mark}"}
    deleted: list[str] = []

    def fake_delete(entry: dict[str, str]) -> bool:
        deleted.append(entry["key"])
        return True

    monkeypatch.setattr(erasure, "delete_object_verified", fake_delete)

    async def _run(sql: str, **params) -> None:
        await session.execute(text(sql), {k: str(v) for k, v in params.items()})

    try:
        async with factory() as session, session.begin():
            async with superadmin_scope(session):
                await _run("INSERT INTO tenants (id, name, domain, spf_dkim_status) "
                           "VALUES (:t, :n, :d, 'pending')", t=a, n=f"own-{a}", d=f"{a}.arch.test")
                session.add(User(id=person_user, role=Role.candidate, status=UserStatus.active,
                                 email=f"{person}@arch.test"))
                await session.flush()
                for cand, tenant, keys in (
                    (sourced, a, (company, shared)), (twin, a, (company,)),
                    (person, a, (f"resumes/{mark}-own",)), (elsewhere, None, (shared,)),
                ):
                    await session.execute(
                        text("INSERT INTO candidates (id, tenant_id, full_name, email, "
                             "consent_databank) VALUES (:c, :t, 'P', :e, false)"),
                        {"c": str(cand), "t": str(tenant) if tenant else None,
                         "e": f"{cand}@arch.test"},
                    )
                    for key in keys:
                        await _run(
                            "INSERT INTO profiles (id, candidate_id, source_tenant_id, "
                            "resume_public_id, resume_storage_provider, resume_url) "
                            "VALUES (:p, :c, :t, :k, 's3', :u)",
                            p=uuid.uuid4(), c=cand, t=a, k=key, u=f"s3://bucket/{key}")
                await _run("UPDATE candidates SET user_id = :u, photo_key = :k WHERE id = :c",
                           u=person_user, k=f"photos/{mark}", c=person)
                await _run("INSERT INTO candidate_projects (id, candidate_id, name, description, "
                           "submission_kind, status, intake_objects_json) VALUES (:i, :c, 'P', "
                           "'A project.', 'files', 'processed', CAST(:o AS jsonb))",
                           i=uuid.uuid4(), c=person, o='[{"key": "project-intake/%s"}]' % mark)
                await _run("INSERT INTO candidate_bgv_documents (id, candidate_id, document_type, "
                           "object_key, original_filename, mime_type, size_bytes, sha256, "
                           "uploaded_at, created_at) VALUES (:i, :c, 'address_proof', :k, 'a.png', "
                           "'image/png', 1, :s, now(), now())",
                           i=uuid.uuid4(), c=person, k=f"bgv-documents/{mark}", s=mark * 2)
                await tenant_deletion.archive_tenant(
                    session, await session.get(Tenant, a), actor_user_id=None)
        async with factory() as session, session.begin():
            async with superadmin_scope(session):
                await _files_become_due(session, a)
                tenant = await session.get(Tenant, a)
                assert await tenant_deletion.erase_objects(session, tenant)
        assert deleted == [company]

        # The rows of the deleted company no longer hold a file back.
        async with factory() as session, session.begin():
            async with superadmin_scope(session):
                for cand in (person, elsewhere):
                    keys = await erasure.candidate_object_keys(session, cand)
                    await _run("DELETE FROM candidates WHERE id = :c", c=cand)
                    outcome = await erasure.delete_candidate_objects(session, keys)
                    assert outcome.remaining == ()
        assert set(deleted) == {company, shared} | own
    finally:
        async with factory() as session, session.begin():
            async with superadmin_scope(session):
                for cand in (sourced, twin, person, elsewhere):
                    await _run("DELETE FROM candidates WHERE id = :c", c=cand)
                await _run("DELETE FROM users WHERE id = :u", u=person_user)
                await _run(purge_tenants_sql("id = :t"), t=a)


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
        async with factory() as session, session.begin():
            async with superadmin_scope(session):
                await _files_become_due(session, a)
                due_later = [
                    t for t in await tenant_deletion.tenants_due_for_erasure(session)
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
                    purge_tenants_sql("id IN (:a, :b)"),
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

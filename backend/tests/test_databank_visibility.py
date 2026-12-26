"""SEC-A06: a tenant sees a self-registered candidate only by consent or its own link.

Real Postgres, read as the RLS-enforcing app role through `tenant_scope`.
"""
from __future__ import annotations

import uuid

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.core.config import get_settings
from app.core.db import superadmin_scope, tenant_scope
from tests.support.tenant_cleanup import purge_tenants_sql


async def _engine_or_skip():
    engine = create_async_engine(get_settings().database_url, pool_size=1, max_overflow=0)
    try:
        async with engine.connect():
            pass
    except Exception:  # noqa: BLE001 -- "no database here"
        await engine.dispose()
        pytest.skip("no database reachable")
    return engine


@pytest.mark.asyncio
async def test_a_tenant_reads_shared_candidates_only_by_consent_or_link() -> None:
    engine = await _engine_or_skip()
    factory = async_sessionmaker(engine, expire_on_commit=False)
    tenant_a, tenant_b, job = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
    names = {k: f"vis-{k}-{uuid.uuid4().hex[:8]}" for k in ("private", "public", "linked", "owned")}
    ids = {k: uuid.uuid4() for k in names}
    profiles = {k: uuid.uuid4() for k in names}
    try:
        async with factory() as session:
            async with session.begin():
                async with superadmin_scope(session):
                    for tid in (tenant_a, tenant_b):
                        await session.execute(
                            text("INSERT INTO tenants (id, name, domain, spf_dkim_status) VALUES (:t, :n, :d, 'pending')"),
                            {"t": str(tid), "n": f"vis-{tid}", "d": f"{tid}.vis.test"},
                        )
                    await session.execute(
                        text(
                            "INSERT INTO jobs (id, tenant_id, title, jd_json, status) "
                            "VALUES (:j, :t, 'Engineer', '{}'::jsonb, 'draft')"
                        ),
                        {"j": str(job), "t": str(tenant_a)},
                    )
                    for key, name in names.items():
                        owner = str(tenant_a) if key == "owned" else None
                        await session.execute(
                            text(
                                "INSERT INTO candidates (id, tenant_id, full_name, email, consent_databank) "
                                "VALUES (:c, :t, :n, :e, :consent)"
                            ),
                            {"c": str(ids[key]), "t": owner, "n": name, "e": f"{name}@vis.test",
                             "consent": key == "public"},
                        )
                        await session.execute(
                            text(
                                "INSERT INTO profiles (id, candidate_id, source_tenant_id, resume_text) "
                                "VALUES (:p, :c, :s, 'resume')"
                            ),
                            {"p": str(profiles[key]), "c": str(ids[key]), "s": owner},
                        )
                    await session.execute(
                        text(
                            "INSERT INTO job_candidate_links (id, tenant_id, job_id, candidate_id, profile_id, source) "
                            "VALUES (:l, :t, :j, :c, :p, 'manual')"
                        ),
                        {"l": str(uuid.uuid4()), "t": str(tenant_a), "j": str(job),
                         "c": str(ids["linked"]), "p": str(profiles["linked"])},
                    )

        async def visible(tenant: uuid.UUID) -> tuple[set[str], set[str]]:
            async with factory() as session:
                async with session.begin():
                    async with tenant_scope(session, tenant):
                        found = (await session.execute(
                            text("SELECT full_name FROM candidates WHERE full_name LIKE 'vis-%' AND id = ANY(:ids)"),
                            {"ids": [str(i) for i in ids.values()]},
                        )).scalars().all()
                        shown = (await session.execute(
                            text("SELECT c.full_name FROM profiles p JOIN candidates c ON c.id = p.candidate_id "
                                 "WHERE p.id = ANY(:ids)"),
                            {"ids": [str(i) for i in profiles.values()]},
                        )).scalars().all()
            return set(found), set(shown)

        outsider_candidates, outsider_profiles = await visible(tenant_b)
        # B holds no link and the others did not consent: only the consented one shows.
        assert outsider_candidates == {names["public"]}
        assert outsider_profiles == {names["public"]}

        own_candidates, own_profiles = await visible(tenant_a)
        assert own_candidates == {names["public"], names["linked"], names["owned"]}
        assert own_profiles == {names["public"], names["linked"], names["owned"]}
        assert names["private"] not in own_candidates  # positive control for the filter
    finally:
        async with factory() as session:
            async with session.begin():
                async with superadmin_scope(session):
                    await session.execute(text("DELETE FROM profiles WHERE id = ANY(:i)"), {"i": [str(i) for i in profiles.values()]})
                    await session.execute(text("DELETE FROM candidates WHERE id = ANY(:i)"), {"i": [str(i) for i in ids.values()]})
                    await session.execute(text(purge_tenants_sql("id = ANY(:i)")), {"i": [str(tenant_a), str(tenant_b)]})
        await engine.dispose()

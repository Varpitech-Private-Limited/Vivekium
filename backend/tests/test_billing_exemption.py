"""The internal-company billing exemption against real Postgres (register C-12).

Needs the test database (migration 0146 applied). The pure half of the grant
script's verification is `test_billing_exemption_cli.py`.

Two properties matter and both are silent when they break:

* a leak: a non-exempt tenant stops being refused and nobody is billed;
* a forgery: something other than the operator script sets the exemption.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.core.config import get_settings
from app.models.billing import EVENT_COMPLETED, ROLE_STEM
from app.scripts import grant_internal_billing_exemption as cli
from app.services import credits, entitlements
from tests.support.tenant_cleanup import purge_tenants_sql


@pytest.fixture(autouse=True)
def _fresh_app_engine():
    """The grant script uses the application's cached engine, whose pool is
    bound to the event loop that first used it; each async test has its own."""
    import app.core.db as db

    db._engine = None
    db._session_factory = None
    yield
    db._engine = None
    db._session_factory = None


async def _factory_or_skip():
    engine = create_async_engine(get_settings().database_url)
    try:
        async with engine.connect():
            pass
    except Exception:  # noqa: BLE001 -- no database reachable
        await engine.dispose()
        pytest.skip("no database reachable")
    return engine, async_sessionmaker(engine, expire_on_commit=False)


async def _scope(session, *, operator: bool = False) -> None:
    await session.execute(text("SELECT set_config('app.bypass_rls', 'on', false)"))
    await session.execute(
        text("SELECT set_config('app.operator', :v, false)"), {"v": "on" if operator else "off"}
    )


async def _tenant(session, *, exempt: bool = False, domain: str | None = None) -> uuid.UUID:
    tenant_id = uuid.uuid4()
    await session.execute(
        text(
            "INSERT INTO tenants (id, name, domain, spf_dkim_status, billing_exemption) "
            "VALUES (:id, :name, :domain, 'pending', :ex)"
        ),
        {
            "id": str(tenant_id),
            "name": f"Exemption Test {tenant_id.hex[:8]}",
            "domain": domain or f"{tenant_id.hex[:12]}.exempt.test",
            "ex": "internal" if exempt else None,
        },
    )
    return tenant_id


@pytest.mark.asyncio
@pytest.mark.parametrize("action", sorted(entitlements.ACTIONS))
async def test_exempt_is_never_refused_and_a_plain_tenant_still_is(action: str) -> None:
    engine, factory = await _factory_or_skip()
    try:
        async with factory() as session:
            await _scope(session, operator=True)
            plain = await _tenant(session)
            exempt = await _tenant(session, exempt=True)
            kwargs = {"role_classification": ROLE_STEM, "count": 50}
            assert await entitlements.restriction_reason(session, plain, action, **kwargs), (
                f"a plain tenant at zero credit may do {action}: the exemption leaked"
            )
            assert await entitlements.restriction_reason(session, exempt, action, **kwargs) is None
            await session.rollback()
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_usage_is_still_ledgered_for_an_exempt_tenant() -> None:
    engine, factory = await _factory_or_skip()
    try:
        async with factory() as session:
            await _scope(session, operator=True)
            exempt = await _tenant(session, exempt=True)
            entry = await credits.consume(
                session, tenant_id=exempt, event_type=EVENT_COMPLETED,
                idempotency_key=f"exempt-usage-{exempt}",
            )
            assert entry is not None
            assert await credits.balance_subunits(session, exempt) < 0
            assert await credits.has_positive_balance(session, exempt)
            summary = await credits.summarize(session, exempt)
            assert summary.unlimited is True and summary.in_deficit is False
            await session.rollback()
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_the_guard_refuses_everyone_but_the_operator_script() -> None:
    engine, factory = await _factory_or_skip()
    try:
        async with factory() as session:
            await _scope(session)  # bypass on, operator off: the application's reach
            with pytest.raises(DBAPIError, match="operator only"):
                async with session.begin_nested():
                    await _tenant(session, exempt=True)
            plain = await _tenant(session)
            with pytest.raises(DBAPIError, match="operator only"):
                async with session.begin_nested():
                    await session.execute(
                        text("UPDATE tenants SET billing_exemption = 'internal' WHERE id = :t"),
                        {"t": str(plain)},
                    )
            with pytest.raises(DBAPIError, match="operator only"):
                async with session.begin_nested():
                    await session.execute(
                        text(
                            "UPDATE tenants SET billing_exemption_reason = 'x' WHERE id = :t"
                        ),
                        {"t": str(plain)},
                    )
            # Every other column still updates normally.
            await session.execute(
                text("UPDATE tenants SET credit_warning_1_sent = TRUE WHERE id = :t"),
                {"t": str(plain)},
            )
            # The CHECK admits only 'internal'.
            await _scope(session, operator=True)
            with pytest.raises(DBAPIError):
                async with session.begin_nested():
                    await session.execute(
                        text("UPDATE tenants SET billing_exemption = 'free' WHERE id = :t"),
                        {"t": str(plain)},
                    )
            await session.execute(
                text("UPDATE tenants SET billing_exemption = 'internal' WHERE id = :t"),
                {"t": str(plain)},
            )
            await session.rollback()
    finally:
        await engine.dispose()


# ── The script, end to end, on committed rows ───────────────────────────────

async def _company(factory, *, domain: str, owner: str, verified: bool = True) -> uuid.UUID:
    """A committed tenant, its `client` user and its registration."""
    from app.core.db import superadmin_scope
    from app.models.company_registration import CompanyRegistration
    from app.models.enums import Role, UserStatus
    from app.models.tenant import Tenant
    from app.models.user import User

    tenant_id, user_id = uuid.uuid4(), uuid.uuid4()
    async with factory() as session, session.begin():
        async with superadmin_scope(session):
            session.add(Tenant(id=tenant_id, name=f"Grant Test {tenant_id.hex[:8]}", domain=domain))
            await session.flush()
            session.add(User(
                id=user_id, tenant_id=tenant_id, role=Role.client, email=owner,
                status=UserStatus.active,
            ))
            await session.flush()
            session.add(CompanyRegistration(
                email=owner, first_name="A", last_name="B", phone="+919876543210",
                company_name="Grant Test", industry="Technology",
                status="email_verified" if verified else "email_verification_pending",
                email_verified_at=datetime.now(timezone.utc) if verified else None,
                tenant_id=tenant_id, user_id=user_id,
            ))
    return tenant_id


async def _drop(factory, tenant_id: uuid.UUID) -> None:
    from app.core.db import superadmin_scope

    async with factory() as session, session.begin():
        async with superadmin_scope(session):
            for sql in (
                "DELETE FROM company_registrations WHERE tenant_id = :t",
                "DELETE FROM users WHERE tenant_id = :t",
                purge_tenants_sql("id = :t"),
            ):
                await session.execute(text(sql), {"t": str(tenant_id)})


async def _read(factory, tenant_id: uuid.UUID) -> tuple[str | None, int]:
    """The committed exemption and the audit rows, from a second connection."""
    async with factory() as session:
        await _scope(session)
        exemption = (
            await session.execute(
                text("SELECT billing_exemption FROM tenants WHERE id = :t"), {"t": str(tenant_id)}
            )
        ).scalar()
        audits = (
            await session.execute(
                text(
                    "SELECT count(*) FROM audit_log WHERE tenant_id = :t "
                    "AND action IN ('billing_exemption_granted', 'billing_exemption_revoked')"
                ),
                {"t": str(tenant_id)},
            )
        ).scalar_one()
        return exemption, audits


@pytest.mark.asyncio
async def test_the_script_grants_audits_and_revokes() -> None:
    engine, factory = await _factory_or_skip()
    suffix = uuid.uuid4().hex[:10]
    domain, admin = f"grant-{suffix}.test", f"admin@grant-{suffix}.test"
    tenant_id = await _company(factory, domain=domain, owner=admin)
    try:
        args = {"domain": domain, "admin_email": admin, "reason": "test"}
        status, lines = await cli.run(**args, apply=False)
        assert status == 0 and "DRY RUN" in lines[0]
        assert await _read(factory, tenant_id) == (None, 0), "a dry run wrote"

        assert (await cli.run(**args, apply=True))[0] == 0
        assert await _read(factory, tenant_id) == ("internal", 1)
        async with factory() as session:
            await _scope(session)
            assert await credits.has_positive_balance(session, tenant_id)

        assert (await cli.run(**args, apply=True))[0] == 0  # nothing to do, no second row
        assert await _read(factory, tenant_id) == ("internal", 1)

        assert (await cli.run(domain=domain, admin_email=None, reason=None, apply=True, revoke=True))[0] == 0
        assert await _read(factory, tenant_id) == (None, 2)
    finally:
        await _drop(factory, tenant_id)
        await engine.dispose()


@pytest.mark.asyncio
async def test_the_script_refuses_and_writes_nothing() -> None:
    engine, factory = await _factory_or_skip()
    suffix = uuid.uuid4().hex[:10]
    domain, admin = f"refuse-{suffix}.test", f"admin@refuse-{suffix}.test"
    tenant_id = await _company(factory, domain=domain, owner=admin)
    unverified = await _company(
        factory, domain=f"pending-{suffix}.test", owner=f"admin@pending-{suffix}.test",
        verified=False,
    )
    try:
        for kwargs in (
            {"domain": domain, "admin_email": f"other@refuse-{suffix}.test"},  # wrong admin
            {"domain": domain, "admin_email": "admin@gmail.com"},  # wrong email domain
            {"domain": f"unknown-{suffix}.test", "admin_email": f"admin@unknown-{suffix}.test"},
            {"domain": f"pending-{suffix}.test", "admin_email": f"admin@pending-{suffix}.test"},
            {"domain": domain, "admin_email": admin, "reason": " "},  # no reason
        ):
            status, lines = await cli.run(**{"reason": "test", **kwargs}, apply=True)
            assert status == 2 and lines[0].startswith("REFUSED"), kwargs
        assert await _read(factory, tenant_id) == (None, 0)
        assert await _read(factory, unverified) == (None, 0)
        # Two tenants cannot share a domain: `tenants.domain` is UNIQUE, so the
        # "more than one" refusal is covered by the pure test only.
    finally:
        await _drop(factory, tenant_id)
        await _drop(factory, unverified)
        await engine.dispose()


@pytest.mark.asyncio
async def test_the_migrate_function_runs_the_grant_script(monkeypatch):
    """The production database is private: this is the only route to the script."""
    from app.scripts import grant_internal_billing_exemption as script
    from app.workers.entrypoints import migrate

    url = get_settings().database_url
    request = {"domain": "nobody.test", "admin_email": "admin@nobody.test", "reason": "r"}
    out = await migrate.grant_billing_exemption(url, request)
    assert out["status"] == 2 and out["lines"] == ["REFUSED: no tenant has that domain."]

    seen: dict = {}

    async def fake_run(**kw):
        seen.update(kw)
        return 0, []

    monkeypatch.setattr(script, "run", fake_run)
    await migrate.grant_billing_exemption(url, {**request, "apply": "false"})
    assert seen["apply"] is False  # only a real JSON true writes

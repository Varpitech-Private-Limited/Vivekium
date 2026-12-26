"""Billing and credit rows never vanish with their tenant (SEC-D11, 0173).

Migration 0173 turned eight ON DELETE CASCADE keys into RESTRICT. The first
test pins the rule in the catalogue; the second proves it on real rows: a plain
tenant delete is refused while any billing row names the tenant, and the one
teardown path tests use (`purge_tenants_sql`) removes every billing table the
key now guards, checked from a second connection.
"""
from __future__ import annotations

import uuid

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from app.models.billing import EVENT_COMPLETED, SUBUNITS_PER_CREDIT
from app.services import credits
from tests.support.tenant_cleanup import BILLING_TABLES, purge_tenants_sql
from tests.test_billing import _factory_or_skip, _tenant
from tests.test_credit_lots import _bypass, _insert_lot, _seed_balance

RESTRICTED = (
    "billing_transactions_tenant_id_fkey",
    "credit_ledger_tenant_id_fkey",
    "credit_purchases_tenant_id_fkey",
    "credit_lots_tenant_id_fkey",
    "credit_lot_draws_tenant_id_fkey",
    "credit_lots_ledger_entry_id_fkey",
    "credit_lot_draws_ledger_entry_id_fkey",
    "credit_lot_draws_lot_id_fkey",
)


@pytest.mark.asyncio
async def test_every_billing_key_is_on_delete_restrict() -> None:
    engine, factory = await _factory_or_skip()
    try:
        async with factory() as session:
            rules = dict(
                (
                    await session.execute(
                        text(
                            "SELECT conname, confdeltype::text FROM pg_constraint "
                            "WHERE contype = 'f' AND conname = ANY(:names)"
                        ),
                        {"names": list(RESTRICTED)},
                    )
                ).all()
            )
        assert rules == {name: "r" for name in RESTRICTED}
    finally:
        await engine.dispose()


async def _billing_counts(session, tenant_id: uuid.UUID) -> dict[str, int]:
    counts = {}
    for table in BILLING_TABLES:
        counts[table] = (
            await session.execute(
                text(f"SELECT count(*) FROM {table} WHERE tenant_id = :t"),
                {"t": str(tenant_id)},
            )
        ).scalar_one()
    return counts


@pytest.mark.asyncio
async def test_a_tenant_with_billing_rows_cannot_be_deleted_only_purged() -> None:
    engine, factory = await _factory_or_skip()
    try:
        async with factory() as session:
            await _bypass(session)
            tenant_id = await _tenant(session)
            await _seed_balance(session, tenant_id, SUBUNITS_PER_CREDIT)
            await _insert_lot(
                session, tenant_id, subunits=SUBUNITS_PER_CREDIT,
                age_days=1, expires_in_days=89,
            )
            await session.execute(
                text(
                    "INSERT INTO billing_transactions (tenant_id, status, transaction_type) "
                    "VALUES (:t, 'success', 'credit_pack')"
                ),
                {"t": str(tenant_id)},
            )
            await session.execute(
                text(
                    "INSERT INTO credit_purchases (id, tenant_id, pack_slug, "
                    "credits_purchased, subtotal_inr, gst_inr, total_inr) "
                    "VALUES (:id, :t, 'starter', 1, 100, 18, 118)"
                ),
                {"id": str(uuid.uuid4()), "t": str(tenant_id)},
            )
            await session.commit()
            assert await credits.consume(
                session,
                tenant_id=tenant_id,
                event_type=EVENT_COMPLETED,
                idempotency_key=f"restrict:{tenant_id}",
            )
            await session.commit()
            # Every guarded table holds a row, so the purge below is tested on all five.
            assert min((await _billing_counts(session, tenant_id)).values()) > 0

            with pytest.raises(IntegrityError, match="violates foreign key constraint"):
                await session.execute(
                    text("DELETE FROM tenants WHERE id = :t"), {"t": str(tenant_id)}
                )
            await session.rollback()

            await _bypass(session)
            await session.execute(text(purge_tenants_sql("id = :t")), {"t": str(tenant_id)})
            await session.commit()

        async with factory() as second:
            await _bypass(second)
            assert await _billing_counts(second, tenant_id) == dict.fromkeys(
                BILLING_TABLES, 0
            )
            assert (
                await second.execute(
                    text("SELECT count(*) FROM tenants WHERE id = :t"),
                    {"t": str(tenant_id)},
                )
            ).scalar_one() == 0
    finally:
        await engine.dispose()

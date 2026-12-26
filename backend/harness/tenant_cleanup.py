"""The one way a test or a harness world teardown removes a tenant row.

Billing and credit rows are to become ON DELETE RESTRICT onto their tenant
and ledger parents (SEC-D11, register H-06): then a plain `DELETE FROM tenants`
is refused while a payment, ledger entry, purchase, lot or draw still names
the tenant. The key change ships one release after this helper, so the
previous release's own teardown already uses it when the CI job "Previous
release on the new schema" runs it against the new keys.
The product never deletes a tenant (it archives, register W-43); only test
teardown does, and it removes those rows explicitly, here, rather than by
loosening the key.

One statement, so it drops into any `execute(text(...), params)` call shape:
the data-modifying CTEs remove the billing rows and the tenant together, and
the RESTRICT checks run at the end of the statement, when no child is left.
"""
from __future__ import annotations

#: Every billing table keyed onto `tenants` (RESTRICT under H-06), children first.
BILLING_TABLES = (
    "credit_lot_draws",
    "credit_lots",
    "credit_ledger",
    "credit_purchases",
    "billing_transactions",
)


def purge_tenants_sql(where: str) -> str:
    """`DELETE FROM tenants WHERE <where>`, billing rows included.

    `where` is the caller's condition on `tenants`, bind parameters and all,
    for example `"id = :t"` or `"id = ANY(:ids)"`.
    """
    purges = ",\n".join(
        f"purge_{table} AS (DELETE FROM {table} WHERE tenant_id IN (SELECT id FROM doomed))"
        for table in BILLING_TABLES
    )
    return (
        f"WITH doomed AS MATERIALIZED (SELECT id FROM tenants WHERE {where}),\n"
        f"{purges}\n"
        "DELETE FROM tenants WHERE id IN (SELECT id FROM doomed)"
    )

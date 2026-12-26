"""Billing and credit rows outlive a tenant delete (security finding SEC-D11).

Revision ID: 0173_billing_fk_restrict
Revises: 0172_outcome_records

Every foreign key below was ON DELETE CASCADE, so one `DELETE FROM tenants`
(or of a ledger row) silently erased the money trail: payments, the credit
ledger, purchases, lots and draws. No application path deletes a tenant (a
company is archived, register W-43), so the cascade served nothing but test
cleanup. Each becomes ON DELETE RESTRICT: the delete is refused while a
billing row still points at its parent.

Constraint-only. The downgrade restores CASCADE.
"""
from __future__ import annotations

from alembic import op

revision = "0173_billing_fk_restrict"
down_revision = "0172_outcome_records"
branch_labels = None
depends_on = None

# (table, column, referenced table). Constraint names are PostgreSQL's
# defaults, `<table>_<column>_fkey`, verified on a migrated database.
FOREIGN_KEYS = (
    ("billing_transactions", "tenant_id", "tenants"),
    ("credit_ledger", "tenant_id", "tenants"),
    ("credit_purchases", "tenant_id", "tenants"),
    ("credit_lots", "tenant_id", "tenants"),
    ("credit_lots", "ledger_entry_id", "credit_ledger"),
    ("credit_lot_draws", "tenant_id", "tenants"),
    ("credit_lot_draws", "ledger_entry_id", "credit_ledger"),
    ("credit_lot_draws", "lot_id", "credit_lots"),
)


def _set_rule(rule: str) -> None:
    for table, column, parent in FOREIGN_KEYS:
        name = f"{table}_{column}_fkey"
        op.execute(
            f"ALTER TABLE {table} DROP CONSTRAINT {name}, "
            f"ADD CONSTRAINT {name} FOREIGN KEY ({column}) "
            f"REFERENCES {parent}(id) ON DELETE {rule}"
        )


def upgrade() -> None:
    _set_rule("RESTRICT")


def downgrade() -> None:
    _set_rule("CASCADE")

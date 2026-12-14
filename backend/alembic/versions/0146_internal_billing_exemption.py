"""Internal-company billing exemption: a column, guarded, never a runtime flag.

Revision ID: 0146_internal_billing_exemption
Revises: 0145_mailbox_connections

Owner statement 2026-12-14 (register C-12). Additive only: the previous
release runs on this schema.

1. `tenants.billing_exemption` (NULL or `internal`, by CHECK) with its
   `_reason`, `_granted_at` and `_granted_by`. NOT `is_demo`: that column means
   "demonstration company". The exemption covers billing REFUSALS and alarms
   only; usage is still ledgered (`credits.is_billing_exempt`).
2. `tenants_billing_exemption_guard`, a BEFORE INSERT OR UPDATE trigger. The
   application role is granted UPDATE on the whole row, and a column cannot be
   revoked back out of a table-level grant, so the guard refuses any change to
   the four columns unless BOTH `app.bypass_rls` and `app.operator` are `on`.
   Only `app.scripts.grant_internal_billing_exemption` sets `app.operator`.
3. The seed: if the registered tenant of straftstudio.com exists AND has its
   `client` user at admin@straftstudio.com, it is exempted. If it does not
   exist yet, nothing happens (the company registers through the product and
   the operator script grants it). Re-running changes nothing.

Downgrade drops the trigger, the CHECK and the columns.
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0146_internal_billing_exemption"
down_revision = "0145_mailbox_connections"
branch_labels = None
depends_on = None

_COLUMNS = (
    "billing_exemption",
    "billing_exemption_reason",
    "billing_exemption_granted_at",
    "billing_exemption_granted_by",
)

_GUARD = """
CREATE OR REPLACE FUNCTION tenants_billing_exemption_guard()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    IF current_setting('app.bypass_rls', true) = 'on'
       AND current_setting('app.operator', true) = 'on' THEN
        RETURN NEW;
    END IF;
    IF TG_OP = 'INSERT' THEN
        IF NEW.billing_exemption IS NOT NULL
           OR NEW.billing_exemption_reason IS NOT NULL
           OR NEW.billing_exemption_granted_at IS NOT NULL
           OR NEW.billing_exemption_granted_by IS NOT NULL THEN
            RAISE EXCEPTION 'tenants: the billing exemption is set by an operator only'
                USING ERRCODE = 'restrict_violation';
        END IF;
    ELSIF NEW.billing_exemption IS DISTINCT FROM OLD.billing_exemption
       OR NEW.billing_exemption_reason IS DISTINCT FROM OLD.billing_exemption_reason
       OR NEW.billing_exemption_granted_at IS DISTINCT FROM OLD.billing_exemption_granted_at
       OR NEW.billing_exemption_granted_by IS DISTINCT FROM OLD.billing_exemption_granted_by THEN
        RAISE EXCEPTION 'tenants %: the billing exemption is set by an operator only', OLD.id
            USING ERRCODE = 'restrict_violation';
    END IF;
    RETURN NEW;
END;
$$
"""

# FORCE RLS on tenants and users would read both as empty without the flag.
_SEED = """
DO $$
BEGIN
    PERFORM set_config('app.bypass_rls', 'on', true);
    PERFORM set_config('app.operator', 'on', true);
    UPDATE tenants t
       SET billing_exemption = 'internal',
           billing_exemption_reason = 'Owner statement 2026-12-14: Straft Studio is an internal company',
           billing_exemption_granted_at = now(),
           billing_exemption_granted_by = 'migration 0146'
     WHERE t.domain = 'straftstudio.com'
       AND t.billing_exemption IS NULL
       AND EXISTS (
           SELECT 1 FROM users u
            WHERE u.tenant_id = t.id
              AND u.role = 'client'
              AND lower(u.email) = 'admin@straftstudio.com'
       );
END $$
"""


def upgrade() -> None:
    op.add_column("tenants", sa.Column("billing_exemption", sa.String(30), nullable=True))
    op.add_column("tenants", sa.Column("billing_exemption_reason", sa.Text(), nullable=True))
    op.add_column(
        "tenants",
        sa.Column("billing_exemption_granted_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "tenants", sa.Column("billing_exemption_granted_by", sa.String(100), nullable=True)
    )
    op.create_check_constraint(
        "ck_tenants_billing_exemption",
        "tenants",
        "billing_exemption IS NULL OR billing_exemption IN ('internal')",
    )
    op.execute(_SEED)
    op.execute(_GUARD)
    op.execute(
        """
        CREATE TRIGGER trg_tenants_billing_exemption_guard
        BEFORE INSERT OR UPDATE ON tenants
        FOR EACH ROW EXECUTE FUNCTION tenants_billing_exemption_guard()
        """
    )


def downgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS trg_tenants_billing_exemption_guard ON tenants")
    op.execute("DROP FUNCTION IF EXISTS tenants_billing_exemption_guard()")
    op.drop_constraint("ck_tenants_billing_exemption", "tenants", type_="check")
    for column in reversed(_COLUMNS):
        op.drop_column("tenants", column)

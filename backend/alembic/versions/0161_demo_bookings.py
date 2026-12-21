"""Product demo bookings from Cal.com, and the capability that manages them.

Revision ID: 0161_demo_bookings
Revises: 0160_candidate_walkthrough

1. `demo_bookings`: platform data with no tenant, so RLS is enabled and FORCED
   with a BYPASS-ONLY policy, as `company_registrations` (0134).
2. `manage_demo_bookings` as a GLOBAL `role_permissions` row for super_admin,
   as `handle_support_threads` (0093). Never in the per-tenant matrix.

The downgrade refuses while any booking exists.
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import ARRAY, UUID

revision = "0161_demo_bookings"
down_revision = "0160_candidate_walkthrough"
branch_labels = None
depends_on = None

TABLE = "demo_bookings"
CAPABILITY = "manage_demo_bookings"
_BYPASS = "current_setting('app.bypass_rls', true) = 'on'"


def _at(name: str, **kwargs) -> sa.Column:
    return sa.Column(name, sa.DateTime(timezone=True), **kwargs)


def upgrade() -> None:
    op.create_table(
        TABLE,
        sa.Column("id", UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("booking_uid", sa.String(255), nullable=False, unique=True),
        sa.Column("superseded_uids", ARRAY(sa.Text), nullable=False, server_default=sa.text("'{}'")),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("email", sa.String(320), nullable=False),
        sa.Column("company", sa.String(255), nullable=True),
        sa.Column("consent", sa.Boolean, nullable=True),
        _at("start_time", nullable=False),
        _at("end_time", nullable=False),
        sa.Column("meeting_url", sa.Text, nullable=True),
        sa.Column("status", sa.String(20), nullable=False),
        _at("last_event_at", nullable=False),
        sa.Column(
            "outcome_by", UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True,
        ),
        _at("outcome_at", nullable=True),
        _at("created_at", server_default=sa.text("now()"), nullable=False),
        _at("updated_at", server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint(
            "status IN ('booked', 'rescheduled', 'cancelled', 'ended', 'held', 'no_show')",
            name="ck_demo_bookings_status",
        ),
    )
    op.execute(f"ALTER TABLE {TABLE} ENABLE ROW LEVEL SECURITY")
    op.execute(f"ALTER TABLE {TABLE} FORCE ROW LEVEL SECURITY")
    op.execute(
        f"CREATE POLICY {TABLE}_bypass_only ON {TABLE} USING ({_BYPASS}) WITH CHECK ({_BYPASS})"
    )
    op.execute(f"GRANT SELECT, INSERT, UPDATE, DELETE ON {TABLE} TO pickready_app")

    op.execute("SELECT set_config('app.bypass_rls', 'on', true)")
    op.execute(
        f"""
        INSERT INTO role_permissions (id, tenant_id, role, capability, allowed)
        SELECT gen_random_uuid(), NULL, 'super_admin', '{CAPABILITY}', true
        WHERE NOT EXISTS (
            SELECT 1 FROM role_permissions
            WHERE tenant_id IS NULL AND role = 'super_admin' AND capability = '{CAPABILITY}'
        )
        """
    )


def downgrade() -> None:
    op.execute(
        f"""
        DO $$
        DECLARE n bigint;
        BEGIN
            PERFORM set_config('app.bypass_rls', 'on', true);
            SELECT count(*) INTO n FROM {TABLE};
            IF n > 0 THEN
                RAISE EXCEPTION '{TABLE}: % booking(s) exist, and this downgrade will not delete them.', n;
            END IF;
        END $$;
        """
    )
    op.execute(f"DELETE FROM role_permissions WHERE capability = '{CAPABILITY}'")
    op.drop_table(TABLE)

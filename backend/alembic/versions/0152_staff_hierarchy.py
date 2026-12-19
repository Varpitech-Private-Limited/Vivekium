"""The staff hierarchy: reporting lines, ownership transfer, staff audit log.

Revision ID: 0152_staff_hierarchy
Revises: 0151_tenant_archive

Additive only: the previous release ignores the column and the new rows.

1. `users.reports_to_id`, nullable, the org chart's one source. No backfill: a
   line nobody set is not invented.
2. `transfer_ownership` (the Company Owner alone) and `view_staff_audit` (the
   owner and the tier beneath), seeded as global template rows. Literals, not
   imported constants, the convention of every seed migration.

Downgrade drops the column and leaves the permission rows, as every earlier
seed migration does.
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import UUID

revision = "0152_staff_hierarchy"
down_revision = "0151_tenant_archive"
branch_labels = None
depends_on = None

ROLES = (
    "client",
    "recruitment_manager",
    "hr_manager",
    "recruiter",
    "hiring_manager",
    "interview_manager",
    "ceo",
    "md",
    "functional_head",
)
GRANTED = {
    "transfer_ownership": ("client",),
    "view_staff_audit": ("client", "recruitment_manager", "hr_manager"),
}


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column(
            "reports_to_id",
            UUID(as_uuid=True),
            sa.ForeignKey(
                "users.id", name="fk_users_reports_to_id", ondelete="SET NULL"
            ),
            nullable=True,
        ),
    )
    op.create_index("ix_users_reports_to_id", "users", ["reports_to_id"])

    for capability, granted in GRANTED.items():
        for role in ROLES:
            allowed = "true" if role in granted else "false"
            where = (
                f"tenant_id IS NULL AND role = '{role}' "
                f"AND capability = '{capability}'"
            )
            op.execute(f"UPDATE role_permissions SET allowed = {allowed} WHERE {where}")
            op.execute(
                "INSERT INTO role_permissions (id, tenant_id, role, capability, allowed) "
                f"SELECT gen_random_uuid(), NULL, '{role}', '{capability}', {allowed} "
                f"WHERE NOT EXISTS (SELECT 1 FROM role_permissions WHERE {where})"
            )


def downgrade() -> None:
    op.drop_index("ix_users_reports_to_id", table_name="users")
    op.drop_constraint("fk_users_reports_to_id", "users", type_="foreignkey")
    op.drop_column("users", "reports_to_id")
